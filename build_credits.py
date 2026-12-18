#!/usr/bin/env python3
"""Write the credits page, the one place every data source and licence is named.
Usage: python3 build_credits.py site/credits.html"""
import sys, os, datetime as dt
from site_regions import STATES, LIVE, CSS as RCSS, JS as RJS, top_html

OUT = sys.argv[1] if len(sys.argv) > 1 else 'site/credits.html'

# (section, [(source, what it provides, licence or terms, link)])
CREDITS = [
 ('Timetables and stops', [
  ('Transport for NSW', 'New South Wales timetables, stops and route shapes (Timetables Complete GTFS) and service alerts',
   'Creative Commons Attribution 4.0', 'https://opendata.transport.nsw.gov.au/'),
  ('Translink, Department of Transport and Main Roads, Queensland', 'Queensland timetables, stops and route shapes: South East Queensland and the 18 regional town networks (Cairns, Townsville, Toowoomba, Mackay and others); the train T-code route mapping and SEQ network map',
   'Creative Commons Attribution 4.0', 'https://www.data.qld.gov.au/dataset/general-transit-feed-specification-gtfs-translink'),
  ('Department of Transport and Planning, Victoria (Transport Victoria)', 'Victorian train, tram, coach and bus timetables, stops and route shapes',
   'Creative Commons Attribution 4.0', 'https://opendata.transport.vic.gov.au/dataset/gtfs-schedule'),
  ('Adelaide Metro – Department for Infrastructure and Transport, South Australia', 'South Australian train, tram, bus, ferry and regional coach timetables, stops and route shapes',
   'Creative Commons Attribution', 'https://www.adelaidemetro.com.au/developer-info'),
  ('Public Transport Authority of Western Australia', 'Western Australian train, bus, ferry and regional timetables, stops and route shapes. Data available free of charge from www.transperth.wa.gov.au',
   'PTA data licence', 'https://www.transperth.wa.gov.au/About/Spatial-Data-Access'),
  ('Department of State Growth, Tasmania (Transport Tasmania)', 'Tasmanian bus and ferry timetables, stops and route shapes',
   'Published for public use', 'https://www.transport.tas.gov.au/public_transport/gtfs-data'),
  ('Department of Logistics and Infrastructure, Northern Territory', 'Darwin and Alice Springs bus timetables, stops and route shapes',
   'Creative Commons Attribution', 'https://data.nt.gov.au/dataset/bus-timetable-data-and-geographic-information-darwin'),
 ]),
 ('Maps', [
  ('OpenStreetMap contributors', 'Street map tiles', 'Open Database Licence', 'https://www.openstreetmap.org/copyright'),
  ('Esri, HERE, Garmin and their data providers', 'Street, grey and satellite basemaps', 'Esri terms of use', 'https://www.esri.com/en-us/legal/terms/full-master-agreement'),
  ('Leaflet', 'Map display library', 'BSD 2-Clause licence', 'https://leafletjs.com/'),
 ]),
 ('Symbols', [
  ('Transport for NSW', 'Mode symbols (train, metro, light rail, ferry, bus, replacement bus) from Transport Mode Symbols and Pictograms',
   'Creative Commons, as published on the Open Data Hub', 'https://opendata.transport.nsw.gov.au/dataset/transport-mode-symbols-and-pictograms'),
  ('Wikimedia Commons contributors', 'NSW line badges (T1 to T9, intercity lines, ferries, light rail), recreations of Transport for NSW designs',
   'Public domain', 'https://commons.wikimedia.org/wiki/File:TfNSW_T1.svg'),
 ]),
 ('Type', [
  ('Public Sans, United States General Services Administration', 'Typeface for the stopping-pattern pages', 'SIL Open Font Licence', 'https://public-sans.digital.gov/'),
  ('Archivo, Omnibus-Type', 'Typeface for the network maps', 'SIL Open Font Licence', 'https://fonts.google.com/specimen/Archivo'),
 ]),
]

def esc(s): return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
items = ''.join((f'<a href="{k if k=="nsw" and False else ("index.html" if k=="nsw" else k+"/index.html")}">{n}</a>' if k in LIVE else
                 f'<button type="button" class="soon" data-r="{n}" title="{n}: under construction">{n}</button>') for k, n in STATES)
secs = ''
for title, rows in CREDITS:
    secs += f'<section><h2>{esc(title)}</h2><dl>'
    for who, what, lic, url in rows:
        secs += (f'<div class="cr"><dt><a href="{url}">{esc(who)}</a></dt><dd>{esc(what)}</dd><dd class="lic">{esc(lic)}</dd></div>')
    secs += '</dl></section>'
html = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Credits · Australian Transport Explorer</title>
<link rel="preload" href="fonts/public-sans-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<style>@font-face{{font-family:"Public Sans";src:url(fonts/public-sans-latin-wght-normal.woff2) format("woff2");font-weight:100 900;font-display:swap}}</style>
<style>
:root{{--bg:#FBFCFC;--ink:#1E2329;--muted:#5D6670;--rule:#DDE2E6;--band:#EEF1F3;--sel:#E4ECF5;color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#15191D;--ink:#E8ECEF;--muted:#9AA4AD;--rule:#2E363D;--band:#1F252A;--sel:#24303C;color-scheme:dark}}}}
*,*::before,*::after{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:"Public Sans",system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:28px 18px 60px}}
h1{{font-weight:800;font-size:clamp(26px,5vw,40px);line-height:1.05;margin:0 0 6px;letter-spacing:-0.01em}}
.sub{{color:var(--muted);margin:0 0 26px;font-size:15px;max-width:70ch}}
h2{{font-size:13px;font-weight:800;letter-spacing:.04em;text-transform:uppercase;margin:26px 0 8px;color:var(--muted)}}
dl{{margin:0;border-top:1px solid var(--rule)}}
.cr{{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr) minmax(0,1.2fr);gap:4px 18px;padding:11px 0;border-bottom:1px solid var(--rule)}}
dt{{font-weight:700;font-size:15px}} dt a{{color:var(--ink)}}
dd{{margin:0;font-size:14.5px;line-height:1.45}} dd.lic{{color:var(--muted);font-size:13.5px}}
@media (max-width:700px){{.cr{{grid-template-columns:1fr}}}}
.note{{color:var(--muted);font-size:13.5px;margin-top:22px;max-width:75ch}}
{RCSS}</style></head><body><main>
{top_html("","credits")}<nav class="regions" aria-label="State or territory">{items}</nav>
<section id="uc" hidden aria-live="polite"><div class="tape"></div><div class="sign"><b>UNDER CONSTRUCTION</b><span id="ucn"></span></div><div class="tape"></div>
<p>Stopping patterns and timetables for <span id="ucn2"></span> aren't built yet. Choose another state or territory above.</p></section>
<h1>Credits</h1>
<p class="sub">The timetables, maps and type used across this site, and the licences they are used under.</p>
{secs}
<p class="note">Timetables are refreshed every night from the sources above. They are used as published and may differ from what actually runs; check with the operator before you travel. Updated {dt.datetime.now(dt.timezone.utc).strftime('%-d %B %Y')}.</p>
</main>
{RJS}</body></html>
'''
os.makedirs(os.path.dirname(OUT) or '.', exist_ok=True)
open(OUT, 'w').write(html)
print('wrote', OUT)
