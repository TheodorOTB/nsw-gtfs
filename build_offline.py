#!/usr/bin/env python3
"""Pack the finished site into one zip that opens without internet, straight from the computer's disk.
Usage: python3 build_offline.py SITE_DIR OUT.zip LEAFLET_DIR

A page opened from disk (file://) may not fetch() its timetable files, but it may load scripts. So every .json file
becomes a small script that hands its text to the page, and assets/offline.js, added to the top of every page,
answers the pages' fetch() calls from those scripts. The pages themselves are unchanged.
Leaflet (the map library, from a CDN online) is copied in from LEAFLET_DIR (leaflet's dist folder).
Street and satellite backgrounds on the maps still need internet; the lines and stops do not."""
import sys, os, re, json, base64, zipfile, datetime as dt

SITE, OUT, LEAF = sys.argv[1], sys.argv[2], sys.argv[3]
TOP = 'Australian Transport Explorer'
built = dt.datetime.now(dt.timezone.utc).astimezone(dt.timezone(dt.timedelta(hours=10)))

SHIM = r'''/* offline copy: answer fetch() for this site's .json files from the matching .json.js scripts */
(function(){
var me=document.currentScript.src,root=me.slice(0,me.lastIndexOf('assets/offline.js'));
var got={},wait={},real=window.fetch;
window.__ATE=function(p,t){got[p]=t;(wait[p]||[]).forEach(function(w){w[0](t)});delete wait[p];};
function load(p){
 if(p in got)return Promise.resolve(got[p]);
 return new Promise(function(ok,no){
  var first=!wait[p];(wait[p]=wait[p]||[]).push([ok,no]);if(!first)return;
  var s=document.createElement('script');s.src=root+encodeURI(p)+'.js';
  s.onerror=function(){var w=wait[p]||[];delete wait[p];w.forEach(function(x){x[1](new Error(p))});};
  (document.head||document.documentElement).appendChild(s);});}
function res(t){return{ok:true,status:200,statusText:'OK',json:function(){return Promise.resolve(JSON.parse(t))},text:function(){return Promise.resolve(t)},clone:function(){return res(t)}};}
var miss={ok:false,status:404,statusText:'Not Found',json:function(){return Promise.reject(new Error('not in the offline copy'))},text:function(){return Promise.resolve('')}};
window.fetch=function(u,o){
 var h;try{h=new URL(typeof u==='string'?u:u.url,location.href).href.split(/[?#]/)[0]}catch(e){h=''}
 if(h.indexOf(root)===0&&/\.json$/.test(h))return load(decodeURI(h.slice(root.length))).then(res,function(){return miss});
 return real?real.apply(this,arguments):Promise.reject(new Error('offline'));};
})();
'''

LAUNCH = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{TOP}</title>
<meta http-equiv="refresh" content="0; url=site/index.html"></head>
<body style="font-family:system-ui,sans-serif;padding:40px"><p><a href="site/index.html">Open {TOP}</a></p></body></html>
'''

README = f'''{TOP} (offline copy)
Timetables as of {built.strftime('%-d %B %Y')}.

1. Unzip this folder first (opening it from inside the zip will not work).
2. Double-click "Open {TOP}.html". It opens in your web browser, without needing internet.

Everything works offline: journey search, line patterns, the network maps and the official map PDFs.
The street and satellite backgrounds behind the network maps need internet; the lines and stops show without it.
For newer timetables, download the latest copy again with the Download button at the top of any page:
https://theodorotb.org
'''

FONTS = {}
def font(name):
    if name not in FONTS: FONTS[name] = base64.b64encode(open(os.path.join(SITE, 'fonts', name), 'rb').read()).decode()
    return FONTS[name]

pages = 0; data = 0
os.makedirs(os.path.dirname(OUT) or '.', exist_ok=True)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    z.writestr(f'{TOP}/Open {TOP}.html', LAUNCH)
    z.writestr(f'{TOP}/README.txt', README)
    z.writestr(f'{TOP}/site/assets/offline.js', SHIM)
    for f in ('leaflet.js', 'leaflet.css'):
        z.write(os.path.join(LEAF, f), f'{TOP}/site/assets/leaflet/{f}')
    if os.path.isdir(os.path.join(LEAF, 'images')):
        for f in os.listdir(os.path.join(LEAF, 'images')):
            z.write(os.path.join(LEAF, 'images', f), f'{TOP}/site/assets/leaflet/images/{f}')
    for d, dirs, files in os.walk(SITE):
        if d == SITE and 'demo' in dirs: dirs.remove('demo')  # the PIN-locked demo isn't part of the download
        for f in sorted(files):
            p = os.path.join(d, f); rel = os.path.relpath(p, SITE).replace(os.sep, '/')
            arc = f'{TOP}/site/{rel}'
            if f.endswith('.zip'): continue
            if f.endswith('.json'):
                t = open(p, encoding='utf-8').read()
                z.writestr(arc + '.js', '__ATE(' + json.dumps(rel) + ',' + json.dumps(t, ensure_ascii=False) + ');\n')
                data += 1
            elif f.endswith('.html'):
                h = open(p, encoding='utf-8').read()
                up = '../' * rel.count('/')
                h = re.sub(r'https://cdnjs\.cloudflare\.com/ajax/libs/leaflet/1\.9\.4/leaflet\.min\.(js|css)', up + r'assets/leaflet/leaflet.\1', h)
                h = re.sub(r'\s(integrity|crossorigin)="[^"]*"(?=[^<>]*leaflet\.)', '', h)
                # browsers won't load font files from disk into a page, so the typefaces go inside the page itself
                h = re.sub(r'<link rel="preload"[^>]*as="font"[^>]*>', '', h)
                h = re.sub(r'url\((?:\.\./)*fonts/([\w.-]+\.woff2)\)', lambda m: 'url(data:font/woff2;base64,' + font(m.group(1)) + ')', h)
                h = re.sub(r'<head>','<head><script src="' + up + 'assets/offline.js"></script>', h, count=1, flags=re.I)
                z.writestr(arc, h); pages += 1
            else:
                z.write(p, arc)
print(f'wrote {OUT}: {pages} pages, {data} data files, {os.path.getsize(OUT)/1e6:.0f} MB')
