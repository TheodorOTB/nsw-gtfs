#!/usr/bin/env python3
"""Download one dataset. Usage: python3 fetch_dataset.py OUTFILE URL
URL may be 'ckan:<package_show API address>': the newest ZIP resource of that open-data entry is downloaded
(Victoria publishes each weekly timetable as a new resource with a new address)."""
import sys, os, json, subprocess
out,url=sys.argv[1],sys.argv[2]
if url.startswith('ckan:'):
    j=json.loads(subprocess.run(['curl','-sSfL','--retry','3',url[5:]],capture_output=True,check=True).stdout)
    rs=[r for r in j['result']['resources'] if (r.get('format') or '').upper()=='ZIP' or r['url'].lower().endswith('.zip')]
    rs.sort(key=lambda r: r.get('last_modified') or r.get('metadata_modified') or r.get('created') or '',reverse=True)
    url=rs[0]['url']; print('newest resource:',rs[0].get('name'),rs[0].get('last_modified'),url)
hdr=[]
if 'api.transport.nsw.gov.au' in url: hdr=['-H','Authorization: apikey '+os.environ.get('KEY','')]
subprocess.run(['curl','-sSfL','--retry','3',*hdr,'-o',out,url],check=True)
