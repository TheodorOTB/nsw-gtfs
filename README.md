# Australian Transport Explorer

Live at **https://theodorotb.org**

Stopping patterns, timetables and a combined network map for public transport across Australia, rebuilt every night from each state's official GTFS timetable feeds.

- **Stopping patterns:** journey search and line patterns for rail, trams, ferries and busways in NSW, Queensland, Victoria, South Australia, Western Australia, Tasmania and the Northern Territory. Canberra (ACT) is coming.
- **Network map:** every route in every state on one map, with a tab per state.
- **Credits:** all data sources and licences are listed on the site's Credits page.

- **Official maps:** the current official map PDFs from the NSW open-data hub and the other states' transport websites (where they allow automated downloads), at `/maps/` and in the `maps` release, checked nightly by `.github/workflows/maps.yml` (`fetch_maps.py`).

The nightly workflow (`.github/workflows/update.yml`) downloads the feeds, publishes the raw NSW feed as the `latest` release and builds the site.
