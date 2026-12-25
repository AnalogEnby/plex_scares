"""Minimal Plex Media Server API client."""
from __future__ import annotations

import re

import httpx

from .i18n import AppError

HEADERS = {
    "Accept": "application/json",
    "X-Plex-Product": "plex_scares",
    "X-Plex-Client-Identifier": "plex-scares",
}


class PlexError(AppError):
    pass


class Plex:
    name = "Plex"

    def __init__(self, url: str, token: str):
        if not url or not token:
            raise PlexError("plex.not_configured")
        self.url = url.rstrip("/")
        self.token = token

    def _get(self, path: str, **params) -> dict:
        try:
            r = httpx.get(self.url + path, params=params,
                          headers={**HEADERS, "X-Plex-Token": self.token}, timeout=30)
        except httpx.HTTPError as e:
            raise PlexError("server.unreachable", server="Plex", error=str(e)) from e
        if r.status_code == 401:
            raise PlexError("plex.unauthorized")
        r.raise_for_status()
        return r.json().get("MediaContainer", {})

    def movie_sections(self) -> list[dict]:
        mc = self._get("/library/sections")
        return [{"key": d["key"], "title": d["title"]}
                for d in mc.get("Directory", []) if d.get("type") == "movie"]

    @staticmethod
    def _movie(m: dict) -> dict:
        tmdb = imdb = None
        for g in m.get("Guid", []) or []:
            gid = g.get("id", "")
            if gid.startswith("tmdb://"):
                tmdb = int(re.sub(r"\D", "", gid[7:]) or 0) or None
            elif gid.startswith("imdb://"):
                imdb = gid[7:]
        if tmdb is None:  # legacy agent: com.plexapp.agents.themoviedb://12345?lang=en
            m2 = re.search(r"themoviedb://(\d+)", m.get("guid", ""))
            if m2:
                tmdb = int(m2.group(1))
        files = [p.get("file") for media in m.get("Media", []) or [] for p in media.get("Part", []) or []]
        return {
            "rating_key": m.get("ratingKey"),
            "title": m.get("title"),
            "year": m.get("year"),
            "summary": m.get("summary", ""),
            "duration": m.get("duration"),
            "thumb": m.get("thumb"),
            "art": m.get("art"),
            "tmdb_id": tmdb,
            "imdb_id": imdb,
            "files": [f for f in files if f],
        }

    def movies(self, section_key: str) -> list[dict]:
        mc = self._get(f"/library/sections/{section_key}/all", type=1, includeGuids=1)
        return [self._movie(m) for m in mc.get("Metadata", [])]

    def movie(self, rating_key: str) -> dict:
        mc = self._get(f"/library/metadata/{rating_key}", includeGuids=1)
        items = mc.get("Metadata", [])
        if not items:
            raise PlexError("server.movie_not_found")
        return self._movie(items[0])

    @staticmethod
    def valid_image(path: str) -> bool:
        return path.startswith("/library/")

    def image(self, path: str, width: int = 300, height: int = 450) -> tuple[bytes, str]:
        r = httpx.get(self.url + "/photo/:/transcode",
                      params={"url": path, "width": width, "height": height, "minSize": 1,
                              "upscale": 1, "X-Plex-Token": self.token},
                      headers=HEADERS, timeout=30)
        r.raise_for_status()
        return r.content, r.headers.get("content-type", "image/jpeg")

    def refresh(self, rating_key: str) -> None:
        httpx.put(f"{self.url}/library/metadata/{rating_key}/refresh",
                  headers={**HEADERS, "X-Plex-Token": self.token}, timeout=30)
