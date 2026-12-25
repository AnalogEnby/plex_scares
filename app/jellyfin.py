"""Minimal Jellyfin API client with the same interface as ``plex.Plex``.

Only the ``Authorization: MediaBrowser …`` header is used: Jellyfin 12 turned the older ways
(``X-Emby-Token``, ``api_key=``) off by default.
"""
from __future__ import annotations

import os
import re

import httpx

from .i18n import AppError

FIELDS = "Path,ProviderIds,Overview"
IMAGE_PATH = re.compile(r"/Items/[0-9a-fA-F-]{32,36}/Images/(Primary|Backdrop)(\?tag=[0-9a-fA-F]+)?")


class JellyfinError(AppError):
    pass


def clean_url(url: str) -> str:
    """Accepts what people paste from the browser, e.g. ``host:8096/web/#/home``."""
    url = re.sub(r"/web(/.*)?$", "", (url or "").strip()).rstrip("/")
    if url and "://" not in url:
        url = "http://" + url
    return url


def _headers(device_id: str, token: str = "") -> dict:
    version = re.sub(r"[^\w.\-]", "", os.environ.get("APP_VERSION", "dev"))
    parts = {"Client": "Plex Scares", "Device": "Plex Scares", "DeviceId": device_id or "plex-scares",
             "Version": version}
    if token:
        parts["Token"] = re.sub(r'[\s",]', "", token)
    return {"Accept": "application/json",
            "Authorization": "MediaBrowser " + ", ".join(f'{k}="{v}"' for k, v in parts.items())}


def _request(method: str, url: str, headers: dict, **kw) -> httpx.Response:
    try:
        r = httpx.request(method, url, headers=headers, timeout=30, **kw)
    except (httpx.HTTPError, httpx.InvalidURL) as e:
        raise JellyfinError("server.unreachable", server="Jellyfin", error=str(e)) from e
    if r.is_redirect:  # e.g. http -> https; following it would turn a POST into a GET
        raise JellyfinError("jf.redirect", url=r.headers.get("location", ""))
    return r


def _json(r: httpx.Response):
    try:
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        raise JellyfinError("server.unreachable", server="Jellyfin", error=f"HTTP {r.status_code}") from e
    except ValueError as e:
        raise JellyfinError("jf.no_server") from e


# ---------------------------------------------------------------- sign-in
def _auth_result(r: httpx.Response) -> dict:
    data = _json(r)
    user = data.get("User") or {}
    if not data.get("AccessToken") or not user.get("Id"):
        raise JellyfinError("jf.no_server")
    return {"jellyfin_token": data["AccessToken"], "jellyfin_user_id": user["Id"],
            "jellyfin_user_name": user.get("Name") or ""}


def login(url: str, username: str, password: str, device_id: str) -> dict:
    r = _request("POST", url + "/Users/AuthenticateByName", _headers(device_id),
                 json={"Username": username, "Pw": password})
    if r.status_code in (400, 401, 403):
        raise JellyfinError("jf.login_failed")
    return _auth_result(r)


def quick_connect_start(url: str, device_id: str) -> dict:
    """Returns {Code, Secret, …}. The user types the code in at their signed-in Jellyfin app."""
    r = _request("POST", url + "/QuickConnect/Initiate", _headers(device_id))
    if r.status_code == 401:
        raise JellyfinError("jf.quick_disabled")
    data = _json(r)
    if not data.get("Code") or not data.get("Secret"):
        raise JellyfinError("jf.no_server")
    return data


def quick_connect_finish(url: str, secret: str, device_id: str) -> dict | None:
    """None while the code hasn't been approved yet."""
    headers = _headers(device_id)
    r = _request("GET", url + "/QuickConnect/Connect", headers, params={"secret": secret})
    if r.status_code == 404:
        raise JellyfinError("jf.quick_expired")
    if not _json(r).get("Authenticated"):
        return None
    return _auth_result(_request("POST", url + "/Users/AuthenticateWithQuickConnect", headers,
                                 json={"Secret": secret}))


# ---------------------------------------------------------------- library
class Jellyfin:
    name = "Jellyfin"

    def __init__(self, url: str, token: str, user_id: str = "", device_id: str = ""):
        self.url = clean_url(url)
        if not self.url or not token:
            raise JellyfinError("jf.not_configured")
        self.user_id = user_id  # empty with an API key, which belongs to no user
        self.headers = _headers(device_id, token)

    def _call(self, method: str, path: str, **kw) -> httpx.Response:
        r = _request(method, self.url + path, self.headers, **kw)
        if r.status_code == 401:
            raise JellyfinError("jf.unauthorized")
        return r

    def _get(self, path: str, **params) -> dict:
        if self.user_id:
            params["userId"] = self.user_id
        return _json(self._call("GET", path, params=params))

    def movie_sections(self) -> list[dict]:
        data = self._get("/UserViews" if self.user_id else "/Library/MediaFolders")
        # libraries with mixed content have no collection type
        return [{"key": d["Id"], "title": d["Name"]} for d in data.get("Items", [])
                if d.get("CollectionType") in ("movies", "mixed", "unknown", None)]

    @staticmethod
    def _movie(m: dict) -> dict:
        ids = {k.lower(): str(v) for k, v in (m.get("ProviderIds") or {}).items() if v}
        base = f"/Items/{m['Id']}/Images/"
        primary = (m.get("ImageTags") or {}).get("Primary")
        backdrops = m.get("BackdropImageTags") or []
        files = [m.get("Path")]
        files += [s.get("Path") for s in m.get("MediaSources") or [] if s.get("Protocol", "File") == "File"]
        return {
            "rating_key": m["Id"],
            "title": m.get("Name"),
            "year": m.get("ProductionYear"),
            "summary": m.get("Overview", ""),
            "duration": (m.get("RunTimeTicks") or 0) // 10_000 or None,
            "thumb": f"{base}Primary?tag={primary}" if primary else None,
            "art": f"{base}Backdrop?tag={backdrops[0]}" if backdrops else None,
            "tmdb_id": int(ids["tmdb"]) if ids.get("tmdb", "").isdecimal() else None,
            "imdb_id": ids.get("imdb"),
            "files": list(dict.fromkeys(f for f in files if f)),
        }

    def movies(self, section_key: str) -> list[dict]:
        data = self._get("/Items", parentId=section_key, recursive="true", includeItemTypes="Movie",
                         fields=FIELDS, collapseBoxSetItems="false", enableUserData="false")
        return [self._movie(m) for m in data.get("Items", [])]

    def movie(self, item_id: str) -> dict:
        items = self._get("/Items", ids=item_id, fields=FIELDS + ",MediaSources").get("Items", [])
        if not items:
            raise JellyfinError("server.movie_not_found")
        return self._movie(items[0])

    @staticmethod
    def valid_image(path: str) -> bool:
        return bool(IMAGE_PATH.fullmatch(path))

    def image(self, path: str, width: int = 300, height: int = 450) -> tuple[bytes, str]:
        path, _, tag = path.partition("?tag=")
        params = {"fillWidth": width, "fillHeight": height, "quality": 90, **({"tag": tag} if tag else {})}
        r = self._call("GET", path, params=params)
        r.raise_for_status()
        return r.content, r.headers.get("content-type", "image/jpeg")

    def refresh(self, item_id: str) -> None:
        if not re.fullmatch(r"[0-9a-fA-F-]{32,36}", item_id):  # it becomes part of the URL
            raise JellyfinError("server.movie_not_found")
        r = self._call("POST", f"/Items/{item_id}/Refresh",
                       params={"metadataRefreshMode": "Default", "imageRefreshMode": "Default"})
        if r.status_code == 403:
            # Only admins may refresh an item, but every user may report a changed file.
            # Jellyfin then looks at the folder after about a minute.
            updates = [{"Path": f, "UpdateType": "Modified"} for f in self.movie(item_id)["files"][:1]]
            r = self._call("POST", "/Library/Media/Updated", json={"Updates": updates})
        r.raise_for_status()

    def logout(self) -> None:
        if self.user_id:
            self._call("POST", "/Sessions/Logout")
