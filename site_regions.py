"""The header (site name, with the network map, credits and offline download on the right) and the state and
territory picker at the top of every page. Live states are links; the rest open an
under-construction page in place. Used by the page builders and by add_regions.py for the NSW template."""
STATES=[('nsw','New South Wales'),('qld','Queensland'),('vic','Victoria'),('sa','South Australia'),
        ('wa','Western Australia'),('tas','Tasmania'),('nt','Northern Territory'),('act','Canberra (ACT)')]
LIVE={'nsw','qld','vic','sa','wa','tas','nt'}
# the whole site with its data, as one zip to open without internet (built nightly by build_offline.py)
DOWNLOAD='https://github.com/TheodorOTB/nsw-gtfs/releases/download/offline/australian-transport-explorer.zip'
ICON={'map':'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4 3 6.5v13.5l6-2.5 6 2.5 6-2.5V4l-6 2.5L9 4Zm0 0v13.5m6-11v13.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
      'info':'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 11v6M12 7.2v.1" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
      'gear':'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 2.8v2.6M12 18.6v2.6M2.8 12h2.6M18.6 12h2.6M5.5 5.5l1.8 1.8M16.7 16.7l1.8 1.8M5.5 18.5l1.8-1.8M16.7 7.3l1.8-1.8" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
      'dl':'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11m-5-5 5 5 5-5M5 20h14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'}
def href(frm,to):
    if frm==to: return 'index.html'
    if frm=='nsw': return to+'/index.html'
    return '../index.html' if to=='nsw' else '../'+to+'/index.html'
CSS='''/* state and territory picker: live sections are links, the rest open an under-construction page */
.top{display:flex;align-items:center;gap:10px 16px;margin:0 0 12px}
.brand{margin:0;font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;flex:1 1 auto;min-width:0}.brand a{color:var(--muted);text-decoration:none}.brand a:hover{color:var(--ink)}
.top .brand{margin:0}
.util{display:flex;align-items:center;gap:4px;flex:none}
.util a{display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:700;white-space:nowrap;text-decoration:none;color:var(--ink);border:1px solid transparent;border-radius:999px;padding:6px 12px}
.util a:hover{background:var(--band)}
.util a[aria-current="page"]{background:var(--band);border-color:var(--rule)}
.util svg{width:16px;height:16px;flex:none}
.util .dl{border-color:var(--ink)}
.util .dl:hover{background:var(--ink);color:var(--bg)}
.regions{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 22px;padding:2px}
.regions a,.regions button{font:inherit;font-size:13px;font-weight:700;white-space:nowrap;text-decoration:none;color:var(--ink);background:transparent;border:1px solid var(--rule);border-radius:999px;padding:6px 13px;cursor:pointer}
.regions a:hover{border-color:var(--ink)}
.regions a[aria-current="page"]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.regions .soon{color:var(--muted);background:var(--band);opacity:.6;font-weight:600}
.regions .soon[aria-pressed="true"]{opacity:1;border-color:var(--muted)}
#uc{padding:10px 0 60px}
#uc .tape{height:22px;border-radius:4px;background:repeating-linear-gradient(-45deg,#F2C200 0 18px,#1E2329 18px 36px)}
#uc .sign{margin:22px 0;padding:34px 20px;text-align:center;border:3px solid #1E2329;border-radius:10px;background:#F2C200;color:#1E2329}
#uc .sign b{display:block;font-size:clamp(28px,6vw,52px);font-weight:800;letter-spacing:.04em;line-height:1.05}
#uc .sign span{display:block;margin-top:10px;font-size:18px;font-weight:600}
#uc p{color:var(--muted);font-size:15px;max-width:60ch}
body.uc-on main>*:not(.regions):not(#uc):not(.top){display:none!important}
body.uc-on{overflow:auto!important}
@media (max-width:640px){.regions{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;margin:0 -14px 14px;padding:2px 14px;-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 30px),transparent);mask-image:linear-gradient(90deg,#000 calc(100% - 30px),transparent)}
.regions::-webkit-scrollbar{display:none}.regions a,.regions button{padding:8px 13px;flex:none}.regions>:last-child{margin-right:24px}
.top{margin:0 0 8px;gap:8px}.brand{font-size:11px}.util{gap:2px}.util a{padding:7px 9px}.util .lbl{display:none}.util svg{width:18px;height:18px}}
'''
JS='''<script>{/* state picker: an under-construction page for the states not built yet; the current state's button takes you back */
const ucOff=()=>{document.body.classList.remove('uc-on');document.getElementById('uc').hidden=true;document.querySelectorAll('.regions .soon').forEach(b=>b.setAttribute('aria-pressed','false'));if(typeof setTab==='function'&&typeof tab!=='undefined')setTab(tab);};
document.querySelectorAll('.regions .soon').forEach(b=>b.onclick=()=>{document.querySelectorAll('.regions .soon').forEach(x=>x.setAttribute('aria-pressed',x===b?'true':'false'));
 document.getElementById('ucn').textContent=b.dataset.r;document.getElementById('ucn2').textContent=b.dataset.r;document.getElementById('uc').hidden=false;document.body.classList.add('uc-on');document.body.classList.remove('maptab');scrollTo(0,0);});
const me=document.querySelector('.regions a[aria-current="page"]');if(me)me.onclick=e=>{if(document.body.classList.contains('uc-on')){e.preventDefault();ucOff();}};
/* on a phone the picker is one sliding row: start it at the page you are on */
const rg=document.querySelector('.regions'),here=me||document.querySelector('.regions [aria-current]');if(rg&&here&&rg.scrollWidth>rg.clientWidth)rg.scrollLeft=Math.max(0,here.offsetLeft-rg.offsetLeft-14);}</script>
'''
def top_html(root,here=None):
    """The site name, and on the right the network map, credits, settings and the offline download."""
    cur=lambda k:' aria-current="page"' if here==k else ''
    return (f'<header class="top"><p class="brand"><a href="{root}index.html">Australian Transport Explorer</a></p><nav class="util" aria-label="Site">'
            f'<a class="maplink" href="{root}australia.html" title="Network map"{cur("map")}>{ICON["map"]}<span class="lbl">Network map</span></a>'
            f'<a class="credits" href="{root}credits.html" title="Credits"{cur("credits")}>{ICON["info"]}<span class="lbl">Credits</span></a>'
            f'<a class="setlink" href="{root}settings.html" title="Settings"{cur("settings")}>{ICON["gear"]}<span class="lbl">Settings</span></a>'
            f'<a class="dl" href="{DOWNLOAD}" download title="Download the whole site, with the latest timetables, to use without internet">{ICON["dl"]}<span class="lbl">Download</span></a>'
            '</nav></header>\n')
def regions_html(here):
    items=''.join(f'<a href="{href(here,k)}"'+(' aria-current="page"' if k==here else '')+f'>{n}</a>' if k in LIVE else
                  f'<button type="button" class="soon" data-r="{n}" title="{n}: under construction">{n}</button>' for k,n in STATES)
    root='' if here=='nsw' else '../'
    return (top_html(root)+f'<nav class="regions" aria-label="State or territory">{items}</nav>\n'
            '<section id="uc" hidden aria-live="polite"><div class="tape"></div><div class="sign"><b>UNDER CONSTRUCTION</b><span id="ucn"></span></div><div class="tape"></div>\n'
            '<p>Stopping patterns and timetables for <span id="ucn2"></span> aren\'t built yet. Choose another state or territory above.</p></section>\n')
