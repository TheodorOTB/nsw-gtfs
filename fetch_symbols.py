#!/usr/bin/env python3
"""Download Transport for NSW's official symbols and pictograms (mode symbols, line badges, pictograms) from the
Open Data Hub, for the site to use. Creative Commons Attribution (credited on the Credits page).

Usage: python3 fetch_symbols.py OUTDIR

Reads the CKAN dataset "Transport Mode Symbols and Pictograms" through the API (package_show), downloads every
resource, unpacks the zips, and keeps the drawings (SVG, plus PNG where a symbol has no SVG). Writes:
  OUTDIR/files/...        every symbol file, by its path inside the zip it came from
  OUTDIR/symbols.json     one entry per file: resource name, path, size
  OUTDIR/symbols.zip      everything above in one file (what the site build downloads)
"""
import sys, os, io, re, json, zipfile, subprocess

OUT = sys.argv[1] if len(sys.argv) > 1 else 'symbols'
APIS = [
    'https://opendata.transport.nsw.gov.au/data/api/3/action/package_show?id=transport-mode-symbols-and-pictograms',
    'https://opendata.transport.nsw.gov.au/data/api/3/action/package_show?id=f14d27dd-cd0a-422c-8442-503335a5efd1',
    'https://data.nsw.gov.au/data/api/3/action/package_show?id=310a3fc6-1cbe-4002-98e2-48dc7a6f8d6d',
    'https://data.gov.au/data/api/3/action/package_show?id=nsw-2-transport-mode-symbols-and-pictograms',
]
KEEP = ('.svg', '.png')

def get(url):
    r = subprocess.run(['curl', '-sSfL', '--retry', '3', '--max-time', '300', '-A', 'Mozilla/5.0 (site build; nsw-gtfs)', url], capture_output=True)
    if r.returncode: raise RuntimeError(f'{url}: {r.stderr.decode()[:200]}')
    return r.stdout

pkg = None
for a in APIS:
    try:
        j = json.loads(get(a))
        if j.get('success'): pkg = j['result']; print('dataset from', a); break
    except Exception as e: print('skip', a, e)
if not pkg: sys.exit('no dataset found')

os.makedirs(os.path.join(OUT, 'files'), exist_ok=True)
index = []
slug = lambda s: re.sub(r'[^A-Za-z0-9]+', '-', s).strip('-').lower()
for res in pkg.get('resources', []):
    name, url = res.get('name') or res.get('id'), res.get('url')
    if not url: continue
    try: data = get(url)
    except Exception as e: print('FAIL', name, e); continue
    print('OK  ', name, len(data), 'bytes')
    base = slug(name)
    if data[:2] == b'PK':
        try: z = zipfile.ZipFile(io.BytesIO(data))
        except Exception as e: print('  not a zip', e); continue
        for n in z.namelist():
            if n.endswith('/') or '__MACOSX' in n or os.path.basename(n).startswith('.'): continue
            if not n.lower().endswith(KEEP): continue
            p = os.path.join(OUT, 'files', base, n)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'wb').write(z.read(n)); index.append({'resource': name, 'file': f'{base}/{n}', 'size': z.getinfo(n).file_size})
    elif url.lower().split('?')[0].endswith(KEEP):
        fn = os.path.basename(url.split('?')[0]); p = os.path.join(OUT, 'files', base, fn)
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(data)
        index.append({'resource': name, 'file': f'{base}/{fn}', 'size': len(data)})
json.dump({'dataset': pkg.get('title'), 'licence': pkg.get('license_title'), 'files': index}, open(os.path.join(OUT, 'symbols.json'), 'w'), indent=1)
with zipfile.ZipFile(os.path.join(OUT, 'symbols.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(OUT, 'symbols.json'), 'symbols.json')
    for e in index: z.write(os.path.join(OUT, 'files', e['file']), 'files/' + e['file'])
print(len(index), 'symbol files')
if not index: sys.exit('no symbols downloaded')
