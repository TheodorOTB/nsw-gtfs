#!/usr/bin/env python3
"""Copy the NSW symbols the site uses into SITE/symbols/, from symbols.zip (made weekly by fetch_symbols.py into the
"symbols" release).
Usage: python3 site_symbols.py symbols.zip SITE

  SITE/symbols/<code>.svg     line badges (T1 ... T9, BMT, CCN, F1, L1 ...) and mode badges, from Wikimedia Commons
  SITE/symbols/<mode>.png     TfNSW's official mode symbols (train, metro, lightrail, ferry, bus, tempbus, schoolbus),
                              made small (64 px) so a page with many of them stays light
  SITE/symbols/index.json     the names available; a page shows a badge only where there is one, else the plain code
"""
import sys, os, io, json, zipfile

ZIP, SITE = sys.argv[1], sys.argv[2]
OUT = os.path.join(SITE, 'symbols'); os.makedirs(OUT, exist_ok=True)
MODES = {'train': 'Train_Mode_Colour_Background', 'metro': 'Metro_Mode_Colour_Background', 'lightrail': 'LightRail_Mode_Colour_Background',
         'ferry': 'Ferry_Mode_Colour_Background', 'bus': 'Bus_Mode_Colour_Background', 'tempbus': 'TempBus_Mode_Colour_Background',
         'schoolbus': 'SchoolBus_Mode_Colour_Background'}
SKIP = {'BMT', 'CCN', 'SCO', 'SHL', 'HUN'}
z = zipfile.ZipFile(ZIP); names = z.namelist(); have = []
for n in names:
    if n.startswith('files/commons/') and n.endswith('.svg'):
        code = os.path.basename(n)[:-4]
        # the intercity files on Commons are a generic intercity sign, not the line's own badge: those keep their code
        if code in SKIP: continue
        open(os.path.join(OUT, code + '.svg'), 'wb').write(z.read(n)); have.append(code)
try:
    from PIL import Image
except ImportError:
    Image = None; print('Pillow missing: mode symbols left out')
if Image:
    for key, stem in MODES.items():
        n = next((x for x in names if os.path.basename(x).startswith(stem) and x.endswith('.png')), None)
        if not n: continue
        im = Image.open(io.BytesIO(z.read(n))).convert('RGBA'); im.thumbnail((64, 64), Image.LANCZOS)
        im.save(os.path.join(OUT, key + '.png'), optimize=True); have.append(key)
json.dump(sorted(have), open(os.path.join(OUT, 'index.json'), 'w'))
print('symbols:', len(have), sorted(have))
