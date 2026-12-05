#!/usr/bin/env python3
"""Build a state's public transport map from its GTFS zip, using the rules in state_configs.py.
Usage: python3 build_state_map.py STATE GTFS.zip site/STATE/map.html state_map_template.html
Same method as build_map.py (NSW); stop times are read in pieces and kept as numbers, so Victoria's
18 million fit in memory."""
import sys, os, re, json, time, zipfile, collections, datetime as dt
import numpy as np, pandas as pd
from shapely.geometry import LineString
T0=time.time()
def log(*a): print(f'[{time.time()-T0:5.0f}s]',*a,flush=True)
from state_configs import CFG
ST=sys.argv[1];CF=CFG[ST];ZIP=sys.argv[2];OUT=sys.argv[3];TPL=sys.argv[4] if len(sys.argv)>4 else 'state_map_template.html'
zf=zipfile.ZipFile(ZIP)
rd=lambda n,**k: pd.read_csv(zf.open(n),dtype=str,encoding='utf-8-sig',low_memory=False,skip_blank_lines=True,**k)

def enc(coords):
    out=[];pl=0;pn=0
    for lon,lat in coords:
        la=int(round(lat*1e5)); lo=int(round(lon*1e5))
        for v in (la-pl,lo-pn):
            v=~(v<<1) if v<0 else v<<1
            while v>=0x20: out.append(chr((0x20|(v&0x1f))+63)); v>>=5
            out.append(chr(v+63))
        pl,pn=la,lo
    return ''.join(out)

r=rd('routes.txt'); a=rd('agency.txt'); t=rd('trips.txt',usecols=['route_id','shape_id','trip_id','direction_id','trip_headsign','service_id'])
a=a if len(a) else pd.DataFrame({'agency_id':[''],'agency_name':['']})
if 'agency_id' not in a: a['agency_id']=''
if 'agency_id' not in r or r.agency_id.isna().all(): r['agency_id']=a.agency_id.iloc[0]
r['agency_id']=r.agency_id.fillna(a.agency_id.iloc[0])
r=r.merge(a[['agency_id','agency_name']],on='agency_id',how='left')
r['route_desc']=r['route_desc'].fillna('') if 'route_desc' in r else ''

# ---------- classify: the state's rules give each route a map tab, category, code and name ----------
UNSURE=set()
if CF.get('prep'): CF['prep'](os.path.dirname(OUT) or '.')
AGN=dict(zip(a.agency_id,a.agency_name)) if len(a) else {}
AREN=CF.get('agency',{})
r['agency_name']=[AREN.get(x,x) for x in r.agency_name.fillna('')]
def group(x):
    raw=x.to_dict();raw={k:('' if (v is None or (isinstance(v,float) and v!=v)) else str(v)) for k,v in raw.items()}
    c=CF['classify'](raw,AGN.get(raw.get('agency_id',''),raw.get('agency_name','')))
    if not c or not c.get('map'): return None
    tab,cat,code,name=c['map']
    if tab=='bus': return ('bus',cat,code,name,x.route_id)
    return (tab,cat,code or name,name,'')
r['g']=r.apply(group,axis=1)
r=r[r.g.notna()].copy()
gm=dict(zip(r.route_id,r.g)); t=t[t.route_id.isin(gm)].copy()
t['direction_id']=t.direction_id.fillna('0')
t['g']=[gm[ri]+((d,) if gm[ri][0]=='bus' else ('',)) for ri,d in zip(t.route_id,t.direction_id)]
log('routes',len(r),'groups',r.g.nunique())

# ---------- shapes ----------
want={}; NML={}
for g,sub in t.dropna(subset=['shape_id']).groupby('g'):
    cnt=sub.shape_id.value_counts()
    if g[0]=='bus':
        mains=[cnt.index[0]]
        want[g]=mains+[s for s,n in cnt.items() if s not in mains and n/cnt.sum()>=0.005][:4]; NML[g]=1
    else: want[g]=list(cnt.index)   # all variants; reduced below by coverage
allw=set(s for v in want.values() for s in v)
pts=collections.defaultdict(list)
for ch in pd.read_csv(zf.open('shapes.txt'),dtype={'shape_id':str},encoding='utf-8-sig',chunksize=4000000,usecols=['shape_id','shape_pt_lat','shape_pt_lon','shape_pt_sequence']):
    ch=ch[ch.shape_id.isin(allw)]
    for sid,g in ch.groupby('shape_id'): pts[sid].append(g[['shape_pt_sequence','shape_pt_lon','shape_pt_lat']].values)
def line(sid,tol):
    arr=np.concatenate(pts[sid]); arr=arr[arr[:,0].argsort()]
    return enc(LineString(arr[:,1:3]).simplify(tol).coords)
log('shapes read',len(pts))
# trains / light rail / ferries: pick the fewest paths that cover every piece of track the line uses
def cells(sid):
    arr=np.concatenate(pts[sid]); return {(int(lo/0.002),int(la/0.002)) for _,lo,la in arr}
for g in list(want):
    if g[0]=='bus': continue
    cand=[x for x in want[g] if x in pts]; cs={x:cells(x) for x in cand}; cov=set(); pick=[]
    while len(pick)<20:
        best=max(cand,key=lambda x:(len(cs[x]-cov),-cand.index(x)),default=None)
        if best is None or len(cs[best]-cov)<3: break
        pick.append(best); cov|=cs[best]; cand.remove(best)
    want[g]=pick or want[g][:1]
log('rail paths chosen')

# ---------- stops ----------
s=rd('stops.txt',usecols=['stop_id','stop_name','stop_lat','stop_lon','parent_station']).set_index('stop_id')
t=t.reset_index(drop=True);TIX={x:i for i,x in enumerate(t.trip_id)}
GL=list(dict.fromkeys(t.g));GIX={g:i for i,g in enumerate(GL)};TG=np.array([GIX[g] for g in t.g],dtype=np.int32)
SIDS=list(s.index);SIX={x:i for i,x in enumerate(SIDS)}
TSET=set(TIX);parts=[]
for ch in pd.read_csv(zf.open('stop_times.txt'),encoding='utf-8-sig',usecols=lambda c:c.strip() in ('trip_id','stop_id','stop_sequence','pickup_type','drop_off_type','arrival_time','departure_time'),dtype=str,chunksize=2000000):
    ch.columns=[c.strip() for c in ch.columns]
    for c in ('pickup_type','drop_off_type'):
        if c not in ch: ch[c]=''
    ch=ch[ch.trip_id.isin(TSET)]
    ch=ch[~((ch.pickup_type=='1')&(ch.drop_off_type=='1'))]
    tm=ch.departure_time.fillna(ch.arrival_time).fillna('0:0:0').str.split(':',expand=True)
    parts.append(pd.DataFrame({'ti':ch.trip_id.map(TIX).astype('int32').values,'si0':ch.stop_id.map(SIX).fillna(-1).astype('int32').values,
        'q':ch.stop_sequence.astype('int32').values,'m':(tm[0].astype(int)*60+tm[1].astype(int)).astype('int32').values}))
st=pd.concat(parts,ignore_index=True);del parts
st=st[st.si0>=0]
st['gi']=TG[st.ti.values]
mainshape={g:set(v[:NML.get(g,len(v))]) for g,v in want.items()}
ISMAIN=np.array([sh in mainshape.get(g,()) for sh,g in zip(t.shape_id,t.g)],dtype=np.int8)
st['main']=ISMAIN[st.ti.values]
st['len']=st.ti.map(st.groupby('ti').size()).astype('int32')
st=st.sort_values(['gi','main','len','ti','q'],ascending=[True,False,False,True,True])
log('stop_times',len(st))
S=[]; key={}; cache={}
def sidx(sid,station):
    ck=(sid,station)
    if ck in cache: return cache[ck]
    row=s.loc[sid]
    if station and isinstance(row.parent_station,str) and row.parent_station in s.index: row=s.loc[row.parent_station]
    nm=row.stop_name
    if station: nm=re.sub(r', (Side [AB]|Platform \d+)$','',nm)
    k=(int(round(float(row.stop_lat)*1e5)),int(round(float(row.stop_lon)*1e5)),nm)
    if k not in key: key[k]=len(S); S.append(list(k))
    cache[ck]=key[k]; return key[k]
SO={}; NM={}
for gi,sub in st.groupby('gi',sort=False):
    g=GL[gi];stn=g[0]!='bus'
    allst=list(dict.fromkeys(sidx(SIDS[x],stn) for x in sub.si0))
    m=sub[sub.main==1]
    if g[0]=='bus' and len(m):
        first=m.ti.iloc[0]
        mains=list(dict.fromkeys(sidx(SIDS[x],stn) for x in m[m.ti==first].si0))
        rest_main=[x for x in dict.fromkeys(sidx(SIDS[y],stn) for y in m.si0) if x not in set(mains)]
        mains=mains+rest_main
        SO[g]=mains+[x for x in allst if x not in set(mains)]; NM[g]=len(mains)
    else: SO[g]=allst; NM[g]=len(allst)
log('stops',len(S))

# ---------- entities ----------
trips=t.groupby('g').size(); E=[]; EG=[]
order=sorted(t.g.unique(),key=lambda g:({'bus':3,'train':0,'lr':1,'ferry':2}[g[0]],g[2],g[4],g[5]))
rsub={g:sub for g,sub in r.groupby('g')}
hs=t.groupby('g').trip_headsign.agg(lambda x:x.value_counts().index[0] if x.notna().any() else '') if 'trip_headsign' in t else {}
def short(n): 
    n=re.sub(r' (Station|Interchange|Light Rail|Wharf)?,? ?(Stand|Platform|Side) [A-Z0-9]+$','',str(n)); return n.split(',')[0].replace(' Station','')
for g in order:
    mode,cat,code,name,_,dirn=g; sub=rsub[g[:5]]
    if mode=='bus' and SO.get(g):
        o_=SO[g]; first=S[o_[0]][2]; last=S[o_[NM.get(g,len(o_))-1]][2]
        dest=hs.get(g,'') if hasattr(hs,'get') else ''
        others=[x for x in hs.index if x[:5]==g[:5] and x!=g] if hasattr(hs,'index') else []
        orig=hs.get(others[0],'') if others else ''
        if not orig or orig==dest: orig=short(first)
        name=f"{orig} to {dest or short(last)}"
        name+=f"  ·  {g[3]}" if False else ''
    lines=[line(x,(0.00025 if i==0 else 0.0004) if mode=='bus' else 0.00005) for i,x in enumerate(want.get(g,[])) if x in pts]
    if not lines: continue
    o=SO.get(g,[]); col=sub.route_color.dropna()
    E.append([mode,code,name,', '.join(sorted(set(sub.agency_name.dropna()))),cat,(sub.route_desc.iloc[0] if mode=='bus' else ''),int(trips.get(g,0)),lines,
              ([o[0]]+[b-a for a,b in zip(o,o[1:])]) if o else [],'#'+col.iloc[0] if len(col) and mode!='bus' else '',1 if code in UNSURE else 0,NM.get(g,len(o)),NML.get(g,len(lines)),(g[4] if mode=='bus' else '')+'|'+g[3],
              ]); EG.append(g)
feed=dt.date.today().strftime('%-d %b %Y')
try:
    fi=rd('feed_info.txt'); feed=dt.datetime.strptime(fi.feed_start_date.iloc[0],'%Y%m%d').strftime('%-d %b %Y')
except Exception: pass
# ---------- shared-stretch networks ----------
GRID=0.0004   # ~40 m cells
def build_network(items, step=0.00018):
    """items: list of (entity_id, Nx2 array lon,lat). Returns list of (encoded_line_coords, [entity ids])"""
    T=time.time()
    eids=[];ca=[];cb=[];sx=[];sy=[];cell_all=[]
    for eid,arr in items:
        if len(arr)<2: continue
        seg=np.diff(arr,axis=0); d=np.hypot(seg[:,0],seg[:,1]); n=np.maximum(1,np.ceil(d/step).astype(int))
        idx=np.repeat(np.arange(len(seg)),n); frac=np.concatenate([np.arange(k)/k for k in n])
        p=np.vstack([arr[idx]+seg[idx]*frac[:,None],arr[-1:]])
        cx=np.floor(p[:,0]/GRID).astype(np.int64); cy=np.floor(p[:,1]/GRID).astype(np.int64)
        c=cx*1000003+cy
        keep=np.r_[True,c[1:]!=c[:-1]]; c=c[keep]
        cell_all.append(pd.DataFrame({'c':cx*1000003+cy,'x':p[:,0],'y':p[:,1]}))
        if len(c)<2: continue
        a=np.minimum(c[:-1],c[1:]); b=np.maximum(c[:-1],c[1:])
        ca.append(a); cb.append(b); eids.append(np.full(len(a),eid))
    if not cell_all or not ca: return []
    cells=pd.concat(cell_all).groupby('c')[['x','y']].mean()
    ed=pd.DataFrame({'a':np.concatenate(ca),'b':np.concatenate(cb),'e':np.concatenate(eids)}).drop_duplicates()
    sig=ed.groupby(['a','b']).e.agg(lambda s:tuple(sorted(s))).reset_index()
    print('edges',len(sig),'cells',len(cells),round(time.time()-T,1),'s')
    # chain edges with identical route sets into polylines
    out=[]
    cxy=cells.to_dict('index')
    for s,g in sig.groupby('e'):
        adj=collections.defaultdict(list)
        for a,b in zip(g.a.values,g.b.values): adj[a].append(b); adj[b].append(a)
        used=set()
        def walk(start,nxt):
            line=[start,nxt]; used.add((min(start,nxt),max(start,nxt))); prev,cur=start,nxt
            while len(adj[cur])==2:
                o=adj[cur][0] if adj[cur][1]==prev else adj[cur][1]
                k=(min(cur,o),max(cur,o))
                if k in used: break
                used.add(k); line.append(o); prev,cur=cur,o
            return line
        for v in adj:
            if len(adj[v])!=2:
                for w in adj[v]:
                    if (min(v,w),max(v,w)) not in used: out.append((walk(v,w),list(s)))
        for v in adj:                      # pure loops
            for w in adj[v]:
                if (min(v,w),max(v,w)) not in used: out.append((walk(v,w),list(s)))
    res=[([(cxy[c]['x'],cxy[c]['y']) for c in line],ids) for line,ids in out]
    print('segments',len(res),round(time.time()-T,1),'s')
    return res

def raw(sid):
    arr=np.concatenate(pts[sid]); return arr[arr[:,0].argsort()][:,1:3]
def net_for(sel):
    items=[]
    for i,(e,g) in enumerate(zip(E,EG)):
        if not sel(e): continue
        shapes=want[g][:1] if e[0]=='bus' else want[g]
        for sid in shapes:
            if sid in pts: items.append((i,raw(sid)))
    res=build_network(items,step=GRID*0.45)
    L=[];C=[];I=[]
    for coords,ids in res:
        if len(coords)<2: continue
        ls=LineString(coords)
        L.append(enc(ls.simplify(0.0001).coords)); C.append(enc(ls.simplify(0.0015).coords)); I.append(ids)
    return dict(L=L,C=C,I=I)
# ---------- departures: every scheduled time for each route at each of its stops ----------
def build_departures(outdir):
    log('departures')
    os.makedirs(outdir+'/data/dep',exist_ok=True)
    cal=rd('calendar.txt'); cdt=rd('calendar_dates.txt')
    P=lambda x: dt.date(int(x[:4]),int(x[4:6]),int(x[6:]))
    alld=list(cal.start_date)+list(cal.end_date)+list(cdt.date)
    D0=P(min(alld)); D1=P(max(alld)); ND=(D1-D0).days+1
    WD=['monday','tuesday','wednesday','thursday','friday','saturday','sunday']
    used=set(t.service_id.dropna()); bits={}
    for r_ in cal.to_dict('records'):
        if r_['service_id'] not in used: continue
        b=bytearray(b'0'*ND); a_,z_=P(r_['start_date']),P(r_['end_date'])
        for k in range(ND):
            d=D0+dt.timedelta(k)
            if a_<=d<=z_ and r_[WD[d.weekday()]]=='1': b[k]=49
        bits[r_['service_id']]=b
    for sid,date,ex in zip(cdt.service_id,cdt.date,cdt.exception_type):
        if sid not in used: continue
        b=bits.setdefault(sid,bytearray(b'0'*ND)); k=(P(date)-D0).days
        if 0<=k<ND: b[k]=49 if ex=='1' else 48
    SV=sorted(bits); SVI={x:i for i,x in enumerate(SV)}
    json.dump({'d0':D0.isoformat(),'n':ND,'v':[bits[x].decode() for x in SV]},open(outdir+'/data/dep/cal.json','w'),separators=(',',':'))
    EGI={g:i for i,g in enumerate(EG)}
    BUSG=np.array([g[0]=='bus' for g in GL]);st['si']=[sidx(SIDS[x],not BUSG[gi]) for x,gi in zip(st.si0.values,st.gi.values)]
    tinfo=list(zip(t.service_id,t.trip_headsign.fillna('')))
    files=0; total=0
    for gi,sub in st.groupby('gi',sort=False):
        g=GL[gi]
        if g not in EGI: continue
        o=SO[g]; pos={x:k for k,x in enumerate(o)}; H={}; rowsout=set()
        for tid,ts in sub.sort_values(['ti','q']).groupby('ti',sort=False):
            sv,hs=tinfo[tid]
            if sv not in SVI: continue
            flat=[SVI[sv],H.setdefault(hs,len(H))]
            for x,m in zip(ts.si.values,ts.m.values): flat+= [pos[x],int(m)]
            rowsout.add(tuple(flat))
        json.dump({'h':list(H),'t':sorted(rowsout,key=lambda r:(r[3] if len(r)>3 else 0))},open(f"{outdir}/data/dep/{EGI[g]}.json",'w'),separators=(',',':'))
        files+=1; total+=len(rowsout)
    log('departure files',files,'trips',total)

import os
outdir=os.path.dirname(OUT) or '.'; os.makedirs(outdir+'/data',exist_ok=True)
def dump(name,obj):
    p=f"{outdir}/data/{name}.json"; json.dump(obj,open(p,'w'),separators=(',',':')); log('wrote',p,round(os.path.getsize(p)/1e6,1),'MB')
rec=lambda i,e:[i]+e[:7]+[[],[]]+e[9:]          # metadata only; paths + stop lists go in geo_* files
geo=lambda sel:{str(i):[e[7],e[8]] for i,e in enumerate(E) if sel(e)}
isb=lambda e:e[0]=='bus'; issch=lambda e:e[0]=='bus' and e[4]=='School bus'
isr=lambda e:not isb(e); isbus=lambda e:isb(e) and not issch(e)
dump('stops',dict(S=S))
for nm,f in (('rail',isr),('bus',isbus),('school',issch)):
    dump(nm,dict(E=[rec(i,e) for i,e in enumerate(E) if f(e)])); dump('geo_'+nm,geo(f))
GRID=0.0008
parts=[net_for(lambda e,m=m:e[0] in m) for m in (('train',),('lr',),('ferry',))]   # never merge across modes
dump('net_rail',dict(L=sum((p['L'] for p in parts),[]),C=sum((p['C'] for p in parts),[]),I=sum((p['I'] for p in parts),[])))
build_departures(outdir)
GRID=0.0005; dump('net_bus',net_for(lambda e:isb(e) and not issch(e)))
dump('net_school',net_for(issch))
# ---------- the page: tabs and categories from what this state has ----------
PAL=['#0072CE','#C9407F','#E2531F','#5B46B3','#00954C','#8A5B10','#16938C','#A3195B','#6D6A64','#D99A00']
MC=CF.get('mapcolors',{});tabs={};pi=0
for e in E:
    tab,cat=e[0],e[4]
    if cat not in tabs.setdefault(tab,{}):
        if cat in MC: c_=MC[cat]
        else: c_=PAL[pi%len(PAL)];pi+=1
        tabs[tab][cat]=c_
LBL={'bus':'Buses','train':'Trains','lr':CF.get('lrlabel','Trams'),'ferry':'Ferries'}
HINT={'bus':'Routes sharing a road are merged into one line — tap it to see every route on that stretch. Tick routes in the list to show only those.',
 'train':'Tap a line to see every service on that track. Tick lines in the list to show only those.','lr':'Tap a line to see every service on it.','ferry':'Tap a route to see its services.'}
MODESJ={t:{'label':LBL[t],'hint':CF.get('hints',{}).get(t,HINT[t]),'cats':[[c_,col_,0 if c_ in CF.get('mapoff',[]) else 1] for c_,col_ in tabs[t].items()],**({'byCat':True} if t=='ferry' else {})}
        for t in ['bus','train','lr','ferry'] if t in tabs}
if 'lr' in tabs and 'train' in MODESJ: MODESJ['train']['cats']+=[[c_,col_,1] for c_,col_ in tabs['lr'].items()]
LRC=next(iter(tabs.get('lr',{})),'Light rail')
rank={c_:i for i,c_ in enumerate(list(tabs.get('train',{}))+list(tabs.get('lr',{})))}
# the same description for the combined Australia map
json.dump({'name':CF['name'],'modes':MODESJ,'buspri':CF.get('buspri',list(tabs.get('bus',{}))),'rank':rank,'lrcat':LRC,'bounds':CF['bounds'],'city':CF['city'],'view':CF['view'],'paytxt':{},'built':dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')},
          open(os.path.join(outdir,'data','mapmeta.json'),'w'),ensure_ascii=False)
html=open(TPL).read()
for k_,v_ in {'__FEED__':feed,'__VER__':dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d%H%M'),'__BUILT__':dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
    '__STATE__':CF['name'],'__MAPMODES__':json.dumps(MODESJ,ensure_ascii=False),'__BUSPRI__':json.dumps(CF.get('buspri',list(tabs.get('bus',{}))),ensure_ascii=False),
    '__VIEWC__':json.dumps(CF['view'][0]),'__VIEWZ__':str(CF['view'][1]),'__LIC__':CF['lic'],'__RANK__':json.dumps(rank,ensure_ascii=False),'__LRCAT__':LRC,
    '__BOUNDS__':json.dumps(CF['bounds']),'__CITY__':json.dumps(CF['city']),'__SRC__':CF['src'],'__SK__':ST}.items(): html=html.replace(k_,v_)
open(OUT,'w').write(html); log('wrote',OUT,collections.Counter((e[0]) for e in E))
