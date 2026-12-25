"""Background jobs that build and store the merged subtitle file."""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
import traceback
import uuid
from pathlib import Path

from . import config, mediaserver, scaredata
from . import offset as offset_mod
from .i18n import AppError, error_text, tr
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


def _movie_stem(subtitle_path: str) -> str:
    """'/m/Film.en.forced.ass' -> '/m/Film', the same as the video path without its extension."""
    return re.sub(r"\.[^./\\]+(\.(forced|sdh))?\.(ass|srt)$", "", subtitle_path)


def state_by_movie(state: dict) -> dict[str, str]:
    return {_movie_stem(e.get("path", "")): k for k, e in state.items()}


def find_key(state: dict, rating_key: str, video: Path | None, by_movie: dict | None = None) -> str | None:
    """State key of a movie. Plex and Jellyfin use different ids for the same file, so a movie
    that got its warnings through the other server is found by its path."""
    if str(rating_key) in state:
        return str(rating_key)
    if video is None:
        return None
    return (state_by_movie(state) if by_movie is None else by_movie).get(str(video.with_suffix("")))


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


def movie_language(rating_key: str, settings: dict, video: Path | None = None) -> str:
    """Per-movie choice (remembered from the last run) or the fixed language."""
    if settings.get("language_mode") == "per_movie":
        state = load_state()
        entry = state.get(find_key(state, rating_key, video) or "") or {}
        if entry.get("language"):
            return entry["language"]
    return (settings.get("language") or "en").strip().lower()


def output_path(video: Path, settings: dict) -> Path:
    ext = ".ass" if settings.get("output_format") == "ass" else ".srt"
    lang = (settings.get("language") or "en").strip().lower()
    flag = (settings.get("subtitle_flag") or "").strip().lower()
    suffix = f".{lang}" + (f".{flag}" if flag in ("forced", "sdh") else "")
    return video.with_name(video.stem + suffix + ext)


def get_job(job_id: str) -> dict | None:
    return _jobs.get(job_id)


def _new_job(kind: str, rating_key: str) -> dict:
    job = {"id": uuid.uuid4().hex[:12], "kind": kind, "rating_key": rating_key, "status": "running",
           "log": [], "started": time.time(), "result": None, "error": None}
    _jobs[job["id"]] = job
    return job


def start(rating_key: str, offset: float = 0.0, tmdb_override: int | None = None,
          warnings_only: bool = False, auto_offset: bool = False, language: str | None = None,
          hint: float | None = None) -> dict:
    job = _new_job("create", rating_key)
    threading.Thread(target=_run, args=(job, offset, tmdb_override, warnings_only, auto_offset, language, hint),
                     daemon=True).start()
    return job


def start_detect(rating_key: str, tmdb_override: int | None = None, hint: float | None = None) -> dict:
    job = _new_job("detect", rating_key)
    threading.Thread(target=_run_detect, args=(job, tmdb_override, hint), daemon=True).start()
    return job


def _logger(job: dict, lang: str):
    def log(key: str, **kw) -> None:
        job["log"].append({"t": time.time(), "msg": tr(lang, key, **kw)})
    return log


def _prepare(job: dict, settings: dict, tmdb_override: int | None, log, need_write: bool = True):
    server = mediaserver.connect(settings)
    log("job.load_movie", server=server.name)
    movie = server.movie(job["rating_key"])
    if not movie["files"]:
        raise AppError("job.no_file", server=server.name)
    video = Path(config.map_path(movie["files"][0], settings))
    folder_ok = is_writable_dir(video.parent) if need_write else video.exists()
    if not folder_ok:
        raise AppError("job.folder", folder=str(video.parent))
    data = scaredata.fetch(movie, settings, tmdb_override, log)
    scares = scaredata.to_jumpscares(data)
    log("job.scares_source", source=scaredata.source_name(data))
    if not scares:
        raise AppError("job.no_scares")
    majors = sum(1 for s in scares if s.severity == "major")
    log("job.scares_found", n=len(scares), major=majors, minor=len(scares) - majors)
    return server, movie, video, scares


def _detect(video: Path, scares, settings: dict, log, hint: float | None = None) -> dict:
    lang = settings.get("ui_language", "en")
    log("off.start")
    r = offset_mod.detect(video, scares, hint=hint)
    log("off.result", offset=f"{r.offset:+.1f}", confidence=tr(lang, f"conf.{r.confidence}"),
        matched=r.matched, total=r.total)
    return {"offset": r.offset, "confidence": r.confidence, "matched": r.matched, "total": r.total,
            "candidates": [{"offset": c.offset, "probability": c.probability, "matched": c.matched}
                           for c in r.candidates]}


def _fail(job: dict, e: Exception, lang: str, log) -> None:
    job["error"] = error_text(e, lang)
    job["status"] = "error"
    log("job.error", error=job["error"])
    if not isinstance(e, AppError):
        traceback.print_exc()


def _run_detect(job: dict, tmdb_override: int | None, hint: float | None = None) -> None:
    settings = config.load()
    lang = settings.get("ui_language", "en")
    log = _logger(job, lang)
    try:
        _, _, video, scares = _prepare(job, settings, tmdb_override, log, need_write=False)
        job["result"] = _detect(video, scares, settings, log, hint)
        job["status"] = "done"
    except Exception as e:  # noqa: BLE001
        _fail(job, e, lang, log)


def _run(job: dict, offset: float, tmdb_override: int | None, warnings_only: bool, auto_offset: bool,
         language: str | None = None, hint: float | None = None) -> None:
    settings = config.load()
    if language:
        settings = {**settings, "language": language.strip().lower()}
    lang = settings.get("ui_language", "en")
    log = _logger(job, lang)
    try:
        server, movie, video, scares = _prepare(job, settings, tmdb_override, log)

        detected = None
        if auto_offset:
            try:
                detected = _detect(video, scares, settings, log, hint)
                if detected["confidence"] in ("high", "medium"):
                    offset = detected["offset"]
                    log("off.used", offset=f"{offset:+.1f}")
                else:
                    log("off.unsure", offset=f"{offset:+.1f}")
            except Exception as e:  # noqa: BLE001
                log("off.failed", error=str(e))

        out = output_path(video, settings)
        state = load_state()
        prev = state.get(find_key(state, job["rating_key"], video) or "")
        _cleanup_previous(prev, out, log)
        own_hashes = {v.get("sha") for v in state.values()}
        backup = None
        if out.exists() and _sha(out) not in own_hashes:
            backup = out.with_name(out.name + ".orig")
            if not backup.exists():
                out.rename(backup)
                log("job.backup", name=backup.name)
        elif prev and prev.get("path") == str(out) and prev.get("backup"):
            backup = Path(prev["backup"])  # created again: still remember the original

        dialogue_cues = []
        source = tr(lang, "src.warnings_only")
        if not warnings_only:
            found = get_dialogue(video, movie, settings, exclude={str(out)}, log=log)
            if not found:
                raise AppError("job.no_subs")
            text, source = found
            dialogue_cues = parse_srt(text)
            log("job.subs", source=source, n=len(dialogue_cues))

        style = style_from(settings, offset)
        log("job.warnings" if warnings_only else "job.merge")
        if settings.get("output_format") == "ass":
            content = merge_ass(dialogue_cues, scares, style)
        else:
            content = merge_srt(dialogue_cues, scares, style)
        tmp = out.with_name(out.name + ".part")
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(out)
        log("job.saved", path=str(out))

        with _state_lock:
            state = load_state()
            state.pop(find_key(state, job["rating_key"], video) or "", None)
            state[str(job["rating_key"])] = {
                "path": str(out), "sha": _sha(out), "created": time.time(),
                "jumpscares": len(scares), "source": source, "offset": offset,
                "warnings_only": warnings_only, "language": settings.get("language", "en"),
                "backup": str(backup) if backup else None, "title": movie["title"],
            }
            _save_state(state)

        if settings.get("refresh_plex", True):
            try:
                server.refresh(job["rating_key"])
                log("job.refresh", server=server.name)
            except Exception as e:  # noqa: BLE001
                log("job.refresh_failed", server=server.name, error=str(e))
        job["result"] = {"path": str(out), "source": source, "jumpscares": len(scares),
                         "offset": offset, "detected": detected, "warnings_only": warnings_only}
        job["status"] = "done"
    except Exception as e:  # noqa: BLE001
        _fail(job, e, lang, log)


def _cleanup_previous(entry: dict | None, new_out: Path, log) -> None:
    """If the file name or format changed since the last run, delete our old file
    (and put back the original it replaced), so the media server doesn't show two tracks."""
    if not entry or entry.get("path") == str(new_out):
        return
    old = Path(entry["path"])
    if old.exists() and _sha(old) == entry.get("sha"):
        old.unlink()
        log("job.old_removed", name=old.name)
    b = entry.get("backup")
    if b and Path(b).exists() and not old.exists():
        Path(b).rename(old)
        log("job.restored", name=old.name)


def remove(rating_key: str, video: Path | None = None) -> dict:
    """Deletes our generated file and restores a backed-up original."""
    with _state_lock:
        state = load_state()
        entry = state.pop(find_key(state, rating_key, video) or "", None)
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
