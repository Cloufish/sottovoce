"""Turns recognised speech into subtitles that are easy to read: at most two
lines and about six seconds, broken where a sentence or a pause ends.

A segment is {"text", "start", "end"} with optional "words", each {"word"}
with optional "start" and "end". The text decides what is shown; the words
only say when. So a word the aligner could not place is never lost.
"""

import bisect
import re
import unicodedata

LINE = 42  # columns; a Chinese or Japanese character takes two
MOST_SECONDS = 6.0
LEAST_SECONDS = 1.0
READING_SPEED = 17  # columns a second
PAUSE = 0.7  # a silence this long always ends a subtitle

_CLOSERS = "\"'”’»«)]"
_ABBREVIATION = re.compile(
    r"(?:\d{1,3}|[^\W\d_]|[IVXLC]+|Dr|Prof|Mr|Mrs|Ms|Mme|Mlle|MM|St|Ste|Nr|Hr|Fr|Frl|Hrsg|bzw|usw|ca|vgl|evtl|"
    r"etc|vs|Sr|Sra|Srta|Ud|Uds|Dott|Sig|ul|prof|dr|np|tzw|tj|św|godz|r|w)\.", re.IGNORECASE)


def width(text: str) -> int:
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1
               for c in text)


def _unspaced(char: str) -> bool:
    """Scripts written without spaces: Thai to Myanmar, Khmer, kana, Han."""
    return "\u0e00" <= char <= "\u109f" or "\u1780" <= char <= "\u17ff" or "\u3040" <= char <= "\u30ff" \
        or "\u3400" <= char <= "\u9fff" or "\uf900" <= char <= "\ufaff" or char >= "\U00020000"


def _tokens(text: str) -> list[list[int]]:
    """[start, end] of the smallest parts that must stay together."""
    parts, previous = [], " "
    for i, char in enumerate(text):
        if char.isspace():
            previous = " "
            continue
        kind = unicodedata.category(char)
        if previous == " ":
            new = True
        elif _unspaced(char):
            new = kind[0] != "M" and unicodedata.category(previous) not in ("Ps", "Pi")
        else:
            new = _unspaced(previous) and (char.isalnum() or kind in ("Ps", "Pi"))
        if new:
            parts.append([i, i + 1])
        else:
            parts[-1][1] = i + 1
        previous = char
    joined, opening = [], False
    for start, end in parts:
        bare = not any(c.isalnum() for c in text[start:end])
        opens = bare and unicodedata.category(text[start]) in ("Ps", "Pi", "Pd")
        if joined and (opening or bare and not opens):
            joined[-1][1] = end
        else:
            joined.append([start, end])
        opening = opens
    return joined


class _Token:
    def __init__(self, text: str, space: bool, start, end):
        self.text, self.space, self.start, self.end = text, space, start, end
        self.width = width(text)


def _timed(segment: dict, earliest: float) -> list[_Token]:
    """The segment's tokens, every one with a time."""
    text = segment.get("text", "").strip()
    known, position = [], 0
    for word in segment.get("words") or []:
        shown = word["word"].strip()
        found = text.find(shown, position) if shown else -1
        if found >= 0:
            position = found + len(shown)
            if word.get("start") is not None and word.get("end") is not None:
                known.append((found, position, word["start"], word["end"]))
    tokens, next_known = [], 0
    for start, end in _tokens(text):
        while next_known < len(known) and known[next_known][1] <= start:
            next_known += 1
        inside, i = [], next_known
        while i < len(known) and known[i][0] < end:
            inside.append(known[i])
            i += 1
        tokens.append(_Token(text[start:end], start > 0 and text[start - 1].isspace(),
                             min(k[2] for k in inside) if inside else None,
                             max(k[3] for k in inside) if inside else None))
    now = max(earliest, segment["start"] if segment.get("start") is not None else earliest)
    i = 0
    while i < len(tokens):
        if tokens[i].start is not None:
            now = tokens[i].start = max(now, tokens[i].start)
            now = tokens[i].end = max(now, tokens[i].end)
            i += 1
            continue
        after = i
        while after < len(tokens) and tokens[after].start is None:
            after += 1
        total = sum(t.width for t in tokens[i:after])
        until = tokens[after].start if after < len(tokens) else segment.get("end")
        # Without anything to go by, assume ordinary reading speed.
        until = max(now, until) if until is not None else now + total / 15
        step = (until - now) / max(total, 1)
        for token in tokens[i:after]:
            token.start, now = now, now + step * token.width
            token.end = now
        i = after
    return tokens


def _break_cost(token: _Token, following: _Token) -> float:
    """How bad it is to end a subtitle after this token."""
    text = token.text.rstrip(_CLOSERS)
    gap = following.start - token.end
    if text.endswith((".", "?", "!", "…", "。", "？", "！", "؟", "।")):
        if not (text.endswith(".") and _ABBREVIATION.fullmatch(text.lstrip("\"'“„«»(["))):
            return 0.0
        return 6.0
    if text.endswith((",", ";", ":", "–", "—", "、", "，", "；", "：", "،", "؛")):
        return 1.5 - min(gap, 0.5)
    return 4.0 - 3 * min(gap, 0.5)


def _two_lines(widths, spaces, costs) -> int | None:
    """Where the second line starts: 0 if one line is enough, None if two
    are not."""
    def across(start, end):
        return sum(widths[start:end]) + sum(spaces[start + 1:end])
    count = len(widths)
    if count == 1 or across(0, count) <= LINE:
        return 0
    best, lowest = None, float("inf")
    for i in range(1, count):
        first, second = across(0, i), across(i, count)
        if first <= LINE and second <= LINE:
            cost = abs(first - second) / LINE * 4 + min(costs[i - 1], 4.0)
            if cost < lowest:
                best, lowest = i, cost
    return best


def _group(tokens: list[_Token]) -> list[tuple[int, int]]:
    """Splits a stretch without pauses where it costs least."""
    count = len(tokens)
    costs = [_break_cost(a, b) for a, b in zip(tokens, tokens[1:])] + [0.0]
    edge = [0]  # columns up to each token, each with the space before it
    for token in tokens:
        edge.append(edge[-1] + token.space + token.width)

    def across(start, end):
        return edge[end] - edge[start] - tokens[start].space

    best, came_from = [0.0] + [float("inf")] * count, [0] * (count + 1)
    for end in range(1, count + 1):
        inside = 0.0
        for start in range(end - 1, -1, -1):
            if start < end - 1 and costs[start] == 0:
                inside += 1.5  # a sentence ends in the middle
            columns, seconds = across(start, end), tokens[end - 1].end - tokens[start].start
            if start < end - 1:
                if columns > 2 * LINE or seconds > MOST_SECONDS:
                    break
                if columns > LINE:  # does it fit in two lines?
                    limit = edge[start] + tokens[start].space + LINE
                    middle = bisect.bisect_right(edge, limit, start + 1, end) - 1
                    if across(middle, end) > LINE:
                        continue
            cost = best[start] + 1 + inside + costs[end - 1]
            cost += max(0.0, 1.2 - seconds) * 1.5 + max(0, 16 - columns) / 8
            if cost < best[end]:
                best[end], came_from[end] = cost, start
    groups, end = [], count
    while end:
        groups.append((came_from[end], end))
        end = came_from[end]
    return groups[::-1]


def _show(tokens: list[_Token]) -> str:
    costs = [_break_cost(a, b) for a, b in zip(tokens, tokens[1:])]
    second = _two_lines([t.width for t in tokens], [t.space for t in tokens], costs)

    def line(part):
        return "".join((" " if t.space and i else "") + t.text for i, t in enumerate(part))
    return f"{line(tokens[:second])}\n{line(tokens[second:])}" if second else line(tokens)


def build(segments) -> list[dict]:
    tokens = []
    for segment in segments:
        new = _timed(segment, tokens[-1].end if tokens else 0.0)
        if new and tokens and not _unspaced(new[0].text[0]):
            new[0].space = True
        tokens += new
    stretches, start = [], 0
    for i in range(1, len(tokens) + 1):
        if i == len(tokens) or tokens[i].start - tokens[i - 1].end >= PAUSE:
            stretches.append(tokens[start:i])
            start = i
    groups = [stretch[a:b] for stretch in stretches for a, b in _group(stretch)]
    cues = []
    for group, following in zip(groups, groups[1:] + [None]):
        begin, spoken = group[0].start, group[-1].end
        # Leave it up long enough to read, if there is a silence to do it in.
        end = max(spoken, begin + max(LEAST_SECONDS, sum(t.space + t.width for t in group) / READING_SPEED))
        if following:
            end = min(end, max(following[0].start, spoken))
        end = min(end, begin + MOST_SECONDS)
        cues.append({"start": begin, "end": end, "text": _show(group)})
    return cues
