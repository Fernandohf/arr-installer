# Configuration constants and service definitions
import os
from pathlib import Path

# Service choices for the installer
SERVICE_CHOICES = [
    {
        "name": "qBittorrent",
        "value": "qbittorrent",
        "checked": True,
        "description": "Torrent client",
    },
    {
        "name": "Prowlarr",
        "value": "prowlarr",
        "checked": True,
        "description": "Indexer manager",
    },
    {
        "name": "Radarr",
        "value": "radarr",
        "checked": True,
        "description": "Movie collection manager",
    },
    {
        "name": "Sonarr",
        "value": "sonarr",
        "checked": True,
        "description": "TV series collection manager",
    },
    {
        "name": "Jellyfin",
        "value": "jellyfin",
        "checked": True,
        "description": "Media server",
    },
    {
        "name": "Jellyseerr",
        "value": "jellyseerr",
        "checked": True,
        "description": "Request management for Jellyfin",
    },
    {
        "name": "Bazarr",
        "value": "bazarr",
        "checked": True,
        "description": "Subtitle management",
    },
    {
        "name": "FlareSolverr",
        "value": "flaresolverr",
        "checked": True,
        "description": "Cloudflare bypass for indexers",
    },
    {
        "name": "Dashy",
        "value": "dashy",
        "checked": True,
        "description": "Dashboard for all services",
    },
    {
        "name": "Hermes-Arr",
        "value": "hermes",
        "checked": False,
        "description": "AI agent (Hermes) that manages the stack, with a restricted Docker proxy",
    },
]

# Hermes-Arr agent
HERMES_NAME = "hermes-arr"  # container name and dedicated system user
HERMES_IMAGE = "nousresearch/hermes-agent:latest"
DOCKER_PROXY_IMAGE = "tecnativa/docker-socket-proxy:latest"
HERMES_DIR = "config/hermes-arr"  # data/ (agent home), skills/, provision/ (secrets)
DEFAULT_PUID = 1000
DEFAULT_PGID = 1000

# Default paths
DEFAULT_INSTALL_PATH = "C:\\Server" if os.name == "nt" else "/opt/server"

# Service port mappings
SERVICE_PORTS = {
    "qbittorrent": 8080,
    "prowlarr": 9696,
    "radarr": 7878,
    "sonarr": 8989,
    "jellyfin": 8096,
    "jellyseerr": 5055,
    "bazarr": 6767,
    "flaresolverr": 8191,
    "dashy": 4000,
}

# Service directory mappings
SERVICE_DIRS = {
    "qbittorrent": "config/qbittorrent",
    "prowlarr": "config/prowlarr",
    "radarr": "config/radarr",
    "sonarr": "config/sonarr",
    "jellyfin": "config/jellyfin",
    "jellyseerr": "config/jellyseerr",
    "bazarr": "config/bazarr",
    "dashy": "config/dashy",
    "hermes": HERMES_DIR,
}
