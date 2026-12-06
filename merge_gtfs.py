#!/usr/bin/env python3
"""Merge several GTFS feeds into one zip, keeping their ids apart.
Usage: python3 merge_gtfs.py OUT.zip IN.zip [IN2.zip ...]
An input zip that holds other zips (Victoria: one google_transit.zip per folder) is opened folder by folder.
Ids get a prefix per feed (the folder name, or the input's position) so two feeds can't clash."""
import sys, io, csv, zipfile, collections
IDS={'route_id','trip_id','service_id','shape_id','stop_id','parent_station','block_id','agency_id','from_stop_id','to_stop_id','from_route_id','to_route_id','from_trip_id','to_trip_id','zone_id','fare_id','level_id','pathway_id'}
out=sys.argv[1]; feeds=[]
for n,p in enumerate(sys.argv[2:]):
    z=zipfile.ZipFile(p); inner=[x for x in z.namelist() if x.lower().endswith('.zip')]
    if inner:
        for x in sorted(inner,key=lambda s:(len(s),s)):
            feeds.append((x.split('/')[0] or str(n),zipfile.ZipFile(io.BytesIO(z.read(x)))))
    else: feeds.append((str(n),z))
# some feeds start a file with a blank line (Alice Springs routes.txt): skip blank lines
def lines(z,nm): return (l for l in io.TextIOWrapper(z.open(nm),encoding='utf-8-sig') if l.strip())
# a feed whose routes name no agency (Queensland's) has them tied to its own agency, so merged feeds keep their operators
FAG={}
for tag,z in feeds:
    if 'agency.txt' in z.namelist():
        r0=next(csv.DictReader(lines(z,'agency.txt')),None)
        FAG[tag]=((r0 or {}).get('agency_id') or '').strip() or '_'
files=collections.OrderedDict()
for tag,z in feeds:
    for nm in z.namelist():
        if nm.endswith('.txt') and '/' not in nm: files.setdefault(nm,[]).append((tag,z))
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as zo:
    for nm,src in files.items():
        heads=['agency_id'] if nm in ('agency.txt','routes.txt') else []
        for tag,z in src:
            h=next(csv.reader(lines(z,nm)),[])
            for c in h:
                c=c.strip()
                if c and c not in heads: heads.append(c)
        with zo.open(nm,'w') as raw:
            f=io.TextIOWrapper(raw,encoding='utf-8',newline='');w=csv.writer(f);w.writerow(heads);n=0
            for tag,z in src:
                for r in csv.DictReader(lines(z,nm)):
                    r={(k or '').strip():v for k,v in r.items()}
                    if nm in ('agency.txt','routes.txt') and not (r.get('agency_id') or '').strip() and tag in FAG: r['agency_id']=FAG[tag]
                    if nm=='feed_info.txt' and n: continue
                    w.writerow([(tag+':'+r[c] if c in IDS and r.get(c) and not (nm=='agency.txt' and False) else r.get(c,'')) for c in heads]);n+=1
            f.flush();f.detach()
        print(nm,n,flush=True)
