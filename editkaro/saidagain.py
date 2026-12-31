"""1 January 2027: live talk that says one thing again and again, named for whoever edits: an offer, never a cut.

`takes` looks for retakes: one sentence recorded twice, the last one stays. Two friends in front of a game don't record again, they talk: "we can do anything in this game" comes three times in fourteen seconds, one word is
turned over and over for nine. A stranger has it after the first time and leaves. The groups of `takes` leave live talk alone on purpose ("chalo chalo" is no fumble), so nobody was told. For a video made from a stream:

  - three sentences of one scene, within half a minute, that share a run of three words with a meaning; or
  - one word that belongs to this moment alone, five times or more in four sentences or more, each soon after the last;

and in both the stretch is long enough to be felt. `takes` lists them for the choice, `cut` says which of them still play. Often one saying is the best one and the others go; as often it is the joke itself ("one man army? one monkey army!"),
and it stays: cut.json "again_ok": ["L204"] ends the question.

Measured on nine finished videos: docs/knowledge/gaming.md, "The cut".
"""
import difflib
from pathlib import Path

from .common import fmt_ts, load_json

WITHIN_S = 30.0                # from one saying to the next one: sentences
RUN = 3                        # so many words with a meaning, in order, are the same sentence said again
SAYINGS = 3                    # twice is how people talk
SOON_S = 6.0                   # one word: from one time to the next
TIMES, SENTENCES = 5, 4        # so often, in so many sentences
ITS_OWN = 0.8                  # and this share of all its times in the video lie here: else it is what the video is about
FELT_S = 6.0                   # a shout three times in three seconds costs nobody anything
PAUSE_S = 0.6                  # a sentence ends at its full stop or at this much silence
LONG = 5                       # a word this long may be heard one letter off ("mohito", "mojito")


def sentences(words, times):
    """[[word numbers]] of the words that have a time, ended by a full stop, a pause, or a cut."""
    out, cur = [], []
    for i in sorted(times):
        if cur and (str(words[cur[-1]]['w']).rstrip()[-1:] in '.?!।' or times[i][0] - times[cur[-1]][1] > PAUSE_S or i - cur[-1] > 3):
            out.append(cur)
            cur = []
        cur.append(i)
    return [*out, cur] if cur else out


def same_words(words, idx):
    """{word number: the word it is}: long words one letter apart are one."""
    from .takes import loose
    known, out = [], {}
    for i in idx:
        w = loose(words[i]['w'])
        if len(w) >= LONG:
            w = next((k for k in known if k == w or k[:1] == w[:1] and abs(len(k) - len(w)) <= 1 and difflib.SequenceMatcher(None, k, w, autojunk=False).ratio() >= 0.8), w)
            if w not in known:
                known.append(w)
        out[i] = w
    return out


def find(words, times, scene=lambda i: 0):
    """[{'what', 'n', 'from', 'to', 'at': [the first word of each saying]}] in time order. times: {word number: (from, to)}, the words that count; scene(i): which scene a word lies in."""
    from .takes import is_content, keyed
    keys, whole = keyed(words), sentences(words, times)
    rows = [[i for i in s if is_content(words, keys, i)] for s in whole]
    a = [times[s[0]][0] for s in whole]
    b = [times[s[-1]][1] for s in whole]
    out, n = [], len(whole)
    link = {}                                               # a sentence said again
    for x in range(n):
        for y in range(x + 1, n):
            if a[y] - b[x] > WITHIN_S:
                break
            if scene(whole[x][0]) != scene(whole[y][0]):
                continue
            p, q = [keys[i] for i in rows[x]], [keys[i] for i in rows[y]]
            m = difflib.SequenceMatcher(None, p, q, autojunk=False).find_longest_match(0, len(p), 0, len(q))
            if m.size >= RUN:
                link.setdefault(x, {})[y] = link.setdefault(y, {})[x] = ' '.join(str(words[i]['w']).strip('.,?!') for i in range(rows[x][m.a], rows[x][m.a + m.size - 1] + 1))
    done = set()
    for x in sorted(link):
        if x in done:
            continue
        group, todo = {x}, [x]
        while todo:
            for y in link[todo.pop()]:
                if y not in group:
                    group.add(y)
                    todo.append(y)
        done |= group
        g = sorted(group)
        if len(g) >= SAYINGS and b[g[-1]] - a[g[0]] >= FELT_S:
            out.append({'what': min((v for k in g for v in link[k].values()), key=len), 'n': len(g), 'from': a[g[0]], 'to': b[g[-1]], 'at': [whole[k][0] for k in g]})
    of = same_words(words, [i for r in rows for i in r if len(keys[i]) >= 3])          # one word turned over and over
    where = {i: k for k, r in enumerate(rows) for i in r}
    uses = {}
    for i, w in of.items():
        uses.setdefault(w, []).append(i)
    for w, idx in uses.items():
        k = 0
        while k < len(idx):
            e = k
            while e + 1 < len(idx) and times[idx[e + 1]][0] - times[idx[e]][1] <= SOON_S and scene(idx[e + 1]) == scene(idx[k]):
                e += 1
            run = idx[k:e + 1]
            ks = sorted({where[i] for i in run})
            if len(run) >= TIMES and len(ks) >= SENTENCES and len(run) >= ITS_OWN * len(idx) and b[ks[-1]] - a[ks[0]] >= FELT_S:
                out.append({'what': str(words[run[0]]['w']).strip('.,?!'), 'n': len(run), 'from': a[ks[0]], 'to': b[ks[-1]], 'at': [whole[x][0] for x in ks]})
            k = e + 1
    kept = []
    for g in sorted(out, key=lambda g: (-(g['to'] - g['from']), g['from'])):            # (two words of one stretch are one offer)
        if not any(min(g['to'], h['to']) - max(g['from'], h['from']) > 0.5 * (g['to'] - g['from']) for h in kept):
            kept.append(g)
    return sorted(kept, key=lambda g: g['from'])


def scene_of(project, words):
    """word number -> its scene (project.json "stream": "scenes")."""
    rows = [s['range'] for s in (project.get('stream') or {}).get('scenes') or [] if (s.get('range') or [None])[0] is not None]

    def scene(i):
        t = words[i]['s'] + 0.01
        return next((k for k, r in enumerate(rows) if r[0] - 0.5 <= t <= r[1] + 0.5), -1)
    return scene


def line_no(lines, i):
    from .takes import line_at
    return f"L{lines[line_at(lines, i)]['n']}"


def told(g, words, lines, clock=fmt_ts):
    """One offer in words."""
    return f"\"{g['what']}\" {g['n']} times in {g['to'] - g['from']:.0f} s, {clock(g['from'])}-{clock(g['to'])} ({', '.join(dict.fromkeys(line_no(lines, i) for i in g['at']))})"


def for_takes(project, words, lines):
    """The lines of takes.txt: over the whole recording of a stream's video, before anything is cut."""
    if not (project.get('stream') or {}).get('from'):
        return []
    skip = [m[:2] for m in project['stream'].get('middles') or []]
    times = {i: (w['s'], w['e']) for i, w in enumerate(words) if not any(x <= (w['s'] + w['e']) / 2 < y for x, y in skip)}
    got = find(words, times, scene_of(project, words))
    return ['# SAID AGAIN AND AGAIN (an offer, nothing goes by itself): a stranger has it after the first time. The best saying stays, the others may go ("extra_removals");',
            '#   or it is the joke itself: then it stays whole.', *(f'#   {told(g, words, lines)}' for g in got)] if got else []


def for_cut(pdir, project, timeline, words, lines, cut=None):
    """What `cut` says: those that still play."""
    from .polish import word_span
    if not (project.get('stream') or {}).get('from'):
        return []
    cut = load_json(Path(pdir) / 'cut.json') if cut is None else cut
    fine = {str(x) for x in ((cut.get('again_ok') if isinstance(cut, dict) else None) or [])}
    times = {i: s for i, w in enumerate(words) if (s := word_span(timeline, w))[0] is not None}
    return [f"   said again and again: {told(g, words, lines)} of the video. A stranger has it after the first time: which saying is the best one? Or it is the joke, and stays: cut.json \"again_ok\": [\"{line_no(lines, g['at'][0])}\"]"
            for g in find(words, times, scene_of(project, words)) if not fine & {line_no(lines, i) for i in g['at']}]
