---
name: arr-health-check
description: Check the health of the whole ARR media stack (containers, app health warnings, disk space, stalled downloads) and produce a short report. Use for status questions, daily reports and before troubleshooting.
---

# ARR health check

Run the checks below, then report **only problems** plus what you did or propose.
Load credentials in the same command: `set -a; . /opt/provision/arr.env; set +a`.

## 1. Containers

```bash
curl -s http://docker-proxy:2375/containers/json?all=1 \
  | python3 -c 'import json,sys; [print(c["Names"][0][1:], c["State"], c["Status"]) for c in json.load(sys.stdin)]'
```

Any container not `running`, or whose status says `unhealthy` / `Restarting`, is a problem.
Read its last log lines before acting (see `arr-container-ops`).

## 2. App health warnings

Radarr / Sonarr use `/api/v3`, Prowlarr uses `/api/v1`:

```bash
set -a; . /opt/provision/arr.env; set +a
curl -s -H "X-Api-Key: $RADARR_API_KEY"   http://radarr:7878/api/v3/health
curl -s -H "X-Api-Key: $SONARR_API_KEY"   http://sonarr:8989/api/v3/health
curl -s -H "X-Api-Key: $PROWLARR_API_KEY" http://prowlarr:9696/api/v1/health
```

Each item has `type` (`warning` / `error`), `source` and `message`. Indexer failures in
Prowlarr usually mean the indexer is down or needs FlareSolverr; tell the user, don't retry in a loop.

## 3. Disk space

```bash
df -h /data
set -a; . /opt/provision/arr.env; set +a
curl -s -H "X-Api-Key: $RADARR_API_KEY" http://radarr:7878/api/v3/diskspace
```

Warn under 15% free, alert under 5%.

## 4. Downloads

```bash
curl -s "http://qbittorrent:8080/api/v2/torrents/info?filter=stalled"
set -a; . /opt/provision/arr.env; set +a
curl -s -H "X-Api-Key: $RADARR_API_KEY" "http://radarr:7878/api/v3/queue?pageSize=50&includeUnknownMovieItems=true"
curl -s -H "X-Api-Key: $SONARR_API_KEY" "http://sonarr:8989/api/v3/queue?pageSize=50&includeUnknownSeriesItems=true"
```

Queue items with `trackedDownloadStatus` = `warning` / `error` or with `statusMessages` need
attention. For fixes, load `arr-downloads-troubleshoot`.

Skip any service that is not listed in `arr-stack-overview`.
If `curl` is missing, use `python3 -c 'import urllib.request ...'` instead.
