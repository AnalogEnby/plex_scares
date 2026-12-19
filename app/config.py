"""Settings: defaults from environment variables, changes from the web UI are stored
in ``$CONFIG_DIR/settings.json``."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("CONFIG_DIR", "/config"))
_lock = threading.Lock()

SECRET_KEYS = {"plex_token", "opensubtitles_api_key", "opensubtitles_password"}


def _env_bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def defaults() -> dict:
    return {
        "plex_url": os.environ.get("PLEX_URL", "http://plex:32400"),
        "plex_token": os.environ.get("PLEX_TOKEN", ""),
        # one mapping per line: "<path as Plex sees it>=<path inside this container>"
        "path_mappings": os.environ.get("PATH_MAPPINGS", ""),
        "opensubtitles_api_key": os.environ.get("OPENSUBTITLES_API_KEY", ""),
        "opensubtitles_username": os.environ.get("OPENSUBTITLES_USERNAME", ""),
        "opensubtitles_password": os.environ.get("OPENSUBTITLES_PASSWORD", ""),
        "jumpscare_sources": os.environ.get("JUMPSCARE_SOURCES", "whenjumpscare,wheresthejump"),
        "subtitle_sources": os.environ.get("SUBTITLE_SOURCES", "local,embedded,opensubtitles"),
        "language": os.environ.get("SUBTITLE_LANGUAGE", "en"),
        "language_mode": os.environ.get("LANGUAGE_MODE", "fixed"),  # fixed | per_movie
        "ui_language": os.environ.get("UI_LANGUAGE", "en"),  # en | de
        "output_format": os.environ.get("OUTPUT_FORMAT", "ass"),  # ass | srt
        # Movie.<language>[.<flag>].ass  — flag: "forced", "sdh" or "" (Plex shows it in the track name)
        "subtitle_flag": os.environ.get("SUBTITLE_FLAG", "forced"),
        "auto_offset": _env_bool("AUTO_OFFSET", True),
        "lead_seconds": int(os.environ.get("LEAD_SECONDS", "5")),
        "template": os.environ.get("WARNING_TEMPLATE", "{SEVERITY} JUMPSCARE IN {n}"),
        "color_major": os.environ.get("COLOR_MAJOR", "#FF2D2D"),
        "color_minor": os.environ.get("COLOR_MINOR", "#FF2D2D"),
        "gradient": _env_bool("GRADIENT", True),
        "color_start": os.environ.get("COLOR_START", "#FFA03C"),
        "color_end": os.environ.get("COLOR_END", "#C8102E"),
        "dialog_alert_seconds": int(os.environ.get("DIALOG_ALERT_SECONDS", "2")),
        "major_only": _env_bool("MAJOR_ONLY", False),
        "position_top": _env_bool("POSITION_TOP", False),
        "merge_mode": os.environ.get("MERGE_MODE", "combined"),
        "refresh_plex": _env_bool("REFRESH_PLEX", True),
    }


def load() -> dict:
    data = defaults()
    f = CONFIG_DIR / "settings.json"
    if f.exists():
        try:
            stored = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            stored = {}
        # settings from v1.0/v1.1 stored the whole suffix (".en.sdh")
        old = stored.pop("filename_suffix", None)
        if old is not None and "subtitle_flag" not in stored:
            parts = [x for x in str(old).lower().split(".") if x]
            stored["subtitle_flag"] = next((x for x in parts if x in ("forced", "sdh")), "")
        data.update(stored)
    return data


def save(changes: dict) -> dict:
    with _lock:
        current = {}
        f = CONFIG_DIR / "settings.json"
        if f.exists():
            try:
                current = json.loads(f.read_text())
            except (OSError, json.JSONDecodeError):
                current = {}
        allowed = defaults().keys()
        for k, v in changes.items():
            if k not in allowed:
                continue
            if k in SECRET_KEYS and v == "********":
                continue  # unchanged secret placeholder from the UI
            current[k] = v
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(current, indent=2))
        tmp.replace(f)
    return load()


def public(settings: dict) -> dict:
    out = dict(settings)
    for k in SECRET_KEYS:
        out[k] = "********" if out.get(k) else ""
    return out


def map_path(plex_path: str, settings: dict) -> str:
    best = None
    for line in str(settings.get("path_mappings", "")).replace(";", "\n").splitlines():
        if "=" not in line:
            continue
        src, dst = (p.strip() for p in line.split("=", 1))
        if src and plex_path.startswith(src) and (best is None or len(src) > len(best[0])):
            best = (src, dst)
    if best:
        rest = plex_path[len(best[0]):]
        if "\\" in plex_path:  # Windows Plex paths
            rest = rest.replace("\\", "/")
        return best[1].rstrip("/") + "/" + rest.lstrip("/")
    return plex_path
