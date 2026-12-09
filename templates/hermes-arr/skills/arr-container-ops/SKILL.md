---
name: arr-container-ops
description: Inspect, read logs from, and start/stop/restart the ARR stack's Docker containers through the restricted Docker proxy. Use when a service is down, misbehaving, or after a config change that needs a restart.
---

# Container operations

Docker is only reachable through `http://docker-proxy:2375` (no docker CLI needed).
Allowed: list, inspect, logs, start, stop, restart. Not allowed: create, exec, pull, remove.

## List and inspect

```bash
curl -s "http://docker-proxy:2375/containers/json?all=1"
curl -s "http://docker-proxy:2375/containers/radarr/json"
```

## Logs (last 200 lines)

The Docker log stream has an 8-byte header per frame; strip it with Python:

```bash
curl -s "http://docker-proxy:2375/containers/radarr/logs?stdout=1&stderr=1&tail=200&timestamps=1" \
  | python3 -c '
import sys
data = sys.stdin.buffer.read()
out, i = [], 0
while i + 8 <= len(data):
    size = int.from_bytes(data[i+4:i+8], "big")
    out.append(data[i+8:i+8+size]); i += 8 + size
sys.stdout.write(b"".join(out).decode("utf-8", "replace") if out else data.decode("utf-8", "replace"))
'
```

Summarize errors; never paste lines that contain keys or tokens.

## Start / stop / restart

```bash
curl -s -X POST "http://docker-proxy:2375/containers/radarr/restart?t=30"
curl -s -X POST "http://docker-proxy:2375/containers/radarr/start"
```

- A restart is fine without asking when a service is unhealthy or hung.
- Stopping a service (and leaving it stopped) needs confirmation.
- Never stop or restart `hermes-arr` or `docker-proxy`.
- Wait ~30 s after a restart and check the service API again before reporting success.

## Things you cannot do

Image updates and compose changes run on the host. Tell the user to run, from the install folder:

```bash
docker compose pull && docker compose up -d
```
