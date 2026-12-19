"""Reads jumpscare timestamps from whenjumpscare.com.

The site has no public API. Every movie page (``/movie/<tmdb id>``) embeds the
jumpscare list in its Next.js payload; the site's own "Download .SRT" button
builds the warning file from exactly that data in the browser. We read the
same data and build our own, better warning track from it.
"""
from __future__ import annotations

import json
import re
import time

import httpx

from .subtitles import Jumpscare, parse_timecode

BASE = "https://www.whenjumpscare.com"
UA = "plex_scares/1.0 (+https://github.com/AnalogEnby/plex_scares)"

_sitemap_cache: tuple[float, set[int]] | None = None
_page_cache: dict[int, tuple[float, dict]] = {}
SITEMAP_TTL = 6 * 3600
PAGE_TTL = 3600


class NotFound(Exception):
    pass


def _client() -> httpx.Client:
    return httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": UA})


def available_ids(force: bool = False) -> set[int]:
    """TMDB ids of all movies that have a page on whenjumpscare.com (from the sitemap)."""
    global _sitemap_cache
    if not force and _sitemap_cache and time.time() - _sitemap_cache[0] < SITEMAP_TTL:
        return _sitemap_cache[1]
    with _client() as c:
        r = c.get(f"{BASE}/sitemap.xml")
        r.raise_for_status()
    ids = {int(m) for m in re.findall(r"/movie/(\d+)", r.text)}
    _sitemap_cache = (time.time(), ids)
    return ids


def _flight_payload(page: str) -> str:
    chunks = re.findall(r"self\.__next_f\.push\(\[1,(\".*?\")\]\)</script>", page, re.S)
    out = []
    for ch in chunks:
        try:
            out.append(json.loads(ch))
        except json.JSONDecodeError:
            continue
    return "".join(out)


def parse_page(page: str) -> dict:
    payload = _flight_payload(page)
    scares: list[dict] = []
    key = '"jumpscares":'
    idx = payload.find(key + "[")
    if idx >= 0:
        try:
            arr, _ = json.JSONDecoder().raw_decode(payload, idx + len(key))
            scares = [a for a in arr if isinstance(a, dict) and a.get("t") and a.get("timed", True)]
        except json.JSONDecodeError:
            scares = []
    if not scares:
        # Fallback: schema.org ItemList ("Major jumpscare at 01:02:03")
        for sev, t in re.findall(r"(Major|Minor) jumpscare at (\d{1,2}:\d{2}:\d{2})", payload or page):
            scares.append({"t": t, "severity": sev.lower(), "desc": ""})
        # de-duplicate (the list can appear more than once)
        seen = set()
        uniq = []
        for s in scares:
            k = (s["t"], s["severity"])
            if k not in seen:
                seen.add(k)
                uniq.append(s)
        scares = uniq
    title_m = re.search(r"<title>(.*?)</title>", page, re.S)
    title = title_m.group(1).split("|")[0].strip() if title_m else ""
    title = title.replace("&amp;", "&").replace(" Jump Scares", "")
    return {
        "title": title,
        "jumpscares": [
            {"t": s["t"], "severity": s.get("severity", "minor"), "desc": s.get("desc", "")}
            for s in sorted(scares, key=lambda s: parse_timecode(s["t"]))
        ],
    }


def fetch_movie(tmdb_id: int, force: bool = False) -> dict:
    cached = _page_cache.get(tmdb_id)
    if not force and cached and time.time() - cached[0] < PAGE_TTL:
        return cached[1]
    with _client() as c:
        r = c.get(f"{BASE}/movie/{tmdb_id}")
    if r.status_code == 404:
        raise NotFound(f"Kein Eintrag auf whenjumpscare.com für TMDB-ID {tmdb_id}")
    r.raise_for_status()
    data = parse_page(r.text)
    data["url"] = str(r.url)
    data["tmdb_id"] = tmdb_id
    _page_cache[tmdb_id] = (time.time(), data)
    return data


def to_jumpscares(data: dict) -> list[Jumpscare]:
    return [Jumpscare(parse_timecode(s["t"]), s["severity"], s.get("desc", "")) for s in data["jumpscares"]]
