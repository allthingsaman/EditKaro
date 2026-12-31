"""The words of a stream's opening, page by page (1 Jan 2027). They were cut by their letters and shown by a share of the time: "He has no arrows any more / left. Oh no... poor man!": half
a sentence stood with the next one, and the funny word was read before it was said.

`timed` finds when each word, as Claude wrote it down, is said in the recording: the two are laid side by side by their sound (what the model heard is often spelt otherwise, "three hundred"
is written "300"), and a word without a partner stands between its neighbours. `pages` makes the pages: a new one at each sentence, a long sentence in parts of about the same length, no
short word left over alone, and each page begins when its first word is said.
"""
from difflib import SequenceMatcher

ALIKE = 0.6              # from here on two spellings are the same word
PAUSE_S = 0.8            # ... and after a pause this long a new page begins, too: what comes after it is not read before it
LEAST_S = 0.6            # a page nobody can read in time goes together with the next one
SHORT = 4                # a word of so few letters never stands alone


def _same(a, b):
    """How much a written and a heard word sound alike (0 to 1)."""
    from .common import sound_key
    from .funstart import key
    if (k := sound_key(a)) and k == sound_key(b):
        return 1.0
    x, y = key(a), key(b)
    return SequenceMatcher(None, x, y, autojunk=False).ratio() if x and y and min(len(x), len(y)) > 1 else 0.0


def partners(written, heard):
    """{index of a written word: index of the heard one}, in order, the most that sounds alike."""
    n, m = len(written), len(heard)
    like = [[s if (s := _same(w, h)) >= ALIKE else 0.0 for h in heard] for w in written]
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best[i][j] = max(best[i + 1][j], best[i][j + 1], best[i + 1][j + 1] + like[i][j] if like[i][j] else 0.0)
    out, i, j = {}, 0, 0
    while i < n and j < m:
        if like[i][j] and best[i][j] == best[i + 1][j + 1] + like[i][j]:
            out[i] = j
            i, j = i + 1, j + 1
        elif best[i][j] == best[i][j + 1]:
            j += 1
        else:
            i += 1
    return out


def _along(spans, share):
    """The second at a share (0 to 1) of what is said in these spans [(from, to)]."""
    left = share * sum(b - a for a, b in spans)
    for a, b in spans:
        if left <= b - a + 1e-9:
            return a + left
        left -= b - a
    return spans[-1][1]


def timed(text, heard, a=0.0, b=0.0):
    """[(from, to, word)] of a written text over what was heard: [(from, to, word)]. Nothing heard: over a..b, by the length of the words."""
    written = str(text).split()
    if not written:
        return []
    pairs = partners(written, [w for _, _, w in heard]) if heard else {}
    out, k = [None] * len(written), 0
    while k < len(written):
        if k in pairs:
            x, y, _ = heard[pairs[k]]
            out[k] = (x, y, written[k])
            k += 1
            continue
        e = k                                              # (a run of words without a partner: over what was heard between its neighbours)
        while e < len(written) and e not in pairs:
            e += 1
        i, j = pairs[k - 1] + 1 if k else 0, pairs[e] if e < len(written) else len(heard)
        spans = [(x, y) for x, y, _ in heard[i:j] if y > x]
        if not spans:
            spans = [(heard[i - 1][1] if i else heard[0][0] if heard else a, heard[j][0] if j < len(heard) else heard[-1][1] if heard else b)]
        size, done = sum(map(len, written[k:e])), 0
        for q in range(k, e):
            out[q] = (_along(spans, done / size), _along(spans, (done + len(written[q])) / size), written[q])
            done += len(written[q])
        k = e
    return out


def _bare(w):
    return str(w).rstrip('"\'”’)')


def _over(w):
    """Is a sentence over with this word? ("..." is a pause in it)"""
    w = _bare(w)
    return w.endswith(('.', '?', '!', '।')) and not w.endswith('..')


def _parts(ws, most):
    """A sentence [(from, to, word)] in as few pages as it needs, about equally long, best broken after a comma; no short word alone."""
    size = lambda i, j: sum(len(w) for _, _, w in ws[i:j]) + j - i - 1
    n = len(ws)

    def cost(i, j):
        if size(i, j) > most and j - i > 1:
            return None
        lone = j - i == 1 and n > 1 and len(_bare(ws[i][2]).strip('.,?!;:…')) <= 2 * SHORT
        return 1.0 + (1 - min(1.0, size(i, j) / most)) ** 2 + (0.0 if j == n else -0.15 if _bare(ws[j - 1][2]).endswith((',', ';', ':', '..', '…')) else 0.0) + (0.8 if lone else 0.0)
    best = [None] * n + [(0.0, n)]
    for i in range(n - 1, -1, -1):
        best[i] = min(((round(c + best[j][0], 6), j) for j in range(i + 1, n + 1) if (c := cost(i, j)) is not None and best[j]), key=lambda x: (x[0], -x[1]), default=None)
    out, i = [], 0
    while i < n:
        out.append(ws[i:best[i][1]])
        i = best[i][1]
    return out


def pages(ws, most):
    """[(from, to, text)] of the pages, from the words [(from, to, word)]; most: letters on a page."""
    rows, cur = [], []
    for k, w in enumerate(ws):
        cur.append(w)
        nxt = ws[k + 1] if k + 1 < len(ws) else None
        rest = len(_bare(nxt[2]).strip('.,?!;:…')) if nxt and (k + 2 >= len(ws) or _over(nxt[2])) else 99       # (one word that would stand alone after the pause)
        if nxt is None or _over(w[2]) or nxt[0] - w[1] >= PAUSE_S and rest > SHORT:
            rows += _parts(cur, most)
            cur = []
    k = 0
    while k < len(rows) - 1:                                # a page that is gone before it is read
        joined = rows[k] + rows[k + 1]
        if rows[k + 1][0][0] - rows[k][0][0] < LEAST_S and sum(len(w) for _, _, w in joined) + len(joined) - 1 <= most:
            rows[k:k + 2] = [joined]
        else:
            k += 1
    return [(round(r[0][0], 3), round(max(y for _, y, _ in r), 3), ' '.join(w for _, _, w in r)) for r in rows]
