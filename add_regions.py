#!/usr/bin/env python3
"""Put the state picker into a page template that has none (the NSW and Queensland templates).
Usage: python3 add_regions.py TEMPLATE STATE"""
import sys
from site_regions import CSS,JS,regions_html
p,here=sys.argv[1],sys.argv[2];s=open(p).read()
assert 'class="regions"' not in s,'already has the picker'
a='</style></head><body><main>\n';assert s.count(a)==1
s=s.replace(a,'\n'+CSS+a+regions_html(here))
b='</script></body></html>';assert s.count(b)==1
s=s.replace(b,'</script>\n'+JS+'</body></html>')
open(p,'w').write(s)
