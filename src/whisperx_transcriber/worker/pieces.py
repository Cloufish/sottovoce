"""Cuts audio at its pauses into pieces the Cohere model can take.

Cohere places words badly around long silences, so those are left out.
"""

FRAME = 512 / 16000  # seconds; the pause detector judges this much at a time
MOST = 34.0          # the model takes 35 seconds
LEAST = 4.0          # shorter pieces are recognised less well
PAUSE = 1.0
PADDING = 0.25
# Low, because a quiet voice under music matters more than a bit of noise.
STARTS, STAYS = 0.3, 0.15
CLICK = 3            # frames; anything shorter isn't speech
LOOK_BACK = 6.0      # how far before the limit to look for a quiet moment


def _spans(speech) -> list[list[int]]:
    spans, inside = [], False
    for i, likely in enumerate(speech):
        if likely >= (STAYS if inside else STARTS):
            if inside:
                spans[-1][1] = i + 1
            else:
                spans.append([i, i + 1])
            inside = True
        else:
            inside = False
    return [s for s in spans if s[1] - s[0] >= CLICK]


def cut(speech, loudness) -> list[tuple[float, float]]:
    """(start, end) in seconds. `speech` is how likely each frame is to hold
    speech, `loudness` how loud it is."""
    total, pause, padding = len(speech), PAUSE / FRAME, round(PADDING / FRAME)
    joined: list[list[int]] = []
    for start, end in _spans(speech):
        if joined and start - joined[-1][1] <= pause:
            joined[-1][1] = end
        else:
            joined.append([start, end])

    least, most = LEAST / FRAME, int(MOST / FRAME)
    pieces: list[list[int]] = []
    for start, end in joined:
        start, end = max(0, start - padding), min(total, end + padding)
        if pieces:
            last = pieces[-1]
            short = last[1] - last[0] < least or end - start < least
            if short and end - last[0] <= most and start - last[1] <= 3 * pause:
                last[1] = end
                continue
        pieces.append([start, end])

    result, window = [], 6
    for start, end in pieces:
        while end - start > most:
            first = start + most - int(LOOK_BACK / FRAME)
            quietest = min(range(first, start + most - window), key=lambda i: sum(loudness[i:i + window]))
            result.append((start * FRAME, (quietest + window // 2) * FRAME))
            start = quietest + window // 2
        result.append((start * FRAME, end * FRAME))
    return result
