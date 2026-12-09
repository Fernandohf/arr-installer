---
name: arr-subtitles
description: Check and fix missing subtitles with Bazarr (list wanted subtitles, trigger searches, check providers). Use when the user mentions subtitles or legendas.
---

# Subtitles (Bazarr)

Bazarr uses the header `X-API-KEY` and base path `/api`.
Load credentials in the same command: `set -a; . /opt/provision/arr.env; set +a`.

## What is missing

```bash
curl -s -H "X-API-KEY: $BAZARR_API_KEY" "http://bazarr:6767/api/movies/wanted?start=0&length=25"
curl -s -H "X-API-KEY: $BAZARR_API_KEY" "http://bazarr:6767/api/episodes/wanted?start=0&length=25"
```

## Search for one item

```bash
# Movie: radarrId from the wanted list
curl -s -X PATCH -H "X-API-KEY: $BAZARR_API_KEY" \
  "http://bazarr:6767/api/movies/subtitles?radarrid=<ID>&language=pt-BR&forced=false&hi=false"
```

Episodes use `/api/episodes/subtitles?seriesid=<ID>&episodeid=<ID>&language=...`.

## Search everything wanted

```bash
curl -s -X POST -H "X-API-KEY: $BAZARR_API_KEY" "http://bazarr:6767/api/system/tasks?taskid=wanted_search_missing_subtitles_movies"
curl -s -X POST -H "X-API-KEY: $BAZARR_API_KEY" "http://bazarr:6767/api/system/tasks?taskid=wanted_search_missing_subtitles_series"
```

## Providers

```bash
curl -s -H "X-API-KEY: $BAZARR_API_KEY" http://bazarr:6767/api/providers
```

If no providers or languages are configured, tell the user to set them up in the Bazarr UI
(Settings → Languages and Settings → Providers). Bazarr's API paths change between versions;
if a call returns 404, check `/api/system/status` for the version and adapt.
