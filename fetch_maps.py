#!/usr/bin/env python3
"""Download the current official network maps from the open-data hubs.

Usage: python3 fetch_maps.py OUTDIR [PREVIOUS_INDEX_URL]

Each source in SOURCES is a CKAN dataset. The script reads its resource list through the CKAN API
(package_show), keeps the PDFs that are still current (skips anything marked superseded or historic, and
keeps only the newest copy of each map), downloads them into OUTDIR, and writes:
  OUTDIR/maps.json   - one entry per map: title, file, source page, effective date text, size, sha256, changed
  OUTDIR/index.html  - a plain list of the maps with links, newest changes first
If PREVIOUS_INDEX_URL (the maps.json from the last run) is given, maps whose file changed are marked as new.
A source that fails is skipped; the script fails only if no map at all was downloaded.
"""
import sys, os, re, json, hashlib, subprocess, html, datetime

# (hub label, list of CKAN package_show addresses to try in order - the first that answers is used)
SOURCES = [
    ('NSW', [
        'https://opendata.transport.nsw.gov.au/data/api/3/action/package_show?id=network-maps',
        'https://data.nsw.gov.au/data/api/3/action/package_show?id=2-network-maps',
        'https://data.gov.au/data/api/3/action/package_show?id=nsw-2-network-maps',
    ]),
]

# maps the hub still lists without saying they are superseded, but that a newer map has replaced
REPLACED = re.compile(r'^Sydney Trains Network Map', re.I)  # replaced by the "Sydney Rail Network Map"
OLD = re.compile(r'supersed|historic|no longer|replaced|archived', re.I)
# a range like "23 Aug 2020 to 23 Oct 2021" or "20/12/2024 - 01/12/2025" marks a map that has ended
RANGE = re.compile(r'\b(19|20)\d\d\b.{0,25}?\b(to|until|-|–)\s+\d{1,2}(st|nd|rd|th)?[ /.-]?\w*[ /.-]?(19|20)\d\d'
                   r'|\d{1,2}/\d{1,2}/(19|20)\d\d\s*(-|–|to|until)\s*\d{1,2}/\d{1,2}/(19|20)\d\d', re.I)
MONTHS = {m: i for i, m in enumerate(
    'jan feb mar apr may jun jul aug sep oct nov dec'.split(), 1)}


def curl(url, out=None):
    args = ['curl', '-sSfL', '--retry', '3', '--max-time', '300', '-A', 'theodorotb.org map fetcher']
    if out:
        subprocess.run(args + ['-o', out, url], check=True)
        return None
    return subprocess.run(args + [url], capture_output=True, check=True).stdout


def package(urls):
    for u in urls:
        try:
            j = json.loads(curl(u))
            if j.get('success'):
                print('  using', u)
                return j['result']
        except Exception as e:
            print('  failed', u, '-', e)
    return None


def is_pdf(r):
    return (r.get('format') or '').upper() == 'PDF' or (r.get('url') or '').lower().split('?')[0].endswith('.pdf')


def is_current(r):
    text = f"{r.get('name') or ''} {r.get('description') or ''}"
    return not OLD.search(text) and not RANGE.search(text)


def effective(r):
    """The 'effective' date written in the title or description, as text (or '')."""
    text = f"{r.get('name') or ''} {r.get('description') or ''}"
    m = re.search(r'(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\s+((?:19|20)\d\d)', text)
    if m and m.group(2)[:3].lower() in MONTHS:
        return f'{int(m.group(1))} {m.group(2)[:3].title()} {m.group(3)}'
    m = re.search(r'\b([A-Za-z]{3,9})\s+((?:19|20)\d\d)\b', text)
    if m and m.group(1)[:3].lower() in MONTHS:
        return f'{m.group(1)[:3].title()} {m.group(2)}'
    return ''


def base_title(name):
    """Map title without its date or 'No Header' tag, used to keep one copy of each map."""
    t = re.sub(r'\(.*?\)', '', name)
    t = re.sub(r'[-–,]?\s*(effective\s*)?(from\s*)?\d{1,2}(st|nd|rd|th)?\s+[A-Za-z]+\s+(19|20)\d\d', '', t, flags=re.I)
    t = re.sub(r'[-–,]?\s*[A-Za-z]+\s+(19|20)\d\d', '', t)
    return re.sub(r'\s+', ' ', t).strip(' -–,').lower()


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:80] or 'map'


def stamp(r):
    return r.get('last_modified') or r.get('metadata_modified') or r.get('created') or ''


def rank(r):
    """Newer effective date first, then newer upload: picks the current copy among maps with the same title."""
    e = effective(r).split()
    d = (int(e[-1]), MONTHS[e[-2].lower()], int(e[0]) if len(e) == 3 else 1) if e else (0, 0, 0)
    return (d, stamp(r))


def main():
    outdir = sys.argv[1]
    prev = {}
    if len(sys.argv) > 2:
        try:
            prev = {m['file']: m for m in json.loads(curl(sys.argv[2]))['maps']}
        except Exception as e:
            print('no previous index:', e)
    os.makedirs(outdir, exist_ok=True)
    maps, used = [], set()
    for hub, urls in SOURCES:
        print(hub)
        pkg = package(urls)
        if not pkg:
            print('  skipped: no hub answered'); continue
        page = (pkg.get('url') or '').strip() or urls[0]
        best = {}
        for r in pkg.get('resources', []):
            if not (is_pdf(r) and is_current(r)) or REPLACED.search((r.get('name') or '').strip()):
                continue
            key = (base_title(r.get('name') or ''), 'no header' in (r.get('name') or '').lower())
            if key not in best or rank(r) > rank(best[key]):
                best[key] = r
        for r in sorted(best.values(), key=lambda r: (r.get('name') or '').lower()):
            name = (r.get('name') or 'Map').strip()
            fn = f'{hub.lower()}-{slug(name)}.pdf'
            while fn in used:
                fn = fn[:-4] + '-2.pdf'
            used.add(fn)
            path = os.path.join(outdir, fn)
            try:
                curl(r['url'], path)
                with open(path, 'rb') as f:
                    head = f.read(5)
                if head != b'%PDF-':
                    raise ValueError('not a PDF (the hub may need a login for this file)')
            except Exception as e:
                print('  FAIL', name, '-', e)
                if os.path.exists(path): os.remove(path)
                continue
            data = open(path, 'rb').read()
            sha = hashlib.sha256(data).hexdigest()
            old = prev.get(fn)
            same = bool(old and old.get('sha256') == sha)
            changed = old['changed'] if same else datetime.date.today().isoformat()
            maps.append({'hub': hub, 'title': name, 'file': fn, 'effective': effective(r),
                         'description': (r.get('description') or '').strip(), 'source': page,
                         'source_url': r['url'], 'hub_updated': stamp(r)[:10], 'bytes': len(data),
                         'sha256': sha, 'changed': changed})
            print('  OK  ', fn, f'{len(data) // 1024} KB', '' if same else '(new or updated)')
    if not maps:
        sys.exit('no maps downloaded')
    maps.sort(key=lambda m: (m['hub'], m['title'].lower()))
    gone = sorted(set(prev) - {m['file'] for m in maps})
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    json.dump({'fetched': now, 'maps': maps, 'removed_since_last_run': gone},
              open(os.path.join(outdir, 'maps.json'), 'w'), indent=1)
    rows = '\n'.join(
        f'<tr><td>{html.escape(m["hub"])}</td><td><a href="{html.escape(m["file"])}">{html.escape(m["title"])}</a></td>'
        f'<td>{html.escape(m["effective"])}</td><td>{m["changed"]}</td><td>{m["bytes"] // 1024:,} KB</td>'
        f'<td><a href="{html.escape(m["source"])}">source</a></td></tr>'
        for m in sorted(maps, key=lambda m: m['changed'], reverse=True))
    open(os.path.join(outdir, 'index.html'), 'w').write(f'''<!DOCTYPE html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Official network maps</title>
<style>body{{font:15px/1.45 system-ui,sans-serif;margin:1.5rem auto;max-width:60rem;padding:0 1rem}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:.35rem .5rem;border-bottom:1px solid #ddd;text-align:left}}
th{{font-weight:600}}td:nth-child(5){{text-align:right;white-space:nowrap}}</style>
<h1>Official network maps</h1>
<p>The current maps published on the transport open-data hubs, checked every night. Last checked {now}.
Maps are &copy; their publishers and shared under the licence shown on each source page.</p>
<table><tr><th>Hub</th><th>Map</th><th>Effective</th><th>Updated here</th><th>Size</th><th></th></tr>
{rows}
</table></html>
''')
    print(len(maps), 'maps;', len(gone), 'removed since last run')


if __name__ == '__main__':
    main()
