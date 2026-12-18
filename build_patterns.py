#!/usr/bin/env python3
"""Build the stopping-pattern page (Intercity, Sydney Trains, Sydney Metro, light rail, ferries, and the buses that
replace Sydney Trains and intercity trains during trackwork) from a TfNSW GTFS zip.
Usage: python3 build_patterns.py gtfs.zip site/index.html patterns_template.html
Writes site/index.html (the home page) and site/data/patterns.json."""
import sys, os, io, csv, math, json, zipfile, datetime as dt, collections, re, time
T0=time.time()
def log(*a): print(f'[{time.time()-T0:5.0f}s]',*a,flush=True)
ZIP=sys.argv[1] if len(sys.argv)>1 else 'gtfs.zip'
OUT=sys.argv[2] if len(sys.argv)>2 else 'site/patterns.html'
TPL=sys.argv[3] if len(sys.argv)>3 else 'patterns_template.html'
zf=zipfile.ZipFile(ZIP)
def rows(name): return csv.DictReader(io.TextIOWrapper(zf.open(name),encoding='utf-8-sig'))

# ---------- load ----------
stn={r['stop_id']:r for r in rows('stops.txt')}
RENAME={'Domestic Airport':'Airport DOM','International Airport':'Airport INT'}
def nm(s):
    p=stn[s]['parent_station'] or s
    n=stn.get(p,stn[s])['stop_name'].replace(' Station','').split(',')[0]
    if n.endswith(' Light Rail'): n=n[:-len(' Light Rail')]
    return RENAME.get(n,n)
routes={r['route_id']:r for r in rows('routes.txt')}
def net(r):
    if r['route_desc']=='Intercity Trains Network': return 'I'
    if r['route_desc']=='Sydney Trains Network': return 'T'
    if r['route_type']=='4': return 'F'
    if r['route_type']=='401': return 'M'   # Sydney Metro: shown under Rail, but on its own track
    if r['route_type']=='900': return 'L'   # light rail: Sydney L1-L3, Parramatta L4, Newcastle, event specials
    if r['route_type']=='714' and repl_line(r['route_short_name']): return 'R'   # buses replacing suburban/intercity trains
# rail replacement buses are numbered by the line they replace: 39T1, 44T2, 36CN, 1HU, 29SC, 5SH (not metro 11M, ferry 10F3)
RCODE={'CN':'CCN','HU':'HUN','SC':'SCO','SH':'SHL','BM':'BMT'}
def repl_line(sn):
    m=re.fullmatch(r'\d+(T\d|CN|HU|SC|SH|BM)',sn or '')
    return m and RCODE.get(m.group(1),m.group(1))
want={k:net(r) for k,r in routes.items() if net(r)}
trips={r['trip_id']:r for r in rows('trips.txt') if r['route_id'] in want}
seq=collections.defaultdict(list)
RB={t for t,r in trips.items() if want[r['route_id']]=='R'}
rbs=collections.defaultdict(list)
for r in rows('stop_times.txt'):
    if r['trip_id'] in trips and not (r['pickup_type']=='1' and r['drop_off_type']=='1'):
        if r['trip_id'] in RB: rbs[r['trip_id']].append((int(r['stop_sequence']),r['stop_id'],r['arrival_time'],r['departure_time']))
        else: seq[r['trip_id']].append((int(r['stop_sequence']),nm(r['stop_id']),r['arrival_time'],r['departure_time']))
for t in seq: seq[t].sort()
# replacement buses stop at bus stops by (or near) the stations: each stop counts as the nearest station within 900 m,
# and stops between stations (a school, a street corner) are left out
LL0={}
for r in stn.values():
    if r['stop_lat'] and not r['parent_station']: LL0.setdefault(nm(r['stop_id']),(float(r['stop_lat']),float(r['stop_lon'])))
for r in stn.values():
    if r['stop_lat']: LL0.setdefault(nm(r['stop_id']),(float(r['stop_lat']),float(r['stop_lon'])))
_rl={}
for t in seq:
    if want[trips[t]['route_id']] not in 'TIM': continue   # train stations only
    for x in seq[t]:
        n=x[1]
        if n not in _rl:
            if n in LL0: _rl[n]=LL0[n]
def near_station(sid):
    s=stn[sid];p=stn.get(s['parent_station']) or s
    try: y,x=float(p['stop_lat'] or s['stop_lat']),float(p['stop_lon'] or s['stop_lon'])
    except ValueError: return None
    best=min(_rl.items(),key=lambda kv:(kv[1][0]-y)**2+((kv[1][1]-x)*0.83)**2,default=None)
    if not best: return None
    d=math.hypot((best[1][0]-y)*111,(best[1][1]-x)*92)
    return best[0] if d<=0.9 else None
_ns={}
for t,l in rbs.items():
    l.sort();out=[]
    for q,sid,a,d in l:
        if sid not in _ns: _ns[sid]=near_station(sid)
        n=_ns[sid]
        if n is None: continue
        if out and out[-1][1]==n: out[-1]=(out[-1][0],n,out[-1][2],d); continue
        out.append((q,n,a,d))
    if len(out)>=2: seq[t]=out
log('replacement bus trips',sum(1 for t in RB if t in seq))
log('trips',len(seq))
def mins(t): h,m,_=t.split(':'); return int(h)*60+int(m)
SN=lambda t: routes[trips[t]['route_id']]['route_short_name']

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
    c=cal.get(s); out=set(); d=FEED[0]
    while d<=FEED[1]:
        k=d.strftime('%Y%m%d')
        if (cd[s][k]=='1') if k in cd[s] else (c is not None and c['start_date']<=k<=c['end_date'] and c[DW[d.weekday()]]=='1'): out.add(d)
        d+=dt.timedelta(1)
    dc[s]=out; return out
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

# ---------- join trips the feed splits in two (same train/ferry, same line) ----------
byblock=collections.defaultdict(list)
for t,r in trips.items():
    if r.get('block_id') and t in seq: byblock[(r['block_id'],r['service_id'])].append(t)
# the feed can give the two halves of one train different service-id variants (e.g. 'X+7' and 'X#1+7'),
# so match halves by block alone, provided they run on at least one common day
TDAYS={}
def tdays(t): return TDAYS[t] if t in TDAYS else days(trips[t]['service_id'])
blk=collections.defaultdict(list)
for t,r in trips.items():
    if r.get('block_id') and t in seq: blk[r['block_id']].append(t)
merged=0
for ts in blk.values():
    ts.sort(key=lambda t: mins(seq[t][0][3] or seq[t][0][2]))
    for a in ts:
        if a not in seq or len(seq[a])<2: continue
        A=seq[a]
        for b in ts:
            if b==a or b not in seq or len(seq[b])<2: continue
            B=seq[b]
            if A[-1][1]==B[0][1] and 0<=mins(B[0][3])-mins(A[-1][2])<=2 and B[1][1]!=A[-2][1] and SN(a)==SN(b):
                common=tdays(a)&tdays(b)
                if not common: continue
                seq[b]=A[:-1]+[(A[-1][0],A[-1][1],A[-1][2],B[0][3])]+B[1:]; del seq[a]; merged+=1
                if common!=tdays(b): TDAYS[b]=common
                break
log('joined split trips',merged)

# ---------- which line a train continues as after the City Circle (same train, next trip in its block) ----------
CC_VIA={'Town Hall','Museum'}
NXT={};PRV={}
for ts in byblock.values():
    ts=sorted([t for t in ts if t in seq],key=lambda t: mins(seq[t][0][3] or seq[t][0][2]))
    for a,b in zip(ts,ts[1:]):
        A,B=seq[a],seq[b]
        if A[-1][1]!='Central' or B[0][1]!='Central': continue
        if not 0<=mins(B[0][3] or B[0][2])-mins(A[-1][2] or A[-1][3])<=20: continue
        via=None
        core={'St James','Circular Quay'}
        if not (any(x[1] in core for x in B[:7]) or any(x[1] in core for x in A[-7:])): continue
        if len(B)>1 and B[1][1] in CC_VIA: via=B[1][1]
        elif len(A)>1 and A[-2][1] in CC_VIA: via='Town Hall' if A[-2][1]=='Museum' else 'Museum'
        if via: NXT[a]=(SN(b),via); PRV[b]=(SN(a),via)
log('City Circle hand-overs',len(NXT))

# ---------- exact days each run operates: a bitmask over the feed period, shared between runs ----------
import base64
DAYIDX={};DAYS=[]
def dkey(ds):
    n=(FEED[1]-FEED[0]).days+1; b=bytearray((n+7)//8)
    for d in ds: o=(d-FEED[0]).days; b[o//8]|=1<<(o%8)
    k=base64.b64encode(bytes(b)).decode()
    if k not in DAYIDX: DAYIDX[k]=len(DAYS); DAYS.append(k)
    return DAYIDX[k]

# ---------- rare = does not run at least once a week for some 2-month stretch ----------
def regular(ds,lo=None,hi=None):
    # not rare = runs at least once a week (Mon-Sun) for 2+ weeks in a row, and on more than 3 days in total
    if len(ds)<=3: return False
    wk=sorted({(d-dt.date(2000,1,3)).days//7 for d in ds})
    return any(b==a+1 for a,b in zip(wk,wk[1:]))

# ---------- geography: tell expresses from detours ----------
LL={}
for r in stn.values():
    n=nm(r['stop_id'])
    if n not in LL and r['stop_lat']: LL[n]=(float(r['stop_lat']),float(r['stop_lon']))
def dist(a,b): (y1,x1),(y2,x2)=LL[a],LL[b]; return math.hypot((y1-y2)*111,(x1-x2)*92)+1e-6
def pathlen(p): return sum(dist(a,b) for a,b in zip(p,p[1:]))
def physset(tl):
    """Pairs of stations that are next to each other on the track."""
    ps=set(tuple(x[1] for x in seq[t]) for t in tl); pairs=set(); skip=set()
    for p in ps:
        for a,b in zip(p,p[1:]):
            if a!=b: pairs.add(frozenset((a,b)))
        for i in range(len(p)):
            for j in range(i+2,min(len(p),i+17)):
                if p[i]!=p[j] and len(set(p[i:j+1]))==j-i+1 and pathlen(p[i:j+1])<=1.5*dist(p[i],p[j]): skip.add(frozenset((p[i],p[j])))
    return {tuple(e) for e in pairs-skip}

# ---------- hand-drawn intercity layouts ----------
IC={
'CCN':[['Western',['Blacktown','Parramatta']],['Main North',['Central','Redfern','Strathfield','North Strathfield','Concord West','Rhodes','Meadowbank','West Ryde','Denistone','Eastwood','Epping','Cheltenham','Beecroft','Pennant Hills','Thornleigh','Normanhurst']],['North Shore',['Town Hall','Wynyard','Milsons Point','North Sydney','Waverton','Wollstonecraft','St Leonards','Artarmon','Chatswood','Gordon']],['Hornsby – Newcastle',['Hornsby','Asquith','Mount Colah','Mount Kuring-gai','Berowra','Cowan','Hawkesbury River','Wondabyne','Woy Woy','Koolewong','Tascott','Point Clare','Gosford','Narara','Niagara Park','Lisarow','Ourimbah','Tuggerah','Wyong','Warnervale','Wyee','Morisset','Dora Creek','Awaba','Fassifern','Booragul','Teralba','Cockle Creek','Cardiff','Kotara','Adamstown','Broadmeadow','Hamilton','Newcastle Interchange']]],
'BMT':[['Central – Bathurst',['Central','Redfern','Strathfield','Lidcombe','Parramatta','Westmead','Blacktown','Penrith','Emu Plains','Lapstone','Glenbrook','Blaxland','Warrimoo','Valley Heights','Springwood','Faulconbridge','Linden','Woodford','Hazelbrook','Lawson','Bullaburra','Wentworth Falls','Leura','Katoomba','Medlow Bath','Blackheath','Mount Victoria','Bell','Zig Zag','Lithgow','Rydal','Tarana','Bathurst']]],
'SHL':[['Central – Goulburn',['Central','Glenfield','Campbelltown','Macarthur','Menangle Park','Menangle','Douglas Park','Picton','Tahmoor','Bargo','Yerrinbool','Mittagong','Bowral','Burradoo','Moss Vale','Exeter','Bundanoon','Penrose','Wingello','Tallong','Marulan','Goulburn']]],
'HUN':[['Newcastle – Maitland',['Newcastle Interchange','Hamilton','Waratah','Warabrook','Sandgate','Hexham','Tarro','Beresfield','Thornton','Metford','Victoria Street','East Maitland','High Street','Maitland']],['To Scone',['Lochinvar','Greta','Branxton','Singleton','Muswellbrook','Aberdeen','Scone']],['To Dungog',['Telarah','Mindaribba','Paterson','Martins Creek','Hilldale','Wallarobba','Wirragulla','Dungog']]],
'SCO':[['Eastern Suburbs',['Bondi Junction','Edgecliff','Kings Cross','Martin Place','Town Hall']],['Central – Waterfall',['Central','Redfern','Sydenham','Tempe','Wolli Creek','Arncliffe','Banksia','Rockdale','Kogarah','Carlton','Allawah','Hurstville','Penshurst','Mortdale','Oatley','Como','Jannali','Sutherland','Loftus','Engadine','Heathcote','Waterfall']],['Illawarra',['Helensburgh','Otford','Stanwell Park','Coalcliff','Scarborough','Wombarra','Coledale','Austinmer','Thirroul','Bulli','Woonona','Bellambi','Corrimal','Towradgi','Fairy Meadow','North Wollongong','Wollongong','Coniston','Unanderra','Kembla Grange','Dapto','Albion Park','Oak Flats','Shellharbour Junction','Minnamurra','Bombo','Kiama']],['Kiama – Bomaderry',['Gerringong','Berry','Bomaderry']],['Port Kembla branch',['Lysaghts','Cringila','Port Kembla North','Port Kembla']]]}
ICNAME={'CCN':'Central Coast & Newcastle','BMT':'Blue Mountains','SCO':'South Coast','SHL':'Southern Highlands','HUN':'Hunter'}
def ic_rank(k,st):
    idx={s:i for i,s in enumerate(st)}; rank={s:float(i) for i,s in enumerate(st)}
    if k=='SCO':
        for j,s in enumerate(['Lysaghts','Cringila','Port Kembla North','Port Kembla']): rank[s]=idx['Coniston']+0.1*(j+1)
    if k=='CCN':
        rank['Blacktown']=-2; rank['Parramatta']=-1
        for j,s in enumerate(IC['CCN'][2][1]): rank[s]=idx['Central']+0.05*(j+1)
    if k=='HUN':
        for j,s in enumerate(IC['HUN'][2][1]): rank[s]=idx['Maitland']+0.01*(j+1)
    return rank

# ---------- one line ----------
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

def build(tlist,phys,fixed=None,gnb=None):
    pats=collections.Counter(tuple(x[1] for x in seq[t]) for t in tlist)
    ps=sorted(pats,key=lambda p:(-len(set(p)),-pats[p]))
    edge=lambda x,y:(x,y) in phys or (y,x) in phys
    if fixed:
        lay=[s for _,l in fixed for s in l]; extra=[s for p in ps for s in p if s not in lay]
        lay+=dd(extra); rank=ic_rank(fixed_key,lay)
        orient={p:(0 if rank[p[0]]<rank[p[-1]] else 1) for p in ps}
        sec=[]; i=0
        for t,l in fixed: sec.append([t,i,i+len(l)-1]); i+=len(l)
        if extra: sec.append(['Other',i,len(lay)-1])
        adj=None
    else:
        orient={ps[0]:0}; rest=ps[1:]; changed=True
        while rest and changed:
            changed=False
            pos={s:i for i,s in enumerate(order_of([p if orient[p]==0 else p[::-1] for p in orient]))}; nr=[]
            for p in rest:
                sh=[s for s in p if s in pos]
                if len(set(sh))>=2:
                    a=sh[0]; b=[s for s in sh if s!=a][-1]; orient[p]=0 if pos[a]<pos[b] else 1; changed=True
                else: nr.append(p)
            rest=nr
        for p in rest: orient[p]=0
        if fixed_key in ORDER:
            rk=ORDER[fixed_key]
            for p in ps:
                e=[x for x in p if x in rk]
                if len(e)>=2 and rk[e[0]]!=rk[e[-1]]: orient[p]=0 if rk[e[0]]<rk[e[-1]] else 1
        if fixed_key=='T7':
            # T7 by where the train goes: direction 0 runs to or through Olympic Park, everything else heads to Lidcombe or Central
            for p in ps: orient[p]=0 if 'Olympic Park' in p[1:] else 1
        opc=sorted([(p if orient[p]==0 else p[::-1],pats[p]) for p in ps],key=lambda x:-x[1])
        lay=dd(max(opc,key=lambda x:x[1]*len(set(x[0])))[0]); allst=set(s for p,_ in opc for s in p); changed=True
        while len(lay)<len(allst):
            if not changed:
                # a pattern that shares no station with any already placed (a T5 Macarthur–Campbelltown shuttle):
                # start it as a new stretch, drawn apart from the rest
                p=next(dd(p) for p,_ in opc if not any(s in lay for s in p)) if any(not any(s in lay for s in p) for p,_ in opc) else None
                if p is None: lay+=[s for s in dd([s for p,_ in opc for s in p]) if s not in lay]; break
                lay.append(p[0])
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
                    A,B=blocks[i],blocks[j]; nb=None
                    if edge(A[-1],B[0]): nb=A+B
                    elif edge(A[-1],B[-1]): nb=A+B[::-1]
                    elif i==0 and edge(A[0],B[-1]): nb=B+A
                    elif i==0 and edge(A[0],B[0]): nb=B[::-1]+A
                    if nb: blocks[i]=nb; del blocks[j]; m=True; break
                if m: break
        lay=[s for b in blocks for s in b]
        adj=[edge(lay[i],lay[i+1]) for i in range(len(lay)-1)]
        sec=[]; s0=0
        for i,a in enumerate(adj):
            if not a: sec.append([lay[s0]+' – '+lay[i] if i>s0 else lay[s0],s0,i]); s0=i+1
        sec.append([lay[s0]+' – '+lay[-1] if len(lay)-1>s0 else lay[s0],s0,len(lay)-1])
    idx={s:i for i,s in enumerate(lay)}; Pt={}
    # replacement buses: which bus route (20T4, 39T1 ...) each run is, so pages can name and search by route
    RT=[];rti={}
    def rname(t):
        r=routes[trips[t]['route_id']]
        if want[r['route_id']]!='R': return None
        k=r['route_short_name']
        if k not in rti: rti[k]=len(RT); RT.append([k,'' if r['route_long_name'].strip().lower() in ('','unknown') else r['route_long_name'].strip()])
        return rti[k]
    for t in tlist:
        l=seq[t]; names=tuple(x[1] for x in l); ids=[idx[n] for n in names]; tm=[mins(x[3] or x[2]) for x in l]
        o=orient[names]; e=Pt.setdefault(tuple(sorted(set(ids))),{'c':[0,0],'path':None,'runs':{}})
        ds=tdays(t); e['c'][o]+=len(ds); e.setdefault('dd',[set(),set()])[o].update(ds)
        if o==0 and e['path'] is None: e['path']=ids
        e['runs'].setdefault((o,tuple(ids),tuple(tm),rname(t)),set()).update(ds)
        for D,key in (('nx',NXT),('pv',PRV)):
            if t in key:
                k=key[t][0]+'|'+key[t][1]; hx=e.setdefault(D,[{},{}])[o]; hx[k]=hx.get(k,0)+len(ds)
    # period the line's timetable really covers: from its first day to the day by which 95% of its services have run
    cnt=collections.Counter()
    for e in Pt.values():
        for o in (0,1):
            for d in e.get('dd',[set(),set()])[o]: cnt[d]+=1
    if cnt:
        LO=min(cnt); tot=sum(cnt.values()); acc=0
        for d in sorted(cnt):
            acc+=cnt[d]
            if acc>=0.95*tot: HI=d; break
    else: LO=HI=FEED[0]
    pl=[]
    for e in Pt.values():
        if sum(e['c'])==0: continue
        path=e['path'] or list(reversed(next(iter(e['runs']))[1]))
        runs=sorted([[d,list(i),list(m),label(s),dkey(s)]+([rn] if rn is not None else []) for (d,i,m,rn),s in e['runs'].items() if s],key=lambda x:(x[0],x[2][0]))
        pl.append([path,e['c'][0],e['c'][1],runs,{'n':e.get('nx',[{},{}]),'p':e.get('pv',[{},{}])},[regular(x,LO,HI) for x in e.get('dd',[set(),set()])]])
        if RT: pl[-1].append(sorted({r[5] for r in runs}))   # the bus routes this pattern runs as
    pl.sort(key=lambda p:-(p[1]+p[2]))
    # full physical path of each pattern, including stations it runs through without stopping
    import heapq
    if gnb is not None: nb=gnb  # whole rail network, so stations only some lines stop at still fall in the right order
    else: nb=trackgraph(phys,idx)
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
    out={'st':lay,'sec':sec,'p':pl,**({'rt':RT} if RT else {}),'xy':[[round(LL[s][0],4),round(LL[s][1],4)] if s in LL else None for s in lay]}
    if adj is not None: out['adj']=adj
    return out

def trackgraph(phys,keep=None):
    nb=collections.defaultdict(set)
    for a,b in phys:
        if keep is None or (a in keep and b in keep): nb[a].add(b); nb[b].add(a)
    import heapq
    def alt(a,b,lim):  # is there another way from a to b, through other stations, about as short as the direct link?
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
    edges=sorted({tuple(sorted((a,b))) for a in nb for b in nb[a]},key=lambda e:-dist(*e))
    # real track that skips a station on the way (Sydenham trains join the East Hills line past Wolli Creek station)
    KEEP={frozenset(('Sydenham','Turrella'))}
    for a,b in edges:  # drop express short-cuts that bypass stations between them
        if frozenset((a,b)) in KEEP: continue
        if alt(a,b,1.2*dist(a,b)+0.3): nb[a].discard(b); nb[b].discard(a)
    return nb
# lines whose direction is fixed by hand: rank along the line, direction 0 runs from low to high
def _sp(x): return [y.strip() for y in x.split(',')]
def _rank(main,branches=(),beside=()):
    r={n:float(i) for i,n in enumerate(main)}
    for at,names in branches:
        for j,n in enumerate(names): r[n]=r[at]+0.1+0.01*j
    for n,near in beside: r[n]=r[near]+0.5
    return r
ORDER={'T1':_rank(_sp('Berowra, Mount Kuring-gai, Mount Colah, Asquith, Hornsby, Waitara, Wahroonga, Warrawee, Turramurra, Pymble, Gordon, Killara, Lindfield, Roseville, Chatswood, Artarmon, St Leonards, Wollstonecraft, Waverton, North Sydney, Milsons Point, Wynyard, Town Hall, Central, Redfern, Macdonaldtown, Newtown, Stanmore, Petersham, Lewisham, Summer Hill, Ashfield, Croydon, Burwood, Strathfield, Homebush, Flemington, Lidcombe, Auburn, Clyde, Granville, Harris Park, Parramatta, Westmead, Wentworthville, Pendle Hill, Toongabbie, Seven Hills, Blacktown, Doonside, Rooty Hill, Mount Druitt, St Marys, Werrington, Kingswood, Penrith, Emu Plains'),
    [('Blacktown',_sp('Marayong, Quakers Hill, Schofields, Riverstone, Vineyard, Mulgrave, Windsor, Clarendon, East Richmond, Richmond'))],[('Olympic Park','Lidcombe')])}
groups=collections.defaultdict(list)
for t in seq:
    r=routes[trips[t]['route_id']]
    if want[r['route_id']]=='R': groups[('R',repl_line(r['route_short_name']),'')].append(t)  # one entry per line replaced
    else: groups[(want[r['route_id']],r['route_short_name'],r['route_long_name'])].append(t)
GPHYS={'T':physset([t for (n,_,_),tl in groups.items() if n=='T' for t in tl])}
RAIL=trackgraph(GPHYS['T']|physset([t for (n,_,_),tl in groups.items() if n=='I' for t in tl]))
def num(c): m=re.search(r'\d+',c); return int(m.group()) if m else 999
RES={'I':[],'T':[],'M':[],'L':[],'F':[],'R':[]}
LRNAME={'NLR':'Newcastle Light Rail'}
for (n,sn,ln),tl in sorted(groups.items(),key=lambda x:(x[0][0],0 if re.fullmatch(r'[TFL]\d+',x[0][1]) else 1,num(x[0][1]),x[0][1])):
    if n=='I' and sn not in IC: continue
    fixed_key=sn
    phys=(GPHYS['T'] if n in 'TR' else set())|physset(tl)
    d=build(tl,phys,IC.get(sn) if n=='I' else None,RAIL if n in 'ITR' else None)
    d.update(k=sn,n=ICNAME.get(sn) or LRNAME.get(sn) or (ln[len(sn)+1:] if ln.startswith(sn+' ') else ln))
    if n=='R': d.update(k='R:'+sn,c=sn)   # replacement buses for line sn; named after the line below
    if n=='R':  # trackwork buses only run on some weekends: none of them counts as rare
        for p in d['p']: p[6]=[True,True]
    if n in 'ML': d['mt']=1   # own track: never filled in from the heavy-rail network
    RES[n].append(d); log(sn,len(d['st']),'stations',len(d['p']),'patterns')
RES['I'].sort(key=lambda L:list(ICNAME).index(L['k']))
_ln={L['k']:L['n'] for L in RES['T']+RES['I']}
for L in RES['R']: L['n']=(_ln.get(L['c']) or L['c'])+' replacement buses'
RES['R'].sort(key=lambda L:(0 if L['c'].startswith('T') else 1,num(L['c']),L['c']))

# ---------- branches ----------
def sp(s): return [x.strip() for x in s.split(',')]
CC=sp('Central, Museum, St James, Circular Quay, Wynyard, Town Hall')
NSH=sp('Waitara, Wahroonga, Warrawee, Turramurra, Pymble, Gordon, Killara, Lindfield, Roseville, Chatswood, Artarmon, St Leonards, Wollstonecraft, Waverton, North Sydney, Milsons Point, Wynyard, Town Hall, Central')
BER=sp('Berowra, Mount Kuring-gai, Mount Colah, Asquith, Hornsby')
IW=sp('Redfern, Macdonaldtown, Newtown, Stanmore, Petersham, Lewisham, Summer Hill, Ashfield, Croydon, Burwood, Strathfield, Homebush, Flemington, Lidcombe, Auburn, Clyde, Granville, Olympic Park')
WT=['Central']+IW+sp('Harris Park, Parramatta, Westmead, Wentworthville, Pendle Hill, Toongabbie, Seven Hills, Blacktown')
SW=sp('Merrylands, Guildford, Yennora, Fairfield, Canley Vale, Cabramatta, Warwick Farm, Liverpool, Casula, Glenfield')
MAC=sp('Glenfield, Macquarie Fields, Ingleburn, Minto, Leumeah, Campbelltown, Macarthur')
RICH=sp('Marayong, Quakers Hill, Schofields, Riverstone, Vineyard, Mulgrave, Windsor, Clarendon, East Richmond, Richmond')
EMU=sp('Doonside, Rooty Hill, Mount Druitt, St Marys, Werrington, Kingswood, Penrith, Emu Plains')
T4S=CC+sp('Bondi Junction, Edgecliff, Kings Cross, Martin Place, Redfern, Erskineville, St Peters, Sydenham, Tempe, Wolli Creek, Arncliffe, Banksia, Rockdale, Kogarah, Carlton, Allawah, Hurstville, Penshurst, Mortdale, Oatley, Como, Jannali, Sutherland')
EH=sp('Wolli Creek, Turrella, Bardwell Park, Bexley North, Kingsgrove, Beverly Hills, Narwee, Riverwood, Padstow, Revesby, Panania, East Hills, Holsworthy')+MAC
W5=sp('Blacktown, Seven Hills, Toongabbie, Pendle Hill, Wentworthville, Westmead, Parramatta')
SEC=lambda k,t:[s for x,l in IC[k] if x==t for s in l]
HN=SEC('CCN','Hornsby – Newcastle'); NS=SEC('CCN','North Shore'); ILL=SEC('SCO','Central – Waterfall')+SEC('SCO','Illawarra')
BMT=[s for _,l in IC['BMT'] for s in l]; SHL=[s for _,l in IC['SHL'] for s in l]
B={
'T1':[['North Shore Line','Berowra to Central via Gordon',BER+NSH],['Western Line','Central to Emu Plains',[x for x in WT+EMU if x!='Olympic Park']],['Richmond Line','Central to Richmond via Blacktown',[x for x in WT+RICH if x!='Olympic Park']],['Olympic Park','Olympic Park to Penrith or Richmond',['Olympic Park']]],
'T2':[['Leppington Line','City Circle to Leppington via Granville',CC+IW+SW+['Edmondson Park','Leppington']],['Parramatta Line','City Circle to Parramatta via the Inner West',CC+IW+['Harris Park','Parramatta']],['Macarthur extras','Glenfield to Macarthur',MAC]],
'T4':[['Cronulla Line','Bondi Junction to Cronulla',T4S+sp('Kirrawee, Gymea, Miranda, Caringbah, Woolooware, Cronulla')],['Illawarra Line','Bondi Junction to Waterfall',T4S+sp('Loftus, Engadine, Heathcote, Waterfall')]],
'T5':[['Cumberland Line','Richmond to Leppington via Parramatta',RICH+W5+['Harris Park']+SW+['Edmondson Park','Leppington']],['Macarthur shuttle','Leppington or Glenfield to Macarthur',['Leppington','Edmondson Park']+MAC],['Penrith extras','Penrith to Parramatta',EMU[:-1]+W5]],
'T7':[['Olympic Park shuttle','Lidcombe to Olympic Park',['Lidcombe','Olympic Park']],['Event specials','Central or Blacktown to Olympic Park','ALLBUT:Lidcombe']],
'T8':[['Airport Line','City Circle to Macarthur via the Airport',CC+sp('Green Square, Mascot, Airport DOM, Airport INT')+EH],['Sydenham Line','City Circle to Macarthur via Sydenham',CC+sp('Redfern, Erskineville, St Peters, Sydenham, Tempe')+EH],['Leppington Line','Glenfield to Leppington',['Glenfield','Edmondson Park','Leppington']]],
'T9':[['North Shore Line','Hornsby to Central via Gordon',['Hornsby']+NSH],['Main North Line','Central to Hornsby via Strathfield',sp('Central, Redfern, Macdonaldtown, Newtown, Stanmore, Petersham, Lewisham, Summer Hill, Ashfield, Croydon, Burwood, Strathfield, North Strathfield, Concord West, Rhodes, Meadowbank, West Ryde, Denistone, Eastwood, Epping, Cheltenham, Beecroft, Pennant Hills, Thornleigh, Normanhurst, Hornsby')],['Berowra shuttle','Hornsby to Berowra',BER]],
'CCN':[['Via Strathfield','Central to Newcastle via Epping',SEC('CCN','Main North')+HN],['Via North Shore','Central to the Central Coast via Gordon',['Central']+NS+HN],['From Blacktown','Via-Gordon runs from Blacktown',['Blacktown','Parramatta']]],
'BMT':[['Blue Mountains','Central to Lithgow',BMT[:BMT.index('Lithgow')+1]],['Bathurst','Lithgow to Bathurst',BMT[BMT.index('Lithgow'):]]],
'SCO':[['Illawarra','Central to Kiama',ILL],['Port Kembla branch','Coniston to Port Kembla',['Coniston']+SEC('SCO','Port Kembla branch')],['Shoalhaven','Kiama to Bomaderry',['Kiama']+SEC('SCO','Kiama – Bomaderry')],['Eastern Suburbs through-runs','Bondi Junction to the South Coast',SEC('SCO','Eastern Suburbs')+['Central']]],
'SHL':[['Southern Highlands','Campbelltown to Moss Vale',SHL[:SHL.index('Moss Vale')+1]],['Goulburn','Moss Vale to Goulburn',SHL[SHL.index('Moss Vale'):]]],
'HUN':[['Newcastle to Maitland','Including Telarah',SEC('HUN','Newcastle – Maitland')+['Telarah']],['Dungog branch','Telarah to Dungog',['Maitland']+SEC('HUN','To Dungog')],['Scone branch','Maitland to Scone',['Maitland']+SEC('HUN','To Scone')]]}
for L in RES['I']+RES['T']:
    if L['k'] not in B: continue
    st=L['st']; L['br']=[]
    for n,dsc,names in B[L['k']]:
        if isinstance(names,str): ex=names.split(':')[1]; names=[s for s in st if s!=ex]
        L['br'].append([n,dsc,sorted(set(st.index(x) for x in names if x in st))])

os.makedirs(os.path.join(os.path.dirname(OUT) or '.','data'),exist_ok=True)
# ---------- run-through trains: one train the feed splits into two trips on different lines ----------
# (a T2 from Newtown ends at Central and the same train, same block, carries on as a T8 round the City Circle
# to the Airport). Joined here so a search across the hand-over finds it as one direct train.
XR=collections.defaultdict(dict)
for ts in byblock.values():
    ts=sorted([t for t in ts if t in seq and len(seq[t])>1],key=lambda t: mins(seq[t][0][3] or seq[t][0][2]))
    for a,b in zip(ts,ts[1:]):
        A,B=seq[a],seq[b]
        if SN(a)==SN(b) or A[-1][1]!=B[0][1]: continue
        if want[trips[a]['route_id']] not in 'IT' or want[trips[b]['route_id']] not in 'IT': continue
        gap=mins(B[0][3] or B[0][2])-mins(A[-1][2] or A[-1][3])
        if not 0<=gap<=10: continue
        # a train that turns back the way it came is a new service, not a run-through
        if B[1][1] in {x[1] for x in A[:-1]} and B[1][1]==A[-2][1]: continue
        common=tdays(a)&tdays(b)
        if not common: continue
        names=[x[1] for x in A]+[x[1] for x in B[1:]]
        tm=[mins(x[3] or x[2]) for x in A[:-1]]+[mins(B[0][3] or B[0][2])]+[mins(x[3] or x[2]) for x in B[1:]]
        k=(SN(a),SN(b),tuple(names),len(A)-1)
        XR[k].setdefault('t',collections.defaultdict(set))[tuple(tm)].update(common);XR[k].setdefault('dd',set()).update(common)
# stored compactly: each run is its start time plus a shared list of minutes between stops
def xpack(k,v):
    gaps=[];out=[]
    # the same times on different days (one block per day) are one run, on all of those days
    for tm,ds in sorted(v['t'].items(),key=lambda x:x[0][0]):
        tm=list(tm);lab=label(ds);dk=dkey(ds)
        g=[b-a for a,b in zip(tm,tm[1:])]
        if g not in gaps: gaps.append(g)
        out.append([tm[0],gaps.index(g),lab,dk])
    return {'k':[k[0],k[1]],'st':list(k[2]),'j':k[3],'g':gaps,'r':out,'rg':regular(v['dd'])}
RES['X']=[xpack(k,v) for k,v in XR.items()]
log('run-through trains',sum(len(v['r']) for v in RES['X']),'in',len(XR),'stop sequences')
RES['feed']=[FEED[0].isoformat(),FEED[1].isoformat()]
RES['days']=DAYS
jp=os.path.join(os.path.dirname(OUT) or '.','data','patterns.json')
json.dump(RES,open(jp,'w'),separators=(',',':'),ensure_ascii=False); log('wrote',jp,round(os.path.getsize(jp)/1e6,1),'MB')
f=lambda d: f"{d.day} {d.strftime('%B %Y')}"
VER=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d%H%M')
from site_regions import regions_html, CSS as RCSS, JS as RJS
html=open(TPL).read().replace('__VER__',VER).replace('__RANGE__',f"{f(FEED[0])} to {f(FEED[1])}")
html=html.replace('__REGIONCSS__',RCSS).replace('__REGIONS__',regions_html('nsw')).replace('__REGIONJS__',RJS)
from site_assets import externalise
html=externalise(html,OUT,'nsw-patterns',{'ver':VER},0)
open(OUT,'w').write(html); log('wrote',OUT)
