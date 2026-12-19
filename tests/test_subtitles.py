from app.subtitles import (Jumpscare, WarningStyle, build_countdown, merge_ass, merge_srt,
                           parse_srt, parse_timecode)

DIALOGUE = """1
00:00:08,000 --> 00:00:11,500
Did you hear that?

2
00:00:20,000 --> 00:00:22,000
<i>Hello?</i>
"""


def test_parse_srt():
    cues = parse_srt("\ufeff" + DIALOGUE.replace("\n", "\r\n"))
    assert [(c.start, c.end) for c in cues] == [(8000, 11500), (20000, 22000)]
    assert cues[1].text == "<i>Hello?</i>"


def test_countdown_counts_down_five_seconds():
    ticks = build_countdown([Jumpscare(10000, "major")], WarningStyle())
    assert [(t.start, t.end, t.n) for t in ticks] == [
        (5000, 6000, 5), (6000, 7000, 4), (7000, 8000, 3), (8000, 9000, 2), (9000, 10000, 1)]


def test_close_scares_do_not_overlap():
    ticks = build_countdown([Jumpscare(10000), Jumpscare(12000, "major")], WarningStyle())
    # first countdown 5..1 then the second only gets its last two seconds
    assert [t.n for t in ticks] == [5, 4, 3, 2, 1, 2, 1]
    assert all(a.end <= b.start for a, b in zip(ticks, ticks[1:]))


def test_offset_and_major_only():
    style = WarningStyle(offset_seconds=2, major_only=True)
    ticks = build_countdown([Jumpscare(10000), Jumpscare(30000, "major")], style)
    assert ticks[0].start == 27000 and ticks[-1].end == 32000


def test_combined_merge_has_no_overlaps_and_red_text():
    out = merge_srt(parse_srt(DIALOGUE), [Jumpscare(parse_timecode("00:00:10"), "major")], WarningStyle())
    cues = parse_srt(out)
    assert all(a.end <= b.start for a, b in zip(cues, cues[1:]))
    at9 = next(c for c in cues if c.start <= 9000 < c.end)
    assert '<font color="#FF2D2D">MAJOR JUMPSCARE IN 1</font>' in at9.text
    assert "Did you hear that?" in at9.text
    at10 = next(c for c in cues if c.start <= 10500 < c.end)
    assert at10.text == "Did you hear that?"
    assert any(c.text == "<i>Hello?</i>" for c in cues)


def test_separate_mode_and_top_position():
    style = WarningStyle(merge_mode="separate", position_top=True)
    out = merge_srt(parse_srt(DIALOGUE), [Jumpscare(10000)], style)
    assert "{\\an8}<font" in out
    assert len(parse_srt(out)) == 2 + 5


def test_template_placeholders():
    style = WarningStyle(template="⚠ {Severity} in {n} {bar}")
    out = merge_srt([], [Jumpscare(10000)], style)
    assert "⚠ Minor in 3 ●●●○○" in out


def test_ass_output():
    out = merge_ass(parse_srt(DIALOGUE), [Jumpscare(10000, "major")], WarningStyle(color_major="#FF0000"))
    assert "Style: JumpMajor,Arial,72,&H000000FF" in out
    assert "Dialogue: 1,0:00:05.00,0:00:06.00,JumpMajor,,0,0,0,,MAJOR JUMPSCARE IN 5" in out
    assert "{\\i1}Hello?{\\i0}" in out
