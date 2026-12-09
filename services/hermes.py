# Hermes-Arr: AI agent (Nous Research Hermes Agent) that manages the stack.
#
# Layout on the host (all inside the install path, never inside this repo):
#   config/hermes-arr/data/       -> /opt/data            agent home (config.yaml, .env, SOUL.md, memory, cron)
#   config/hermes-arr/skills/     -> /opt/data/skills/arr-stack (read-only, regenerated on every run)
#   config/hermes-arr/provision/  -> /opt/provision       (read-only) arr.env with the stack API keys
#
# The agent home is owned by the dedicated `hermes-arr` system user so it is isolated from
# other Hermes agents on the same machine. Skills and provision stay owned by the installer
# user so reruns can refresh them without sudo; provision is group-readable by hermes-arr only.
import json
import logging
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import questionary
from rich.panel import Panel

from config import DEFAULT_PGID, DEFAULT_PUID, HERMES_DIR, HERMES_NAME
from ui import console

TEMPLATES = Path(__file__).resolve().parent.parent / "templates" / "hermes-arr"

PROVIDERS = {
    "anthropic": {"label": "Anthropic", "env": "ANTHROPIC_API_KEY", "model": "claude-sonnet-5-5"},
    "openrouter": {"label": "OpenRouter", "env": "OPENROUTER_API_KEY", "model": "anthropic/claude-sonnet-5.5"},
}

# Internal endpoints the agent uses (Compose service names, container ports).
STACK_SERVICES = {
    "radarr": ("Radarr", "Movies", "http://radarr:7878/api/v3", "X-Api-Key: $RADARR_API_KEY"),
    "sonarr": ("Sonarr", "TV series", "http://sonarr:8989/api/v3", "X-Api-Key: $SONARR_API_KEY"),
    "prowlarr": ("Prowlarr", "Indexers", "http://prowlarr:9696/api/v1", "X-Api-Key: $PROWLARR_API_KEY"),
    "bazarr": ("Bazarr", "Subtitles", "http://bazarr:6767/api", "X-API-KEY: $BAZARR_API_KEY"),
    "jellyseerr": ("Jellyseerr", "Requests", "http://seerr:5055/api/v1", "X-Api-Key: $JELLYSEERR_API_KEY"),
    "qbittorrent": ("qBittorrent", "Torrent client", "http://qbittorrent:8080/api/v2", "none (internal network is whitelisted)"),
    "jellyfin": ("Jellyfin", "Media server", "http://jellyfin:8096", "not provisioned (use the UI)"),
    "flaresolverr": ("FlareSolverr", "Cloudflare bypass for Prowlarr", "http://flaresolverr:8191", "none"),
    "dashy": ("Dashy", "Dashboard", "http://dashy:8080", "none"),
}

KEY_VARS = {
    "radarr": "RADARR_API_KEY",
    "sonarr": "SONARR_API_KEY",
    "prowlarr": "PROWLARR_API_KEY",
    "bazarr": "BAZARR_API_KEY",
    "jellyseerr": "JELLYSEERR_API_KEY",
}


@dataclass
class HermesSettings:
    provider: str | None = None  # key of PROVIDERS, or None to configure later
    api_key: str = ""
    model: str = ""
    telegram_token: str = ""
    telegram_users: str = ""
    dedicated_user: bool = False
    uid: int = DEFAULT_PUID
    gid: int = DEFAULT_PGID
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- prompts


def prompt_hermes_settings() -> HermesSettings:
    console.print(
        Panel.fit(
            "[bold cyan]Hermes-Arr Agent[/bold cyan]\n"
            "[dim]Secrets are written only to the install folder (never to this repository).[/dim]",
            border_style="cyan",
        )
    )
    s = HermesSettings()

    provider = questionary.select(
        "LLM provider for Hermes-Arr:",
        choices=[
            questionary.Choice("Anthropic (API key)", value="anthropic"),
            questionary.Choice("OpenRouter (API key)", value="openrouter"),
            questionary.Choice("Configure later (Nous Portal, OAuth, others)", value=None),
        ],
    ).ask()
    if provider:
        s.provider = provider
        s.api_key = (questionary.password(f"{PROVIDERS[provider]['label']} API key:").ask() or "").strip()
        s.model = (
            questionary.text("Model:", default=PROVIDERS[provider]["model"]).ask() or PROVIDERS[provider]["model"]
        ).strip()

    if questionary.confirm(
        "Connect a Telegram bot? (use a NEW bot, not the one your other Hermes agent uses)",
        default=True,
    ).ask():
        s.telegram_token = (questionary.password("Telegram bot token (from @BotFather):").ask() or "").strip()
        s.telegram_users = (
            questionary.text(
                "Allowed Telegram user IDs (numeric, comma-separated, from @userinfobot):",
                validate=lambda v: True
                if re.fullmatch(r"\s*\d+(\s*,\s*\d+)*\s*", v or "")
                else "Use numeric IDs separated by commas.",
            ).ask()
            or ""
        ).replace(" ", "")

    if os.name == "posix":
        s.dedicated_user = questionary.confirm(
            f"Run the agent as a dedicated system user '{HERMES_NAME}'? (recommended, needs sudo)",
            default=True,
        ).ask()
    return s


# --------------------------------------------------------------------------- host user


def _privileged(cmd: list[str]) -> subprocess.CompletedProcess:
    if os.name == "posix" and os.geteuid() != 0:
        cmd = ["sudo", *cmd]
    logging.info("Running privileged command: %s", " ".join(cmd))
    return subprocess.run(cmd, check=True, text=True, capture_output=True)


def _lookup_ids(name: str) -> tuple[int, int] | None:
    try:
        uid = int(subprocess.run(["id", "-u", name], check=True, capture_output=True, text=True).stdout)
        gid = int(subprocess.run(["id", "-g", name], check=True, capture_output=True, text=True).stdout)
        return uid, gid
    except (subprocess.CalledProcessError, FileNotFoundError, ValueError):
        return None


def ensure_hermes_user(s: HermesSettings) -> None:
    """Create the `hermes-arr` system user (no login, no home) and store its uid/gid."""
    if not s.dedicated_user:
        return
    ids = _lookup_ids(HERMES_NAME)
    if ids is None:
        console.print(f"[yellow]Creating system user '{HERMES_NAME}' (sudo may ask for your password)...[/yellow]")
        try:
            _privileged(
                ["useradd", "--system", "--user-group", "--no-create-home", "--shell", "/sbin/nologin", HERMES_NAME]
            )
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            logging.error("useradd failed: %s", getattr(e, "stderr", e))
            console.print(f"[red]Could not create user '{HERMES_NAME}'. Falling back to UID {DEFAULT_PUID}.[/red]")
            s.dedicated_user = False
            return
        ids = _lookup_ids(HERMES_NAME)
    if ids:
        s.uid, s.gid = ids
        console.print(f"[green]Hermes-Arr will run as {HERMES_NAME} (uid {s.uid}, gid {s.gid})[/green]")


# --------------------------------------------------------------------------- files


def _write_secret(path: Path, content: str, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w") as f:
        f.write(content)
    os.chmod(path, mode)


def _render_config(s: HermesSettings) -> str:
    lines = ["# Generated by arr-installer on first install. Hermes and you may edit it freely.", ""]
    if s.provider:
        lines += ["model:", f'  provider: "{s.provider}"', f'  default: "{s.model}"', ""]
    lines += [
        "approvals:",
        "  mode: smart          # risky shell commands are reviewed; destructive ones ask you in chat",
        "  cron_mode: deny      # scheduled jobs never run commands that need approval",
        "",
        "terminal:",
        "  backend: local       # runs inside the hermes-arr container",
    ]
    if os.name == "nt":  # Docker Desktop bind mounts can corrupt SQLite WAL files
        lines += ["", "database:", "  journal_mode: delete"]
    return "\n".join(lines) + "\n"


def _render_env(s: HermesSettings) -> str:
    lines = ["# Hermes-Arr secrets. Never commit this file."]
    if s.provider and s.api_key:
        lines.append(f"{PROVIDERS[s.provider]['env']}={s.api_key}")
    if s.telegram_token:
        lines.append(f"TELEGRAM_BOT_TOKEN={s.telegram_token}")
        lines.append(f"TELEGRAM_ALLOWED_USERS={s.telegram_users}")
    return "\n".join(lines) + "\n"


def _render_overview(selected_services: set[str], timezone: str) -> str:
    rows = [
        f"| {name} | {role} | `{url}` | {auth} |"
        for sid, (name, role, url, auth) in STACK_SERVICES.items()
        if sid in selected_services
    ]
    return f"""---
name: arr-stack-overview
description: Map of this ARR media stack - every installed service, its internal URL, API base path, auth header and the folder layout. Load this before any task involving the media server.
---

# ARR stack overview

Generated by arr-installer; it lists only the services installed on this server.
Timezone: `{timezone}`.

## Services (reach them by Compose service name)

| Service | Role | Internal API base | Auth header |
|---|---|---|---|
{chr(10).join(rows)}

Credentials: `set -a; . /opt/provision/arr.env; set +a` in the same shell command as the request.
Never print the keys.

Docker (restricted proxy): `http://docker-proxy:2375` - list, inspect, logs, start, stop, restart.

## Folders

| Path in containers | Content |
|---|---|
| `/data/torrents` | qBittorrent downloads |
| `/data/media/movies` | Radarr library (Jellyfin "Movies") |
| `/data/media/tv` | Sonarr library (Jellyfin "TV Shows") |

The same `/data` tree is mounted read-only in this agent's container.

## How the pieces connect

- Prowlarr syncs indexers to Radarr and Sonarr (and Bazarr); FlareSolverr helps Prowlarr with Cloudflare.
- Radarr/Sonarr send releases to qBittorrent (category per app), then hard-link/import into `/data/media`.
- Jellyfin serves `/data/media`; Jellyseerr turns user requests into Radarr/Sonarr additions.
- Bazarr fetches subtitles for what Radarr/Sonarr imported.

Related skills: `arr-health-check`, `arr-media-requests`, `arr-downloads-troubleshoot`,
`arr-container-ops`, `arr-subtitles`.
"""


def prepare_hermes(install_path: Path, s: HermesSettings, selected_services: set[str], timezone: str) -> None:
    """Write agent files before the stack starts. Agent home files are only created on first install."""
    root = install_path / HERMES_DIR
    data, skills, provision = root / "data", root / "skills", root / "provision"
    for d in (data, skills, provision):
        d.mkdir(parents=True, exist_ok=True)

    # Skills: installer-owned, regenerated every run, world-readable (no secrets).
    for child in skills.iterdir():
        if child.is_dir() and child.name.startswith("arr-"):
            shutil.rmtree(child)
    shutil.copytree(TEMPLATES / "skills", skills, dirs_exist_ok=True)
    overview = skills / "arr-stack-overview" / "SKILL.md"
    overview.parent.mkdir(parents=True, exist_ok=True)
    overview.write_text(_render_overview(selected_services, timezone), encoding="utf-8")
    if "bazarr" not in selected_services:
        shutil.rmtree(skills / "arr-subtitles", ignore_errors=True)

    # Agent home: create files only if missing, so the agent's own changes survive reruns.
    first_install = not (data / "config.yaml").exists() and os.access(data, os.W_OK)
    if first_install:
        (data / "config.yaml").write_text(_render_config(s), encoding="utf-8")
        (data / "SOUL.md").write_text((TEMPLATES / "SOUL.md").read_text(encoding="utf-8"), encoding="utf-8")
        _write_secret(data / ".env", _render_env(s), 0o600)
        # Mount point of the read-only arr-stack skills. If the container runtime creates it
        # instead, it is root-owned and Hermes cannot sync its bundled skills into /opt/data/skills.
        (data / "skills").mkdir(exist_ok=True)
        logging.info("Hermes-Arr agent home initialized.")
    else:
        s.notes.append(
            "Existing Hermes-Arr home kept (config.yaml, .env, SOUL.md untouched). "
            f"Change settings with: docker exec -it {HERMES_NAME} hermes setup"
        )

    if s.dedicated_user and os.name == "posix":
        try:
            if first_install:
                _privileged(["chown", "-R", f"{s.uid}:{s.gid}", str(data)])
            # Every run: create or repair the skills mount point (installs made before this fix
            # have it root-owned), without walking the rest of the agent home.
            _privileged(["install", "-d", "-o", str(s.uid), "-g", str(s.gid), str(data / "skills")])
            _privileged(["chgrp", str(s.gid), str(provision)])
            _privileged(["chmod", "2750", str(provision)])  # setgid: new files inherit the group
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            logging.error("Permission setup failed: %s", getattr(e, "stderr", e))
            s.notes.append(f"Could not fix ownership of {root}; check permissions manually.")
    elif os.name == "posix":
        os.chmod(provision, 0o755)


def _jellyseerr_key(install_path: Path, keys: dict) -> str:
    if keys.get("jellyseerr"):
        return keys["jellyseerr"]
    settings = install_path / "config/jellyseerr/settings.json"
    try:
        return json.loads(settings.read_text(encoding="utf-8")).get("main", {}).get("apiKey", "")
    except (OSError, ValueError):
        return ""


def write_hermes_credentials(install_path: Path, keys: dict, s: HermesSettings) -> int:
    """Write the stack API keys for the agent. Returns how many keys were written."""
    values = {var: keys.get(sid, "") for sid, var in KEY_VARS.items()}
    values["JELLYSEERR_API_KEY"] = _jellyseerr_key(install_path, keys)
    lines = ["# ARR stack API keys for Hermes-Arr. Generated by arr-installer. Never commit this file."]
    lines += [f"{var}={val}" for var, val in values.items() if val]
    path = install_path / HERMES_DIR / "provision" / "arr.env"
    # 0640 + setgid dir: readable by the hermes-arr group only. Without a dedicated user the
    # container runs with the installer's uid, so 0600 is enough.
    _write_secret(path, "\n".join(lines) + "\n", 0o640 if s.dedicated_user else 0o600)
    return sum(1 for v in values.values() if v)


def is_hermes_running() -> bool:
    try:
        res = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Running}}", HERMES_NAME],
            check=True,
            capture_output=True,
            text=True,
        )
        return res.stdout.strip() == "true"
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


# --------------------------------------------------------------------------- compose


def hermes_compose(timezone: str, s: HermesSettings) -> str:
    return f"""
  docker-proxy:
    # Restricted Docker API for Hermes-Arr: read + start/stop/restart only.
    # No container creation, exec, image pulls or deletes, so the agent cannot escalate to root.
    image: tecnativa/docker-socket-proxy:latest
    container_name: docker-proxy
    environment:
      - CONTAINERS=1
      - INFO=1
      - IMAGES=1
      - POST=0
      - ALLOW_START=1
      - ALLOW_STOP=1
      - ALLOW_RESTARTS=1
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
    security_opt:
      - label=disable  # SELinux (Fedora): allow reading the Docker socket
    networks:
      - hermes-docker
    restart: unless-stopped

  {HERMES_NAME}:
    image: nousresearch/hermes-agent:latest
    container_name: {HERMES_NAME}
    command: gateway run
    environment:
      - TZ={timezone}
      - HERMES_UID={s.uid}  # image remaps its user to this uid/gid at boot
      - HERMES_GID={s.gid}
    volumes:
      - ./{HERMES_DIR}/data:/opt/data
      - ./{HERMES_DIR}/skills:/opt/data/skills/arr-stack:ro
      - ./{HERMES_DIR}/provision:/opt/provision:ro
      - ./data:/data:ro
    networks:
      - default
      - hermes-docker
    depends_on:
      - docker-proxy
    restart: unless-stopped
"""


HERMES_NETWORKS = """
networks:
  hermes-docker:
    internal: true  # only hermes-arr can reach the Docker proxy
"""
