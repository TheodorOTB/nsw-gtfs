#!/usr/bin/env python3
"""Site-wide settings, kept in the browser (localStorage 'ate:settings'), and the Settings page.

  python3 site_settings.py SITE_DIR      writes SITE_DIR/settings.html and puts the settings script at the top of
                                         every page in SITE_DIR (so a page is drawn in the chosen look from the start)

Settings: theme (system / light / dark), text size, which way line diagrams run, the page theodorotb.org opens on,
and whether pages remember where you left off."""
import sys, os, re, datetime as dt
from site_regions import STATES, LIVE, CSS as RCSS, JS as RJS, top_html

# runs first on every page: applies the settings before anything is drawn
HEAD = r'''<script>(function(){var S={};try{S=JSON.parse(localStorage.getItem('ate:settings')||'{}')||{}}catch(e){}window.ATE=S;var d=document.documentElement;
if(S.theme==='light'||S.theme==='dark')d.setAttribute('data-theme',S.theme);
if(S.size&&S.size!=1)d.style.zoom=S.size;
if(S.remember===false){try{for(var i=localStorage.length-1;i>=0;i--){var k=localStorage.key(i);if(/:last$/.test(k))localStorage.removeItem(k)}}catch(e){}}
%HOME%})()</script>'''
# only on the home page: open on the chosen state instead (not when coming from another page of the site)
HOME = r'''if(S.home&&S.home!=='nsw'&&!location.hash&&!location.search&&!(document.referrer&&document.referrer.indexOf(location.origin)===0)){location.replace(S.home==='map'?'australia.html':S.home+'/index.html');}'''

def inject(site):
    n = 0
    for d, dirs, files in os.walk(site):
        if os.path.relpath(d, site).split(os.sep)[0] in ('maps', 'fonts', 'assets'): continue
        for f in files:
            if not f.endswith('.html'): continue
            p = os.path.join(d, f); h = open(p, encoding='utf-8').read()
            if 'window.ATE=S' in h or '<head>' not in h: continue
            home = HOME if os.path.relpath(p, site) == 'index.html' else ''
            h = h.replace('<head>', '<head>' + HEAD.replace('%HOME%', home), 1)
            open(p, 'w', encoding='utf-8').write(h); n += 1
    return n

PAGE_CSS = '''
.set{border-top:1px solid var(--rule);max-width:760px}
.row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 24px;align-items:center;padding:16px 0;border-bottom:1px solid var(--rule)}
.row h2{margin:0;font-size:16px;font-weight:700}
.row p{margin:4px 0 0;color:var(--muted);font-size:14px;line-height:1.4}
.seg{display:inline-flex;flex-wrap:wrap;gap:4px;background:var(--band);border-radius:999px;padding:3px}
.seg button{font:inherit;font-size:14px;font-weight:600;color:var(--ink);background:none;border:0;border-radius:999px;padding:7px 14px;cursor:pointer;white-space:nowrap}
.seg button[aria-pressed="true"]{background:var(--bg);box-shadow:0 1px 3px rgba(0,0,0,.18);font-weight:800}
select{font:inherit;font-size:15px;color:var(--ink);background:var(--bg);border:1px solid var(--rule);border-radius:8px;padding:8px 10px}
.act{display:flex;gap:10px;flex-wrap:wrap;margin-top:22px}
.act button{font:inherit;font-size:14px;font-weight:700;color:var(--ink);background:none;border:1px solid var(--ink);border-radius:999px;padding:8px 16px;cursor:pointer}
#done{color:var(--muted);font-size:14px;margin-top:12px;min-height:20px}
@media (max-width:640px){.row{grid-template-columns:1fr}.seg{justify-self:start}}
'''

PAGE_JS = r'''<script>{const K='ate:settings';let S={};try{S=JSON.parse(localStorage.getItem(K)||'{}')||{}}catch(e){}
const def={theme:'system',size:1,vert:'auto',home:'nsw',remember:true};
const get=k=>S[k]===undefined?def[k]:S[k];
const save=()=>{try{localStorage.setItem(K,JSON.stringify(S))}catch(e){}apply();const d=document.getElementById('done');d.textContent='Saved. It applies on every page.';clearTimeout(save.t);save.t=setTimeout(()=>d.textContent='',2500);};
const apply=()=>{const r=document.documentElement;if(get('theme')==='system')r.removeAttribute('data-theme');else r.setAttribute('data-theme',get('theme'));r.style.zoom=get('size')==1?'':get('size');};
document.querySelectorAll('.seg').forEach(g=>{const k=g.dataset.k;const mark=()=>g.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(String(get(k))===b.dataset.v)));mark();
 g.querySelectorAll('button').forEach(b=>b.onclick=()=>{let v=b.dataset.v;if(k==='size')v=+v;if(k==='remember')v=v==='true';S[k]=v;mark();save();});});
const hm=document.getElementById('home');hm.value=get('home');hm.onchange=()=>{S.home=hm.value;save();};
document.getElementById('reset').onclick=()=>{S={};try{localStorage.removeItem(K)}catch(e){}document.querySelectorAll('.seg').forEach(g=>g.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(String(def[g.dataset.k])===b.dataset.v))));hm.value='nsw';apply();document.getElementById('done').textContent='Back to the defaults.';};
document.getElementById('forget').onclick=()=>{try{for(let i=localStorage.length-1;i>=0;i--){const k=localStorage.key(i);if(k!==K)localStorage.removeItem(k)}}catch(e){}document.getElementById('done').textContent='Saved places and searches cleared.';};}</script>
'''

def seg(k, opts):
    return f'<div class="seg" role="group" data-k="{k}">' + ''.join(f'<button type="button" data-v="{v}">{t}</button>' for v, t in opts) + '</div>'

def page(out):
    homes = ''.join(f'<option value="{k}">{n}</option>' for k, n in STATES if k in LIVE) + '<option value="map">Network map</option>'
    rows = [
        ('Appearance', 'Light or dark, or follow your device.', seg('theme', [('system', 'Automatic'), ('light', 'Light'), ('dark', 'Dark')])),
        ('Text size', 'Makes everything on the page bigger, diagrams included.', seg('size', [('1', 'Normal'), ('1.15', 'Large'), ('1.3', 'Larger')])),
        ('Line diagrams', 'Which way stopping-pattern diagrams run. Automatic runs them top to bottom on a phone and left to right on a bigger screen.',
         seg('vert', [('auto', 'Automatic'), ('h', 'Left to right'), ('v', 'Top to bottom')])),
        ('Open on', 'The page theodorotb.org opens on.', f'<select id="home" aria-label="Open on">{homes}</select>'),
        ('Remember where I left off', 'Each page reopens on the last line, search and tab you had.', seg('remember', [('true', 'On'), ('false', 'Off')])),
    ]
    body = ''.join(f'<div class="row"><div><h2>{h}</h2><p>{p}</p></div>{c}</div>' for h, p, c in rows)
    items = ''.join((f'<a href="{"index.html" if k=="nsw" else k+"/index.html"}">{n}</a>' if k in LIVE else
                     f'<button type="button" class="soon" data-r="{n}" title="{n}: under construction">{n}</button>') for k, n in STATES)
    html = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Settings · Australian Transport Explorer</title>
<style>@font-face{{font-family:"Public Sans";src:url(fonts/public-sans-latin-wght-normal.woff2) format("woff2");font-weight:100 900;font-display:swap}}</style>
<style>
:root{{--bg:#FBFCFC;--ink:#1E2329;--muted:#5D6670;--rule:#DDE2E6;--band:#EEF1F3;--sel:#E4ECF5;color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#15191D;--ink:#E8ECEF;--muted:#9AA4AD;--rule:#2E363D;--band:#1F252A;--sel:#24303C;color-scheme:dark}}}}
:root[data-theme="dark"]{{--bg:#15191D;--ink:#E8ECEF;--muted:#9AA4AD;--rule:#2E363D;--band:#1F252A;--sel:#24303C;color-scheme:dark}}
*,*::before,*::after{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:"Public Sans",system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:28px 18px 60px}}
h1{{font-weight:800;font-size:clamp(26px,5vw,40px);line-height:1.05;margin:0 0 6px;letter-spacing:-0.01em}}
.sub{{color:var(--muted);margin:0 0 22px;font-size:15px;max-width:70ch}}
{RCSS}{PAGE_CSS}</style></head><body><main>
{top_html("","settings")}<nav class="regions" aria-label="State or territory">{items}</nav>
<section id="uc" hidden aria-live="polite"><div class="tape"></div><div class="sign"><b>UNDER CONSTRUCTION</b><span id="ucn"></span></div><div class="tape"></div>
<p>Stopping patterns and timetables for <span id="ucn2"></span> aren't built yet. Choose another state or territory above.</p></section>
<h1>Settings</h1>
<p class="sub">Saved in this browser only, so set them on each device you use.</p>
<div class="set">{body}</div>
<div class="act"><button type="button" id="reset">Reset settings</button><button type="button" id="forget">Clear saved places and searches</button></div>
<p id="done" aria-live="polite"></p>
<p class="sub" style="margin-top:30px">Testing new features: <a href="/demo/index.html" style="color:var(--ink)">demo site</a> (PIN needed).</p>
</main>
{RJS}{PAGE_JS}</body></html>
'''
    open(out, 'w').write(html)

if __name__ == '__main__':
    site = sys.argv[1] if len(sys.argv) > 1 else 'site'
    page(os.path.join(site, 'settings.html'))
    print('wrote settings.html; settings script added to', inject(site), 'pages')
