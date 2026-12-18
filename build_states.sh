#!/bin/bash
# Build the pages for every state other than NSW into $O/<state>/.
# Usage: build_states.sh DOWNLOAD_BASE [OUT]   (the release the nightly job mirrors the timetables to; OUT defaults to site)
# A state that fails is skipped, so the rest of the site still deploys.
B=$1
O=${2:-site}
get(){ curl -sSfL --retry 3 -o "$1" "$B/$1"; }
pages(){ st=$1
  python3 build_state_patterns.py $st $st.zip $O/$st/index.html state_patterns_template.html && \
  python3 build_state_map.py $st $st.zip $O/$st/map.html state_map_template.html || { echo "::warning::$st pages failed"; rm -rf $O/$st; }
  rm -f $st.zip; }
# Queensland: its own patterns builder (T lines and busways), the shared map builder
# (SEQ first, then every regional town feed that downloads; a missing town is skipped)
if get SEQ_GTFS.zip; then
  REG=""; for c in BOW BUN CNS GLT GYM INN KIL MKY MAG MIF MAL MHB NSI RKY TWB TSV WAR WHT; do get QLD_${c}_GTFS.zip && REG="$REG QLD_${c}_GTFS.zip"; done
  python3 merge_gtfs.py qld.zip SEQ_GTFS.zip $REG >/dev/null && \
  python3 build_qld_patterns.py qld.zip $O/qld/index.html state_patterns_template.html qld_tcodes.csv && \
  python3 build_state_map.py qld qld.zip $O/qld/map.html state_map_template.html || { echo "::warning::qld pages failed"; rm -rf $O/qld; }
  rm -f qld.zip
fi
# every feed goes through merge_gtfs.py: it tidies headers and blank lines, and joins Victoria's eight feeds and the NT's two
get VIC_GTFS.zip && python3 merge_gtfs.py vic.zip VIC_GTFS.zip >/dev/null && pages vic
get SA_GTFS.zip && python3 merge_gtfs.py sa.zip SA_GTFS.zip >/dev/null && pages sa
get WA_GTFS.zip && python3 merge_gtfs.py wa.zip WA_GTFS.zip >/dev/null && pages wa
get TAS_GTFS.zip && python3 merge_gtfs.py tas.zip TAS_GTFS.zip >/dev/null && pages tas
get NT_DARWIN_GTFS.zip && get NT_ALICE_GTFS.zip && python3 merge_gtfs.py nt.zip NT_DARWIN_GTFS.zip NT_ALICE_GTFS.zip >/dev/null && pages nt
exit 0
