#!/bin/bash
# Build the whole site into OUT from gtfs.zip (in the current folder) and the timetables in the release.
# Usage: build_site.sh OUT DOWNLOAD_BASE [nomaps]
# The nightly job runs it twice: the live site from main into site/, and the demo site from the demo branch into site/demo/.
# With nomaps the official map PDFs are left out (the demo uses the live site's copies).
set -u
O=$1; B=$2; NOMAPS=${3:-}
mkdir -p "$O"
python3 build_map.py gtfs.zip "$O/map.html" template.html || exit 1
python3 build_patterns.py gtfs.zip "$O/index.html" patterns_template.html || exit 1
# the other states and territories, each in $O/<state>/; a state that fails is left out
./build_states.sh "$B" "$O" || echo "::warning::state pages failed"
python3 build_combined_map.py "$O" combined_map_template.html || echo "::warning::combined map failed"
if [ -z "$NOMAPS" ]; then gh release download maps -R "$GITHUB_REPOSITORY" -D "$O/maps" --clobber || echo "::warning::maps not copied"; fi
python3 build_credits.py "$O/credits.html"
# old patterns.html links keep working
printf '<!DOCTYPE html><meta charset="utf-8"><title>Stopping patterns</title><meta http-equiv="refresh" content="0; url=./"><link rel="canonical" href="./"><a href="./">Stopping patterns have moved here</a>\n' > "$O/patterns.html"
# typefaces are served from the site itself (no third-party font requests)
cp -r fonts "$O/fonts"
# official NSW symbols (line badges, mode symbols), from the weekly "symbols" release
if gh release download symbols -R "$GITHUB_REPOSITORY" -p symbols.zip -D /tmp/sym_$$ --clobber; then python3 site_symbols.py /tmp/sym_$$/symbols.zip "$O" || echo "::warning::symbols failed"; rm -rf /tmp/sym_$$; fi
# the settings page, and the settings applied on every page
python3 site_settings.py "$O"
