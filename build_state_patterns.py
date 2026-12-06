#!/usr/bin/env python3
"""Build a state's stopping-pattern page from its GTFS zip, using the rules in state_configs.py.
Usage: python3 build_state_patterns.py STATE GTFS.zip site/STATE/index.html state_patterns_template.html
Writes site/STATE/index.html, site/STATE/data/patterns.json and, for states with many bus routes, data/buses.json.
The method is the same as build_qld_patterns.py and build_patterns.py (NSW)."""
import sys, os, io, csv, math, json, zipfile, datetime as dt, collections, re, time, heapq, base64
from state_configs import CFG, NOPATTERNS
from site_regions import regions_html, CSS as RCSS, JS as RJS
T0=time.time()
def log(*a): print(f'[{time.time()-T0:5.0f}s]',*a,flush=True)
ST=sys.argv[1];C=CFG[ST]
ZIP=sys.argv[2];OUT=sys.argv[3];TPL=sys.argv[4] if len(sys.argv)>4 else 'state_patterns_template.html'
zf=zipfile.ZipFile(ZIP)
def rows(name):
    if name not in zf.namelist(): return iter(())
    return csv.DictReader(l for l in io.TextIOWrapper(zf.open(name),encoding='utf-8-sig') if l.strip())

# ---------- routes ----------
AG={r.get('agency_id',''):r.get('agency_name','') for r in rows('agency.txt')}
AG0=next(iter(AG.values()),'')
routes={r['route_id']:r for r in rows('routes.txt')}
RL={}
for k,r in routes.items():
    a=AG.get(r.get('agency_id',''),AG0) if r.get('agency_id') else (AG0 if len(AG)==1 else AG.get(r.get('agency_id',''),''))
    c=C['classify'](r,a)
    if c and c['m'] not in NOPATTERNS: RL[k]=c
trips={}
for r in rows('trips.txt'):
    if r['route_id'] in RL: trips[r['trip_id']]=r
log(ST,'routes',len(RL),'trips',len(trips))

# ---------- stops and their names ----------
stn={r['stop_id']:r for r in rows('stops.txt')}
REN=[(re.compile(a),b) for a,b in C.get('rename',[])]
def base(s):
    p=stn[s].get('parent_station') or s
    if p not in stn: p=s
    n=stn[p]['stop_name'].strip()
    for a,b in REN: n=a.sub(b,n).strip()
    return n,p
def km(a,b): return math.hypot((a[0]-b[0])*111,(a[1]-b[1])*95)
# two different places with one stop name get told apart: by suburb where the feed has one, else by stop number.
# Only stops the page's own services call at count: a Ballarat bus stop called Leawarra is no reason to rename the
# Stony Point line's Leawarra station (set once stop_times has been read, before any name is used)
AMB=set()
def setamb(used):
    LOC={}
    for s in used:
        if s not in stn: continue
        n,p=base(s)
        if stn[p].get('stop_lat'): LOC.setdefault(n,set()).add((float(stn[p]['stop_lat']),float(stn[p]['stop_lon'])))
    AMB.update(n for n,v in LOC.items() if any(km(min(v),x)>1.2 for x in v))
NMC={}
def nm(s):
    if s in NMC: return NMC[s]
    n,p=base(s)
    if n in AMB:
        d=stn[p].get('stop_desc','') or ''
        sub=d.rsplit(', ',1)[1].strip() if ', ' in d else ''
        if sub and not n.endswith(sub): n=n+', '+sub
        else: n=n+' (stop '+(stn[p].get('stop_code') or p.split(':')[-1])+')'
    NMC[s]=n;return n
# ---------- calendar ----------
cal={r['service_id']:r for r in rows('calendar.txt')}
cd=collections.defaultdict(dict)
for r in rows('calendar_dates.txt'): cd[r['service_id']][r['date']]=r['exception_type']
alld=[c['start_date'] for c in cal.values()]+[c['end_date'] for c in cal.values()]+[d for x in cd.values() for d in x]
P=lambda s: dt.date(int(s[:4]),int(s[4:6]),int(s[6:]))
FEED=(P(min(alld)),P(max(alld)))
DW=['monday','tuesday','wednesday','thursday','friday','saturday','sunday']
dc={}
def days(s):
    if s in dc: return dc[s]
    c=cal.get(s); out=set()
    if c:
        d=max(FEED[0],P(c['start_date']));e=min(FEED[1],P(c['end_date']))
        while d<=e:
            if c[DW[d.weekday()]]=='1': out.add(d)
            d+=dt.timedelta(1)
    for k,x in cd[s].items():
        if x=='1': out.add(P(k))
        else: out.discard(P(k))
    dc[s]=frozenset(out); return dc[s]
DN=['Mon','Tue','Wed','Thu','Fri','Sat','Sun']
def label(ds):
    ds=sorted(ds)
    if len(ds)<=4: return ', '.join(f"{DN[d.weekday()]} {d.day} {d.strftime('%b')}" for d in ds)
    w=sorted(set(d.weekday() for d in ds)); out=[]; s=p=w[0]
    for x in w[1:]:
        if x==p+1: p=x
        else: out.append((s,p)); s=p=x
    out.append((s,p))
    l=', '.join(DN[a] if a==b else (DN[a]+'–'+DN[b] if b-a>1 else DN[a]+', '+DN[b]) for a,b in out)
    if ds[0]-FEED[0]>dt.timedelta(6): l+=f" from {ds[0].day} {ds[0].strftime('%b')}"
    if FEED[1]-ds[-1]>dt.timedelta(6): l+=f" until {ds[-1].day} {ds[-1].strftime('%b')}"
    return l
DAYIDX={};DAYS=[]
def dkey(ds):
    n=(FEED[1]-FEED[0]).days+1; b=bytearray((n+7)//8)
    for d in ds: o=(d-FEED[0]).days; b[o//8]|=1<<(o%8)
    k=base64.b64encode(bytes(b)).decode()
    if k not in DAYIDX: DAYIDX[k]=len(DAYS); DAYS.append(k)
    return DAYIDX[k]
def regular(ds):
    # not rare = runs at least once a week (Mon-Sun) for 2+ weeks in a row, and on more than 3 days in total
    if len(ds)<=3: return False
    wk=sorted({(d-dt.date(2000,1,3)).days//7 for d in ds})
    return any(b==a+1 for a,b in zip(wk,wk[1:]))

# ---------- in-seat transfers: one train the feed splits into two trips (Victoria: at Flinders Street and Town Hall) ----------
LINK=[]
for r in rows('transfers.txt'):
    a,b=r.get('from_trip_id',''),r.get('to_trip_id','')
    if r.get('transfer_type')=='4' and a in trips and b in trips: LINK.append((a,b))
INSEAT={t for x in LINK for t in x};TSEQ={}
log('in-seat transfers',len(LINK))
# ---------- stop times: one entry per distinct trip, with every day it runs ----------
def mins(t): h,m,_=t.split(':'); return int(h)*60+int(m)
cur=None;buf=[]
RUN=collections.defaultdict(set)
HS=collections.defaultdict(collections.Counter)
def flush(tid,buf):
    if not buf: return
    buf.sort(); t=trips[tid]; c=RL[t['route_id']]
    seq=tuple((nm(s),mins(a or d)) for _,s,a,d in buf if (a or d))
    if len(seq)<2: return
    k=(c['m'],c['k'])
    RUN[(k,t.get('direction_id') or '',seq)]|=days(t['service_id'])
    if tid in INSEAT: TSEQ[tid]=(k,t.get('direction_id') or '',seq)
    HS[(k,t.get('direction_id') or '')][t.get('trip_headsign','').strip()]+=1
# stop_times is usually grouped by trip, which lets it be read in one pass; a feed that is not grouped is gathered first
def stream():
    cur=None;buf=[]
    for r in rows('stop_times.txt'):
        tid=r['trip_id']
        if tid!=cur:
            if cur is not None: yield cur,buf
            cur=tid;buf=[]
        if tid in trips and not (r.get('pickup_type')=='1' and r.get('drop_off_type')=='1'):
            buf.append((int(r['stop_sequence']),r['stop_id'],r.get('arrival_time',''),r.get('departure_time','')))
    if cur is not None: yield cur,buf
seen=set();split=False;used=set()
for tid,b in stream():
    if tid in seen: split=True;break
    seen.add(tid);used.update(x[1] for x in b)
del seen
if split:
    log('stop_times not grouped by trip: gathering first')
    grouped={}
    for tid,b in stream():
        if tid in trips: grouped.setdefault(tid,[]).extend(b)
    it=grouped.items();used={x[1] for b in grouped.values() for x in b}
else: it=((t,b) for t,b in stream() if t in trips)
setamb(used);del used
log('names told apart',len(AMB))
for tid,b in it: flush(tid,b)
log('distinct runs',len(RUN))
# Joined here so a journey across the hand-over finds it as one direct train (the page's run-through list, X), and
# so a line's diagram can say what its trains continue as. A train that carries on round the City Loop and back out
# past stations it has already called at (Craigieburn > Loop > Flinders Street > North Melbourne > Upfield) counts
# all the way.
XR=collections.defaultdict(dict);NX=collections.defaultdict(dict);PV=collections.defaultdict(dict);HO=set()
for a,b in LINK:
    if a not in TSEQ or b not in TSEQ: continue
    ka,da,A=TSEQ[a];kb,db,B=TSEQ[b]
    if ka[0] not in C.get('rail',[]) or kb[0] not in C.get('rail',[]) or A[-1][0]!=B[0][0]: continue
    if not 0<=B[0][1]-A[-1][1]<=15: continue
    common=days(trips[a]['service_id'])&days(trips[b]['service_id'])
    if not common: continue
    via=A[-1][0];HO.add(via)
    if ka!=kb:
        for D,key,code in ((NX,(ka,da,A),kb[1]),(PV,(kb,db,B),ka[1])): D[key][code+'|'+via]=D[key].get(code+'|'+via,0)+len(common)
    # a train that turns straight back the way it came is a new service, not a run-through
    if len(A)>1 and len(B)>1 and B[1][0]==A[-2][0]: continue
    tail=B[1:]
    if not tail: continue
    names=tuple(n for n,_ in A)+tuple(n for n,_ in tail)
    tm=tuple(m for _,m in A[:-1])+(B[0][1],)+tuple(m for _,m in tail)
    k=(ka[1],kb[1],names,len(A)-1)
    XR[k].setdefault('t',collections.defaultdict(set))[tm].update(common);XR[k].setdefault('dd',set()).update(common)
log('hand-over stations',sorted(HO))
# ---------- geography ----------
LL={}
for s,r in stn.items():
    n=nm(s)
    if n not in LL and r['stop_lat']:
        p=stn.get(r['parent_station']) or r
        LL[n]=(float(p['stop_lat'] or r['stop_lat']),float(p['stop_lon'] or r['stop_lon']))
def dist(a,b): (y1,x1),(y2,x2)=LL[a],LL[b]; return math.hypot((y1-y2)*111,(x1-x2)*99)+1e-6
def pathlen(p): return sum(dist(a,b) for a,b in zip(p,p[1:]))
def physset(paths):
    """Pairs of stops that are next to each other on the line."""
    pairs=set(); skip=set()
    for p in paths:
        for a,b in zip(p,p[1:]):
            if a!=b: pairs.add(frozenset((a,b)))
        for i in range(len(p)):
            for j in range(i+2,min(len(p),i+17)):
                if p[i]!=p[j] and len(set(p[i:j+1]))==j-i+1 and pathlen(p[i:j+1])<=1.5*dist(p[i],p[j]): skip.add(frozenset((p[i],p[j])))
    return {tuple(e) for e in pairs-skip}
def trackgraph(phys,keep=None):
    nb=collections.defaultdict(set)
    for a,b in phys:
        if keep is None or (a in keep and b in keep): nb[a].add(b); nb[b].add(a)
    def alt(a,b,lim):
        D={a:0};h=[(0,a)]
        while h:
            d,u=heapq.heappop(h)
            if u==b: return True
            if d>D[u]: continue
            for w in nb[u]:
                if u==a and w==b: continue
                nd=d+dist(u,w)
                if nd<=lim and nd<D.get(w,1e18): D[w]=nd; heapq.heappush(h,(nd,w))
        return False
    for a,b in sorted({tuple(sorted((a,b))) for a in nb for b in nb[a]},key=lambda e:-dist(*e)):
        if alt(a,b,1.2*dist(a,b)+0.3): nb[a].discard(b); nb[b].discard(a)
    return nb
def dd(p):
    o=[]
    for s in p:
        if s not in o: o.append(s)
    return o
def order_of(paths):
    nodes=[]; E=set()
    for p in paths:
        for s in p:
            if s not in nodes: nodes.append(s)
        for a,b in zip(p,p[1:]):
            if a!=b: E.add((a,b))
    indeg={n:0 for n in nodes}; succ=collections.defaultdict(set)
    for a,b in E: succ[a].add(b)
    for a in succ:
        for b in succ[a]: indeg[b]+=1
    out=[]; stack=[n for n in reversed(nodes) if indeg[n]==0]
    while stack:
        n=stack.pop(); out.append(n)
        for b in sorted(succ[n],key=nodes.index,reverse=True):
            indeg[b]-=1
            if indeg[b]==0: stack.append(b)
    return out+[n for n in nodes if n not in out]

# ---------- one line ----------
def build(runs,phys,orient_of,gnb=None,hand=None):
    """runs: list of (direction_id, ((name,min),...), days). orient_of(names, direction_id) -> 0/1."""
    pats=collections.Counter()
    for d,seq,ds in runs: pats[tuple(x[0] for x in seq)]+=len(ds)
    ps=sorted(pats,key=lambda p:(-len(set(p)),-pats[p]))
    edge=lambda x,y:(x,y) in phys or (y,x) in phys
    DIR=collections.defaultdict(collections.Counter)
    for d,seq,ds in runs: DIR[tuple(x[0] for x in seq)][d]+=len(ds)
    orient={p:orient_of(p,DIR[p].most_common(1)[0][0]) for p in ps}
    opc=sorted([(p if orient[p]==0 else p[::-1],pats[p]) for p in ps],key=lambda x:-x[1])
    lay=dd(max(opc,key=lambda x:x[1]*len(set(x[0])))[0]); allst=set(s for p,_ in opc for s in p); changed=True
    while changed and len(lay)<len(allst):
        changed=False
        for p,_ in opc:
            p=dd(p)
            for k,s in enumerate(p):
                if s in lay: continue
                pv=p[k-1] if k>0 else None; nx=p[k+1] if k+1<len(p) else None
                if pv in lay:
                    i=lay.index(pv)
                    if i==len(lay)-1 or not edge(pv,lay[i+1]): lay.insert(i+1,s)
                    else: lay.append(s)
                    changed=True
                elif nx in lay:
                    i=lay.index(nx)
                    if i==0: lay.insert(0,s)
                    elif not edge(lay[i-1],nx): lay.insert(i,s)
                    else: lay.append(s)
                    changed=True
    lay+= [s for s in allst if s not in lay]
    blocks=[[lay[0]]]
    for i in range(1,len(lay)):
        if edge(lay[i-1],lay[i]): blocks[-1].append(lay[i])
        else: blocks.append([lay[i]])
    m=True
    while m and len(blocks)>1:
        m=False
        for i in range(len(blocks)):
            for j in range(1,len(blocks)):
                if i==j: continue
                A,B=blocks[i],blocks[j]; nb_=None
                if edge(A[-1],B[0]): nb_=A+B
                elif edge(A[-1],B[-1]): nb_=A+B[::-1]
                elif i==0 and edge(A[0],B[-1]): nb_=B+A
                elif i==0 and edge(A[0],B[0]): nb_=B[::-1]+A
                if nb_: blocks[i]=nb_; del blocks[j]; m=True; break
            if m: break
    lay=[s for b in blocks for s in b]
    adj=[edge(lay[i],lay[i+1]) for i in range(len(lay)-1)]
    sec=[]; s0=0
    for i,a in enumerate(adj):
        if not a: sec.append([lay[s0]+' – '+lay[i] if i>s0 else lay[s0],s0,i]); s0=i+1
    sec.append([lay[s0]+' – '+lay[-1] if len(lay)-1>s0 else lay[s0],s0,len(lay)-1])
    idx={s:i for i,s in enumerate(lay)}; Pt={}
    for d,seq,ds in runs:
        names=tuple(x[0] for x in seq); ids=[idx[n] for n in names]; tm=[x[1] for x in seq]
        o=orient[names]; e=Pt.setdefault(tuple(sorted(set(ids))),{'c':[0,0],'path':None,'runs':{}})
        e['c'][o]+=len(ds); e.setdefault('dd',[set(),set()])[o].update(ds)
        if o==0 and e['path'] is None: e['path']=ids
        e['runs'].setdefault((o,tuple(ids),tuple(tm)),set()).update(ds)
        if hand:
            for D,h in zip(('nx','pv'),hand(d,seq)):
                hx=e.setdefault(D,[{},{}])[o]
                for q,v in (h or {}).items(): hx[q]=hx.get(q,0)+v
    pl=[]
    for e in Pt.values():
        if sum(e['c'])==0: continue
        path=e['path'] or list(reversed(next(iter(e['runs']))[1]))
        rr=sorted([[d,list(i),list(m_),s] for (d,i,m_),s in e['runs'].items() if s],key=lambda x:(x[0],x[2][0]))
        pl.append([path,e['c'][0],e['c'][1],rr,{'n':e.get('nx',[{},{}]),'p':e.get('pv',[{},{}])},[regular(x) for x in e.get('dd',[set(),set()])]])
    pl.sort(key=lambda p:-(p[1]+p[2]))
    nb=gnb if gnb is not None else trackgraph(phys,idx)
    def route(a,b):
        if b in nb[a]: return [a,b]
        D={a:0}; prev={}; h=[(0,a)]
        while h:
            d,u=heapq.heappop(h)
            if u==b: break
            if d>D[u]: continue
            for w in nb[u]:
                nd=d+dist(u,w)
                if nd<D.get(w,1e18): D[w]=nd; prev[w]=u; heapq.heappush(h,(nd,w))
        if b not in prev: return [a,b]
        r=[b]
        while r[-1]!=a: r.append(prev[r[-1]])
        r=r[::-1]
        if pathlen(r)>1.6*dist(a,b)+2: return [a,b]
        return [x for x in r if x in idx]
    for p in pl:
        names=[lay[i] for i in p[0]]; fp=[names[0]]
        for a,b in zip(names,names[1:]):
            if a!=b: fp+=route(a,b)[1:]
        p.insert(4,[idx[n] for n in fp])
    return {'st':lay,'sec':sec,'p':pl,'adj':adj,'xy':[[round(LL[s][0],4),round(LL[s][1],4)] if s in LL else None for s in lay]}


# ---------- group the runs by line ----------
G=collections.defaultdict(list)
for (k,d,seq),ds in RUN.items():
    if ds: G[k].append((d,seq,ds))
log('lines',len(G))
RAILM=set(C.get('rail',[]))
RRUNS=[x for (m,_),v in G.items() if m in RAILM for x in v]
RPHYS=physset({tuple(n for n,_ in seq) for _,seq,_ in RRUNS}) if RRUNS else set()
RAIL=trackgraph(RPHYS) if RRUNS else None
def geo_orient(runs):
    """Direction for a line whose feed gives no direction: along its busiest long pattern."""
    pats=collections.Counter()
    for d,seq,ds in runs: pats[tuple(n for n,_ in seq)]+=len(ds)
    ref=max(pats,key=lambda p:pats[p]*len(set(p)));pos={n:i for i,n in enumerate(ref)}
    a,b=LL.get(ref[0]),LL.get(ref[-1])
    def f(p,d):
        s=sum(1 if pos[y]>pos[x] else -1 for x,y in zip(p,p[1:]) if x in pos and y in pos)
        if s: return 0 if s>0 else 1
        if a and b and p[0] in LL and p[-1] in LL:
            v=(b[0]-a[0],b[1]-a[1]);w=(LL[p[-1]][0]-LL[p[0]][0],LL[p[-1]][1]-LL[p[0]][1])
            return 0 if v[0]*w[0]+v[1]*w[1]>=0 else 1
        return 0
    return f
# ---------- sections: by stops called at (busways), by region, or as the rules say ----------
SS=C.get('stopsections',{})
def stop_sections(m,runs):
    out=[];tot=sum(len(ds) for _,_,ds in runs) or 1
    for sec,grps in SS.get(m,{}).items():
        for g,st in grps.items():
            use=sum(len(ds) for _,seq,ds in runs if len({n for n,_ in seq}&set(st))>=2)
            if use>=max(3,0.05*tot): out.append([sec,g])
    return out
def region_of(runs):
    pts=[LL[n] for _,seq,_ in runs[:50] for n,_ in seq if n in LL]
    if not pts: return None
    y=sum(p[0] for p in pts)/len(pts);x=sum(p[1] for p in pts)/len(pts)
    best=None
    for name,ry,rx,rk in C.get('regions',[]):
        d=km((y,x),(ry,rx))
        if d<=rk and (best is None or d<best[0]): best=(d,name)
    return best[1] if best else None
def num(c): m=re.search(r'\d+',c); return int(m.group()) if m else 9999
MODES=[m for m,_,_ in C['modes']]
RES={m:[] for m in MODES}
info={}
for k,v in RL.items(): info.setdefault((v['m'],v['k']),[]).append((k,v))
for (m,code),runs in sorted(G.items(),key=lambda x:(MODES.index(x[0][0]),num(x[0][1]),x[0][1])):
    rr=info[(m,code)];c=rr[0][1]
    dset={d for d,_,_ in runs}
    if len(dset)>=2 and '' not in dset: ori=lambda p,d: 0 if d==sorted(dset)[0] else 1
    else: ori=geo_orient(runs)
    def hs(d):
        h=HS[((m,code),d)]
        if not h or not h.most_common(1)[0][0]: return ''
        x=re.sub(r' (station|Station|Interchange|interchange)$','',h.most_common(1)[0][0])
        for a_,b_ in C.get('hsclean',[]): x=re.sub(a_,b_,x).strip()
        return x
    ds_=sorted(dset)
    if len(ds_)>=2 and '' not in ds_: h0,h1=hs(ds_[0]),hs(ds_[1])
    else: h0=h1=''
    phys=(RPHYS if m in RAILM else set())|physset({tuple(n for n,_ in seq) for _,seq,_ in runs})
    L=build(runs,phys,ori,RAIL if m in RAILM else None,(lambda d,seq,K=(m,code):(NX.get((K,d,seq)),PV.get((K,d,seq)))) if NX or PV else None)
    ho=[i for i,s in enumerate(L['st']) if s in HO]
    if ho and m in RAILM: L['ho']=ho
    if not h0 or not h1:
        P=L['p'][0][0];h0=L['st'][P[-1]];h1=L['st'][P[0]]
    col=next((r['route_color'] for k,_ in rr for r in [routes[k]] if r.get('route_color')),'')
    L.update(k=code,n=max((x['n'] for _,x in rr),key=len),dn=['Towards '+h0,'Towards '+h1],c=('#'+col) if col and len(col)==6 else '')
    sec=[]
    for _,x in rr:
        for s in x.get('sec',[]):
            if s not in sec: sec.append(s)
    sec+=[s for s in stop_sections(m,runs) if s not in sec]
    if c.get('reg'):
        rg=region_of(runs)
        if rg: sec.append([rg,rg+' buses'])
    if sec: L['sg']=sec
    if c.get('og'): L['og']=c['og']
    if c.get('d') and c['d']!=code: L['d']=c['d']
    RES[m].append(L)
    if len(RES[m])%100==0: log(m,len(RES[m]))
log('built',{m:len(v) for m,v in RES.items()})

# ---------- pack: runs as a start time plus shared gaps; labels and stop lists in shared tables ----------
LAB={};LABS=[]
def lab(ds):
    k=label(ds)
    if k not in LAB: LAB[k]=len(LABS);LABS.append(k)
    return LAB[k]
def pack(L):
    I={};G_={}
    for p in L['p']:
        out=[]
        for d,ids,tm,ds in p[3]:
            ki=tuple(ids);g=tuple(b-a for a,b in zip(tm,tm[1:]))
            if ki not in I: I[ki]=len(I)
            if g not in G_: G_[g]=len(G_)
            out.append([d,I[ki],tm[0],G_[g],lab(ds),dkey(ds)])
        p[3]=out
    L['I']=[list(x) for x in I];L['G']=[list(x) for x in G_]
for m in RES:
    for L in RES[m]: pack(L)
OD=os.path.join(os.path.dirname(OUT) or '.','data');os.makedirs(OD,exist_ok=True)
def dump(name,obj):
    p=os.path.join(OD,name);json.dump(obj,open(p,'w'),separators=(',',':'),ensure_ascii=False);log('wrote',p,round(os.path.getsize(p)/1e6,1),'MB')
def xpack(k,v):
    gaps=[];out=[]
    for tm,ds in sorted(v['t'].items(),key=lambda x:x[0][0]):
        tm=list(tm);g=[b-a for a,b in zip(tm,tm[1:])]
        if g not in gaps: gaps.append(g)
        out.append([tm[0],gaps.index(g),label(ds),dkey(ds)])
    return {'k':[k[0],k[1]],'st':list(k[2]),'j':k[3],'g':gaps,'r':out,'rg':regular(v['dd'])}
RES['X']=[xpack(k,v) for k,v in XR.items()]
log('run-through trains',sum(len(v['r']) for v in RES['X']),'in',len(XR),'stop sequences')
big=[m for m in C.get('big',[]) if RES.get(m)]
meta={'feed':[FEED[0].isoformat(),FEED[1].isoformat()],'modes':[[m,l,c] for m,l,c in C['modes'] if RES.get(m)],'rail':sorted(RAILM),
      'sections':{m:v for m,v in C.get('sections',{}).items()},'labels':LABS,'days':DAYS}
dump('patterns.json',dict(meta,**{m:RES[m] for m in RES if m not in big}))
dump('buses.json',{m:RES[m] for m in big})
f=lambda d: f"{d.day} {d.strftime('%B %Y')}"
LIVE=[l for m,l,_ in C['modes'] if RES.get(m)]
SRC=C['src'] if C['src'].startswith('the ') else 'the '+C['src']
SUB=(f"Every stopping pattern on {C['region']} public transport ({', '.join(LIVE)}) in the timetable for {f(FEED[0])} to {f(FEED[1])}. Buses are on the network map." if LIVE else
     f"{C['name']} has no train, tram or ferry services in its timetable, only buses, so there are no stopping patterns for it.")
rep={'__VER__':dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d%H%M'),'__RANGE__':f"{f(FEED[0])} to {f(FEED[1])}",'__STATE__':C['name'],'__REGIONAL__':C['region'],
     '__EGA__':C['ega'],'__EGB__':C['egb'],'__TZ__':C['tz'],'__SK__':ST,'__SRC__':C['src'],'__LIC__':C['lic'],'__SUB__':SUB,
     '__REGIONS__':regions_html(ST),'__REGIONCSS__':RCSS,'__REGIONJS__':RJS}
html=open(TPL).read()
for a,b in rep.items(): html=html.replace(a,b)
from site_assets import externalise
html=externalise(html,OUT,'patterns',{'sk':ST,'tz':C['tz'],'ver':rep['__VER__']},1)
open(OUT,'w').write(html); log('wrote',OUT)
