"""Highlight selection and caption timing for osave Clip Studio."""
import math
import re
import textwrap


def suggest_clips(segments, limit=5, min_seconds=20, max_seconds=60):
    """Rank complete speech segments with a transparent, lightweight heuristic."""
    candidates = []
    hooks = re.compile(r"\b(how|why|what|never|mistake|secret|because|first|learn|instead|important|imagine)\b", re.I)
    for i, first in enumerate(segments):
        group = []
        for seg in segments[i:]:
            duration = seg["end"] - first["start"]
            if duration > max_seconds:
                break
            group.append(seg)
            if duration < min_seconds:
                continue
            text = " ".join(s["text"].strip() for s in group).strip()
            words = re.findall(r"\b[\w']+\b", text.lower())
            if len(words) < 12:
                continue
            opening = first["text"].strip()
            score = (
                min(len(hooks.findall(text)), 5) * 1.5
                + (2 if hooks.search(opening) or "?" in opening else 0)
                + (1 if text.endswith((".", "!", "?")) else 0)
                + min(len(set(words)) / len(words), 1)
                - abs(duration - 35) / 20
            )
            candidates.append({"start": round(first["start"], 2), "end": round(seg["end"], 2),
                               "text": text, "score": round(score, 2)})
    chosen = []
    for item in sorted(candidates, key=lambda c: c["score"], reverse=True):
        if any(item["start"] < c["end"] and item["end"] > c["start"] for c in chosen):
            continue
        chosen.append(item)
        if len(chosen) >= limit:
            break
    return chosen


def ass_time(seconds):
    cs = max(0, round(seconds * 100))
    hours, cs = divmod(cs, 360000)
    minutes, cs = divmod(cs, 6000)
    secs, fraction = divmod(cs, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{fraction:02d}"


def make_captions(segments, start, end):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,42,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,45,45,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for seg in segments:
        a, b = max(start, seg["start"]), min(end, seg["end"])
        if b <= a:
            continue
        text = seg["text"].strip().replace("\\", " ").replace("{", "(").replace("}", ")")
        text = " ".join(text.split())
        if not text:
            continue
        text = "\\N".join(textwrap.wrap(text, width=30))
        lines.append(f"Dialogue: 0,{ass_time(a-start)},{ass_time(b-start)},Default,,0,0,0,,{text}\n")
    return "".join(lines)


def valid_interval(start, end, duration):
    return all(math.isfinite(x) for x in (start, end, duration)) and 0 <= start < end <= duration + 0.05 and 1 <= end - start <= 120
