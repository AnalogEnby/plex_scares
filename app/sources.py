"""Where the normal (dialogue) subtitles come from.

* local        – an existing sidecar file next to the movie (e.g. Movie.en.srt)
* embedded     – a text subtitle track inside the video file (extracted with ffmpeg)
* opensubtitles – download from opensubtitles.com (needs a free API key)
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
from pathlib import Path
from typing import Callable

import httpx

from .i18n import AppError, tr
from .subtitles import decode_bytes, parse_srt

# ISO 639-1 -> other spellings that show up in subtitle file names and stream tags
LANG3 = {
    "en": ["eng", "en", "english"], "de": ["ger", "deu", "de", "german", "deutsch"],
    "fr": ["fre", "fra", "fr", "french"], "es": ["spa", "es", "spanish", "espanol"],
    "it": ["ita", "it", "italian"], "nl": ["dut", "nld", "nl", "dutch"],
    "pt": ["por", "pt", "portuguese", "pob", "pt-br"], "pl": ["pol", "pl", "polish"],
    "sv": ["swe", "sv", "swedish"], "da": ["dan", "da", "danish"], "no": ["nor", "nob", "no", "nb", "norwegian"],
    "fi": ["fin", "fi", "finnish"], "cs": ["cze", "ces", "cs", "czech"], "hu": ["hun", "hu", "hungarian"],
    "ro": ["rum", "ron", "ro", "romanian"], "el": ["gre", "ell", "el", "greek"], "tr": ["tur", "tr", "turkish"],
    "ru": ["rus", "ru", "russian"], "uk": ["ukr", "uk", "ukrainian"], "ja": ["jpn", "ja", "japanese"],
    "ko": ["kor", "ko", "korean"], "zh": ["chi", "zho", "zh", "chinese"], "ar": ["ara", "ar", "arabic"],
    "he": ["heb", "he", "hebrew"], "hi": ["hin", "hi", "hindi"],
}

UA = "plex_scares v1.0"
OS_API = "https://api.opensubtitles.com/api/v1"


class SourceError(AppError):
    pass


def lang_tokens(lang: str) -> list[str]:
    return LANG3.get(lang.lower(), [lang.lower()])


# --------------------------------------------------------------------------- local


def find_local(video: Path, lang: str, exclude: set[str]) -> Path | None:
    stem = video.stem
    tokens = lang_tokens(lang)
    candidates: list[tuple[int, Path]] = []
    try:
        entries = list(video.parent.iterdir())
    except OSError:
        return None
    for p in entries:
        name = p.name
        if not name.startswith(stem + ".") or str(p) in exclude:
            continue
        lower = name.lower()
        if lower.endswith(".srt.orig"):
            middle = lower[len(stem) + 1:-len(".srt.orig")]
            prio = 0  # our own backup of the original file: best choice
        elif lower.endswith(".srt"):
            middle = lower[len(stem) + 1:-len(".srt")]
            prio = 1
        else:
            continue
        parts = [x for x in middle.split(".") if x]
        if any(t in parts for t in tokens):
            if "forced" in parts:
                continue  # forced subs only contain a few lines
            candidates.append((prio + (1 if "sdh" in parts or "cc" in parts else 0), p))
    if not candidates:
        return None
    candidates.sort(key=lambda c: c[0])
    return candidates[0][1]


# --------------------------------------------------------------------------- embedded

TEXT_CODECS = {"subrip", "srt", "ass", "ssa", "mov_text", "webvtt", "text"}


def extract_embedded(video: Path, lang: str) -> str | None:
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "s", "-show_entries",
             "stream=index,codec_name:stream_tags=language,title:stream_disposition=forced,hearing_impaired",
             "-of", "json", str(video)],
            capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if probe.returncode != 0:
        return None
    streams = json.loads(probe.stdout or "{}").get("streams", [])
    tokens = lang_tokens(lang)
    best = None
    for s in streams:
        if s.get("codec_name") not in TEXT_CODECS:
            continue
        tags = {k.lower(): v for k, v in (s.get("tags") or {}).items()}
        if tags.get("language", "").lower() not in tokens:
            continue
        disp = s.get("disposition") or {}
        title = tags.get("title", "").lower()
        if disp.get("forced") or "forced" in title:
            continue
        score = 1 if (disp.get("hearing_impaired") or "sdh" in title) else 0
        if best is None or score < best[0]:
            best = (score, s["index"])
    if best is None:
        return None
    try:
        out = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(video), "-map", f"0:{best[1]}", "-f", "srt", "-"],
            capture_output=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0 or not out.stdout:
        return None
    return decode_bytes(out.stdout)


# --------------------------------------------------------------------------- opensubtitles


def opensubtitles_hash(path: Path) -> str | None:
    """The 64-bit hash opensubtitles uses to match exact releases."""
    try:
        size = path.stat().st_size
        if size < 131072:
            return None
        h = size
        with open(path, "rb") as f:
            for offset in (0, size - 65536):
                f.seek(offset)
                buf = f.read(65536)
                for (v,) in struct.iter_unpack("<Q", buf):
                    h = (h + v) & 0xFFFFFFFFFFFFFFFF
        return f"{h:016x}"
    except OSError:
        return None


def download_opensubtitles(video: Path | None, tmdb_id: int | None, imdb_id: str | None,
                           title: str, year: int | None, lang: str, settings: dict,
                           log: Callable[..., None]) -> str | None:
    key = settings.get("opensubtitles_api_key")
    if not key:
        raise SourceError("os.no_key")
    headers = {"Api-Key": key, "User-Agent": UA, "Accept": "application/json"}
    with httpx.Client(timeout=30, follow_redirects=True, headers=headers) as c:
        token = None
        if settings.get("opensubtitles_username") and settings.get("opensubtitles_password"):
            r = c.post(f"{OS_API}/login", json={"username": settings["opensubtitles_username"],
                                                "password": settings["opensubtitles_password"]})
            if r.status_code == 200:
                token = r.json().get("token")
            else:
                log("os.login_failed", status=r.status_code)

        params: dict = {"languages": lang.lower(), "type": "movie", "order_by": "download_count"}
        if tmdb_id:
            params["tmdb_id"] = tmdb_id
        elif imdb_id:
            params["imdb_id"] = imdb_id.lstrip("t")
        else:
            params["query"] = title
            if year:
                params["year"] = year
        mh = opensubtitles_hash(video) if video else None
        if mh:
            params["moviehash"] = mh
        r = c.get(f"{OS_API}/subtitles", params=dict(sorted(params.items())))
        if r.status_code != 200:
            raise SourceError("os.search_failed", status=r.status_code, body=r.text[:200])
        data = r.json().get("data", [])
        if not data:
            return None

        def score(item: dict) -> tuple:
            a = item.get("attributes", {})
            return (
                1 if a.get("moviehash_match") else 0,
                0 if a.get("foreign_parts_only") else 1,
                0 if a.get("machine_translated") or a.get("ai_translated") else 1,
                0 if a.get("hearing_impaired") else 1,
                a.get("download_count", 0),
            )

        data.sort(key=score, reverse=True)
        best = data[0]["attributes"]
        files = best.get("files") or []
        if not files:
            return None
        log("os.picked_exact" if best.get("moviehash_match") else "os.picked",
            name=best.get("release") or files[0].get("file_name"))
        dl_headers = {"Authorization": f"Bearer {token}"} if token else {}
        r = c.post(f"{OS_API}/download", json={"file_id": files[0]["file_id"], "sub_format": "srt"},
                   headers=dl_headers)
        if r.status_code != 200:
            raise SourceError("os.download_refused", status=r.status_code, body=r.text[:200])
        info = r.json()
        if info.get("remaining") is not None:
            log("os.remaining", n=info["remaining"])
        link = info.get("link")
        if not link:
            raise SourceError("os.no_link")
        f = httpx.get(link, timeout=60, follow_redirects=True, headers={"User-Agent": UA})
        f.raise_for_status()
        return decode_bytes(f.content)


def get_dialogue(video: Path, movie: dict, settings: dict, exclude: set[str],
                 log: Callable[..., None]) -> tuple[str, str] | None:
    """Returns (srt_text, source description) or None."""
    lang = settings.get("language", "en")
    lang_ui = settings.get("ui_language", "en")
    order = [s.strip() for s in str(settings.get("subtitle_sources", "")).split(",") if s.strip()]
    errors = []
    for src in order:
        try:
            if src == "local":
                p = find_local(video, lang, exclude)
                if p:
                    text = decode_bytes(p.read_bytes())
                    if parse_srt(text):
                        return text, tr(lang_ui, "src.local", name=p.name)
                log("src.local_none")
            elif src == "embedded":
                log("src.embedded_search")
                text = extract_embedded(video, lang)
                if text and parse_srt(text):
                    return text, tr(lang_ui, "src.embedded")
                log("src.embedded_none")
            elif src == "opensubtitles":
                log("src.os_search")
                text = download_opensubtitles(
                    video if video.exists() else None, movie.get("tmdb_id"), movie.get("imdb_id"),
                    movie.get("title", ""), movie.get("year"), lang, settings, log)
                if text and parse_srt(text):
                    return text, "OpenSubtitles.com"
                log("src.os_none")
        except SourceError as e:
            errors.append(str(e))
            log(e.key, **e.kw)
        except (OSError, httpx.HTTPError) as e:
            errors.append(f"{src}: {e}")
            log("job.error", error=f"{src}: {e}")
    return None


def is_writable_dir(p: Path) -> bool:
    return p.is_dir() and os.access(p, os.W_OK)
