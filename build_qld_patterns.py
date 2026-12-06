#!/usr/bin/env python3
"""Build the Queensland (SEQ) stopping-pattern page from a Translink GTFS zip.
Usage: python3 build_qld_patterns.py SEQ_GTFS.zip site/qld/index.html state_patterns_template.html qld_tcodes.csv
Writes site/qld/index.html and site/qld/data/patterns.json (trains, G:link, ferries) and site/qld/data/buses.json.
Same approach as build_patterns.py (NSW); Queensland rules are kept here so the NSW build is untouched."""
import sys, os, io, csv, math, json, zipfile, datetime as dt, collections, re, time, heapq, base64
T0=time.time()
def log(*a): print(f'[{time.time()-T0:5.0f}s]',*a,flush=True)
ZIP=sys.argv[1] if len(sys.argv)>1 else 'SEQ_GTFS.zip'
OUT=sys.argv[2] if len(sys.argv)>2 else 'site/qld/index.html'
TPL=sys.argv[3] if len(sys.argv)>3 else 'state_patterns_template.html'
TCODES=sys.argv[4] if len(sys.argv)>4 else 'qld_tcodes.csv'
zf=zipfile.ZipFile(ZIP)
def rows(name): return csv.DictReader(io.TextIOWrapper(zf.open(name),encoding='utf-8-sig'))

# ---------- routes: which network and line each route belongs to ----------
# Train routes in the feed are origin-destination codes (BRCA = Brisbane City - Caboolture); Translink's T-code
# mapping turns each into its new T line and the part of the line it serves.
TC={}
for r in csv.reader(open(TCODES,encoding='utf-8-sig')):
    if len(r)>=3 and re.fullmatch(r'[A-Z]{4}',r[0]): TC[r[0]]=(r[1],r[2])
TCOL={'27855A':'T1','6CC6E9':'T2','9B60A6':'T3','4778B2':'T4','FFC425':'T5','D53E45':'T6'}
TNAME={'T1':'Ipswich / Rosewood – Caboolture / Nambour','T2':'Springfield Central – Kippa-Ring','T3':'Doomben – Roma Street',
 'T4':'Cleveland – Shorncliffe','T5':'Varsity Lakes – Brisbane Airport','T6':'Beenleigh – Ferny Grove','EX':'Exhibition specials'}
routes={r['route_id']:r for r in rows('routes.txt')}
def line_of(r):
    t=r['route_type'];sn=r['route_short_name']
    # regional Queensland feeds (merged after SEQ, so their ids don't start with 0:): the ferries join Ferries; town
    # buses stay off the stopping patterns, like every other bus
    if ':' in r['route_id'] and not r['route_id'].startswith('0:'):
        return ('F','MIF' if 'Magnetic' in r['route_long_name'] else sn or r['route_long_name'],'') if t=='4' else None
    if t=='2':
        if sn in TC: return ('T',TC[sn][0],TC[sn][1])
        return ('T',TCOL.get(r['route_color'].upper(),'T?'),'')
    if t=='0': return ('L',sn,'')
    if t=='4': return ('F',sn,'')
    if t=='3': return ('B',sn,'')
    return None
RL={k:line_of(r) for k,r in routes.items()}
RL={k:v for k,v in RL.items() if v}
trips={}
for r in rows('trips.txt'):
    if r['route_id'] in RL: trips[r['trip_id']]=r
log('trips',len(trips))

# ---------- stops and their names ----------
stn={r['stop_id']:r for r in rows('stops.txt')}
def base(s):
    p=stn[s]['parent_station'] or s
    if p not in stn: p=s
    n=stn[p]['stop_name'].strip()
    n=re.sub(r' busway station$',' busway',n)
    if not n.endswith(' bus station'): n=re.sub(r' (station|ferry terminal)$','',n)
    # a bus stop's number tells the two sides of the road apart; without it both sides are one place, as stations are
    n=re.sub(r',? +[Ss]top +[0-9A-Za-z/]+$','',n).strip()
    return n,p
# two different places with the same stop name (a "Main St at Smith St" in two suburbs) get the suburb added
LOC={}
for s,r in stn.items():
    n,p=base(s)
    if stn[p]['stop_lat']: LOC.setdefault(n,[]).append((float(stn[p]['stop_lat']),float(stn[p]['stop_lon']),stn[p].get('stop_desc','') or ''))
def km(a,b): return math.hypot((a[0]-b[0])*111,(a[1]-b[1])*99)
AMB={n for n,v in LOC.items() if any(km(v[0],x)>1.2 for x in v[1:])}
NMC={}
def nm(s):
    if s in NMC: return NMC[s]
    n,p=base(s)
    if n in AMB:
        d=stn[p].get('stop_desc','') or ''
        sub=d.rsplit(', ',1)[1].strip() if ', ' in d else ''
        if sub and not n.endswith(sub): n=n+', '+sub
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

# ---------- stop times: one entry per distinct trip, with every day it runs ----------
def mins(t): h,m,_=t.split(':'); return int(h)*60+int(m)
cur=None;buf=[]
RUN=collections.defaultdict(set)   # (line key, direction, ((name,min),...)) -> days
HS=collections.defaultdict(collections.Counter)
def flush(tid,buf):
    if not buf: return
    buf.sort(); t=trips[tid]; m,code,br=RL[t['route_id']]
    seq=tuple((nm(s),mins(a or d)) for _,s,a,d in buf)
    if len(seq)<2: return
    k=(m,code)
    RUN[(k,t.get('direction_id') or '0',br,seq)]|=days(t['service_id'])
    HS[(k,t.get('direction_id') or '0')][t.get('trip_headsign','').strip()]+=1
for r in rows('stop_times.txt'):
    tid=r['trip_id']
    if tid!=cur:
        if cur in trips: flush(cur,buf)
        cur=tid;buf=[]
    if tid in trips and not (r['pickup_type']=='1' and r['drop_off_type']=='1'):
        buf.append((int(r['stop_sequence']),r['stop_id'],r['arrival_time'],r['departure_time']))
if cur in trips: flush(cur,buf)
log('distinct runs',len(RUN))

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
def build(runs,phys,orient_of,gnb=None):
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
    pl=[]
    for e in Pt.values():
        if sum(e['c'])==0: continue
        path=e['path'] or list(reversed(next(iter(e['runs']))[1]))
        rr=sorted([[d,list(i),list(m_),s] for (d,i,m_),s in e['runs'].items() if s],key=lambda x:(x[0],x[2][0]))
        pl.append([path,e['c'][0],e['c'][1],rr,{'n':[{},{}],'p':[{},{}]},[regular(x) for x in e.get('dd',[set(),set()])]])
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
G=collections.defaultdict(list); BR=collections.defaultdict(lambda: collections.defaultdict(set))
for (k,d,br,seq),ds in RUN.items():
    if not ds: continue
    G[k].append((d,seq,ds))
    if br:
        for n,_ in seq: BR[k][br].add(n)
log('lines',len(G))

# ---------- trains: one direction along each T line, found from the track ----------
TRAIN_RUNS=[x for (m,_),v in G.items() if m=='T' for x in v]
RPHYS=physset({tuple(n for n,_ in seq) for _,seq,_ in TRAIN_RUNS})
RAIL=trackgraph(RPHYS)
def spath(a,b):
    D={a:0};prev={};h=[(0,a)]
    while h:
        d,u=heapq.heappop(h)
        if u==b: break
        if d>D[u]: continue
        for w in RAIL[u]:
            nd=d+dist(u,w)
            if nd<D.get(w,1e18): D[w]=nd;prev[w]=u;heapq.heappush(h,(nd,w))
    if b not in D: return [a,b]
    r=[b]
    while r[-1]!=a: r.append(prev[r[-1]])
    return r[::-1]
def rank_along(a,b):
    main=spath(a,b); R={n:float(i) for i,n in enumerate(main)}
    # stations off the main line: before its start, past its end, or on a branch part-way
    D={n:(0,n) for n in main};q=collections.deque(main)
    while q:
        u=q.popleft()
        for w in RAIL[u]:
            if w not in D: D[w]=(D[u][0]+1,D[u][1]);q.append(w)
    for n,(h,at) in D.items():
        if n in R: continue
        R[n]=-h if at==main[0] else len(main)-1+h if at==main[-1] else R[at]+0.01*h
    return R
# direction 0 runs from the first end to the second; names shown for each direction
TDIR={'T1':('Rosewood','Gympie North','Towards Caboolture / Nambour','Towards Ipswich / Rosewood'),
 'T2':('Springfield Central','Kippa-Ring','Towards Kippa-Ring','Towards Springfield Central'),
 'T3':('Roma Street','Doomben','Towards Doomben','Towards Roma Street'),
 'T4':('Cleveland','Shorncliffe','Towards Shorncliffe','Towards Cleveland'),
 'T5':('Varsity Lakes','Domestic Airport','Towards Brisbane Airport','Towards Varsity Lakes'),
 'T6':('Beenleigh','Ferny Grove','Towards Ferny Grove','Towards Beenleigh')}
# branches: the stretch of track each part of a line covers, between two stations on it
TBR={'T1':[['Ipswich / Rosewood','Roma Street to Rosewood','Rosewood','Roma Street'],['Caboolture','Roma Street to Caboolture','Roma Street','Caboolture'],['Nambour / Gympie North','Caboolture to Gympie North','Caboolture','Gympie North']],
 'T2':[['Springfield','Roma Street to Springfield Central','Springfield Central','Roma Street'],['Redcliffe Peninsula','Roma Street to Kippa-Ring','Roma Street','Kippa-Ring']],
 'T4':[['Cleveland','Roma Street to Cleveland','Cleveland','Roma Street'],['Shorncliffe','Roma Street to Shorncliffe','Roma Street','Shorncliffe']],
 'T5':[['Gold Coast','Roma Street to Varsity Lakes','Varsity Lakes','Roma Street'],['Airport','Roma Street to Brisbane Airport','Roma Street','Domestic Airport']],
 'T6':[['Beenleigh','Roma Street to Beenleigh','Beenleigh','Roma Street'],['Ferny Grove','Roma Street to Ferny Grove','Roma Street','Ferny Grove']]}

# ---------- busways ----------
BUSWAY={'South East Busway':['Cultural Centre','South Bank busway','Mater Hill','Woolloongabba','Buranda busway','Greenslopes','Holland Park West','Griffith University','Upper Mt Gravatt','Eight Mile Plains','Rochedale','Springwood'],
 'Eastern Busway':['UQ Lakes','Dutton Park Place','Boggo Road busway','PA Hospital','Buranda busway','Langlands Park','Stones Corner'],
 'Inner Northern Busway':['Roma Street busway','King George Square bus station','Normanby','QUT Kelvin Grove','Herston','RBWH'],
 'Northern Busway':['RBWH','Windsor','Federation Street','Lutwyche','Kedron Brook','Truro Street']}
missing=[s for v in BUSWAY.values() for s in v if s not in LL]
if missing: log('WARNING busway stations not in feed:',missing)
def busways(runs):
    """Busways a route really runs along: two or more of a busway's stations on one trip, on a regular pattern."""
    use=collections.Counter()
    for d,seq,ds in runs:
        names={n for n,_ in seq}
        for b,st in BUSWAY.items():
            if len(names&set(st))>=2: use[b]+=len(ds)
    tot=sum(len(ds) for _,_,ds in runs) or 1
    return [b for b,_ in sorted(use.items(),key=lambda x:-x[1]) if use[b]>=max(3,0.05*tot)]

# ---------- build every line ----------
def num(c): m=re.search(r'\d+',c); return int(m.group()) if m else 9999
RES={'T':[],'L':[],'F':[],'B':[],'W':[]};BWR=['M1','M2']
# the Busway network: every route along the busways (Brisbane Metro included), each drawn between busway stations only;
# the whole route is kept beside it, for when one route is looked at on its own
BWSET={s for v in BUSWAY.values() for s in v}|{'Queen Street bus station'}
def on_busway(runs):
    # each unbroken stretch of busway stations is its own trip: where a route leaves the busway (61 along Logan Road
    # between Woolloongabba and Stones Corner) it is split, so no link is drawn that isn't busway
    out=[]
    for d,seq,ds in runs:
        part=[]
        for x in list(seq)+[('',0)]:
            if x[0] in BWSET: part.append(x)
            else:
                if len(part)>=2: out.append((d,tuple(part),ds))
                part=[]
    return out
for (m,code),runs in sorted(G.items(),key=lambda x:(x[0][0],num(x[0][1]),x[0][1])):
    # buses are left out of the stopping patterns, apart from Brisbane Metro; the map still needs to know which run along the busways
    bwy=None
    if m=='B':
        bwy=busways(runs)
        if re.search('train replacement',' '.join(routes[k]['route_long_name'] for k,v in RL.items() if v[:2]==('B',code)),re.I): bwy=[]
        if code in ('M1','M2') and not bwy: bwy=['South East Busway']
        if code not in ('M1','M2'):
            if not bwy: continue
            BWR.append(code)
    hs=lambda d: re.sub(r' (station|interchange|Interchange|ferry terminal)$','',HS[((m,code),d)].most_common(1)[0][0]) if HS[((m,code),d)] else ''
    if m=='T' and code in TDIR:
        a,b,o0,o1=TDIR[code]; R=rank_along(a,b)
        def ori(p,d,R=R):
            e=[x for x in p if x in R]
            return 0 if len(e)<2 or R[e[0]]<=R[e[-1]] else 1
        dn=[o0,o1]
    elif m=='T' and code=='EX':
        ori=lambda p,d: 0 if p[-1]=='Exhibition' else 1; dn=['Towards Exhibition','From Exhibition']
    else:
        ori=lambda p,d: 0 if d=='0' else 1
        h0,h1=hs('0'),hs('1'); dn=['Towards '+h0 if h0 else '','Towards '+h1 if h1 else '']
    phys=(RPHYS if m=='T' else set())|physset({tuple(n for n,_ in seq) for _,seq,_ in runs})
    L=build(runs,phys,ori,RAIL if m=='T' else None)
    rr=[routes[k] for k,v in RL.items() if v[0]==m and v[1]==code]
    ln=TNAME.get(code) if m=='T' else (max(rr,key=lambda r:len(r['route_long_name']))['route_long_name'] if rr else code)
    col=(rr[0]['route_color'] if rr and rr[0]['route_color'] else '')
    L.update(k=code,n=ln,dn=dn,c=('#'+col) if col else '')
    if m=='T' and code in TBR:
        R=rank_along(TDIR[code][0],TDIR[code][1]);L['br']=[]
        for nmb,dsc,x,y in TBR[code]:
            if x not in R or y not in R: continue
            lo,hi=sorted((R[x],R[y]))
            L['br'].append([nmb,dsc,sorted(i for i,s in enumerate(L['st']) if s in R and lo-1e-9<=R[s]<=hi+0.5)])
    if m=='B':
        bw=busways(runs);repl=bool(re.search('train replacement',L['n'],re.I))
        if bw and not repl: L['sg']=[['Via Busways',x] for x in bw]
        L['og']='Train replacement' if repl else 'NightLink' if re.match(r'N\d',code) else 'Other routes'
        L['c']={'M1':'#4E9A2E','M2':'#16938C'}.get(code,'#A3195B' if L.get('sg') else '#C9407F')
    if m=='F': L['c']='#2A9BA3'
    if m=='B':
        L['c']={'M1':'#4E9A2E','M2':'#16938C'}.get(code,'#A3195B');L.pop('og',None);L.pop('sg',None)
        tr=on_busway(runs)
        if tr:
            W=build(tr,physset({tuple(n for n,_ in seq) for _,seq,_ in tr}),ori)
            W.update(k=code,n=L['n'],dn=dn,c=L['c'],full=L,sg=[['Busways',x] for x in bwy]+([['Busways','Brisbane Metro']] if code in ('M1','M2') else []))
            RES['W'].append(W)
        if code not in ('M1','M2'): continue
    RES[m].append(L);
    if m!='B' or len(RES['B'])%50==0: log(m,code,len(L['st']),'stops',len(L['p']),'patterns')

# ---------- pack: runs as a start time plus shared gaps, labels and stop lists in shared tables ----------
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
    return L
for m in RES:
    for L in RES[m]:
        pack(L)
        if L.get('full') and 'I' not in L['full']: pack(L['full'])
os.makedirs(os.path.join(os.path.dirname(OUT) or '.','data'),exist_ok=True)
meta={'feed':[FEED[0].isoformat(),FEED[1].isoformat()],'modes':[['T','Rail','#27855A'],['L','G:link','#D99A00'],['F','Ferries','#2A9BA3'],['B','Brisbane Metro','#4E9A2E'],['W','Busway','#A3195B']],'rail':['T'],
      'sections':{'W':[['Busways',"Every route that runs along Brisbane's busways, drawn between busway stations only. Choose a route and press Show whole route to see all of it."]]}}
def dump(name,obj):
    p=os.path.join(os.path.dirname(OUT) or '.','data',name)
    json.dump(obj,open(p,'w'),separators=(',',':'),ensure_ascii=False); log('wrote',p,round(os.path.getsize(p)/1e6,1),'MB')
# labels and day masks are shared by both files, so they are written after both are packed
dump('patterns.json',dict(meta,T=RES['T'],L=RES['L'],F=RES['F'],labels=LABS,days=DAYS))
dump('buses.json',dict(B=RES['B'],W=RES['W']))
dump('busways.json',BWR)
f=lambda d: f"{d.day} {d.strftime('%B %Y')}"
from site_regions import regions_html, CSS as RCSS, JS as RJS
rep={'__VER__':dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d%H%M'),'__RANGE__':f"{f(FEED[0])} to {f(FEED[1])}",'__STATE__':'Queensland','__REGIONAL__':'Queensland',
     '__EGA__':'Roma Street','__EGB__':'Nambour','__TZ__':'Australia/Brisbane','__SK__':'qld','__SRC__':'Translink','__LIC__':'Translink, Department of Transport and Main Roads (CC BY 4.0)',
     '__SUB__':f"Every stopping pattern on Queensland's rail, G:link, ferries (South East Queensland and Magnetic Island), Brisbane Metro and the busways in the timetable for {f(FEED[0])} to {f(FEED[1])}. Busway routes are shown between busway stations; other buses, including the regional town networks, are on the network map.",'__REGIONS__':regions_html('qld'),'__REGIONCSS__':RCSS,'__REGIONJS__':RJS}
html=open(TPL).read()
for a_,b_ in rep.items(): html=html.replace(a_,b_)
from site_assets import externalise
html=externalise(html,OUT,'patterns',{'sk':'qld','tz':'Australia/Brisbane','ver':rep['__VER__']},1)
open(OUT,'w').write(html); log('wrote',OUT)
