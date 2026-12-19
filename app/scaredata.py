"""Picks the jumpscare source for a movie: whenjumpscare.com first, wheresthejump.com as fallback."""
from __future__ import annotations

import httpx

from . import wheresthejump, whenjumpscare
from .i18n import AppError
from .subtitles import Jumpscare

SOURCES = ("whenjumpscare", "wheresthejump")


class NoData(AppError):
    pass


def enabled(settings: dict) -> list[str]:
    order = [s.strip() for s in str(settings.get("jumpscare_sources", "")).split(",") if s.strip()]
    return [s for s in order if s in SOURCES] or list(SOURCES)


def fetch(movie: dict, settings: dict, tmdb_override: int | None = None, log=None) -> dict:
    """Returns {title, url, source, jumpscares: [{t, severity, desc}]}."""
    reasons: list[AppError] = []
    tmdb_id = tmdb_override or movie.get("tmdb_id")
    for src in enabled(settings):
        try:
            if src == "whenjumpscare":
                if not tmdb_id:
                    continue
                if log:
                    log("job.load_scares_from", source="whenjumpscare.com")
                data = dict(whenjumpscare.fetch_movie(int(tmdb_id)))
                data["source"] = "whenjumpscare"
            else:
                if not movie.get("title"):
                    continue
                if log:
                    log("job.load_scares_from", source="wheresthejump.com")
                data = wheresthejump.fetch_movie(movie.get("imdb_id"), movie["title"], movie.get("year"), log=log)
            if data.get("jumpscares"):
                return data
        except AppError as e:
            reasons.append(e)
        except httpx.HTTPError as e:
            reasons.append(AppError("wjs.unreachable" if src == "whenjumpscare" else "wtj.unreachable", error=str(e)))
    if reasons:
        raise reasons[0] if len(reasons) == 1 else NoData("scares.none_anywhere")
    raise NoData("wjs.no_tmdb")


def to_jumpscares(data: dict) -> list[Jumpscare]:
    return wheresthejump.to_jumpscares(data)


def source_name(data: dict) -> str:
    return "wheresthejump.com" if data.get("source") == "wheresthejump" else "whenjumpscare.com"
