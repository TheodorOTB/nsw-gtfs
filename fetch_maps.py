#!/usr/bin/env python3
"""Download the current official network maps from the open-data hubs and the transport agencies' websites.

Usage: python3 fetch_maps.py OUTDIR [PREVIOUS_INDEX_URL] [STATES, e.g. NSW,QLD]

NSW: each source in SOURCES is a CKAN dataset. The script reads its resource list through the CKAN API
(package_show), keeps the PDFs that are still current (skips anything marked superseded or historic, and
keeps only the newest copy of each map). Other states: WEB_SOURCES lists each agency's maps pages, and the map
PDFs linked from them are taken (those pages only show current maps). Everything is downloaded into OUTDIR with:
  OUTDIR/maps.json   - one entry per map: title, file, source page, effective date text, size, sha256, changed
  OUTDIR/index.html  - a plain list of the maps with links, newest changes first
If PREVIOUS_INDEX_URL (the maps.json from the last run) is given, maps whose file changed are marked as new.
A source that fails is skipped; the script fails only if no map at all was downloaded.
"""
import sys, os, re, json, hashlib, subprocess, html, datetime
from urllib.parse import urljoin, urlparse, unquote, quote
from urllib import robotparser

# (hub label, list of CKAN package_show addresses to try in order - the first that answers is used)
SOURCES = [
    ('NSW', [
        'https://opendata.transport.nsw.gov.au/data/api/3/action/package_show?id=network-maps',
        'https://data.nsw.gov.au/data/api/3/action/package_show?id=2-network-maps',
        'https://data.gov.au/data/api/3/action/package_show?id=nsw-2-network-maps',
    ]),
]

# Other states publish their maps on the agency websites, not on a data hub. Each entry lists the maps pages to read;
# PDF links whose text or address matches `include` (and not `exclude`) are downloaded. `follow` lets the reader
# open linked sub-pages (up to `depth` steps, `max_pages` pages) to find maps one level down.
WEB_SOURCES = [
    # The Victorian maps pages refuse automated requests, so the map files they link to are also listed directly.
    # If a file moves, its download fails and shows in the log: update the address here.
    {'hub': 'VIC', 'pinned_page': 'https://transport.vic.gov.au/plan-a-journey/network-maps', 'pinned': [
        ('Victorian train network map', 'https://edge.sitecorecloud.io/stategovernc45d-cftw-production-c9ca/media/Project/TransportWebsite/Forms/Vic-Train-Network-Map-Sept-2026.pdf'),
        ('Melbourne tram network map', 'https://edge.sitecorecloud.io/stategovernc45d-cftw-production-c9ca/media/Project/TransportWebsite/TransportWebsite/News-and-resources/Maps/tram/Melbourne-tram-network-map.pdf'),
        ('Melbourne Free Tram Zone and City Circle map', 'https://edge.sitecorecloud.io/stategovernc45d-cftw-production-c9ca/media/Project/TransportWebsite/TransportWebsite/News-and-resources/Maps/tram/melbourne-free-tram-zone-and-city-circle-tram-map.pdf')],
     'pages': ['https://transport.vic.gov.au/plan-a-journey/network-maps',
                             'https://transport.vic.gov.au/plan-a-journey/network-maps/melbourne-public-transport-maps',
                             'https://transport.vic.gov.au/plan-a-journey/maps/regional-victorian-public-transport-maps'],
     'follow': r'transport\.vic\.gov\.au/plan-a-journey/(network-)?maps/', 'depth': 2, 'max_pages': 40},
    {'hub': 'QLD', 'pages': ['https://translink.com.au/plan-your-journey/maps']},
    {'hub': 'SA', 'pages': ['https://www.adelaidemetro.com.au/plan-a-trip/network-maps',
                            'https://adelaidemetro.com.au/Maps2/'],
     'follow': r'adelaidemetro\.com\.au/(plan-a-trip/network-maps|maps2?)/?[^?]*$', 'depth': 1},
    {'hub': 'WA', 'pages': ['https://www.transperth.wa.gov.au/journey-planner/network-maps'],
     'include': r'map|network|system'},
    {'hub': 'TAS', 'pages': ['https://www.transport.tas.gov.au/public_transport/bus_timetables'],
     'follow': r'transport\.tas\.gov\.au/public_transport/bus_timetables/', 'depth': 3, 'max_pages': 60},
    {'hub': 'NT', 'pages': ['https://transport.nt.gov.au/public/bus/darwin',
                            'https://nt.gov.au/driving/public-transport-cycling/public-bus-timetables-maps-darwin',
                            'https://nt.gov.au/driving/public-transport-cycling/public-bus-timetables-maps-alice-springs'],
     'include': r'map|interchange', 'exclude': r'school|timetable|walk|cycl'},
]

# maps the hub still lists without saying they are superseded, but that a newer map has replaced
REPLACED = re.compile(r'^Sydney Trains Network Map', re.I)  # replaced by the "Sydney Rail Network Map"
OLD = re.compile(r'supersed|historic|no longer|replaced|archived', re.I)
# a range like "23 Aug 2020 to 23 Oct 2021" or "20/12/2024 - 01/12/2025" marks a map that has ended
RANGE = re.compile(r'\b(19|20)\d\d\b.{0,25}?\b(to|until|-|–)\s+\d{1,2}(st|nd|rd|th)?[ /.-]?\w*[ /.-]?(19|20)\d\d'
                   r'|\d{1,2}/\d{1,2}/(19|20)\d\d\s*(-|–|to|until)\s*\d{1,2}/\d{1,2}/(19|20)\d\d', re.I)
MONTHS = {m: i for i, m in enumerate(
    'jan feb mar apr may jun jul aug sep oct nov dec'.split(), 1)}


def status(url):
    """HTTP status of url, for error messages."""
    r = subprocess.run(['curl', '-s', '-o', '/dev/null', '-L', '-w', '%{http_code}', '--max-time', '60', '-A', UA, url],
                       capture_output=True, text=True)
    return r.stdout.strip() or '?'


UA = 'Mozilla/5.0 (compatible; theodorotb.org map fetcher; +https://theodorotb.org)'


def curl(url, out=None):
    url = quote(url, safe=":/?&=%#+~@!$,;*()'[]")
    args = ['curl', '-sSfL', '--retry', '3', '--max-time', '300', '-A', UA]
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


_robots = {}


def allowed(url):
    """Respect each site's robots.txt for this fetcher."""
    host = '{0.scheme}://{0.netloc}'.format(urlparse(url))
    if host not in _robots:
        rp = robotparser.RobotFileParser()
        try:
            rp.parse(curl(host + '/robots.txt').decode('utf-8', 'replace').splitlines())
        except Exception:
            rp.parse([])  # no robots.txt (or not readable): nothing is disallowed
        _robots[host] = rp
    return _robots[host].can_fetch(UA, url)


def page_links(url):
    """(absolute href, link text) for every <a> on a page."""
    raw = curl(url).decode('utf-8', 'replace')
    out = []
    for m in re.finditer(r'<a\b[^>]*?href\s*=\s*["\']([^"\'#][^"\']*)["\'][^>]*>(.*?)</a>', raw, re.S | re.I):
        href = urljoin(url, html.unescape(m.group(1).strip()))
        inner = m.group(2)
        alt = re.search(r'(?:alt|title|aria-label)\s*=\s*["\']([^"\']+)', m.group(0) + inner, re.I)
        text = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', inner))).strip()
        out.append((href, text or (alt.group(1).strip() if alt else '')))
    return raw, out


def looks_like_file(href):
    h = href.lower()
    return ('.pdf' in h or '/pdf_file/' in h or '.widen.net/s/' in h or '.widen.net/view/' in h
            or '.widen.net/content/' in h)


WIDEN = re.compile(r'^(https?://[^/]+\.widen\.net)/(?:s|view/pdf|content)/([a-z0-9]+)/(?:pdf/)?([^/?#]+?)(?:\.pdf)?(?:[?#].*)?$', re.I)


def direct(href):
    """Widen share and viewer links (translink.widen.net/s/ID/NAME) point at the file /content/ID/pdf/NAME.pdf."""
    m = WIDEN.match(href)
    return f'{m.group(1)}/content/{m.group(2)}/pdf/{m.group(3)}.pdf' if m else href


def slug_title(href):
    name = unquote(urlparse(href).path.rstrip('/').split('/')[-1])
    name = re.sub(r'\.pdf$', '', name, flags=re.I)
    name = re.sub(r'^(\d{2,4}[-_]?){1,3}[-_]+', '', name)  # leading dates such as 260907- or 2023-06-01---
    name = re.sub(r'[-_]+', ' ', name).strip()
    return name[:1].upper() + name[1:]


def clean_title(text, href):
    if WIDEN.match(href):
        return slug_title(href)[:120]
    t = re.sub(r'\(?\b(pdf|download)\b[^)]*\)?', ' ', text, flags=re.I)
    t = re.sub(r'\b\d+(\.\d+)?\s*(kb|mb)\b', ' ', t, flags=re.I)
    t = re.sub(r'\b(view or download( the)?|click here( to)?|thumbnail\d*)\b', ' ', t, flags=re.I)
    t = re.sub(r'[\[\]|]', ' ', t)
    t = re.sub(r'\s+', ' ', t).strip(' -–,:')
    if len(t) < 3:
        t = re.sub(r'[-_]+', ' ', unquote(urlparse(href).path.rstrip('/').split('/')[-1]))
        t = re.sub(r'\.pdf$', '', t, flags=re.I).strip()
    return t[:120]


def crawl(src):
    """Map PDFs linked from an agency's maps pages: [(title, url, page)]."""
    seen, queue, found = set(), [(u, 0) for u in src['pages']], {}
    inc = re.compile(src.get('include', r'map|network|guide|interchange|locality|zone'), re.I)
    exc = re.compile(src.get('exclude', r'timetable|fare|annual report|application|form\b|brochure|survey'), re.I)
    follow = re.compile(src['follow'], re.I) if src.get('follow') else None
    while queue and len(seen) < src.get('max_pages', 25):
        url, depth = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        if not allowed(url):
            print('  page skipped (robots.txt)', url); continue
        try:
            _, links = page_links(url)
        except Exception:
            print('  page failed', url, '- HTTP', status(url)); continue
        print(f'  page {url}: {len(links)} links')
        for href, text in links:
            both = f'{text} {href}'
            if looks_like_file(href):
                d = direct(href)
                name_part = f'{text} {unquote(urlparse(href).path.split("/")[-1])}'
                if inc.search(both) and not exc.search(name_part) and d not in found:
                    found[d] = (clean_title(text, href), d, url)
            elif follow and depth < src.get('depth', 1) and follow.search(href) and href not in seen:
                queue.append((href.split('#')[0], depth + 1))
    return list(found.values())


def fetch_pdf(url, path):
    """Download url to path. Viewer pages (e.g. Widen share links) are opened and their PDF link followed once."""
    if not allowed(url):
        raise ValueError('robots.txt asks automated tools not to fetch this address')
    try:
        curl(url, path)
    except subprocess.CalledProcessError:
        raise ValueError(f'HTTP {status(url)}')
    with open(path, 'rb') as f:
        if f.read(5) == b'%PDF-':
            return url
    raw = open(path, 'rb').read().decode('utf-8', 'replace')
    cands = re.findall(r'(https?:[^"\'\s<>]+?\.pdf[^"\'\s<>]*|https?:[^"\'\s<>]+?/download[^"\'\s<>]*)', html.unescape(raw).replace('\\/', '/'))
    for c in cands:
        if not allowed(c):
            continue
        try:
            curl(c, path)
            with open(path, 'rb') as f:
                if f.read(5) == b'%PDF-':
                    return c
        except Exception:
            pass
    raise ValueError('not a PDF, and no PDF link found on the page')


def main():
    outdir = sys.argv[1]
    only = set(sys.argv[3].split(',')) if len(sys.argv) > 3 else None
    prev = {}
    if len(sys.argv) > 2 and sys.argv[2]:
        try:
            prev = {m['file']: m for m in json.loads(curl(sys.argv[2]))['maps']}
        except Exception as e:
            print('no previous index:', e)
    os.makedirs(outdir, exist_ok=True)
    maps, used, done_urls = [], set(), set()

    def save(hub, name, url, page, eff='', desc='', updated=''):
        if url in done_urls:
            return
        done_urls.add(url)
        fn = f'{hub.lower()}-{slug(name)}.pdf'
        while fn in used:
            fn = fn[:-4] + '-2.pdf'
        used.add(fn)
        path = os.path.join(outdir, fn)
        try:
            got = fetch_pdf(url, path)
        except Exception as e:
            print('  FAIL', name, url, '-', e)
            used.discard(fn)
            if os.path.exists(path): os.remove(path)
            return
        data = open(path, 'rb').read()
        sha = hashlib.sha256(data).hexdigest()
        if any(m['sha256'] == sha for m in maps):
            print('  same file as an earlier map, skipped:', name)
            os.remove(path); used.discard(fn)
            return
        old = prev.get(fn)
        same = bool(old and old.get('sha256') == sha)
        changed = old['changed'] if same else datetime.date.today().isoformat()
        maps.append({'hub': hub, 'title': name, 'file': fn, 'effective': eff or effective({'name': name}),
                     'description': desc, 'source': page, 'source_url': got, 'hub_updated': updated,
                     'bytes': len(data), 'sha256': sha, 'changed': changed})
        print('  OK  ', fn, f'{len(data) // 1024} KB', '' if same else '(new or updated)')

    for hub, urls in SOURCES:
        if only and hub not in only:
            continue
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
            save(hub, (r.get('name') or 'Map').strip(), r['url'], page, effective(r),
                 (r.get('description') or '').strip(), stamp(r)[:10])

    for src in WEB_SOURCES:
        if only and src['hub'] not in only:
            continue
        print(src['hub'], '(agency website)')
        files = crawl(src) + [(t, u, src.get('pinned_page', u)) for t, u in src.get('pinned', [])]
        print(f'  {len(files)} map files linked')
        for title, url, page in sorted(files):
            save(src['hub'], title, url, page)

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
        for m in maps)
    open(os.path.join(outdir, 'index.html'), 'w').write(f'''<!DOCTYPE html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Official network maps</title>
<style>body{{font:15px/1.45 system-ui,sans-serif;margin:1.5rem auto;max-width:60rem;padding:0 1rem}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:.35rem .5rem;border-bottom:1px solid #ddd;text-align:left}}
th{{font-weight:600}}td:nth-child(5){{text-align:right;white-space:nowrap}}</style>
<h1>Official network maps</h1>
<p>The current official public transport maps from the open-data hubs and the transport agencies' websites,
checked every night. Some agencies' websites refuse automated requests or ask automated tools not to download their
maps; those maps are not included. Last checked {now}.
Maps are &copy; their publishers and shared under the licence shown on each source page.</p>
<table><tr><th>Hub</th><th>Map</th><th>Effective</th><th>Updated here</th><th>Size</th><th></th></tr>
{rows}
</table></html>
''')
    print(len(maps), 'maps;', len(gone), 'removed since last run')


if __name__ == '__main__':
    main()
