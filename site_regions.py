"""The state and territory picker at the top of every page. Live states are links; the rest open an
under-construction page in place. Used by the page builders and by add_regions.py for the NSW template."""
STATES=[('nsw','New South Wales'),('qld','Queensland'),('vic','Victoria'),('sa','South Australia'),
        ('wa','Western Australia'),('tas','Tasmania'),('nt','Northern Territory'),('act','Canberra (ACT)')]
LIVE={'nsw','qld','vic','sa','wa','tas','nt'}
def href(frm,to):
    if frm==to: return 'index.html'
    if frm=='nsw': return to+'/index.html'
    return '../index.html' if to=='nsw' else '../'+to+'/index.html'
CSS='''/* state and territory picker: live sections are links, the rest open an under-construction page */
.brand{margin:0 0 10px;font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase}.brand a{color:var(--muted);text-decoration:none}.brand a:hover{color:var(--ink)}
.regions{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 22px;padding:2px}
.regions a,.regions button{font:inherit;font-size:13px;font-weight:700;white-space:nowrap;text-decoration:none;color:var(--ink);background:transparent;border:1px solid var(--rule);border-radius:999px;padding:6px 13px;cursor:pointer}
.regions a:hover{border-color:var(--ink)}
.regions a[aria-current="page"]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.regions .soon{color:var(--muted);background:var(--band);opacity:.6;font-weight:600}
.regions .soon[aria-pressed="true"]{opacity:1;border-color:var(--muted)}
.regions .maplink{margin-left:auto;border-color:var(--ink);font-weight:800}
.regions .maplink+.credits{margin-left:0}
.regions .credits{margin-left:auto;border-color:transparent;color:var(--muted);font-weight:600}
.regions .credits:hover{color:var(--ink);border-color:var(--rule)}
#uc{padding:10px 0 60px}
#uc .tape{height:22px;border-radius:4px;background:repeating-linear-gradient(-45deg,#F2C200 0 18px,#1E2329 18px 36px)}
#uc .sign{margin:22px 0;padding:34px 20px;text-align:center;border:3px solid #1E2329;border-radius:10px;background:#F2C200;color:#1E2329}
#uc .sign b{display:block;font-size:clamp(28px,6vw,52px);font-weight:800;letter-spacing:.04em;line-height:1.05}
#uc .sign span{display:block;margin-top:10px;font-size:18px;font-weight:600}
#uc p{color:var(--muted);font-size:15px;max-width:60ch}
body.uc-on main>*:not(.regions):not(#uc){display:none!important}
body.uc-on{overflow:auto!important}
@media (max-width:640px){.regions{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;margin:0 -14px 14px;padding:2px 14px;-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 30px),transparent);mask-image:linear-gradient(90deg,#000 calc(100% - 30px),transparent)}
.regions::-webkit-scrollbar{display:none}.regions a,.regions button{padding:8px 13px;flex:none}.regions .maplink,.regions .credits{margin-left:0}.regions .credits{margin-right:24px}}
'''
JS='''<script>{/* state picker: an under-construction page for the states not built yet; the current state's button takes you back */
const ucOff=()=>{document.body.classList.remove('uc-on');document.getElementById('uc').hidden=true;document.querySelectorAll('.regions .soon').forEach(b=>b.setAttribute('aria-pressed','false'));if(typeof setTab==='function'&&typeof tab!=='undefined')setTab(tab);};
document.querySelectorAll('.regions .soon').forEach(b=>b.onclick=()=>{document.querySelectorAll('.regions .soon').forEach(x=>x.setAttribute('aria-pressed',x===b?'true':'false'));
 document.getElementById('ucn').textContent=b.dataset.r;document.getElementById('ucn2').textContent=b.dataset.r;document.getElementById('uc').hidden=false;document.body.classList.add('uc-on');document.body.classList.remove('maptab');scrollTo(0,0);});
const me=document.querySelector('.regions a[aria-current="page"]');if(me)me.onclick=e=>{if(document.body.classList.contains('uc-on')){e.preventDefault();ucOff();}};
/* on a phone the picker is one sliding row: start it at the page you are on */
const rg=document.querySelector('.regions'),here=me||document.querySelector('.regions [aria-current]');if(rg&&here&&rg.scrollWidth>rg.clientWidth)rg.scrollLeft=Math.max(0,here.offsetLeft-rg.offsetLeft-14);}</script>
'''
def regions_html(here):
    items=''.join(f'<a href="{href(here,k)}"'+(' aria-current="page"' if k==here else '')+f'>{n}</a>' if k in LIVE else
                  f'<button type="button" class="soon" data-r="{n}" title="{n}: under construction">{n}</button>' for k,n in STATES)
    root='' if here=='nsw' else '../'
    # the network map is its own page, apart from the states
    items+=f'<a class="maplink" href="{root}australia.html">Network map</a><a class="credits" href="{root}credits.html">Credits</a>'
    return (f'<p class="brand"><a href="{root}index.html">Australian Transport Explorer</a></p>\n<nav class="regions" aria-label="State or territory">{items}</nav>\n'
            '<section id="uc" hidden aria-live="polite"><div class="tape"></div><div class="sign"><b>UNDER CONSTRUCTION</b><span id="ucn"></span></div><div class="tape"></div>\n'
            '<p>Stopping patterns and timetables for <span id="ucn2"></span> aren\'t built yet. Choose another state or territory above.</p></section>\n')
