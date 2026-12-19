from app import wheresthejump as w

PAGE = """<h1 class="entry-title">Jump Scares In [Rec] (2007)</h1>
<p><a href="https://www.imdb.com/title/tt1038988/">IMDb</a></p>
<p>00:18:00 &#8211; A body falls down from the stairwell.<br>
<strong>01:05:51 &#8211; The camera spins around in the attic.</strong><br></p>
<p>Watch with subtitles that warn you about jump scares!
<a href="https://wheresthejump.com/subtitles/Rec-2007.srt">Download</a> the .srt file.</p>"""

SRT = """1
00:17:55,000 --> 00:18:00,000
Upcoming jump scare (Minor)

2
00:01:00,000 --> 00:01:02,000
Some other text

3
01:05:46,500 --> 01:05:51,500
Upcoming jump scare (Major)
"""

INDEX = """<tr><td><a href="https://wheresthejump.com/jump-scares-in-rec-2007/">[Rec]</a></td><td>2007</td></tr>
<tr><td><a href="https://wheresthejump.com/jump-scares-in-the-ring-2002/">The Ring</a></td></tr>"""


def test_parse_movie_page():
    info = w.parse_movie_page(PAGE.replace("&#8211;", "–"))
    assert info["imdb"] == "tt1038988"
    assert info["srt_url"] == "https://wheresthejump.com/subtitles/Rec-2007.srt"
    assert [(s["t"], s["severity"]) for s in info["page_scares"]] == [("00:18:00", "minor"), ("01:05:51", "major")]


def test_parse_warning_srt_uses_cue_end_and_severity():
    info = w.parse_movie_page(PAGE.replace("&#8211;", "–"))
    scares = w.parse_warning_srt(SRT, info["page_scares"])
    assert [(s["t"], s["severity"]) for s in scares] == [("00:18:00,000", "minor"), ("01:05:51,500", "major")]
    assert scares[1]["desc"].startswith("The camera spins")
    js = w.to_jumpscares({"jumpscares": scares})
    assert js[1].at == 3951500 and js[1].severity == "major"


def test_index_and_title_matching():
    movies = w.parse_index(INDEX)
    assert movies[1] == {"title": "The Ring", "year": 2002, "url": "https://wheresthejump.com/jump-scares-in-the-ring-2002/"}
    keys = w.available_keys(movies)
    assert w.has_movie(keys, "Ring", 2002) and w.has_movie(keys, "[REC]", 2008)
    assert not w.has_movie(keys, "The Ring Two", 2005)
    assert w.slugify("Don't Breathe") == "dont-breathe"


def test_movie_not_in_index_needs_no_page_request(monkeypatch, tmp_path):
    monkeypatch.setattr(w, "_cache_file", lambda: tmp_path / "wtj.json")
    monkeypatch.setattr(w, "index", lambda **kw: [
        {"title": "Paddington", "year": 2014, "url": w.BASE + "/jump-scares-in-paddington-2014/"},
        {"title": "Sinister", "year": 2012, "url": w.BASE + "/jump-scares-in-sinister-2012/"}])
    assert w._candidates("Sinister", 2012, None) == [w.BASE + "/jump-scares-in-sinister-2012/"]
    assert w._candidates("Unknown Movie", 2012, None) == []


def test_unreachable_site_fails_fast(monkeypatch):
    import httpx
    import time
    calls = []

    def boom(*a, **kw):
        calls.append(1)
        raise httpx.ConnectError("nope")
    monkeypatch.setattr(w.httpx, "get", boom)
    monkeypatch.setattr(w, "_last_request", 0.0)
    monkeypatch.setattr(w, "_down_until", 0.0)
    for _ in range(3):
        try:
            w._get("/full-movie-list/")
        except httpx.HTTPError:
            pass
    assert len(calls) == 1
    assert w._down_until > time.time()
