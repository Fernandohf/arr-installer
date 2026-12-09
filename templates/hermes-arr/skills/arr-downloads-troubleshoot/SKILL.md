---
name: arr-downloads-troubleshoot
description: Diagnose and fix stuck, stalled, failed or unimported downloads across qBittorrent, Radarr and Sonarr (blocklist and re-search, force import refresh, restart the client). Use when a download is stuck, slow, failed or never shows up in the library.
---

# Download troubleshooting

Load credentials in the same command: `set -a; . /opt/provision/arr.env; set +a`.
qBittorrent accepts requests from the internal Docker network without a login.

## 1. Find the problem

```bash
curl -s "http://qbittorrent:8080/api/v2/torrents/info?filter=stalled"
curl -s "http://qbittorrent:8080/api/v2/torrents/info?filter=errored"
curl -s -H "X-Api-Key: $RADARR_API_KEY" "http://radarr:7878/api/v3/queue?pageSize=100&includeUnknownMovieItems=true"
curl -s -H "X-Api-Key: $SONARR_API_KEY" "http://sonarr:8989/api/v3/queue?pageSize=100&includeUnknownSeriesItems=true"
```

Common cases:

| Symptom | Likely cause | Fix |
|---|---|---|
| Stalled, 0 seeds for hours | Dead release | Blocklist + re-search (step 2) |
| `importBlocked` / "No files found eligible" | Sample/extras only, or wrong match | Tell the user; manual import may be needed |
| "Not an upgrade" / "Not a Custom Format upgrade" | Already have equal quality | Remove from queue without blocklist |
| Completed in qBittorrent, not imported | Import scan pending | Refresh (step 3) |
| qBittorrent errored, path issues | Disk full or permissions | Check `df -h /data`, report |

## 2. Blocklist a bad release and search again

Ask first if this affects more than 3 items.

```bash
curl -s -X DELETE -H "X-Api-Key: $RADARR_API_KEY" \
  "http://radarr:7878/api/v3/queue/<QUEUE_ID>?removeFromClient=true&blocklist=true&skipRedownload=false"
```

(Use `sonarr:8989` and `SONARR_API_KEY` for series.)

## 3. Force an import refresh

```bash
curl -s -X POST -H "X-Api-Key: $RADARR_API_KEY" -H "Content-Type: application/json" \
  http://radarr:7878/api/v3/command -d '{"name": "RefreshMonitoredDownloads"}'
```

## 4. qBittorrent actions

```bash
curl -s -X POST http://qbittorrent:8080/api/v2/torrents/reannounce -d "hashes=<HASH>"
curl -s -X POST http://qbittorrent:8080/api/v2/torrents/start -d "hashes=<HASH>"
```

(Older qBittorrent versions use `/torrents/resume` instead of `/torrents/start`.)
Deleting torrents with files (`/torrents/delete`, `deleteFiles=true`) always needs confirmation.

## 5. Still broken

Read the service logs (`arr-container-ops`), then restart only the affected service.
