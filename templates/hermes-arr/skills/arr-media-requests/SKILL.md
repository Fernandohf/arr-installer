---
name: arr-media-requests
description: Search for and add movies (Radarr) or TV series (Sonarr), check whether something is already in the library, and follow a request until it is downloaded. Use when the user asks to download, add, find or check a movie or show.
---

# Media requests

Load credentials in the same command: `set -a; . /opt/provision/arr.env; set +a`.

## Movies (Radarr)

1. Look it up (results include `tmdbId`, `title`, `year`; an `id` means it is already in the library):

   ```bash
   curl -s -G -H "X-Api-Key: $RADARR_API_KEY" --data-urlencode "term=Dune Part Two" \
     http://radarr:7878/api/v3/movie/lookup
   ```

2. If several results match, show the top 3 (title + year) and ask which one.
3. Pick the quality profile and root folder:

   ```bash
   curl -s -H "X-Api-Key: $RADARR_API_KEY" http://radarr:7878/api/v3/qualityprofile
   curl -s -H "X-Api-Key: $RADARR_API_KEY" http://radarr:7878/api/v3/rootfolder
   ```

   Use the profile the user asked for (e.g. "4K"); otherwise the first one. Root folder is
   normally `/data/media/movies`.

4. Add and search:

   ```bash
   curl -s -X POST -H "X-Api-Key: $RADARR_API_KEY" -H "Content-Type: application/json" \
     http://radarr:7878/api/v3/movie -d '{
       "tmdbId": 693134, "title": "Dune: Part Two", "year": 2024,
       "qualityProfileId": 1, "rootFolderPath": "/data/media/movies",
       "monitored": true, "addOptions": {"searchForMovie": true}
     }'
   ```

## Series (Sonarr)

Same flow with `http://sonarr:8989/api/v3/series/lookup?term=...`, then `POST /api/v3/series`
with `tvdbId`, `title`, `qualityProfileId`, `rootFolderPath` (normally `/data/media/tv`),
`seasonFolder: true`, `monitored: true` and
`"addOptions": {"monitor": "all", "searchForMissingEpisodes": true}`.
If the user only wants some seasons, set `monitor` to `"none"` and then mark those seasons
as monitored in the `seasons` array.

## Following a request

- Queue: `GET /api/v3/queue` (Radarr or Sonarr) shows progress and ETA.
- Done: the movie's `hasFile` is `true` (`GET /api/v3/movie/{id}`), or the episode's `hasFile`.
- If nothing is found after a search, say so and offer to try another quality profile.

If Jellyseerr is installed, requests made there by other users show up in Radarr/Sonarr as usual.
