from app.config import map_path


def test_map_path():
    s = {"path_mappings": "/data=/x\n/data/movies=/movies"}
    assert map_path("/data/movies/A (2020)/A.mkv", s) == "/movies/A (2020)/A.mkv"
    assert map_path("/other/B.mkv", s) == "/other/B.mkv"
    assert map_path("D:\\Filme\\C.mkv", {"path_mappings": "D:\\Filme=/movies"}) == "/movies/C.mkv"
