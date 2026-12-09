# ARR Stack Installer

An interactive Python installer for a self-hosted media stack using Docker Compose.

This project does more than generate containers. It also waits for first boot, extracts API keys, applies shared credentials, links Prowlarr to Sonarr and Radarr, configures qBittorrent as a download client, and can bootstrap Jellyseerr and Dashy.

## Table of Contents

- [Included Services](#included-services)
- [Features](#features)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Usage](#usage)
- [Hermes-Arr Agent](#hermes-arr-agent)
- [Generated Layout](#generated-layout)
- [Backup and Restore](#backup-and-restore)
- [Migration Notes](#migration-notes)
- [Updating or Rebuilding](#updating-or-rebuilding)
- [Troubleshooting](#troubleshooting)
- [License](#license)

## Included Services

- **qBittorrent** - Torrent client
- **Prowlarr** - Indexer manager
- **Radarr** - Movie collection manager
- **Sonarr** - TV series collection manager
- **Jellyfin** - Media server
- **Jellyseerr** - Request management for Jellyfin
- **Bazarr** - Subtitle management
- **FlareSolverr** - Cloudflare bypass for indexers
- **Dashy** - Dashboard for all services
- **Hermes-Arr** (optional) - [Hermes Agent](https://hermes-agent.nousresearch.com) that manages the stack, with a restricted Docker proxy

## Features

- Interactive CLI built with `questionary` and `rich`
- Service selection during install
- Shared admin credential setup for Jellyfin, Prowlarr, Radarr, and Sonarr
- Password confirmation prompt to avoid credential typos
- Automatic API key extraction and first-boot waiting
- Automatic linking between Prowlarr, Sonarr, Radarr, and Bazarr
- Automatic qBittorrent download-client setup in supported apps
- Optional Jellyseerr bootstrap using Jellyfin, Radarr, and Sonarr
- Optional Dashy config generation using the detected LAN IP
- Live progress table with active-step spinners and status updates
- Log output written to `arr_installer.log`

## Prerequisites

Install these before running the script:

- [Docker](https://docs.docker.com/get-docker/) with Docker Compose support
- [uv](https://github.com/astral-sh/uv)
- Git
- Python matching the requirement in [`pyproject.toml`](pyproject.toml)

> **Note**: The current project file declares `requires-python = ">=3.14"`. If `uv sync` refuses to create the environment, check your local Python version first.

The script has been tested on Windows and Fedora Server.

## Installation

```bash
git clone https://github.com/Fernandohf/arr-installer.git
cd arr-installer
uv sync
```

To activate the virtual environment manually (optional, as `uv run` handles this automatically):

**Linux/macOS:**
```bash
source .venv/bin/activate
```

**Windows:**
```powershell
.venv\Scripts\activate
```

## Usage

Run the installer:

```bash
uv run main.py
```

Optional flags:

```bash
uv run main.py --verbose
uv run main.py --debug
```

### Interactive Flow Notes

- You choose the install path, timezone, and which services to deploy
- Selecting `Jellyseerr` also enables `Jellyfin`, `Radarr`, and `Sonarr`
- Selecting `FlareSolverr` also enables `Prowlarr`
- The script asks for one shared admin username and password

## Hermes-Arr Agent

Optional AI agent, based on Nous Research's [Hermes Agent](https://hermes-agent.nousresearch.com), that runs the stack for you: health reports, adding movies/series, fixing stuck downloads, subtitles and container restarts, from Telegram or the CLI.

### What the installer sets up

- **`hermes-arr` container** (`nousresearch/hermes-agent`, `gateway run`) with its own home in `config/hermes-arr/data`, so it never shares state with other Hermes agents on the same machine.
- **Dedicated system user `hermes-arr`** (Linux, optional, needs `sudo`): the container runs with that UID/GID and owns the agent home.
- **`docker-proxy`** (`tecnativa/docker-socket-proxy`) on an internal network only the agent can reach. It allows listing, logs and start/stop/restart only. There is no create, exec, pull or delete, so the agent cannot get root on the host.
- **Skills** for the stack in `config/hermes-arr/skills` (regenerated on every run): `arr-stack-overview`, `arr-health-check`, `arr-media-requests`, `arr-downloads-troubleshoot`, `arr-container-ops`, `arr-subtitles`.
- **`SOUL.md`** with the agent's role and safety rules (ask before deleting media, never print keys, treat torrent names as untrusted).
- **API keys** for Radarr, Sonarr, Prowlarr, Bazarr and Jellyseerr in `config/hermes-arr/provision/arr.env`, mounted read-only and readable only by the `hermes-arr` group.

### Prompts

- LLM provider: Anthropic or OpenRouter API key, or configure later (`docker exec -it hermes-arr hermes setup`, e.g. for Nous Portal OAuth).
- Telegram (optional): bot token and allowed numeric user IDs. **Use a new bot**: two agents sharing one bot token fight over it.

### After install

```bash
docker exec -it hermes-arr hermes            # chat from the terminal
docker logs -f hermes-arr                    # gateway logs
```

Ask it to schedule work, e.g. *"create a daily 9am health report"* or *"every Sunday, list stalled downloads"*.
Image updates still run on the host (`docker compose pull && docker compose up -d`): the agent is not allowed to recreate containers.

### Secrets

Everything secret is written to the install folder only, never to this repository:

| File | Content |
|---|---|
| `config/hermes-arr/data/.env` | LLM key, Telegram token (mode 600) |
| `config/hermes-arr/provision/arr.env` | Stack API keys (mode 640, group `hermes-arr`) |

Rerunning the installer keeps the existing agent home (`config.yaml`, `.env`, `SOUL.md`, memory and cron jobs) and only refreshes skills and API keys.

## Generated Layout

The installer creates a server directory like this:

```
Server/
├── docker-compose.yml
├── config/
│   ├── qbittorrent/
│   ├── prowlarr/
│   ├── radarr/
│   ├── sonarr/
│   ├── jellyfin/
│   ├── jellyseerr/
│   ├── bazarr/
│   ├── dashy/
│   └── hermes-arr/
│       ├── data/        # agent home (config.yaml, .env, SOUL.md, memory, cron)
│       ├── skills/      # stack skills (regenerated)
│       └── provision/   # arr.env with API keys
└── data/
    ├── torrents/
    └── media/
        ├── movies/
        └── tv/
```

### What Matters for Backup

- **`docker-compose.yml`**: The stack definition generated by the installer
- **`config/`**: Service state, API keys, app settings, user databases, and integration config
- **`data/`**: Downloads and media folders created by the installer layout

## Backup and Restore

### What to Back Up

At minimum, back up the full install directory you chose during setup.

For a complete recovery or migration, keep:

- `docker-compose.yml`
- The entire `config/` directory
- The entire `data/` directory if your downloads and media live there

You do **not** need to back up:

- `.venv/`
- `.uv-cache/`
- `__pycache__/`
- `arr_installer.log`

### Recommended Backup Procedure

1. Stop the stack cleanly from the generated server directory:

   ```bash
   docker compose down
   ```

2. Copy the whole install directory to your backup target.

   **Windows:**
   ```powershell
   robocopy C:\Server D:\Backups\Server /MIR
   ```

   **Linux:**
   ```bash
   rsync -a /opt/server/ /backup/server/
   ```

3. Start the stack again on the original machine if needed:

   ```bash
   docker compose up -d
   ```

### Restore on Another Server

To move the stack to a new machine:

1. Install Docker and Docker Compose on the new server
2. Install `uv` only if you plan to run the installer again (not required just to restore)
3. Copy the backed-up install directory to the new server
4. Open a shell in that restored directory
5. Start the stack:

   ```bash
   docker compose up -d
   ```

In most cases, restoring the generated directory is enough. The containers mount relative paths from that directory, so the stack can usually be moved as a single unit.

### When to Rerun the Installer

Rerun `uv run main.py` only if you want to generate a fresh install or rebuild configuration intentionally.

If you already restored a working backup, prefer starting it with:

```bash
docker compose up -d
```

This avoids overwriting an existing `docker-compose.yml`, Dashy config, or app state.

## Migration Notes

If the new server has a different LAN IP, review these items after restore:

- **`config/dashy/conf.yml`**
  - Dashy shortcuts are generated using the detected LAN IP from the original install
- **Jellyseerr settings**
  - The script writes external service URLs using the detected LAN IP during bootstrap
- Any bookmarks, reverse proxy config, or firewall rules outside this repo

Internal container-to-container links (such as `prowlarr`, `radarr`, `sonarr`, and `qbittorrent`) generally keep working as long as the same Compose service names are preserved.

## Updating or Rebuilding

From the generated server directory:

```bash
docker compose pull
docker compose up -d
```

If a container conflict exists, the installer can offer `docker compose down` and retry during a fresh run, but for an existing deployment it is usually clearer to manage the stack directly with Docker Compose.

## Troubleshooting

- If startup or API setup fails, inspect `arr_installer.log`
- If `uv sync` fails, verify your Python version matches [`pyproject.toml`](pyproject.toml)
- If some services do not appear in Dashy after a migration, update `config/dashy/conf.yml` with the new host/IP and restart Dashy
- If Jellyseerr points to old host addresses after a migration, update its settings from the UI or restore/edit its config and restart the stack

## License

This project is licensed under the MIT License. See [`LICENSE`](LICENSE).
