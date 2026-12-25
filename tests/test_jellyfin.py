import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, jellyfin, jobs, main, mediaserver
from app.jellyfin import Jellyfin, JellyfinError, clean_url

ITEM = "8762edcc5601c4ebd05e40bbf4c2d069"
MOVIE = {  # shape taken from a Jellyfin 12.4 server
    "Name": "Night of the Living Dead", "Id": ITEM, "ProductionYear": 1968, "RunTimeTicks": 57_600_000_000,
    "Path": "/media/Night (1968)/Night (1968).mkv", "ProviderIds": {"Imdb": "tt0063350", "Tmdb": "10331"},
    "ImageTags": {"Primary": "6a05"}, "BackdropImageTags": [],
    "MediaSources": [{"Protocol": "File", "Path": "/media/Night (1968)/Night (1968).mkv"}],
}


class FakeJellyfin:
    """Answers httpx.request like a server; ``admin`` decides if items may be refreshed."""

    def __init__(self):
        self.calls = []
        self.admin = True
        self.approved = False

    def __call__(self, method, url, headers=None, params=None, json=None, timeout=None):
        path = httpx.URL(url).path
        self.calls.append((method, path, headers["Authorization"], params, json))
        status, body = self.answer(path, json)
        return httpx.Response(status, json=body, request=httpx.Request(method, url))

    def answer(self, path, body):
        auth = {"AccessToken": "tok", "User": {"Id": "u1", "Name": "sam"}}
        if path == "/Users/AuthenticateByName":
            return (200, auth) if body == {"Username": "sam", "Pw": "pw"} else (401, None)
        if path == "/QuickConnect/Initiate":
            return 200, {"Code": "123456", "Secret": "s3cret", "Authenticated": False}
        if path == "/QuickConnect/Connect":
            return 200, {"Authenticated": self.approved}
        if path == "/Users/AuthenticateWithQuickConnect":
            return 200, auth
        if path in ("/UserViews", "/Library/MediaFolders"):
            return 200, {"Items": [{"Id": "l1", "Name": "Movies", "CollectionType": "movies"},
                                   {"Id": "l2", "Name": "Shows", "CollectionType": "tvshows"},
                                   {"Id": "l3", "Name": "Mixed"}]}
        if path == "/Items":
            return 200, {"Items": [MOVIE]}
        if path.endswith("/Refresh"):
            return (204, None) if self.admin else (403, None)
        return 204, None


@pytest.fixture
def server(monkeypatch, tmp_path):
    fake = FakeJellyfin()
    monkeypatch.setattr(httpx, "request", fake)
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    return fake


def test_clean_url():
    assert clean_url(" host:8096/web/#/home ") == "http://host:8096"
    assert clean_url("https://example.org/jellyfin/web/index.html") == "https://example.org/jellyfin"
    assert clean_url("http://host:8096/") == "http://host:8096"
    assert clean_url("") == ""


def test_library_and_movie(server):
    j = Jellyfin("http://jf", "tok", "u1", "dev")
    assert [s["title"] for s in j.movie_sections()] == ["Movies", "Mixed"]
    m = j.movies("l1")[0]
    assert (m["tmdb_id"], m["imdb_id"], m["year"], m["duration"]) == (10331, "tt0063350", 1968, 5_760_000)
    assert m["files"] == ["/media/Night (1968)/Night (1968).mkv"]
    assert j.valid_image(m["thumb"]) and m["art"] is None
    assert not j.valid_image("/Items/../System/Logs/Images/Primary")
    method, path, auth, params, _ = server.calls[-1]
    assert auth.startswith("MediaBrowser ") and 'Token="tok"' in auth and params["userId"] == "u1"


def test_api_key_has_no_user(server):
    Jellyfin("http://jf", "key").movie_sections()
    assert server.calls[-1][1] == "/Library/MediaFolders" and server.calls[-1][3] == {}


def test_refresh_falls_back_for_normal_users(server):
    j = Jellyfin("http://jf", "tok", "u1")
    j.refresh(ITEM)
    assert server.calls[-1][1] == f"/Items/{ITEM}/Refresh"
    server.admin = False
    j.refresh(ITEM)
    assert server.calls[-1][1] == "/Library/Media/Updated"
    assert server.calls[-1][4]["Updates"][0]["Path"] == MOVIE["Path"]
    with pytest.raises(JellyfinError):
        j.refresh("../System/Shutdown")


def test_password_login_and_logout(server):
    c = TestClient(main.app)
    bad = c.post("/api/jellyfin/login", json={"url": "jf:8096", "username": "sam", "password": "no"})
    assert bad.status_code == 502 and config.load()["media_server"] == "plex"
    assert c.post("/api/jellyfin/login", json={"url": "jf:8096", "username": "sam", "password": "pw"}).json()["user"] == "sam"
    s = c.get("/api/settings").json()
    assert (s["media_server"], s["jellyfin_url"], s["jellyfin_token"]) == ("jellyfin", "http://jf:8096", "********")
    assert "pw" not in json.loads((config.CONFIG_DIR / "settings.json").read_text()).values()
    c.post("/api/jellyfin/logout")
    assert server.calls[-1][1] == "/Sessions/Logout"
    assert config.load()["jellyfin_token"] == ""


def test_quick_connect(server):
    c = TestClient(main.app)
    q = c.post("/api/jellyfin/quickconnect", json={"url": "http://jf"}).json()
    assert q["code"] == "123456" and "s3cret" not in str(q)
    assert c.post(f"/api/jellyfin/quickconnect/{q['id']}").json() == {"status": "pending"}
    server.approved = True
    assert c.post(f"/api/jellyfin/quickconnect/{q['id']}").json()["status"] == "done"
    assert config.load()["jellyfin_token"] == "tok"
    assert c.post(f"/api/jellyfin/quickconnect/{q['id']}").status_code == 410
    # code request and sign-in must come from the same device
    assert len({call[2] for call in server.calls}) == 1


def test_default_server(monkeypatch):
    for k in ("MEDIA_SERVER", "PLEX_TOKEN", "JELLYFIN_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert mediaserver.name(config.defaults()) == "Plex"
    monkeypatch.setenv("JELLYFIN_API_KEY", "k")
    assert mediaserver.name(config.defaults()) == "Jellyfin"
    monkeypatch.setenv("PLEX_TOKEN", "t")
    assert mediaserver.name(config.defaults()) == "Plex"


def test_warnings_from_the_other_server_are_found(monkeypatch, tmp_path):
    from pathlib import Path
    state = {"42": {"path": "/movies/Film 2.0 (2020)/Film 2.0 (2020).en.forced.ass"}}
    video = Path("/movies/Film 2.0 (2020)/Film 2.0 (2020).mkv")
    assert jobs.find_key(state, ITEM, video) == "42"
    assert jobs.find_key(state, "42", None) == "42"
    assert jobs.find_key(state, ITEM, Path("/movies/Film (2020)/Film.mkv")) is None


def test_creating_again_keeps_the_backup(server, tmp_path, monkeypatch):
    folder = tmp_path / "Night (1968)"
    folder.mkdir()
    (folder / "Night (1968).mkv").write_bytes(b"x")
    original = folder / "Night (1968).en.forced.ass"
    original.write_text("mine")
    config.save({"media_server": "jellyfin", "jellyfin_url": "http://jf", "jellyfin_token": "tok",
                 "path_mappings": f"/media={tmp_path}"})
    monkeypatch.setattr(jobs.scaredata, "fetch", lambda *a, **k: {
        "source": "whenjumpscare", "jumpscares": [{"t": "00:01:00", "severity": "major", "desc": "", "timed": True}]})
    for _ in range(2):
        job = jobs._new_job("create", ITEM)
        jobs._run(job, 0.0, None, True, False)
        assert job["status"] == "done", job["error"]
    assert "JUMPSCARE" in original.read_text()
    assert jobs.remove(ITEM)["restored"] and original.read_text() == "mine"
