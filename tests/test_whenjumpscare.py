import json

from app import whenjumpscare


def _page(payload: str) -> str:
    return ("<html><head><title>Test Movie (2020) Jump Scares | WhenJumpScare</title></head><body>"
            f"<script>self.__next_f.push([1,{json.dumps(payload)}])</script></body></html>")


def test_parse_flight_payload():
    data = [{"t": "00:10:00", "timed": True, "severity": "major", "desc": "Boo"},
            {"t": "00:04:58", "timed": True, "severity": "minor", "desc": "Noise"}]
    page = _page('39:["$","div",null,{"children":["$","$L65","1",{"jumpscares":' + json.dumps(data) + '}]}]')
    out = whenjumpscare.parse_page(page)
    assert out["title"] == "Test Movie (2020)"
    assert [s["t"] for s in out["jumpscares"]] == ["00:04:58", "00:10:00"]
    js = whenjumpscare.to_jumpscares(out)
    assert js[0].at == 298000 and js[1].severity == "major"


def test_parse_fallback_itemlist():
    page = _page('{"name":"Minor jumpscare at 00:01:02"},{"name":"Major jumpscare at 01:00:00"}')
    out = whenjumpscare.parse_page(page)
    assert out["jumpscares"] == [{"t": "00:01:02", "severity": "minor", "desc": ""},
                                 {"t": "01:00:00", "severity": "major", "desc": ""}]
