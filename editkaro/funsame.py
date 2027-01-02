"""EK-054, second part: is this line in the library already? Asked before a line is fetched, so the same one never comes twice under two names.

In the first part 45 of 174 new lines were doubles and were put aside by hand ("gajab bejati hai" and "ghazab beizzati hai yaar" are one line). They are
compared as they sound (funstart.key), with the words said in every clip and with its name (some clips were put away by their name alone):

    the same from start to end          "ruko zara sabar karo" = "ruko zara, sabar karo"
    a long piece of the longer one      "tere baap ko mat sikha" in "haan maloom hai, chal, tere baap ko mat sikha"
    a very short line                   only when it is exactly the same: "nahi" is said in half of all lines

    of(words, rows)      the row that says the same, or None
    groups(rows)         the clips that are in the library twice
"""
import functools

from . import funstart as fs

WHOLE, WHOLE_SHORT = 0.86, 0.94      # so much alike from start to end (a line of two or three words: "maza aaya" is not "maza aayega")
INSIDE, LONG = 0.88, 13   # ... or so much of the shorter one is said in the longer one, when it has so many letters (as they sound)
PART, SOME = 0.38, 10     # ... or it is a little shorter than that, and so much of the longer one
SHORT = 6                 # with fewer letters than this only the very same
CLIPS = ('full', 'clip', 'sticker', 'meme')        # (meme: a line that is known and not fetched yet)


@functools.lru_cache(maxsize=20000)
def sound(text):
    """The words of a line as they sound, a word or a whole line that is said again and again once: ("o", "bai", "maro")."""
    ks = [k for k in fs.keys(text)]
    out = [k for n, k in enumerate(ks) if not n or k != ks[n - 1]]
    for size in range(2, len(out) // 2 + 1):                 # ("khopdi tod, khopdi tod")
        n = 0
        while n + 2 * size <= len(out):
            if out[n:n + size] == out[n + size:n + 2 * size]:
                del out[n + size:n + 2 * size]
            else:
                n += 1
    return tuple(out)


def alike(a, b):
    """Two lines: do they say the same?"""
    a, b = sorted((sound(a), sound(b)), key=lambda x: len(''.join(x)))
    s, l = ''.join(a), ''.join(b)
    if not s:
        return False
    if len(s) < SHORT:
        return s == l
    if 2 * len(s) > WHOLE * (len(s) + len(l)) and fs.alike(s, l) >= (WHOLE if len(s) >= LONG else WHOLE_SHORT):
        return True
    share = len(s) / len(l)
    if len(s) < SOME or len(s) < LONG and share < PART or not _near(a, b):
        return False
    return _inside(a, b) >= INSIDE


def _near(a, b):
    """Cheap, before the letters are compared: half of the shorter one's words are somewhere in the longer one."""
    have = set(b)
    return 2 * sum(k in have or any(len(k) > 3 and k[:3] == h[:3] for h in have) for k in a) >= len(a)


def _inside(a, b):
    return fs.heard_in(' '.join(a), [{'w': k, 's': 0.0, 'e': 0.0} for k in b])[0]


def texts(row):
    return [t for t in dict.fromkeys((str(row.get('words') or '').strip(), str(row.get('name') or '').strip())) if t]


def of(words, rows, but=()):
    """The clip of these rows that says the same line (the one that is most like it), or None. but: ids that don't count."""
    got = [r for r in rows if r.get('kind') in CLIPS and r['id'] not in but and any(alike(words, t) for t in texts(r))]
    line = ''.join(sound(words))
    return max(got, key=lambda r: max(fs.alike(line, ''.join(sound(t))) for t in texts(r)), default=None)


def groups(rows):
    """[[row, row ...]]: clips that say the same line, by their words alone (two clips can share a name). For a person to look at, nothing is done with it."""
    left, out = [r for r in rows if r.get('kind') in CLIPS and r.get('words')], []
    while left:
        r = left.pop(0)
        same = [x for x in left if alike(r['words'], x['words'])]
        if same:
            left = [x for x in left if x not in same]
            out.append([r, *same])
    return out


# ---------------------------------------------------------------- the same scene, in another upload?

WIDE, LOOKS, FPS = 480, 6, 4     # pictures so wide; so many of the first clip, each looked for among so many a second of the other
POINTS, FIT = 25, 0.35            # so many details of a picture lie in the same place, and so much of all that were matched
SEEN = 0.6                        # so many of the first clip's pictures are found


def _details(img):
    """The corners of one picture with what is around each (nothing but OpenCV: no model)."""
    import cv2
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return cv2.ORB_create(700, fastThreshold=8).detectAndCompute(g, None)


def _one_place(a, b):
    """Do two pictures show the same thing from the same place, whatever their size, crop or sign? Their details must fit on each other with one move and one size.
    -> how large the first one stands in the second (both so wide: 1 = the same), or 0"""
    import cv2
    import numpy as np
    (ka, da), (kb, db) = a, b
    if da is None or db is None or len(ka) < POINTS or len(kb) < POINTS:
        return 0.0
    pairs = [m for m, *n in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2) if n and m.distance < 0.78 * n[0].distance]
    if len(pairs) < POINTS:
        return 0.0
    move, fits = cv2.estimateAffinePartial2D(np.float32([ka[m.queryIdx].pt for m in pairs]), np.float32([kb[m.trainIdx].pt for m in pairs]), method=cv2.RANSAC, ransacReprojThreshold=5)
    if move is None or fits is None:
        return 0.0
    size = float(np.hypot(move[0, 0], move[1, 0]))
    return size if int(fits.sum()) >= max(POINTS, FIT * len(pairs)) and 0.3 < size < 3.5 else 0.0


def pictures(row, fps):
    """The clip's pictures (its own seconds of the file), so wide that two sizes can be compared."""
    from . import fun
    a = float(row.get('in') or 0.0)
    s = max(0.3, (float(row['out']) - a) if row.get('out') else float(row.get('s') or 3.0))
    w, h = int(row.get('w') or 640), int(row.get('h') or 360)
    big = max(2, round(WIDE * h / max(1, w) / 2) * 2)
    return fun._pictures(row['path'], a, s, WIDE, big, fps=fps)


def same_scene(a, b):
    """Two clips (rows with "path", "s", "w", "h"): is the one the other, out of another upload? 0 to 1: how many pictures of the first were found in the second."""
    return compare(a, b)[0]


def compare(a, b):
    """-> (how many pictures of the first were found in the second, 0 to 1; how large the scene stands in the second's picture: 1 = as in the first, 0.4 = small inside somebody's meme)"""
    import numpy as np
    one, two = pictures(a, FPS), pictures(b, FPS)
    if not len(one) or not len(two):
        return 0.0, 0.0
    some = [_details(one[k]) for k in sorted({int(x) for x in np.linspace(0, len(one) - 1, LOOKS)})]
    there = [_details(x) for x in two]
    sizes = [max((_one_place(x, y) for y in there), default=0.0) for x in some]
    found = [s for s in sizes if s]
    return len(found) / len(some), float(np.median(found)) if found else 0.0
