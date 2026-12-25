"""Picks the media server chosen in the settings: Plex or Jellyfin."""
from __future__ import annotations

from .jellyfin import Jellyfin
from .plex import Plex


def kind(settings: dict) -> str:
    return "jellyfin" if settings.get("media_server") == "jellyfin" else "plex"


def name(settings: dict) -> str:
    return "Jellyfin" if kind(settings) == "jellyfin" else "Plex"


def connect(settings: dict) -> Plex | Jellyfin:
    if kind(settings) == "jellyfin":
        return Jellyfin(settings.get("jellyfin_url", ""), settings.get("jellyfin_token", ""),
                        settings.get("jellyfin_user_id", ""), settings.get("jellyfin_device_id", ""))
    return Plex(settings["plex_url"], settings["plex_token"])
