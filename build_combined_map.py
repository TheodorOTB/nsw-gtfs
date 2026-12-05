#!/usr/bin/env python3
"""Build the combined Australia map (one map, a tab for each state) from the state maps already built.
Usage: python3 build_combined_map.py site combined_map_template.html
Reads site/<state>/data/mapmeta.json (written by build_state_map.py) and, for NSW, the categories in template.html.
Writes site/australia.html. States whose map wasn't built are left out."""
import sys, os, json, re, datetime as dt
SITE=sys.argv[1] if len(sys.argv)>1 else 'site'; TPL=sys.argv[2] if len(sys.argv)>2 else 'combined_map_template.html'
ORDER=[('nsw','NSW','New South Wales'),('qld','QLD','Queensland'),('vic','VIC','Victoria'),('sa','SA','South Australia'),('wa','WA','Western Australia'),('tas','TAS','Tasmania'),('nt','NT','Northern Territory'),('act','ACT','Canberra (ACT)')]
t=open('template.html').read()
js=lambda name: re.search(r'const '+name+r'=(.*?);\n',t,re.S).group(1)
parts=[]
for st,short,name in ORDER:
    if st=='nsw':
        if not os.path.exists(os.path.join(SITE,'data','bus.json')): continue
        parts.append(f"nsw:{{name:'New South Wales',short:'NSW',base:'data/',modes:{js('MODES')},paytxt:{js('PAYTXT')},buspri:{js('BUSPRI')},"
                     "rank:{'Sydney Trains':0,'Sydney Metro':1,'Intercity trains':2,'NSW TrainLink':3},lrcat:'Light rail',"
                     "bounds:[[-37.5,141],[-28.2,153.6]],city:[[-34.08,150.98],[-33.55,151.32]],built:'"+dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')+"'}")
        continue
    p=os.path.join(SITE,st,'data','mapmeta.json')
    if not os.path.exists(p): continue
    m=json.load(open(p));m.update(name=name,short=short,base=st+'/data/')
    parts.append(st+':'+json.dumps(m,ensure_ascii=False))
html=open(TPL).read().replace('__META__','{'+',\n'.join(parts)+'}').replace('__VER__',dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d%H%M')).replace('__BUILT__',dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
out=os.path.join(SITE,'australia.html');open(out,'w').write(html);print('wrote',out,len(parts),'states')
