# Buses and coaches are left out of the stopping-pattern pages (they stay on the maps)
NOPATTERNS={'B','C'}
"""Rules for each state's pages: which routes go in which network, what each line is called, and the sections the
bus list is split into. Used by build_state_patterns.py and build_state_map.py (Queensland has its own builder for
the patterns page, build_qld_patterns.py, because of its T lines and busways; its map uses the rules here).

classify(route, agency_name) returns None to leave a route out, or a dict:
  m   network letter (one of the state's modes)
  k   line key, unique within the network; routes with the same key are one line
  n   line name
  sec list of [section, group] pairs the line is listed under (optional)
  og  group in "Other" for a line in no section (optional)
  reg True: list the line under the region its stops are in (REGIONS)
  map (map tab, map category, map code, map name), for the network map
"""
import re
def rt(r): return r['route_type']
def sn(r): return (r.get('route_short_name') or '').strip()
def ln(r): return (r.get('route_long_name') or '').strip()
def feed(r): return r['route_id'].split(':',1)[0]
def second_place(name):
    p=re.split(r' - | to | – ',name)
    x=p[1] if len(p)>1 else p[0]
    return re.split(r' via |\(',x)[0].strip()
def first_place(name):
    p=re.split(r' - | to | via |\(| – ',name)[0].strip()
    p=re.sub(r'\b(Railway Station|Station|Town Service|Interchange|City|Central|Shopping Centre|SC)\b','',p).strip(' -,')
    return p or name

# ---------------------------------------------------------------- Victoria
def vic(r,ag):
    f=feed(r);t=rt(r);s=sn(r);l=ln(r)
    if f=='2':
        if s=='Replacement Bus': return dict(m='B',k=l.replace(' Line','')+' replacement',n='Train replacement bus · '+l,og='Train replacement',map=('bus','Train replacement',s,l))
        return dict(m='T',k=s,n=l or s,map=('train','Metro trains',s,l or s))
    if f=='3': return dict(m='L',k=s,n=l,map=('lr','Trams',s,l))
    if f in ('1','10'):
        k=s if f=='1' else l
        return dict(m='T',k=k,n=('V/Line '+k+' line') if f=='1' else l+' ('+s+')',map=('train','V/Line trains' if f=='1' else 'Interstate trains',k,l))
    if f=='5': return dict(m='C',k=l,n=l,sec=[['V/Line coaches',s if s not in ('Coach','') else 'Other coaches']],map=('bus','V/Line coach','',l))
    if f=='11': return dict(m='B',k='SkyBus '+re.sub(r'(?i)^sky ?bus *-? *','',l),d=re.sub(r'(?i)^sky ?bus *-? *','',l).split(' - ')[-1],n=l,sec=[['Airport buses','SkyBus']],map=('bus','SkyBus','SkyBus',l))
    if f in ('4','6'):
        if t=='701' or f=='6':
            town=first_place(l); code=s or l
            return dict(m='B',k=(code+' '+town) if s else l,d=s or second_place(l),n=l,sec=[['Regional town buses',town]],map=('bus','Regional bus',s,l))
        if re.fullmatch(r'90[0-9]',s): return dict(m='B',k=s,n=l,sec=[['SmartBus','SmartBus']],map=('bus','SmartBus',s,l))
        if re.fullmatch(r'9[4-8][0-9]',s): return dict(m='B',k=s,n=l,og='Night Network',map=('bus','Night bus',s,l))
        return dict(m='B',k=s or l,n=l,og='Metro buses',map=('bus','Metro bus',s,l))
    return None

# ---------------------------------------------------------------- South Australia
SA_LINES={'BEL':'Belair','FLNDRS':'Flinders','GAW':'Gawler','GAWC':'Gawler','SALIS':'Gawler','GRNG':'Grange','OUTHA':'Outer Harbor','OSBORN':'Outer Harbor','PTDOCK':'Outer Harbor','SEAFRD':'Seaford','NOAR':'Seaford'}
def sa(r,ag):
    t=rt(r);s=sn(r);l=ln(r)
    if t=='2':
        k=SA_LINES.get(s,l.split(' to ')[0]);return dict(m='T',k=k,n=k+' line',map=('train','Trains',k,k+' line'))
    if t=='0': return dict(m='L',k=s,n=l,map=('lr','Trams',s,l))
    if t=='4': return dict(m='F',k=s,n=l,map=('ferry','Ferry',s,l))
    if t=='712': return dict(m='B',k=s,n=l,og='School buses',map=('bus','School bus',s,l))
    if t=='3': return dict(m='B',k=s,n=l,og='Regular routes',map=('bus','Adelaide Metro bus',s,l))
    if t=='701': return dict(m='C',k=s,n=l,sec=[['Regional SA',ag]],map=('bus','Regional coach',s,l))
    return None

# ---------------------------------------------------------------- Western Australia
# The data licence does not allow the operator's trademarks to be used with the data, so its name is not shown.
WA_TOWN=lambda ag: re.sub(r'^Trans','',ag)
def wa(r,ag):
    t=rt(r);s=sn(r);l=ln(r)
    if t=='2':
        if ag=='Transwa': return dict(m='T',k=l,n=l+' (regional)',map=('train','Regional trains',l,l))
        k=l.replace(' Line','');return dict(m='T',k=k,n=l,map=('train','Perth trains',k,l))
    if t=='4': return dict(m='F',k='Ferry',n='Elizabeth Quay – Mends Street ferry',map=('ferry','Ferry','',l or 'Ferry'))
    if t=='3':
        if ag=='Transwa': return dict(m='C',k=l or s,n=l or s,map=('bus','Regional coach',s,l))
        if 'CAT' in l: return dict(m='B',k=l,n=l+' (free)',sec=[['CAT buses','Free Central Area Transit']],map=('bus','CAT (free)','CAT',l))
        if ag.startswith('Trans') and ag!='Transperth': return dict(m='B',k=s+' '+WA_TOWN(ag),d=s,n=l or (WA_TOWN(ag)+' route '+s),sec=[['Regional towns',WA_TOWN(ag)]],map=('bus','Regional town bus',s,l))
        return dict(m='B',k=s or l,n=l or ('Route '+s),og='Perth buses',map=('bus','Perth bus',s,l))
    return None
WA_AGENCY={'Transperth':'Perth public transport','Transwa':'Regional WA trains and coaches'}

# ---------------------------------------------------------------- Tasmania
def tas(r,ag):
    t=rt(r);s=sn(r);l=ln(r)
    if t=='4': return dict(m='F',k=s,n=l,map=('ferry','Ferry',s,l))
    if ag=='Metro Tasmania': return dict(m='B',k=s,n=l,reg=True,map=('bus','Metro Tasmania',s,l))
    return dict(m='B',k=(s+' '+ag) if s else l,d=s or second_place(l),n=l,sec=[['Coaches and other operators',ag]],map=('bus','Other operators',s,l))
TAS_REGIONS=[('Hobart',-42.88,147.33,40),('Launceston',-41.44,147.14,35),('Burnie and the North West',-41.10,145.85,60),('Devonport',-41.18,146.35,25)]

# ---------------------------------------------------------------- Northern Territory
def nt(r,ag):
    town='Alice Springs' if feed(r)=='1' else 'Darwin'
    s=sn(r);l=ln(r)
    return dict(m='B',k=s,n=l,sec=[[town,town+' buses']],map=('bus',town,s,l))

CFG={
 'vic':dict(name='Victoria',region='Victorian',tz='Australia/Melbourne',ega='Flinders Street',egb='Frankston',
   src='Transport Victoria',lic='Contains Transport Victoria open data (CC BY 4.0)',classify=vic,
   modes=[('T','Rail','#0072CE'),('L','Trams','#78BE20'),('C','V/Line coaches','#A57FB2'),('B','Buses','#FF8200')],
   big=['B','C'],rail=['T'],
   rename=[(r' Railway Station( \(.*\))?$',''),(r' Station( \(.*\))?$','')],
   sections={'B':[['SmartBus','Melbourne\'s high-frequency orbital and cross-town routes.'],['Airport buses','SkyBus services to Melbourne and Avalon airports.'],['Regional town buses','Town and local bus routes in regional Victoria, by town.']],
             'C':[['V/Line coaches','Coaches that extend and connect with V/Line trains, by corridor.']]},
   view=([-37.81,144.96],10),bounds=[[-39.2,140.9],[-33.9,150.0]],city=[[-37.95,144.75],[-37.65,145.2]]),
 'sa':dict(name='South Australia',region='South Australian',tz='Australia/Adelaide',ega='Adelaide',egb='Glenelg',
   src='Adelaide Metro',lic='Adelaide Metro – Department for Infrastructure and Transport, South Australia',classify=sa,
   modes=[('T','Rail','#C23B33'),('L','Trams','#FFA300'),('F','Ferry','#007DC3'),('B','Buses','#243E8C'),('C','Regional coaches','#90489A')],
   big=['B','C'],rail=['T'],
   rename=[(r'^Zone [A-Z0-9]+ ',''),(r' - (North|South|East|West|North East|North West|South East|South West) side( \(.*\))?$',''),(r' Railway Station$','')],
   stopsections={'B':{'O-Bahn':{'O-Bahn busway':['Tea Tree Plaza Interchange','Paradise Interchange','Klemzig Interchange','Paradise Interchange Terminus']}}},
   sections={'B':[['O-Bahn','Routes along the O-Bahn guided busway, calling at two or more of its interchanges.']],'C':[['Regional SA','Country coaches and town buses, by operator.']]},
   view=([-34.93,138.6],11),bounds=[[-38.1,129.0],[-26.0,141.0]],city=[[-35.1,138.45],[-34.65,138.75]]),
 'wa':dict(name='Western Australia',region='Western Australian',tz='Australia/Perth',ega='Perth',egb='Fremantle',
   src='the Public Transport Authority of WA',lic='Data available free of charge from www.transperth.wa.gov.au',classify=wa,agency=WA_AGENCY,
   modes=[('T','Rail','#002F6C'),('F','Ferry','#009645'),('B','Buses','#009645'),('C','Coaches','#CF4520')],
   big=['B'],rail=['T'],
   rename=[(r' Stn$','')],hsclean=[(r' Stn\b.*$',''),(r' Transwa .*$',''),(r'^Transwa ','')],
   sections={'B':[['CAT buses','Free Central Area Transit buses in Perth, Fremantle, Joondalup and Midland.'],['Regional towns','Town bus networks in regional WA, by town.']]},
   view=([-31.95,115.86],11),bounds=[[-35.2,113.0],[-17.9,123.0]],city=[[-32.3,115.65],[-31.6,116.1]]),
 'tas':dict(name='Tasmania',region='Tasmanian',tz='Australia/Hobart',ega='Brooke Street Pier',egb='Bellerive Pier',
   src='Transport Tasmania',lic='Contains Transport Tasmania GTFS data',classify=tas,regions=TAS_REGIONS,
   modes=[('B','Buses','#008000'),('F','Ferry','#1F78B4')],
   big=['B'],rail=[],
   rename=[(r', Stop [A-Z0-9]+$','')],
   sections={'B':[['Hobart','Metro buses in and around Hobart.'],['Launceston','Metro buses in and around Launceston.'],['Burnie and the North West','Metro buses in Burnie and the North West.'],['Devonport',''],['Coaches and other operators','Intercity coaches and other bus companies, by operator.']]},
   view=([-42.88,147.33],11),bounds=[[-43.7,144.5],[-40.6,148.5]],city=[[-42.98,147.15],[-42.75,147.5]]),
 'nt':dict(name='Northern Territory',region='Northern Territory',tz='Australia/Darwin',ega='Casuarina',egb='Darwin',
   src='the NT Department of Logistics and Infrastructure',lic='Contains NT Government open data',classify=nt,
   modes=[('B','Buses','#BD0021')],big=[],rail=[],rename=[],
   sections={'B':[['Darwin','Darwin and Palmerston buses.'],['Alice Springs','Alice Springs town buses.']]},
   view=([-12.42,130.9],11),bounds=[[-24.0,130.6],[-12.3,134.0]],city=[[-12.55,130.8],[-12.35,131.05]]),
}

# ---------------------------------------------------------------- Queensland (map only; patterns use build_qld_patterns.py)
QLD={'tc':{},'bw':set()}
def qld_prep(outdir):
    import csv,json,os
    for r in csv.reader(open('qld_tcodes.csv',encoding='utf-8-sig')):
        if len(r)>=3 and re.fullmatch(r'[A-Z]{4}',r[0]): QLD['tc'][r[0]]=r[1]
    try: QLD['bw']=set(json.load(open(os.path.join(outdir,'data','busways.json'))))
    except Exception as ex: print('no busway list',ex)
QTCOL={'27855A':'T1','6CC6E9':'T2','9B60A6':'T3','4778B2':'T4','FFC425':'T5','D53E45':'T6'}
QTNAME={'T1':'Ipswich / Rosewood – Caboolture / Nambour','T2':'Springfield Central – Kippa-Ring','T3':'Doomben – Roma Street',
 'T4':'Cleveland – Shorncliffe','T5':'Varsity Lakes – Brisbane Airport','T6':'Beenleigh – Ferny Grove','EX':'Exhibition specials'}
def qld(r,ag):
    t=rt(r);c=sn(r);l=ln(r)
    reg=':' in r['route_id'] and not r['route_id'].startswith('0:')
    if t=='3' and reg: return dict(m='B',k=c,n=l,map=('bus','Regional town bus',c,l))
    if t=='4' and reg: return dict(m='F',k=c,n=l,map=('ferry','Regional ferry',c,l))
    if t=='3':
        if re.search('train replacement',l,re.I): k='Train replacement'
        elif c in ('M1','M2'): k='Brisbane Metro'
        elif c in QLD['bw']: k='Busway route'
        elif re.match(r'^N\d',c): k='NightLink'
        else: k='Regular bus'
        return dict(m='B',k=c,n=l,map=('bus',k,c,l))
    if t=='2':
        tc=QLD['tc'].get(c) or QTCOL.get((r.get('route_color') or '').upper(),c)
        return dict(m='T',k=tc,n=QTNAME.get(tc,tc),map=('train','City network',tc,QTNAME.get(tc,tc)))
    if t=='0': return dict(m='L',k=c,n=l,map=('lr','G:link',c,l))
    if t=='4': return dict(m='F',k=c,n=l,map=('ferry','Bay islands' if c in ('F50','SMBI') else 'Brisbane River',c,l))
    return None
CFG['qld']=dict(name='Queensland',src='Translink',lic='Translink, Queensland Government open data',classify=qld,prep=qld_prep,lrlabel='G:link',
   mapcolors={'Brisbane Metro':'#4E9A2E','Busway route':'#A3195B','Regular bus':'#C9407F','NightLink':'#5b46b3','Train replacement':'#e2531f','Regional town bus':'#0072CE','City network':'#27855A','G:link':'#D99A00','Brisbane River':'#2A9BA3','Bay islands':'#1f78b4','Regional ferry':'#16938C'},
   buspri=['Train replacement','Brisbane Metro','Busway route','NightLink','Regular bus','Regional town bus'],
   hints={'bus':"Routes sharing a road are merged into one line — tap it to see every route on that stretch. Busway routes are the ones running along Brisbane's busways. Tick routes in the list to show only those."},
   view=([-27.5,153.0],10),bounds=[[-29.2,138.0],[-10.6,153.6]],city=[[-27.56,152.98],[-27.42,153.2]])
CFG['vic'].update(mapcolors={'Metro trains':'#0072CE','V/Line trains':'#8F1A95','Interstate trains':'#444','Trams':'#78BE20','Metro bus':'#FF8200','SmartBus':'#C9407F','Night bus':'#5b46b3','Regional bus':'#E2531F','V/Line coach':'#A57FB2','SkyBus':'#D7182A','Train replacement':'#6D6A64'},
   buspri=['Train replacement','SkyBus','SmartBus','Night bus','Metro bus','Regional bus','V/Line coach'])
CFG['sa'].update(mapcolors={'Trains':'#C23B33','Trams':'#FFA300','Ferry':'#007DC3','Adelaide Metro bus':'#243E8C','School bus':'#E0A100','Regional coach':'#90489A'},mapoff=['School bus'],
   buspri=['Adelaide Metro bus','Regional coach','School bus'])
CFG['wa'].update(mapcolors={'Perth trains':'#002F6C','Regional trains':'#CF4520','Ferry':'#009645','Perth bus':'#009645','CAT (free)':'#9D2235','Regional town bus':'#E2531F','Regional coach':'#CF4520'},
   buspri=['CAT (free)','Perth bus','Regional town bus','Regional coach'])
CFG['tas'].update(mapcolors={'Metro Tasmania':'#008000','Other operators':'#1F78B4','Ferry':'#1F78B4'})
CFG['nt'].update(mapcolors={'Darwin':'#BD0021','Alice Springs':'#E2531F'})
