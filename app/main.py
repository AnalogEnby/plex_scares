from __future__ import annotations

import os
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, jobs, scaredata, wheresthejump, whenjumpscare
from .i18n import AppError, error_text, tr
from .plex import Plex, PlexError
from .sources import is_writable_dir
from .subtitles import merge_srt

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="plex_scares")


def _lang() -> str:
    return config.load().get("ui_language", "en")


def _plex() -> Plex:
    s = config.load()
    try:
        return Plex(s["plex_url"], s["plex_token"])
    except PlexError as e:
        raise HTTPException(400, e.text(_lang())) from e


def _wrap(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except AppError as e:
        raise HTTPException(502, e.text(_lang())) from e
    except httpx.HTTPError as e:
        raise HTTPException(502, tr(_lang(), "net.error", error=str(e))) from e


@app.get("/api/settings")
def get_settings():
    return config.public(config.load())


@app.put("/api/settings")
def put_settings(body: dict):
    return config.public(config.save(body))


@app.post("/api/settings/test")
def test_settings():
    s = config.load()
    lang = s.get("ui_language", "en")
    result = {"plex": None, "whenjumpscare": None, "wheresthejump": None, "opensubtitles": None}
    try:
        secs = Plex(s["plex_url"], s["plex_token"]).movie_sections()
        result["plex"] = {"ok": True, "msg": tr(lang, "plex.sections_found", n=len(secs))}
    except Exception as e:  # noqa: BLE001
        result["plex"] = {"ok": False, "msg": error_text(e, lang)}
    try:
        n = len(whenjumpscare.available_ids(force=True))
        result["whenjumpscare"] = {"ok": True, "msg": tr(lang, "wjs.available", n=n)}
    except Exception as e:  # noqa: BLE001
        result["whenjumpscare"] = {"ok": False, "msg": str(e)}
    if "wheresthejump" in scaredata.enabled(s):
        idx = wheresthejump.cached_index()
        result["wheresthejump"] = ({"ok": True, "msg": tr(lang, "wtj.available", n=len(idx))} if idx
                                   else {"ok": True, "msg": tr(lang, "wtj.pending")})
    else:
        result.pop("wheresthejump")
    if s.get("opensubtitles_api_key"):
        try:
            r = httpx.get("https://api.opensubtitles.com/api/v1/infos/formats",
                          headers={"Api-Key": s["opensubtitles_api_key"], "User-Agent": "plex_scares v1.0"},
                          timeout=20)
            ok = r.status_code == 200
            result["opensubtitles"] = {"ok": ok, "msg": tr(lang, "os.key_ok") if ok else f"HTTP {r.status_code}"}
        except Exception as e:  # noqa: BLE001
            result["opensubtitles"] = {"ok": False, "msg": str(e)}
    else:
        result["opensubtitles"] = {"ok": False, "msg": tr(lang, "os.key_missing")}
    return result


@app.get("/api/libraries")
def libraries():
    return _wrap(_plex().movie_sections)


@app.get("/api/libraries/{key}/movies")
def movies(key: str):
    items = _wrap(_plex().movies, key)
    srcs = scaredata.enabled(config.load())
    avail = wtj = None
    if "whenjumpscare" in srcs:
        try:
            avail = whenjumpscare.available_ids()
        except Exception:  # noqa: BLE001
            avail = None
    if "wheresthejump" in srcs:
        idx = wheresthejump.cached_index()
        wtj = wheresthejump.available_keys(idx) if idx is not None else None
    state = jobs.load_state()
    for m in items:
        known = None
        if avail is not None or wtj is not None:
            known = bool((avail and m["tmdb_id"] in avail)
                         or (wtj and wheresthejump.has_movie(wtj, m["title"], m["year"])))
        m["has_jumpscares"] = known
        m["generated"] = str(m["rating_key"]) in state
    return items


@app.get("/api/movies/{rating_key}")
def movie_detail(rating_key: str, tmdb: int | None = None):
    s = config.load()
    lang = s.get("ui_language", "en")
    m = _wrap(_plex().movie, rating_key)
    m["jumpscare_data"] = None
    m["jumpscare_error"] = None
    try:
        data = scaredata.fetch(m, s, tmdb)
        data["source_name"] = scaredata.source_name(data)
        m["jumpscare_data"] = data
    except AppError as e:
        m["jumpscare_error"] = e.text(lang)
    m["language"] = jobs.movie_language(rating_key, s)
    m["language_mode"] = s.get("language_mode", "fixed")
    if m["files"]:
        local = Path(config.map_path(m["files"][0], s))
        m["local_path"] = str(local)
        m["folder_ok"] = is_writable_dir(local.parent)
        m["output_path"] = str(jobs.output_path(local, {**s, "language": m["language"]}))
    else:
        m["local_path"] = None
        m["folder_ok"] = False
    m["generated"] = jobs.load_state().get(str(rating_key))
    return m


@app.get("/api/thumb")
def thumb(path: str, w: int = 300, h: int = 450):
    if not path.startswith("/library/"):
        raise HTTPException(400, "invalid path")
    try:
        data, ctype = _plex().image(path, w, h)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, str(e)) from e
    return Response(data, media_type=ctype, headers={"Cache-Control": "public, max-age=86400"})


class JobRequest(BaseModel):
    rating_key: str
    offset_seconds: float = 0.0
    tmdb_id: int | None = None
    warnings_only: bool = False
    auto_offset: bool = False
    language: str | None = None
    hint_seconds: float | None = Field(None, ge=-3600, le=3600)  # rough offset typed in by the user


@app.post("/api/jobs")
def create_job(req: JobRequest):
    return jobs.start(req.rating_key, req.offset_seconds, req.tmdb_id, req.warnings_only, req.auto_offset,
                      req.language, req.hint_seconds)


class DetectRequest(BaseModel):
    rating_key: str
    tmdb_id: int | None = None
    hint_seconds: float | None = Field(None, ge=-3600, le=3600)


@app.post("/api/detect-offset")
def detect_offset(req: DetectRequest):
    return jobs.start_detect(req.rating_key, req.tmdb_id, req.hint_seconds)


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    j = jobs.get_job(job_id)
    if not j:
        raise HTTPException(404, tr(_lang(), "job.not_found"))
    return j


@app.delete("/api/movies/{rating_key}/subtitle")
def delete_subtitle(rating_key: str):
    res = jobs.remove(rating_key)
    s = config.load()
    if res.get("removed") and s.get("refresh_plex", True):
        try:
            _plex().refresh(rating_key)
        except Exception:  # noqa: BLE001
            pass
    return res


class PreviewRequest(BaseModel):
    tmdb_id: int
    offset_seconds: float = 0.0


@app.post("/api/preview")
def preview(req: PreviewRequest):
    """Warning track only, for a quick look in the UI."""
    data = _wrap(whenjumpscare.fetch_movie, req.tmdb_id)
    style = jobs.style_from(config.load(), req.offset_seconds)
    return Response(merge_srt([], scaredata.to_jumpscares(data), style), media_type="text/plain")


@app.get("/healthz")
def healthz():
    return {"ok": True, "version": os.environ.get("APP_VERSION", "dev")}


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
