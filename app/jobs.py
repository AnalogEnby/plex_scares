"""Background jobs that build and store the merged subtitle file."""
from __future__ import annotations

import hashlib
import json
import threading
import time
import traceback
import uuid
from pathlib import Path

from . import config, whenjumpscare
from .plex import Plex
from .sources import get_dialogue, is_writable_dir
from .subtitles import WarningStyle, merge_ass, merge_srt, parse_srt

_jobs: dict[str, dict] = {}
_state_lock = threading.Lock()


def _state_file() -> Path:
    return config.CONFIG_DIR / "state.json"


def load_state() -> dict:
    try:
        return json.loads(_state_file().read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def _save_state(state: dict) -> None:
    config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _state_file().with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2))
    tmp.replace(_state_file())


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def style_from(settings: dict, offset: float = 0.0) -> WarningStyle:
    return WarningStyle(
        lead_seconds=int(settings.get("lead_seconds", 5)),
        template=settings.get("template") or "{SEVERITY} JUMPSCARE IN {n}",
        color_major=settings.get("color_major", "#FF2D2D"),
        color_minor=settings.get("color_minor", "#FF2D2D"),
        major_only=bool(settings.get("major_only")),
        offset_seconds=float(offset or 0),
        position_top=bool(settings.get("position_top")),
        merge_mode=settings.get("merge_mode", "combined"),
        gradient=bool(settings.get("gradient", True)),
        color_start=settings.get("color_start", "#FFA03C"),
        color_end=settings.get("color_end", "#C8102E"),
        dialog_alert_seconds=int(settings.get("dialog_alert_seconds", 2) or 0),
    )


def output_path(video: Path, settings: dict) -> Path:
    ext = ".ass" if settings.get("output_format") == "ass" else ".srt"
    suffix = settings.get("filename_suffix", ".en") or ""
    if suffix and not suffix.startswith("."):
        suffix = "." + suffix
    return video.with_name(video.stem + suffix + ext)


def get_job(job_id: str) -> dict | None:
    return _jobs.get(job_id)


def start(rating_key: str, offset: float = 0.0, tmdb_override: int | None = None,
          warnings_only: bool = False) -> dict:
    job = {"id": uuid.uuid4().hex[:12], "rating_key": rating_key, "status": "running",
           "log": [], "started": time.time(), "result": None, "error": None}
    _jobs[job["id"]] = job
    threading.Thread(target=_run, args=(job, offset, tmdb_override, warnings_only), daemon=True).start()
    return job


def _run(job: dict, offset: float, tmdb_override: int | None, warnings_only: bool) -> None:
    def log(msg: str) -> None:
        job["log"].append({"t": time.time(), "msg": msg})

    try:
        settings = config.load()
        plex = Plex(settings["plex_url"], settings["plex_token"])
        log("Lade Film aus Plex …")
        movie = plex.movie(job["rating_key"])
        if not movie["files"]:
            raise RuntimeError("Plex kennt keine Datei zu diesem Film.")
        video = Path(config.map_path(movie["files"][0], settings))
        if not is_writable_dir(video.parent):
            raise RuntimeError(
                f"Ordner {video.parent} ist im Container nicht erreichbar oder nicht beschreibbar. "
                "Prüfe das Volume und die Pfad-Zuordnung in den Einstellungen.")

        tmdb_id = tmdb_override or movie["tmdb_id"]
        if not tmdb_id:
            raise RuntimeError("Plex liefert keine TMDB-ID für diesen Film. Trage sie manuell ein.")
        log("Lade Jumpscare-Zeiten von whenjumpscare.com …")
        data = whenjumpscare.fetch_movie(int(tmdb_id))
        scares = whenjumpscare.to_jumpscares(data)
        if not scares:
            raise RuntimeError("whenjumpscare.com hat für diesen Film keine Jumpscares mit Zeitstempel.")
        majors = sum(1 for s in scares if s.severity == "major")
        log(f"{len(scares)} Jumpscares gefunden ({majors} heftige, {len(scares) - majors} leichte)")

        out = output_path(video, settings)
        state = load_state()
        _cleanup_previous(state.get(str(job["rating_key"])), out, log)
        own_hashes = {v.get("sha") for v in state.values()}
        backup = None
        if out.exists() and _sha(out) not in own_hashes:
            backup = out.with_name(out.name + ".orig")
            if not backup.exists():
                out.rename(backup)
                log(f"Vorhandene Datei gesichert als {backup.name}")

        dialogue_cues = []
        source = "keine (nur Warnungen)"
        if not warnings_only:
            found = get_dialogue(video, movie, settings, exclude={str(out)}, log=log)
            if not found:
                raise RuntimeError(
                    "Keine passenden Untertitel gefunden. Du kannst die Datei auch nur mit den "
                    "Jumpscare-Warnungen erstellen.")
            text, source = found
            dialogue_cues = parse_srt(text)
            log(f"Untertitel: {source} ({len(dialogue_cues)} Zeilen)")

        style = style_from(settings, offset)
        log("Füge Untertitel und Countdown-Warnungen zusammen …")
        if settings.get("output_format") == "ass":
            content = merge_ass(dialogue_cues, scares, style)
        else:
            content = merge_srt(dialogue_cues, scares, style)
        tmp = out.with_name(out.name + ".part")
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(out)
        log(f"Gespeichert: {out}")

        with _state_lock:
            state = load_state()
            state[str(job["rating_key"])] = {
                "path": str(out), "sha": _sha(out), "created": time.time(),
                "jumpscares": len(scares), "source": source, "offset": offset,
                "backup": str(backup) if backup else None, "title": movie["title"],
            }
            _save_state(state)

        if settings.get("refresh_plex", True):
            try:
                plex.refresh(job["rating_key"])
                log("Plex aktualisiert den Film, die Untertitel erscheinen gleich in Plex")
            except Exception as e:  # noqa: BLE001
                log(f"Plex-Aktualisierung fehlgeschlagen: {e}")
        job["result"] = {"path": str(out), "source": source, "jumpscares": len(scares)}
        job["status"] = "done"
    except Exception as e:  # noqa: BLE001
        job["error"] = str(e)
        job["status"] = "error"
        log(f"Fehler: {e}")
        traceback.print_exc()


def _cleanup_previous(entry: dict | None, new_out: Path, log) -> None:
    """If the file name or format changed since the last run, delete our old file
    (and put back the original it replaced), so Plex doesn't show two tracks."""
    if not entry or entry.get("path") == str(new_out):
        return
    old = Path(entry["path"])
    if old.exists() and _sha(old) == entry.get("sha"):
        old.unlink()
        log(f"Alte Datei entfernt: {old.name}")
    b = entry.get("backup")
    if b and Path(b).exists() and not old.exists():
        Path(b).rename(old)
        log(f"Ursprüngliche Datei wiederhergestellt: {old.name}")


def remove(rating_key: str) -> dict:
    """Deletes our generated file and restores a backed-up original."""
    with _state_lock:
        state = load_state()
        entry = state.pop(str(rating_key), None)
        if not entry:
            return {"removed": False}
        p = Path(entry["path"])
        if p.exists() and _sha(p) == entry.get("sha"):
            p.unlink()
        restored = False
        b = entry.get("backup")
        if b and Path(b).exists() and not p.exists():
            Path(b).rename(p)
            restored = True
        _save_state(state)
    return {"removed": True, "restored": restored}
