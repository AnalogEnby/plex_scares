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
    style = WarningStyle(gradient=False, dialog_alert_seconds=0)
    out = merge_srt(parse_srt(DIALOGUE), [Jumpscare(parse_timecode("00:00:10"), "major")], style)
    cues = parse_srt(out)
    assert all(a.end <= b.start for a, b in zip(cues, cues[1:]))
    at9 = next(c for c in cues if c.start <= 9000 < c.end)
    assert '<font color="#FF2D2D">MAJOR JUMPSCARE IN 1</font>' in at9.text
    assert "Did you hear that?" in at9.text
    at10 = next(c for c in cues if c.start <= 10500 < c.end)
    assert at10.text == "Did you hear that?"
    assert any(c.text == "<i>Hello?</i>" for c in cues)


def test_separate_mode_and_top_position():
    style = WarningStyle(position_top=True, dialog_alert_seconds=0)
    out = merge_srt(parse_srt(DIALOGUE), [Jumpscare(10000)], style)
    assert "{\\an8}<font" in out
    assert len(parse_srt(out)) == 2 + 5


def test_template_placeholders():
    style = WarningStyle(template="⚠ {Severity} in {n} {bar}")
    out = merge_srt([], [Jumpscare(10000)], style)
    assert "⚠ Minor in 3 ●●●○○" in out


def test_ass_output():
    out = merge_ass(parse_srt(DIALOGUE), [Jumpscare(10000, "major")], WarningStyle(color_major="#FF0000", gradient=False))
    assert "Style: JumpMajor,Arial,72,&H000000FF" in out
    assert "Dialogue: 1,0:00:05.00,0:00:06.00,JumpMajor,,0,0,0,,{\\c&H0000FF&}MAJOR JUMPSCARE IN 5" in out
    assert "{\\i1}Hello?{\\i0}" in out


def test_gradient_from_orange_to_blood_red():
    style = WarningStyle(color_start="#FFA03C", color_end="#C8102E")
    cues = parse_srt(merge_srt([], [Jumpscare(10000)], style))
    assert '<font color="#FFA03C">' in cues[0].text and "IN 5" in cues[0].text
    assert '<font color="#C8102E">' in cues[-1].text and "IN 1" in cues[-1].text
    assert '<font color="#E45835">' in cues[2].text  # halfway


def test_dialogue_turns_red_two_seconds_before_and_white_after():
    dialogue = parse_srt(DIALOGUE)  # line 8.0s - 11.5s
    cues = parse_srt(merge_srt(dialogue, [Jumpscare(10000)], WarningStyle()))
    at7 = next(c for c in cues if c.start <= 7000 < c.end)
    assert "Did you hear" not in at7.text
    at85 = next(c for c in cues if c.start <= 8500 < c.end)
    assert "Did you hear that?" in at85.text and '#C8102E">Did you hear' in at85.text
    at105 = next(c for c in cues if c.start <= 10500 < c.end)
    assert at105.text == "Did you hear that?"


def test_top_position_keeps_warning_separate_from_dialogue():
    out = merge_srt(parse_srt(DIALOGUE), [Jumpscare(10000)], WarningStyle(position_top=True))
    cues = parse_srt(out)
    warn = [c for c in cues if "JUMPSCARE" in c.text]
    assert len(warn) == 5 and all(c.text.startswith("{\\an8}") for c in warn)
    assert not any("JUMPSCARE" in c.text and "Did you" in c.text for c in cues)


def test_ass_tints_dialogue():
    out = merge_ass(parse_srt(DIALOGUE), [Jumpscare(10000)], WarningStyle())
    assert "Default,,0,0,0,,{\\c&H2E10C8&}Did you hear that?{\\c}" in out


def test_offset_estimation_on_synthetic_onsets():
    import numpy as np

    from app.offset import HOP, estimate_offset
    n = int(900 / HOP)
    rng = np.random.default_rng(0)
    onset = rng.uniform(0, 2, n)
    times = [60, 130, 200, 300, 420, 500, 610, 700, 820]
    for t in times:
        onset[int((t + 23) / HOP)] = 20
    for t in rng.uniform(0, 890, 10):
        onset[int(t / HOP)] = 15
    r = estimate_offset(onset, [Jumpscare(t * 1000, "major") for t in times])
    assert abs(r.offset - 23) <= 0.2 and r.confidence == "high"
