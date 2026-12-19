"""SRT parsing/writing, jumpscare countdown generation and merging.

All times are handled in milliseconds (int).
"""
from __future__ import annotations

import html
import math
import re
from dataclasses import dataclass, field

from charset_normalizer import from_bytes


@dataclass
class Cue:
    start: int
    end: int
    text: str


@dataclass
class Jumpscare:
    at: int  # ms
    severity: str = "minor"  # "major" | "minor"
    desc: str = ""


@dataclass
class WarningStyle:
    lead_seconds: int = 5
    template: str = "{SEVERITY} JUMPSCARE IN {n}"
    color_major: str = "#FF2D2D"
    color_minor: str = "#FF2D2D"
    major_only: bool = False
    offset_seconds: float = 0.0
    position_top: bool = False  # put warnings on top of the screen (SRT {\an8} / ASS alignment 8)
    merge_mode: str = "combined"  # "combined" (one cue, no overlaps) | "separate" (overlapping cues)
    gradient: bool = True  # countdown colour fades from color_start (first second) to color_end (last)
    color_start: str = "#FFA03C"
    color_end: str = "#C8102E"
    dialog_alert_seconds: int = 2  # normal subtitles turn color_end this many seconds before a scare
    extra: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- SRT I/O

_TIME_RE = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})"
)


def decode_bytes(data: bytes) -> str:
    for enc in ("utf-8-sig",):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    best = from_bytes(data).best()
    if best is not None:
        return str(best)
    return data.decode("latin-1")


def _ms(h: str, m: str, s: str, frac: str) -> int:
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(frac.ljust(3, "0")[:3])


def parse_srt(text: str) -> list[Cue]:
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    cues: list[Cue] = []
    for block in re.split(r"\n\s*\n", text):
        lines = [ln for ln in block.split("\n")]
        # find timing line
        for i, ln in enumerate(lines):
            m = _TIME_RE.search(ln)
            if m:
                start = _ms(*m.groups()[:4])
                end = _ms(*m.groups()[4:])
                body = "\n".join(lines[i + 1 :]).strip("\n")
                if body.strip() and end > start:
                    cues.append(Cue(start, end, body))
                break
    cues.sort(key=lambda c: (c.start, c.end))
    return cues


def fmt_srt_time(ms: int) -> str:
    ms = max(0, int(ms))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(cues: list[Cue]) -> str:
    out = []
    for i, c in enumerate(cues, 1):
        out.append(f"{i}\n{fmt_srt_time(c.start)} --> {fmt_srt_time(c.end)}\n{c.text}\n")
    return "\n".join(out)


# --------------------------------------------------------------------------- countdown


@dataclass
class CountdownTick:
    start: int
    end: int
    n: int
    severity: str
    target: int


def parse_timecode(t: str) -> int:
    """'HH:MM:SS', 'MM:SS' or with fractions ('00:18:00,500') -> milliseconds."""
    parts = [p or "0" for p in t.strip().replace(",", ".").split(":")]
    while len(parts) < 3:
        parts.insert(0, "0")
    h, m, s = parts[-3:]
    return int(round(((int(h) * 60 + int(m)) * 60 + float(s)) * 1000))


def effective_scares(jumpscares: list[Jumpscare], style: WarningStyle) -> list[Jumpscare]:
    off = int(round(style.offset_seconds * 1000))
    scares = sorted(
        (Jumpscare(j.at + off, j.severity, j.desc) for j in jumpscares
         if not style.major_only or j.severity == "major"),
        key=lambda j: j.at,
    )
    return [j for j in scares if j.at > 0]


def build_countdown(jumpscares: list[Jumpscare], style: WarningStyle) -> list[CountdownTick]:
    """One tick per second before each jumpscare. When warnings of two scares overlap,
    the nearer (next upcoming) jumpscare wins, so the countdown never jumps backwards
    inside one window."""
    lead = max(1, int(style.lead_seconds)) * 1000
    scares = effective_scares(jumpscares, style)
    ticks: list[CountdownTick] = []
    prev_at = -10**12
    for j in scares:
        window_start = max(0, j.at - lead, prev_at)
        t = window_start
        while t < j.at:
            remaining = j.at - t
            n = math.ceil(remaining / 1000)
            # end of this tick = next whole-second boundary relative to the scare
            tick_end = j.at - (n - 1) * 1000
            ticks.append(CountdownTick(t, min(tick_end, j.at), n, j.severity, j.at))
            t = tick_end
        prev_at = j.at
    return ticks


def tick_text(tick: CountdownTick, style: WarningStyle) -> str:
    sev = tick.severity if tick.severity in ("major", "minor") else "minor"
    try:
        return style.template.format(
            n=tick.n,
            severity=sev,
            Severity=sev.capitalize(),
            SEVERITY=sev.upper(),
            bar="●" * tick.n + "○" * max(0, style.lead_seconds - tick.n),
        )
    except (KeyError, IndexError, ValueError):
        return f"{sev.upper()} JUMPSCARE IN {tick.n}"


def _hex(c: str) -> tuple[int, int, int]:
    h = c.lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        h = "FF2D2D"
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def tick_color(tick: CountdownTick, style: WarningStyle) -> str:
    if not style.gradient:
        return style.color_major if tick.severity == "major" else style.color_minor
    lead = max(1, int(style.lead_seconds))
    f = 1.0 if lead == 1 else min(1.0, max(0.0, (lead - tick.n) / (lead - 1)))
    a, b = _hex(style.color_start), _hex(style.color_end)
    return "#" + "".join(f"{round(x + (y - x) * f):02X}" for x, y in zip(a, b))


def _srt_color(text: str, color: str) -> str:
    return f'<font color="{color}">{html.escape(text, quote=False)}</font>'


def warning_cues_srt(jumpscares: list[Jumpscare], style: WarningStyle) -> list[Cue]:
    return [Cue(t.start, t.end, _srt_color(tick_text(t, style), tick_color(t, style)))
            for t in build_countdown(jumpscares, style)]


def alert_windows(jumpscares: list[Jumpscare], style: WarningStyle) -> list[tuple[int, int]]:
    secs = max(0, int(style.dialog_alert_seconds or 0))
    if not secs:
        return []
    wins: list[list[int]] = []
    for j in effective_scares(jumpscares, style):
        a, b = max(0, j.at - secs * 1000), j.at
        if wins and a <= wins[-1][1]:
            wins[-1][1] = max(wins[-1][1], b)
        else:
            wins.append([a, b])
    return [(a, b) for a, b in wins]


def tint_dialogue(dialogue: list[Cue], jumpscares: list[Jumpscare], style: WarningStyle) -> list[Cue]:
    """Splits dialogue cues at the alert windows and colours the parts inside them."""
    wins = alert_windows(jumpscares, style)
    if not wins:
        return list(dialogue)
    out: list[Cue] = []
    for c in dialogue:
        cuts = sorted({c.start, c.end} | {x for w in wins for x in w if c.start < x < c.end})
        for a, b in zip(cuts, cuts[1:]):
            inside = any(wa <= a and b <= wb for wa, wb in wins)
            text = f'<font color="{style.color_end}">{c.text}</font>' if inside else c.text
            out.append(Cue(a, b, text))
    return out


# --------------------------------------------------------------------------- merge


def merge_srt(dialogue: list[Cue], jumpscares: list[Jumpscare], style: WarningStyle) -> str:
    warnings = warning_cues_srt(jumpscares, style)
    dialogue = tint_dialogue(dialogue, jumpscares, style)
    top = "{\\an8}" if style.position_top else ""

    # Warnings at the top only work as their own cues; in one combined cue they would
    # be pulled down to the dialogue whenever both are on screen.
    if style.merge_mode == "separate" or style.position_top:
        cues = list(dialogue) + [Cue(w.start, w.end, top + w.text) for w in warnings]
        cues.sort(key=lambda c: (c.start, c.end))
        return write_srt(cues)

    # combined: cut the timeline at every boundary so no two cues overlap.
    bounds = sorted({c.start for c in dialogue} | {c.end for c in dialogue}
                    | {w.start for w in warnings} | {w.end for w in warnings})
    out: list[Cue] = []
    di = 0
    wi = 0
    active_d: list[Cue] = []
    for a, b in zip(bounds, bounds[1:]):
        # collect cues active in [a, b)
        while di < len(dialogue) and dialogue[di].start <= a:
            active_d.append(dialogue[di])
            di += 1
        active_d = [c for c in active_d if c.end > a]
        while wi < len(warnings) and warnings[wi].end <= a:
            wi += 1
        w = warnings[wi] if wi < len(warnings) and warnings[wi].start <= a < warnings[wi].end else None
        parts = []
        if w is not None:
            parts.append((top if not active_d else "") + w.text)
        parts.extend(c.text for c in active_d)
        if not parts:
            continue
        text = "\n".join(parts)
        if out and out[-1].end == a and out[-1].text == text:
            out[-1].end = b
        else:
            out.append(Cue(a, b, text))
    return write_srt(out)


# --------------------------------------------------------------------------- ASS output


def _ass_time(ms: int) -> str:
    cs = max(0, int(ms)) // 10
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ass_bgr(hex_color: str) -> str:
    r, g, b = _hex(hex_color)
    return f"{b:02X}{g:02X}{r:02X}"


def _ass_color(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        h = "FF2D2D"
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H00{b}{g}{r}".upper()


_TAG_RE = re.compile(r"<[^>]+>")


def _srt_to_ass_text(text: str) -> str:
    t = re.sub(r'<font color="?(#[0-9a-fA-F]{6})"?>', lambda m: "{\\c&H" + _ass_bgr(m.group(1)) + "&}", text)
    t = t.replace("</font>", "{\\c}")
    t = t.replace("<i>", "{\\i1}").replace("</i>", "{\\i0}")
    t = t.replace("<b>", "{\\b1}").replace("</b>", "{\\b0}")
    t = _TAG_RE.sub("", t)
    return html.unescape(t).replace("\n", "\\N")


def merge_ass(dialogue: list[Cue], jumpscares: list[Jumpscare], style: WarningStyle) -> str:
    align = 8 if style.position_top else 2
    header = f"""[Script Info]
; Generated by plex_scares
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,64,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,3,1,2,60,60,50,1
Style: JumpMajor,Arial,72,{_ass_color(style.color_major)},&H000000FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,3.5,1,{align},60,60,{60 if align == 8 else 160},1
Style: JumpMinor,Arial,72,{_ass_color(style.color_minor)},&H000000FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,3.5,1,{align},60,60,{60 if align == 8 else 160},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    dialogue = tint_dialogue(dialogue, jumpscares, style)
    for c in dialogue:
        lines.append(f"Dialogue: 0,{_ass_time(c.start)},{_ass_time(c.end)},Default,,0,0,0,,{_srt_to_ass_text(c.text)}")
    for t in build_countdown(jumpscares, style):
        st = "JumpMajor" if t.severity == "major" else "JumpMinor"
        color = "{\\c&H" + _ass_bgr(tick_color(t, style)) + "&}"
        lines.append(f"Dialogue: 1,{_ass_time(t.start)},{_ass_time(t.end)},{st},,0,0,0,,{color}{tick_text(t, style)}")
    return header + "\n".join(lines) + "\n"
