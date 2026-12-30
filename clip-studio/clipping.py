"""Highlight selection and caption timing for osave Clip Studio."""
import math
import re
import textwrap
from collections import Counter


def suggest_clips(segments, limit=5, min_seconds=20, max_seconds=60):
    """Prefer self-contained speech units and topical continuity over scene length."""
    if not segments or limit <= 0:
        return []
    clean = [s for s in segments if s["text"].strip() and s["end"] > s["start"]]
    clean.sort(key=lambda s: s["start"])
    units, pending = [], []
    for i, seg in enumerate(clean):
        pending.append(seg)
        next_start = clean[i+1]["start"] if i+1 < len(clean) else float("inf")
        text = " ".join(s["text"].strip() for s in pending)
        if re.search(r'[.!?]["”’\']?\s*$', text) or next_start - seg["end"] >= 1.2:
            units.append({"start": pending[0]["start"], "end": seg["end"], "text": text})
            pending = []
    if pending:
        units.append({"start": pending[0]["start"], "end": pending[-1]["end"],
                      "text": " ".join(s["text"].strip() for s in pending)})

    stop = set("the a an and or but to of in on at for is are was were it that this i you we they he she my your our so be with as by from have has do does not just like um uh".split())
    hooks = re.compile(r"\b(how|why|what|never|mistake|secret|because|first|learn|instead|important|imagine)\b", re.I)
    dependent = re.compile(r"^(and|but|so|because|then|he|she|they|it|that|those|these|which|also)\b", re.I)
    filler = re.compile(r"\b(um|uh|you know|sort of|kind of)\b", re.I)

    def terms(text):
        return Counter(w for w in re.findall(r"[^\W\d_]+", text.lower()) if len(w) > 2 and w not in stop)

    def similarity(a, b):
        denom = math.sqrt(sum(v*v for v in a.values()) * sum(v*v for v in b.values()))
        return sum(v*b.get(k, 0) for k, v in a.items()) / denom if denom else 0

    candidates = []
    for i, first in enumerate(units):
        group, counts = [], Counter()
        for unit in units[i:]:
            duration = unit["end"] - first["start"]
            if duration > max_seconds:
                break
            # Avoid crossing long silences or unrelated sections of a recording.
            if group and unit["start"] - group[-1]["end"] > 3:
                break
            group.append(unit)
            counts.update(terms(unit["text"]))
            if duration < min_seconds or not re.search(r'[.!?]["”’\']?\s*$', unit["text"]):
                continue
            text = " ".join(s["text"] for s in group)
            words = re.findall(r"\b[\w']+\b", text.lower())
            if len(words) < 12:
                continue
            coherence = sum(similarity(terms(u["text"]), counts) for u in group) / len(group)
            opening = first["text"]
            score = (4 * coherence
                     + (1.5 if hooks.search(opening) else 0)
                     + (1 if "?" in opening else 0)
                     - (2.5 if dependent.search(opening.strip()) else 0)
                     - min(2, len(filler.findall(text)) / 2)
                     - abs(duration - 35) / 30)
            candidates.append({"start": round(first["start"], 2), "end": round(unit["end"], 2),
                               "text": text, "score": round(score, 2),
                               "reason": "Sentence boundary and topical continuity score"})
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


def suggest_montage(segments, duration, max_seconds=60):
    """Join separated speech moments that share words about a topic.

    This is a local text heuristic. It does not analyze visual interest.
    """
    stop = set("the a an and or but to of in on at for is are was were it that this i you we they he she my your our so be with as by from have has do does not just like um uh what why how then there their they about into will would can could".split())
    def words(text):
        return set(w for w in re.findall(r"[^\W\d_]+", text.lower()) if len(w) > 2 and w not in stop)

    clean = sorted((s for s in segments if s["text"].strip() and s["end"] > s["start"]), key=lambda s: s["start"])
    moments, pending = [], []
    for i, seg in enumerate(clean):
        if pending and seg["start"] - pending[-1]["end"] > 2:
            pending = []
        pending.append(seg)
        text = " ".join(s["text"].strip() for s in pending)
        next_start = clean[i+1]["start"] if i+1 < len(clean) else float("inf")
        if re.search(r'[.!?]["”’\']?\s*$', text) or next_start - seg["end"] >= 1.2:
            start, end = pending[0]["start"], seg["end"]
            tokens = words(text)
            if 2 <= end-start <= 25 and len(tokens) >= 3:
                moments.append({"start": round(start, 2), "end": round(end, 2), "text": text, "words": tokens})
            pending = []
        elif seg["end"] - pending[0]["start"] > 25:
            pending = []

    if len(moments) < 2:
        return []
    best, best_score = [], 0
    for seed in moments:
        selected = [seed]
        total = seed["end"] - seed["start"]
        topic = seed["words"]
        matches = []
        for other in moments:
            if other is seed:
                continue
            shared = topic & other["words"]
            # Require two shared content words to reduce unrelated cuts.
            if len(shared) < 2:
                continue
            similarity = len(shared) / math.sqrt(len(topic) * len(other["words"]))
            matches.append((similarity, other))
        for similarity, other in sorted(matches, key=lambda pair: pair[0], reverse=True):
            length = other["end"] - other["start"]
            if total + length > max_seconds or len(selected) >= 5:
                continue
            # Keep cuts distinct and avoid overlapping speech.
            if any(other["start"] < s["end"] + 2 and other["end"] > s["start"] - 2 for s in selected):
                continue
            selected.append(other)
            total += length
        if len(selected) < 2:
            continue
        score = sum(len(topic & s["words"]) / math.sqrt(len(topic) * len(s["words"])) for s in selected[1:])
        if score > best_score:
            best, best_score = selected, score
    return [{k: s[k] for k in ("start", "end", "text")} for s in sorted(best, key=lambda s: s["start"])]


def valid_montage(ranges, duration):
    if not isinstance(ranges, list) or not 2 <= len(ranges) <= 6:
        return False
    try:
        pairs = [(float(r["start"]), float(r["end"])) for r in ranges]
        if not all(valid_interval(a, b, duration) for a, b in pairs):
            return False
        if sum(b-a for a, b in pairs) > 120:
            return False
        ordered = sorted(pairs)
        return all(a >= previous_end for (_, previous_end), (a, _) in zip(ordered, ordered[1:]))
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def visual_moments(cuts, duration, limit=5):
    """Propose separated intervals around detected visual changes."""
    if not math.isfinite(duration) or duration < 4:
        return []
    result = []
    for cut in sorted(set(cuts)):
        if not math.isfinite(cut) or not 0 < cut < duration:
            continue
        start = max(0, cut - 1)
        end = min(duration, cut + 5)
        if end - start < 2 or any(start < m["end"] + 5 and end > m["start"] - 5 for m in result):
            continue
        result.append({"start": round(start, 2), "end": round(end, 2),
                       "text": "Visual change detected; review this scene."})
        if len(result) >= limit:
            break
    return result if len(result) >= 2 else []
