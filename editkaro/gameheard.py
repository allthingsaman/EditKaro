"""EK-053: can a viewer HEAR what the joke is about? A game's character says a line, everybody in the room talks over it, and the clip that
answers that line makes no sense: nobody heard it. (His words, 1 January 2027: "the game sound is too low", and "we are also talking over it".)

    python run.py fun <project> --heard        every stop, meme and written joke with a line of the game just before it: how far that line lies
                                               under the room's talk, how long somebody talks over it, and which of them are HARD TO HEAR

`polish --check` says it in a NOTE with the three ways out (its words on screen, lift it, move the joke), the joke judge reads it in its input,
and so can whoever watches the finished video as a stranger (`hard`).

What code knows here, and what it doesn't. A stream has ONE sound: the game, a call and his microphone are mixed (the four streams measured on
1 January 2027 are mono, the two sides the same to the last bit, so they can't be told apart by left and right either). So:
  * that the game speaks, and what, is read from its subtitles on the picture (game/scan.json every 2 s, the finer looks round a reaction);
  * the room is what the transcript has, without the words the recogniser took from the game (a word of the subtitle that is as quiet as the
    game, one he called "not me");
  * how loud the line is can only be measured where nobody in the room talks over it. Covered from its first word to its last: it is taken to be as
    loud as the game's other lines ("about").
A game without subtitles: a quiet voice between the room's words is found by its sound alone, and then it can't be said whether it is the game or
somebody far from his microphone. That is said ("a quiet voice").
Nothing here changes a sound or stops an edit. gamevoice.py lifts the game.
"""
import hashlib
import json
import re
from pathlib import Path

import numpy as np

from .common import fmt_ts, load_json, part_zero, save_json

V = 1
FPS = 50                      # the sound is measured in steps of 20 ms
BEFORE_S = 4.0                # a line that ends this long before a joke is the one it answers
HARD_DB = 9.0                 # further under the room's talk than this the words are lost (films keep 4 to 7; 11 was "too low" to the owner, 1 January 2027)
OVER = 0.5                    # ... and nobody does when the room talks over so much of it
WORD_PAD = 0.08               # the edges of a word are not exact
LOOK_GAP = 2.6                # two looks at the picture this close show one and the same line
NEAR_S = 60.0                 # the room's talk "at that time"
TALKS_S = 3.0                 # a line of the game this near to a stop: the picture is read there, whether one stands at that very moment
LOUD_UNDER, LOUD_S = 11.0, 0.3     # as near to the room's level as this, and as long: somebody in the room, also when the transcript has no word there (a laugh, "haan haan")
SHORT = 0.3                   # so much of a line is heard, or it isn't there
KINDS = ('meme', 'joke', 'freeze', 'black', 'comment', 'emoji')
HEAD = 'HARD TO HEAR'
SENTENCE = re.compile(r'[.!?…,]["\')]?\s*$')


# ---------------------------------------------------------------- what the game says

def _looks(pdir):
    """[(recording second, [the lines the characters say, as they stand on the picture])] from every look there is."""
    from . import gamescan
    scan, out = gamescan.fresh(pdir, 'scan.json'), {}
    if not scan:
        return []
    for t, _, text in scan['shows']:
        out[round(float(t), 2)] = text
    for name in ('near.json', 'near-faces.json'):
        for rows in ((load_json(Path(pdir) / 'game' / name, {}) or {}).get('spans') or {}).values():
            for t, x in rows:
                out[round(float(t), 2)] = x
    rows = [(t, list(zip(x.get('sub') or [], x.get('at') or [None] * 9))) for t, x in sorted(out.items())]
    sure = [b for _, lns in rows for ln, b in lns if b and SENTENCE.search(ln)]

    def spoken(ln, b):
        """A line with the end of a sentence is one; any other only where, and as large as, those stand (a shop's sign, a poster is none)."""
        return bool(SENTENCE.search(ln)) or not b or sum(abs((b[1] + b[3]) - (r[1] + r[3])) <= 0.03 and 0.65 <= (b[3] - b[1]) / max(1e-3, r[3] - r[1]) <= 1.5
                                                         and abs((b[0] + b[2]) - (r[0] + r[2])) <= 0.05 for r in sure) >= 3
    return [(t, [ln for ln, b in lns if spoken(ln, b)]) for t, lns in rows]


def lines(pdir):
    """[(from, to, line)] in recording seconds: what the game's characters say, as its subtitles stand on the picture (its tasks left out)."""
    from . import gamescan
    from .gamecut import alike, screen_lines
    scan = gamescan.fresh(pdir, 'scan.json')
    if not scan:
        return []
    tasks, looks, out = [ln for _, ln in screen_lines(scan['shows'])[1]], _looks(pdir), []
    for k, (t, subs) in enumerate(looks):
        subs = [s for s in subs if not any(alike(s, x) for x in tasks)]
        if not subs:
            continue
        before = min(1.0, (t - looks[k - 1][0]) / 2) if k else 1.0
        after = min(1.0, (looks[k + 1][0] - t) / 2) if k + 1 < len(looks) else 1.0
        said = ' '.join(subs)
        last = out[-1] if out else None
        if last and t - last[3] <= LOOK_GAP and (alike(last[2], said) or any(alike(a, b) for a in last[4] for b in subs)):
            last[1], last[3] = t + after, t
            last[2], last[4] = (said, subs) if len(said) > len(last[2]) else (last[2], last[4])
        else:
            out.append([max(t - before, last[1] if last else 0.0), t + after, said, t, subs])
    return [(round(a, 2), round(b, 2), ln) for a, b, ln, _, _ in out]


def spoken(pdir, timeline):
    """[(from, to, line)] in seconds of the clean video: what the game's characters say in what stays of the recording."""
    from fractions import Fraction
    from .common import rate
    said, fps, out = lines(pdir), rate(timeline['fps']), []
    for it in (timeline['tracks'].get('V1') or []) if said else []:
        if not it.get('rec_range'):
            continue
        t, (a, b) = float(Fraction(it['rec_f']) / fps), map(float, it['rec_range'][:2])
        for x, y, ln in said:
            p, q = max(a, x), min(b, y)
            if q - p < SHORT:
                continue
            if out and out[-1][2] == ln and t + p - a - out[-1][1] < 0.5:         # (a cut inside the line)
                out[-1] = (out[-1][0], round(t + q - a, 2), ln)
            else:
                out.append((round(t + p - a, 2), round(t + q - a, 2), ln))
    return out


def line_ends(pdir, timeline, t, most, said=None):
    """EK-055: the clean second at which the line the game has on the picture at clean second t is gone, or the next one is about to begin; None when none stands there,
    infinity when it stands longer than `most`. said: `lines`, when they are known.
    The picture is read NEAR_FPS times a second there (kept in game/near-stops.json), and only where the game talks at all: a line of it within TALKS_S."""
    from . import gamescan, gameviews
    from .funmend import rec_of
    from .gamecut import alike
    from .gaming import clean_of
    rec, said = rec_of(timeline, t), lines(pdir) if said is None else said
    if rec is None or not any(a - TALKS_S <= rec <= b + TALKS_S for a, b, _ in said):
        return None
    project, scan, spans = load_json(Path(pdir) / 'project.json') or {}, gamescan.fresh(pdir, 'scan.json'), []
    for it in timeline['tracks']['V1']:                     # (the recording's seconds that play from t on, over the joins of the cut)
        if it.get('rec_range'):
            a, b = map(float, it['rec_range'][:2])
            zero = clean_of(timeline, a)
            x, y = max(a, a + t - 0.3 - zero), min(b, a + t + most + 0.3 - zero)
            if y - x > 0.05:
                spans.append((x, y))
    looks = []
    for at, some in ((r[0], r) for r in gameviews.near_words(pdir, project, spans, 'near-stops.json', 0.0)):
        if (c := clean_of(timeline, at)) is not None:
            here = [ln for _, lns in gameviews.story_rows(scan, [some]) for ln, _ in lns]
            looks.append((c, [ln for ln in here if SENTENCE.search(ln) or any(alike(ln, x) for _, _, x in said)]))
    looks.sort(key=lambda x: x[0])
    near = [x for x in looks if x[0] <= t + 0.05]
    now = near[-1][1] if near else []
    if not now or not any(ln for c, lns in near[:-1] for ln in lns):       # (it has to stand there before t, too: a line that only begins is the next one)
        return None
    last = near[-1][0]
    for c, lns in looks:
        if c <= last:
            continue
        new = any(not any(alike(x, y) for x in now) for y in lns)      # (the next one comes, often under the old one that only moves up: this one is said)
        if new or not any(alike(x, y) for x in now for y in lns):
            end = max(t, last) if new else c                # (before the next one begins; else once it is really gone)
            return round(end, 3) if end - t <= most else float('inf')
        last = c
    return float('inf')


def room_words(words, said, loud=None, room_db=None):
    """The words somebody in the room says: [(from, to)]. Left out: "not me" ("caption": false), and a run of words that stands in the game's
    subtitle at that time (the recogniser heard the game; loud(a, b): only when it is as quiet as the game)."""
    from .common import norm_token
    plain = [norm_token(w['w']) for w in words]
    of_line = [None] * len(words)
    for a, b, ln in said:
        have = {norm_token(x) for x in ln.split()} - {''}
        for k, w in enumerate(words):
            if a - 1.0 <= w['s'] <= b + 1.0 and plain[k] in have:
                of_line[k] = True
    out, k = [], 0
    while k < len(words):
        j = k + 1
        while j < len(words) and words[j]['s'] - words[j - 1]['e'] < 0.6:
            j += 1
        hits = [i for i in range(k, j) if of_line[i]]
        runs, i = set(), 0
        while i < len(hits):                                # (the stretch of the run that reads like the subtitle: three of its words and most of it)
            e = i
            while e + 1 < len(hits) and hits[e + 1] - hits[e] <= 2:
                e += 1
            a, b = hits[i], hits[e]
            if e - i + 1 >= 3 and (e - i + 1) / (b - a + 1) >= 0.5:
                db = loud(words[a]['s'], words[b]['e']) if loud else None
                if db is None or room_db is None or db < room_db - 6.0:
                    runs |= set(range(a, b + 1))
            i = e + 1
        out += [(float(words[i]['s']), float(words[i]['e'])) for i in range(k, j) if i not in runs and words[i].get('caption') is not False]
        k = j
    return out


# ---------------------------------------------------------------- how loud

def power(x, sr):
    """The sound's strength in every step of 20 ms (mono or stereo)."""
    x = x if x.ndim == 1 else x.mean(1)
    n = sr // FPS
    return (x[:len(x) // n * n].astype(np.float32).reshape(-1, n) ** 2).mean(1)


def level(pw):
    """How loud somebody speaks in these steps (dB), his pauses and a bang in between left out; None: too short to tell."""
    if pw is None or len(pw) < 8:
        return None
    db = 10 * np.log10(np.asarray(pw, np.float64) + 1e-12)
    top = np.percentile(db, 75)
    keep_ = db[(db > top - 10) & (db < top + 6)]
    return round(float(10 * np.log10(np.mean(10 ** (keep_ / 10)))), 1)


def marks(spans, n, pad=0.0, zero=0.0):
    """True for every step that lies in one of the spans (seconds; `pad` wider)."""
    out = np.zeros(n, bool)
    for a, b in spans:
        i, j = int(np.floor((a - pad - zero) * FPS)), int(np.ceil((b + pad - zero) * FPS))
        out[max(0, i):max(0, j)] = True
    return out


class Ear:
    """The sound of one project as the edit plays it, in recording seconds."""

    def __init__(self, pdir, recorded=False):
        import soundfile as sf
        from .voice import sound_of
        self.pdir = Path(pdir)
        self.project = load_json(self.pdir / 'project.json', {}) or {}
        x, sr = sf.read(str(self.pdir / 'audio16k.wav'), dtype='float32')
        self.pw = power(x, sr)                              # (as it was recorded)
        for s in self.project.get('sources') or []:         # (the microphone on a track of its own: audio16k.wav is that alone, the video plays the first track, with the game)
            if s.get('mic_track'):
                i, got = int(round(float(s.get('offset', 0.0)) * FPS)), power(self.mix(s, 0.0, float(s['duration'])), 16000)
                self.pw[i:i + len(got)] = got[:max(0, len(self.pw) - i)]
        self.n, self.said = len(self.pw), lines(self.pdir)
        self.played = {}                                    # a part's other sound: the lifted game, the cleaned voice
        for k, s in enumerate(self.project.get('sources') or []):
            f = None if recorded else sound_of(self.pdir, {'path': s['path'], 'sound': s.get('sound')})
            if f and str(f) not in (str(s['path']), str(s.get('sound'))):
                self.played[k] = f
        words = load_json(self.pdir / 'transcript' / 'words.json') or []
        first = level(self.recorded([(w['s'], w['e']) for w in words]))
        self.words = room_words(words, self.said, lambda a, b: level(self.pw[int(a * FPS):int(b * FPS)]), first)
        self.room_db = level(self.recorded(self.words)) if self.words else first
        self._usual, self.loud = False, np.zeros(self.n, bool)
        before, self.played = self.played, {}
        usual, self.played = self.usual(), before           # (the game as it was recorded)
        if usual is not None and usual < self.room_db - LOUD_UNDER - 3:       # a game this quiet: what is as loud as the room is somebody in it, written down or not
            over = 10 * np.log10(np.convolve(self.pw, np.ones(5) / 5, 'same') + 1e-12) > self.room_db - LOUD_UNDER
            edges = np.flatnonzero(np.diff(np.concatenate([[0], over.astype(np.int8), [0]])))
            for a, b in zip(edges[::2], edges[1::2]):
                self.loud[a:b] = b - a >= LOUD_S * FPS       # (a bang is short, and the game's)
        self._usual = False

    def mix(self, s, a, b):
        """The sound the video plays of one source, 16 kHz, one channel, from a to b seconds after its start."""
        from .gamevoice import _pcm
        return np.concatenate([x.mean(1) for x in _pcm(s['path'], float(s.get('in', 0.0)) + a, b - a, 16000)] or [np.zeros(0, np.float32)])

    def heard(self, a, b):
        """(the recorded sound between two recording seconds, its samples a second)"""
        import soundfile as sf
        for s in self.project.get('sources') or []:
            o = float(s.get('offset', 0.0))
            if s.get('mic_track') and o <= a < o + float(s['duration']):
                return self.mix(s, a - o, min(b - o, float(s['duration']))), 16000
        with sf.SoundFile(str(self.pdir / 'audio16k.wav')) as h:
            h.seek(min(h.frames, int(a * h.samplerate)))
            return h.read(int((b - a) * h.samplerate), dtype='float32'), h.samplerate

    def recorded(self, spans):
        return self.pw[marks(spans, self.n)]

    def steps(self, a, b):
        """(the strength of every step between a and b as it is played, which of them nobody in the room talks over)."""
        import soundfile as sf
        i, j = max(0, int(round(a * FPS))), min(self.n, int(round(b * FPS)))
        pw = self.pw[i:j].copy()
        for k, f in self.played.items():
            s = self.project['sources'][k]
            o, e = float(s.get('offset', 0.0)), float(s.get('offset', 0.0)) + float(s['duration'])
            p, q = max(a, o), min(b, e)
            if q - p < 2 / FPS:
                continue
            with sf.SoundFile(str(f)) as h:
                sr, at = h.samplerate, int(round((round(p * FPS) / FPS - part_zero(s)) * h.samplerate))
                if at >= h.frames:
                    continue
                h.seek(max(0, at))
                got = power(h.read(int((q - p) * sr), dtype='float32', always_2d=True), sr)
            z = int(round(p * FPS)) - i
            pw[z:z + len(got)] = got[:max(0, len(pw) - z)]
        near = marks([w for w in self.words if w[1] > a - 1 and w[0] < b + 1], j - i, WORD_PAD, i / FPS)
        return pw, ~(near | self.loud[i:j])

    def room_at(self, t):
        """How loud the room talks around the recording second t."""
        got = level(self.recorded([w for w in self.words if t - NEAR_S < w[0] < t + NEAR_S]))
        return self.room_db if got is None else got

    def usual(self):
        """How loud the game's lines are in this video where they can be measured (the middle one), or None."""
        if self._usual is False:
            got = [db for a, b, _ in self.said[:400] for pw, free in [self.steps(a, b)] if free.sum() >= 25 and (db := level(pw[free])) is not None]
            self._usual = float(np.median(got)) if got else None
        return self._usual

    def line(self, a, b, text):
        """One line of the game: {'under': dB under the room's talk, 'about': not measured itself, 'over_s', 'share', 'hard'}"""
        pw, free = self.steps(a, b)
        room, db, about = self.room_at((a + b) / 2), level(pw[free]) if free.sum() >= 10 else None, False
        if db is None or free.sum() < 0.5 * len(free):       # (covered for the most part: what is left may be only the pause after it)
            db, about = max([v for v in (db, self.usual()) if v is not None], default=None), True
        n = len(pw)
        over = float((marks([w for w in self.words if w[1] > a and w[0] < b], n, 0.0, a) | self.loud[int(round(a * FPS)):][:n]).sum()) / FPS
        under = None if db is None or room is None else round(room - db, 1)
        share = over / max(0.1, b - a)
        return {'line': text, 'a': round(a, 2), 'b': round(b, 2), 'under': under, 'about': about, 'over_s': round(over, 1), 'share': round(share, 2),
                'hard': bool(share >= OVER or under is not None and under > HARD_DB)}


def quiet_voices(ear, a, b):
    """A game without subtitles: [(from, to)] where somebody speaks quietly between the room's words (the game, or somebody far away)."""
    from .gamevoice import speech
    pw, free = ear.steps(a, b)
    if free.sum() < SHORT * FPS:
        return []
    heard = speech(*ear.heard(a, b))[:len(free)]
    on, out = heard & free[:len(heard)], []
    edges = np.flatnonzero(np.diff(np.concatenate([[0], on.astype(int), [0]])))
    for i, j in zip(edges[::2], edges[1::2]):
        if out and i / FPS + a - out[-1][1] < 0.5:
            out[-1] = (out[-1][0], a + j / FPS)
        else:
            out.append((a + i / FPS, a + j / FPS))
    return [(p, q) for p, q in out if q - p >= SHORT]


# ---------------------------------------------------------------- the things that were added

def before(timeline, t):
    """[(from, to)] in recording seconds: what runs in the clean video just before its second t, the last piece first."""
    from fractions import Fraction
    from .common import rate
    fps, out = rate(timeline['fps']), []
    for it in reversed(timeline['tracks']['V1']):
        a = float(Fraction(it['rec_f']) / fps)
        b = a + float(Fraction(it['len_f']) / fps)
        if a >= t - 1e-3 or not it.get('rec_range'):
            continue
        if b <= t - BEFORE_S:
            break
        r = float(it['rec_range'][0])
        out.append((r, r + min(b, t) - a, min(b, t)))       # (it ends at this clean second)
    return out


def _same_words(text, entry):
    """Does the entry's own text (why, what happens, the joke) speak of this line?"""
    from .gamescan import plain
    mine = {w for w in plain(text).split() if len(w) > 2}
    have = set(plain(' '.join(str(entry.get(k) or '') for k in ('why', 'happens', 'text'))).split())
    return len(mine) >= 2 and len(mine & have) >= max(2, 0.6 * len(mine))


def shown(timeline_or_jobs, text):
    """Are the line's words on screen already (a "words" entry with its own text, EK-053)?"""
    from .gamecut import alike
    return any(j.get('kind') == 'words' and j.get('text') and alike(j['text'], text) for j in timeline_or_jobs or [])


def at(ear, timeline, t, entry=None, jobs=()):
    """The line of the game just before the clean second t: `Ear.line`'s answer and 'at' (its clean second), or None when the game says nothing there. Of several the
    one the entry speaks of, else the last one."""
    got = []
    for a, b, end in before(timeline, t):
        found = [(max(a, x), min(b, y), ln) for x, y, ln in ear.said if min(b, y) - max(a, x) >= SHORT and end - (b - min(b, y)) > t - BEFORE_S]
        if not ear.said:                                    # (no subtitles in this game)
            found = [(x, y, '') for x, y in quiet_voices(ear, max(a, b - BEFORE_S), b)]
        got += [(x, y, ln, end - (b - x)) for x, y, ln in reversed(found)]
    if not got:
        return None
    x, y, ln, clean = next((g for g in got if g[2] and _same_words(g[2], entry or {})), got[0])
    out = {**ear.line(x, y, ln), 'at': round(clean, 2)}
    if out['hard'] and ln and shown(jobs, ln):
        out.update(hard=False, shown=True)
    return out


def words_of(r):
    """What is said about a line that is hard to hear."""
    short = r['line'] if len(r['line']) <= 70 else r['line'][:67].rsplit(' ', 1)[0] + ' ...'
    what = f"the game's line just before this (\"{short}\")" if r['line'] else 'a quiet voice just before this (the game, or somebody far from the microphone: one sound track, it can\'t be told)'
    low = f"{'about ' if r['about'] else ''}{r['under']:.0f} dB under the room's talk" if r['under'] is not None and r['under'] > HARD_DB else ''
    over = f"they talk over {r['over_s']:.1f} s of its {r['b'] - r['a']:.1f} s" if r['over_s'] >= 0.3 or not low else ''
    return f"{HEAD}: {what} is {low}" + (f', and {over}' if over else '') if low else f'{HEAD}: {what}: {over}'


def _key(pdir, timeline):
    from . import gamevoice
    plan = load_json(Path(pdir) / 'polish.json', {}) or {}
    what = [V, HARD_DB, OVER, timeline.get('built'), timeline.get('duration'), [it.get('rec_range') for it in timeline['tracks']['V1']], plan.get('fun'), gamevoice.state(pdir)]
    return hashlib.md5(json.dumps(what, sort_keys=True, default=str).encode()).hexdigest()


def _jobs(pdir, timeline):
    """The things of polish.json where the edit has them (of a joke the judge hasn't seen: its first idea)."""
    from . import fun, funjokes
    plan = load_json(Path(pdir) / 'polish.json', {}) or {}
    if not plan.get('fun'):
        return []
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    return fun.resolve(pdir, {**plan, 'fun': funjokes.settle(pdir, plan['fun'], 0)[0]}, timeline, funjokes.anchors(pdir, timeline, words), words)[0]


def rows(pdir, timeline, jobs=None, ear=None):
    """[{'id', 't', 'kind', 'line', 'under', 'about', 'over_s', 'share', 'hard', 'at' ...}] for every stop, meme and written joke with a line of the game just
    before it, in the order of the video. jobs: fun.resolve's, when the caller has them."""
    jobs = _jobs(pdir, timeline) if jobs is None else jobs
    some = [j for j in jobs if j['kind'] in KINDS]
    if not some:
        return []
    ear, out = ear or Ear(pdir), []
    for j in some:
        r = at(ear, timeline, j['t'], j, jobs)
        if r:
            out.append({'id': j['id'], 't': j['t'], 'kind': j['kind'], **r})
    return out


def for_entries(pdir, timeline, entries, plan=()):
    """{id: 'HARD TO HEAR: ...'} for entries of polish.json that aren't built yet: [(entry, its clean second)]. plan: everything in it (a line whose words are on screen is read)."""
    if not entries or not timeline.get('gaming') or not Path(pdir, 'audio16k.wav').exists():
        return {}
    try:
        ear = Ear(pdir)
        return {str(x.get('id')): words_of(r) for x, t in entries for r in [at(ear, timeline, t, x, plan)] if r and r['hard']}
    except Exception as e:                                  # (only something to know)
        print(f'   ! whether the game is heard could not be measured ({type(e).__name__}: {str(e)[:100]})')
        return {}


def hard(pdir):
    """{'U9': 'HARD TO HEAR: ...'}: for the input of whoever judges the video. {} for a video without a game, or when it can't be measured. Kept in
    polish/fun/heard.json until the edit, its jokes or its sound change."""
    pdir = Path(pdir)
    timeline = load_json(pdir / 'timeline.json')
    if not (timeline and timeline.get('gaming')):
        return {}
    path, key = pdir / 'polish' / 'fun' / 'heard.json', _key(pdir, timeline)
    old = load_json(path, {}) or {}
    if old.get('key') != key:
        try:
            old = {'key': key, 'rows': rows(pdir, timeline)}
        except Exception as e:                              # (only something to know: a sound that can't be read stops nothing)
            print(f'   ! whether the game is heard could not be measured ({type(e).__name__}: {str(e)[:100]})')
            return {}
        path.parent.mkdir(parents=True, exist_ok=True)
        save_json(path, old)
    return {r['id']: words_of(r) for r in old['rows'] if r['hard']}


# ---------------------------------------------------------------- `polish --check`

def on_screen(pdir, timeline, r, name='G1', ear=None):
    """The entry for polish.json that puts the line's words on the picture while it is said (None: no word of the room to hang it on).
    The picture is looked at every two seconds, so where the line begins is heard (ear), unless somebody talks over its start."""
    if ear and r['line']:
        voices = quiet_voices(ear, r['a'], r['b'])
        if voices and not any(w[0] < voices[0][0] and w[1] > r['a'] for w in ear.words):
            r = {**r, 'at': r['at'] + voices[0][0] - r['a'], 'a': voices[0][0], 'b': max(voices[-1][1], voices[0][0] + 1.0)}
    from .polish import word_kept, word_span
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    sentences = load_json(Path(pdir) / 'transcript' / 'sentences.json') or []
    best = None
    for ln in sentences:
        for k in range(ln['i0'], min(ln['i1'] + 1, len(words))):
            if word_kept(timeline, words[k]) and (s := word_span(timeline, words[k])[0]) is not None and s <= r['at'] + 0.05:
                if best is None or s > best[0]:
                    best = (s, ln, k)
    if not best or r['at'] - best[0] > 19.0 or not r['line']:
        return None
    from .polish import find_words
    _, ln, k = best
    for i in range(k, max(ln['i0'], k - 4) - 1, -1):        # (as many words as it takes to mean this place)
        say = ' '.join(w['w'] for w in words[i:k + 1])
        if (got := find_words(words, ln, say, kept=lambda n: word_kept(timeline, words[n]))) and got[0] == i:
            first = word_span(timeline, words[i])[0]
            return {'id': name, 'kind': 'words', 'who': 'game', 'text': r['line'], 'anchor': {'line': f"L{ln['n']}", 'say': say},
                    'after': round(max(0.0, r['at'] - first), 2), 's': round(min(5.0, max(1.0, r['b'] - r['a'])), 1)}
    return None


def notes(pdir, timeline, jobs):
    """For `polish --check`: a line for every joke that speaks of a line of the game nobody can hear, with the ways out; the others, where only the writer knows
    whether the joke needs the line, together in one."""
    if not jobs or not Path(pdir, 'audio16k.wav').exists():
        return []
    try:
        ear = Ear(pdir)
        bad = [(r, _same_words(r['line'], next(j for j in jobs if j['id'] == r['id']))) for r in rows(pdir, timeline, jobs, ear) if r['hard']]
    except Exception as e:                                  # (only something to know)
        return [f'whether the game is heard before the jokes could not be measured ({type(e).__name__}: {str(e)[:100]})']
    from . import gamevoice
    out, name, more = [], Path(pdir).name, [r for r, mine in bad if not mine]
    lift = [f'lift the game (python run.py gamevoice {name})'] if gamevoice.state(pdir) is None and gamevoice.can(pdir) else []
    for n, r in enumerate((r for r, mine in bad if mine), 1):
        entry = on_screen(pdir, timeline, r, f'G{n}', ear)
        ways = ([f'its words on screen: {json.dumps(entry, ensure_ascii=False)}'] if entry else []) + lift + ['the joke after a line that is heard']
        out.append(f"{r['id']} ({fmt_ts(r['t'])}) speaks of a line nobody can make out. {words_of(r)}. Ways: " + '; or '.join(ways))
    if more:
        out.append(f"{HEAD}: the game's line just before {', '.join(r['id'] + ' ' + fmt_ts(r['t']) for r in more[:12])}{' ...' if len(more) > 12 else ''}. Does one of these jokes need it? python run.py fun {name} --heard "
                   'shows the lines; then its words on screen ("kind": "words", "who": "game", "text": the line), ' + (lift[0] + ', ' if lift else '') + 'or another place')
    return out


def report(pdir):
    """`fun <project> --heard`."""
    timeline = load_json(Path(pdir) / 'timeline.json') or {}
    if not timeline.get('gaming'):
        return ['not a gaming video: there is no game to hear']
    from . import gamevoice
    ear = Ear(pdir)
    got = rows(pdir, timeline, ear=ear)
    out = [f"the room talks at {ear.room_db} dB" + (f", the game's lines lie {ear.room_db - ear.usual():.0f} dB under it" if ear.room_db is not None and ear.usual() is not None else '')
           + (' (the game is lifted where nobody talks: gamevoice)' if gamevoice.state(pdir) else ' (as it was recorded)') + (f'; {len(ear.said)} lines of the game on the picture' if ear.said else
                                                                                                                       '; no subtitles in this game: only quiet voices can be found')]
    for r in got:
        out.append(f"   {r['id']:<5}{fmt_ts(r['t'])}  " + (words_of(r) if r['hard'] else f"heard: \"{r['line'][:70]}\"" + (' (its words are on screen)' if r.get('shown') else f" ({r['under']:.0f} dB under the room)"
                                                                                                                     if r['under'] is not None else '')))
    n = sum(r['hard'] for r in got)
    out.append(f"{n} of {len(got)} things with a line of the game just before them are hard to hear" if got else 'the game says nothing just before the memes and jokes of this video')
    return out
