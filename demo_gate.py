#!/usr/bin/env python3
"""Turn a built copy of the site in DEMO_DIR (site/demo) into the PIN-locked demo site.
Usage: python3 demo_gate.py site/demo

- every page gets a lock at the very top: without the PIN it goes to login.html before anything loads
- the PIN is checked against demo_pin.txt in the repo (a SHA-256 hash, never the PIN itself), read live from GitHub,
  so changing the PIN there takes effect without rebuilding the site
- the demo keeps its own saved places and searches (stored under "demo:"), apart from the live site's
- a bar at the bottom of every page: Change PIN, and Log out, which clears everything the demo stored
- the official map PDFs are the live site's copies (one level up)
Note: this keeps casual visitors out. It is not real security: the demo's files are on a public site."""
import sys, os, re

DEMO = sys.argv[1]
REPO = 'TheodorOTB/nsw-gtfs'
PIN_URL = f'https://raw.githubusercontent.com/{REPO}/main/demo_pin.txt'
EDIT_URL = f'https://github.com/{REPO}/edit/main/demo_pin.txt'
here = os.path.dirname(os.path.abspath(__file__))
PIN_HASH = open(os.path.join(here, 'demo_pin.txt')).read().strip()

GATE = r'''<meta name="robots" content="noindex,nofollow"><script>(function(){
/* demo: its own saved data, kept apart from the live site's */
var P='demo:',SP=Storage.prototype,g=SP.getItem,s=SP.setItem,r=SP.removeItem,own=function(k){k=String(k);return k.indexOf(P)===0||k==='ate:demo'||k==='ate:settings'?k:P+k};
SP.getItem=function(k){return g.call(this,own(k))};SP.setItem=function(k,v){if(window.__demoOut)return;return s.call(this,own(k),v)};SP.removeItem=function(k){return r.call(this,own(k))};
var ROOT='%ROOT%',ok=null;try{ok=JSON.parse(g.call(localStorage,'ate:demo')||'null')}catch(e){}
window.ATE_DEMO={root:ROOT,pinUrl:'%PINURL%',built:'%HASH%'};
if(!ok||!ok.h){try{window.stop()}catch(e){}location.replace(ROOT+'login.html?next='+encodeURIComponent(location.href));return;}
/* the PIN may have been changed since this browser unlocked: check, and lock again if so */
fetch('%PINURL%',{cache:'no-store'}).then(function(x){return x.ok?x.text():null}).then(function(t){t=t&&t.trim();if(t&&/^[0-9a-f]{64}$/.test(t)&&t!==ok.h){r.call(localStorage,'ate:demo');location.replace(ROOT+'login.html?next='+encodeURIComponent(location.href));}}).catch(function(){});
})()</script>'''

BAR_CSS = '''<style>#demobar{position:fixed;left:50%;bottom:calc(12px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);z-index:9999;display:flex;align-items:center;gap:4px;
font:700 13px "Public Sans",system-ui,sans-serif;background:#1E2329;color:#fff;border-radius:999px;padding:4px 4px 4px 14px;box-shadow:0 6px 20px rgba(0,0,0,.3);white-space:nowrap}
#demobar b{letter-spacing:.08em;margin-right:6px;color:#F2C200}#demobar a,#demobar button{font:inherit;color:#fff;background:none;border:0;border-radius:999px;padding:7px 11px;cursor:pointer;text-decoration:none}
#demobar a:hover,#demobar button:hover{background:rgba(255,255,255,.14)}#demobar .out{background:#fff;color:#1E2329}#demobar .out:hover{background:#E8ECEF}
body{padding-bottom:70px}</style>'''
BAR = r'''<div id="demobar" role="region" aria-label="Demo site"><b>DEMO</b><a href="%ROOT%login.html?change=1">Change PIN</a><button type="button" class="out" id="demoout">Log out</button></div>
<script>document.getElementById('demoout').onclick=async()=>{window.__demoOut=1;
/* log out: drop everything the demo stored in this browser, then go to the live site */
try{const ls=localStorage,ks=[];for(let i=0;i<ls.length;i++)ks.push(ls.key(i));const rm=Storage.prototype.removeItem;ks.forEach(k=>{if(k&&(k.indexOf('demo:')===0))rm.call(ls,k)});}catch(e){}
try{Storage.prototype.removeItem.call(localStorage,'ate:demo')}catch(e){}try{sessionStorage.clear()}catch(e){}
try{if(window.caches){for(const k of await caches.keys())await caches.delete(k)}}catch(e){}
location.replace(ATE_DEMO.root+'../index.html');};</script>'''

LOGIN = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>Demo · Australian Transport Explorer</title>
<style>@font-face{font-family:"Public Sans";src:url(fonts/public-sans-latin-wght-normal.woff2) format("woff2");font-weight:100 900;font-display:swap}
:root{--bg:#FBFCFC;--ink:#1E2329;--muted:#5D6670;--rule:#DDE2E6;--band:#EEF1F3;color-scheme:light}
@media (prefers-color-scheme:dark){:root{--bg:#15191D;--ink:#E8ECEF;--muted:#9AA4AD;--rule:#2E363D;--band:#1F252A;color-scheme:dark}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:"Public Sans",system-ui,sans-serif}
main{max-width:420px;margin:0 auto;padding:60px 20px}
.brand{font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:0 0 14px}.brand a{color:inherit;text-decoration:none}
h1{font-size:32px;margin:0 0 6px}p{color:var(--muted);line-height:1.45;margin:0 0 18px}
label{display:block;font-size:13px;font-weight:700;margin:14px 0 6px}
input{width:100%;font:inherit;font-size:26px;letter-spacing:.4em;text-align:center;color:var(--ink);background:var(--bg);border:1px solid var(--rule);border-radius:10px;padding:12px}
input:focus{outline:2px solid var(--ink);outline-offset:-1px}
button{width:100%;margin-top:18px;font:inherit;font-size:16px;font-weight:800;color:var(--bg);background:var(--ink);border:0;border-radius:10px;padding:13px;cursor:pointer}
#msg{min-height:22px;margin-top:14px;font-size:14px;font-weight:600}#msg.bad{color:#C8102E}
#step2{display:none}#step2 code{display:block;word-break:break-all;background:var(--band);border-radius:8px;padding:10px;font-size:12px;margin:8px 0}
.alt{display:block;text-align:center;margin-top:16px;color:var(--muted);font-size:14px}</style></head><body><main>
<p class="brand"><a href="../index.html">Australian Transport Explorer</a></p>
<h1 id="h">Demo site</h1><p id="lead">Enter the PIN to open the demo. It has the changes that aren't on the live site yet.</p>
<form id="f"><label for="pin" id="l1">PIN</label><input id="pin" inputmode="numeric" autocomplete="off" maxlength="12" required>
<div id="nw" hidden><label for="pin2">New PIN</label><input id="pin2" inputmode="numeric" autocomplete="off" maxlength="12"><label for="pin3">New PIN again</label><input id="pin3" inputmode="numeric" autocomplete="off" maxlength="12"></div>
<button id="go">Open the demo</button></form>
<div id="step2"><p>New PIN ready. Last step: save it to the site. Tap <b>Copy and open GitHub</b>, replace the line in demo_pin.txt with the copied code, then tap <b>Commit changes</b>. The new PIN works within a few minutes, and every browser that's logged in has to enter it again.</p>
<code id="hash"></code><button id="copy">Copy and open GitHub</button></div>
<p id="msg" aria-live="polite"></p><a class="alt" href="../index.html">Back to the live site</a>
</main><script>
const PIN_URL='%PINURL%',BUILT='%HASH%',EDIT='%EDIT%',q=new URLSearchParams(location.search),change=q.has('change'),$=id=>document.getElementById(id);
const hash=async p=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode('ate-demo:'+p)))].map(b=>b.toString(16).padStart(2,'0')).join('');
const current=async()=>{try{const r=await fetch(PIN_URL,{cache:'no-store'});const t=r.ok&&(await r.text()).trim();if(/^[0-9a-f]{64}$/.test(t))return t;}catch(e){}return BUILT;};
if(change){$('h').textContent='Change the PIN';$('lead').textContent='Enter the current PIN, then the new one twice.';$('l1').textContent='Current PIN';$('nw').hidden=false;$('go').textContent='Make the new PIN';}
$('pin').focus();
$('f').onsubmit=async e=>{e.preventDefault();const m=$('msg');m.className='';m.textContent='Checking…';const h=await current();
 if(await hash($('pin').value.trim())!==h){m.className='bad';m.textContent='That PIN isn\'t right.';$('pin').select();return;}
 if(!change){localStorage.setItem('ate:demo',JSON.stringify({h,t:Date.now()}));let n=q.get('next');try{if(!n||new URL(n).origin!==location.origin)n=null}catch(x){n=null}location.replace(n||'index.html');return;}
 const a=$('pin2').value.trim(),b=$('pin3').value.trim();if(!/^\d{4,12}$/.test(a)){m.className='bad';m.textContent='Use 4 to 12 digits.';return;}if(a!==b){m.className='bad';m.textContent='The new PINs don\'t match.';return;}
 $('hash').textContent=await hash(a);$('f').style.display='none';$('step2').style.display='block';m.textContent='';};
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('hash').textContent)}catch(e){}open(EDIT,'_blank');};
</script></body></html>
'''

n = 0
for d, dirs, files in os.walk(DEMO):
    rel = os.path.relpath(d, DEMO)
    if rel.split(os.sep)[0] in ('fonts', 'maps'): continue
    depth = 0 if rel == '.' else rel.count(os.sep) + 1
    root = '../' * depth
    for f in files:
        p = os.path.join(d, f)
        if f.endswith('.js') and rel.split(os.sep)[0] == 'assets':
            # the map PDFs are the live site's, one level up
            j = open(p, encoding='utf-8').read()
            j2 = j.replace("dir:'../maps/'", "dir:'../../maps/'").replace("dir:'maps/'", "dir:'../maps/'")
            if j2 != j: open(p, 'w', encoding='utf-8').write(j2)
            continue
        if not f.endswith('.html'): continue
        h = open(p, encoding='utf-8').read()
        if 'ATE_DEMO' in h or '<head>' not in h: continue
        h = h.replace('<head>', '<head>' + GATE.replace('%ROOT%', root).replace('%PINURL%', PIN_URL).replace('%HASH%', PIN_HASH), 1)
        h = h.replace('</head>', BAR_CSS + '</head>', 1) if '</head>' in h else h
        i = h.rfind('</body>')
        h = (h[:i] + BAR.replace('%ROOT%', root) + h[i:]) if i >= 0 else h + BAR.replace('%ROOT%', root)
        open(p, 'w', encoding='utf-8').write(h); n += 1
open(os.path.join(DEMO, 'login.html'), 'w').write(LOGIN.replace('%PINURL%', PIN_URL).replace('%HASH%', PIN_HASH).replace('%EDIT%', EDIT_URL))
print('demo: locked', n, 'pages')
