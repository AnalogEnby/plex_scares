"""Second jumpscare source: wheresthejump.com.

Used when whenjumpscare.com has no entry for a movie. The site's robots.txt asks for
20 seconds between requests, so every request goes through one throttle and all
results are cached on disk (``$CONFIG_DIR/wheresthejump.json``).

Each movie page links its IMDb entry and a ready-made SRT whose cues read
"Upcoming jump scare (Minor|Major)" and end exactly on the scare.
"""
from __future__ import annotations

import html
import json
import re
import threading
import time
import unicodedata

import httpx

from . import config
from .i18n import AppError
from .subtitles import Jumpscare, decode_bytes, fmt_srt_time, parse_srt, parse_timecode

BASE = "https://wheresthejump.com"
UA = "plex_scares/1.2 (+https://github.com/AnalogEnby/plex_scares)"
CRAWL_DELAY = 20.0
INDEX_TTL = 24 * 3600
MOVIE_TTL = 7 * 24 * 3600
MISS_TTL = 24 * 3600
DOWN_PAUSE = 10 * 60              # after a failed connection, don't try again for a while

_lock = threading.Lock()          # one request at a time
_last_request = 0.0
_down_until = 0.0
_cache_lock = threading.Lock()
_index_thread: threading.Thread | None = None


class NotFound(AppError):
    pass


# --------------------------------------------------------------------------- cache


def _cache_file():
    return config.CONFIG_DIR / "wheresthejump.json"


def _load() -> dict:
    try:
        return json.loads(_cache_file().read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def _save(data: dict) -> None:
    with _cache_lock:
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        tmp = _cache_file().with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(_cache_file())


# --------------------------------------------------------------------------- http


def _get(path_or_url: str, log=None) -> httpx.Response:
    """One request at a time, at most one every CRAWL_DELAY seconds (robots.txt).
    When the site can't be reached, fail fast for DOWN_PAUSE instead of waiting again."""
    global _last_request, _down_until
    url = path_or_url if path_or_url.startswith("http") else BASE + path_or_url
    if time.time() < _down_until:
        raise httpx.ConnectError("wheresthejump.com was unreachable a moment ago")
    with _lock:
        if time.time() < _down_until:
            raise httpx.ConnectError("wheresthejump.com was unreachable a moment ago")
        wait = _last_request + CRAWL_DELAY - time.time()
        if wait > 0:
            if log:
                log("wtj.wait", seconds=int(wait + 0.99))
            time.sleep(wait)
        try:
            r = httpx.get(url, headers={"User-Agent": UA}, timeout=30, follow_redirects=True)
        except httpx.TransportError:
            _down_until = time.time() + DOWN_PAUSE
            raise
        finally:
            _last_request = time.time()
    if r.status_code in (403, 429) or r.status_code >= 500:
        _down_until = time.time() + DOWN_PAUSE
        r.raise_for_status()
    return r


# --------------------------------------------------------------------------- parsing


def norm(title: str) -> str:
    t = unicodedata.normalize("NFKD", html.unescape(title or "")).encode("ascii", "ignore").decode()
    t = t.lower().replace("&", " and ")
    t = re.sub(r"^(the|a|an)\s+", "", t)
    return re.sub(r"[^a-z0-9]+", "", t)


def slugify(title: str) -> str:
    t = unicodedata.normalize("NFKD", html.unescape(title or "")).encode("ascii", "ignore").decode()
    t = re.sub(r"['’]", "", t.lower())
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def parse_index(page: str) -> list[dict]:
    """Rows of the full movie list: title, year and movie page URL."""
    movies = []
    seen = set()
    for m in re.finditer(r'href="(https?://wheresthejump\.com/jump-scares-in-[^"]+?)/?"[^>]*>(.*?)</a>', page, re.S):
        url = m.group(1).rstrip("/") + "/"
        title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        ym = re.search(r"-(\d{4})/$", url)
        if not title or not ym or url in seen:
            continue
        seen.add(url)
        movies.append({"title": html.unescape(title), "year": int(ym.group(1)) if ym else None, "url": url})
    return movies


def _clean_title(raw: str) -> str:
    t = html.unescape(re.sub(r"<[^>]+>", "", raw)).strip()
    t = re.sub(r"^Jump Scares in\s+", "", t, flags=re.I)
    return re.sub(r"\s*\(\d{4}\)$", "", t)


def parse_movie_page(page: str) -> dict:
    imdb = re.search(r"imdb\.com/title/(tt\d+)", page)
    srt = re.search(r'href="([^"]*/subtitles/[^"]+\.srt)"', page)
    title = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    scares = []
    # Fallback list on the page: "00:18:00 – description", major ones in bold
    # e.g. <p><strong>00:36:56 <span class="spoilerdescription">– A man walks ...</span>
    for m in re.finditer(r"(<(?:strong|b)>)?\s*(\d{1,2}:\d{2}:\d{2})\s*(?:<(?:span|em|i)[^>]*>\s*)*[–—-]\s*(.*?)"
                         r"(?=</span|<span|<br|</p|</li|\n)", page):
        desc = re.sub(r"<[^>]+>", "", m.group(3)).strip()
        scares.append({"t": m.group(2), "severity": "major" if m.group(1) else "minor", "desc": html.unescape(desc)})
    return {
        "imdb": imdb.group(1) if imdb else None,
        "srt_url": html.unescape(srt.group(1)) if srt else None,
        "title": _clean_title(title.group(1)) if title else "",
        "page_scares": scares,
    }


def parse_warning_srt(text: str, descriptions: list[dict] | None = None) -> list[dict]:
    """Cues end on the scare; the text says Minor or Major."""
    out = []
    for c in parse_srt(text):
        low = c.text.lower()
        if "jump" not in low and "scare" not in low:
            continue
        sev = "major" if "major" in low else "minor"
        t = fmt_srt_time(c.end)
        out.append({"t": t, "ms": c.end, "severity": sev, "desc": ""})
    # borrow descriptions from the page list where the times agree
    for s in out:
        for d in descriptions or []:
            if abs(parse_timecode(d["t"]) - s["ms"]) <= 2000:
                s["desc"] = d["desc"]
                break
    return out


# --------------------------------------------------------------------------- lookup


def index(force: bool = False, log=None) -> list[dict]:
    data = _load()
    idx = data.get("index")
    if not force and idx and time.time() - idx.get("fetched", 0) < INDEX_TTL:
        return idx["movies"]
    r = _get("/full-movie-list/", log)
    r.raise_for_status()
    movies = parse_index(r.text)
    data = _load()
    data["index"] = {"fetched": time.time(), "movies": movies}
    _save(data)
    return movies


def cached_index() -> list[dict] | None:
    """The index if we have one; starts a background refresh when it is missing or old."""
    global _index_thread
    idx = _load().get("index")
    fresh = idx and time.time() - idx.get("fetched", 0) < INDEX_TTL
    if not fresh and (_index_thread is None or not _index_thread.is_alive()):
        def run():
            try:
                index(force=True)
            except Exception:  # noqa: BLE001
                pass
        _index_thread = threading.Thread(target=run, daemon=True)
        _index_thread.start()
    return idx["movies"] if idx else None


def available_keys(movies: list[dict] | None) -> set[tuple[str, int | None]]:
    return {(norm(m["title"]), m.get("year")) for m in movies or []}


def has_movie(keys: set, title: str, year: int | None) -> bool:
    n = norm(title)
    return any((n, y) in keys for y in (year, (year or 0) - 1, (year or 0) + 1, None))


def _candidates(title: str, year: int | None, log) -> list[str]:
    """Pages that may belong to the movie, from the site's full movie list.
    A movie that isn't in the list costs no further requests."""
    n = norm(title)
    urls = []
    for m in index(log=log):
        if norm(m["title"]) == n and (not year or not m.get("year") or abs(m["year"] - year) <= 1):
            if m["url"] not in urls:
                urls.append(m["url"])
    if urls and title and year:
        guess = f"{BASE}/jump-scares-in-{slugify(title)}-{year}/"
        if guess in urls:
            urls.remove(guess)
            urls.insert(0, guess)
    return urls[:3]


def fetch_movie(imdb_id: str | None, title: str, year: int | None, force: bool = False, log=None) -> dict:
    key = imdb_id or f"{norm(title)}:{year}"
    data = _load()
    hit = data.get("movies", {}).get(key)
    if hit and not force:
        age = time.time() - hit.get("fetched", 0)
        if hit.get("missing") and age < MISS_TTL:
            raise NotFound("wtj.not_found", title=title)
        if not hit.get("missing") and age < MOVIE_TTL:
            return hit["data"]

    found = None
    for url in _candidates(title, year, log):
        r = _get(url, log)
        if r.status_code == 404:
            continue
        r.raise_for_status()
        info = parse_movie_page(r.text)
        if imdb_id and info["imdb"] and info["imdb"] != imdb_id:
            continue  # same title, different movie
        found = (str(r.url), info)
        break

    data = _load()
    data.setdefault("movies", {})
    if not found:
        data["movies"][key] = {"fetched": time.time(), "missing": True}
        _save(data)
        raise NotFound("wtj.not_found", title=title)

    url, info = found
    scares = []
    if info["srt_url"]:
        r = _get(info["srt_url"], log)
        if r.status_code == 200:
            scares = parse_warning_srt(decode_bytes(r.content), info["page_scares"])
    if not scares:
        scares = info["page_scares"]
    result = {
        "title": info["title"] or title,
        "url": url,
        "source": "wheresthejump",
        "imdb_id": info["imdb"],
        "jumpscares": [{"t": s["t"], "severity": s["severity"], "desc": s.get("desc", "")}
                       for s in sorted(scares, key=lambda s: parse_timecode(s["t"]))],
    }
    data["movies"][key] = {"fetched": time.time(), "data": result}
    _save(data)
    return result


def to_jumpscares(data: dict) -> list[Jumpscare]:
    return [Jumpscare(parse_timecode(s["t"]), s["severity"], s.get("desc", "")) for s in data["jumpscares"]]
