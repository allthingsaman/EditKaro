"""The style card's numbers (Phase 2): per video, per channel and for all channels, from shots.json and Claude's
labels.json. Pure code, no Claude usage, so the card can be rebuilt any time.

Each number is a target (the middle value across the videos, each channel counting equally) and a range (what
most videos fall inside: the middle 80 %; with fewer than 3 videos, from the smallest to the largest).
"""
import datetime
import json
import re

import numpy as np

from .common import die, fmt_ts, load_json, save_json

CARD_V = 1
BROLL = ('movie_clip', 'still', 'poster', 'meme_gif', 'text_card', 'screenshot', 'map_diagram', 'gameplay')
FULL_TEXT = ('text_card', 'poster', 'screenshot', 'meme_gif')
POPUP_AREA = 0.004        # text covering at least this share of the picture (on a shot that isn't all text)
MOVING = 0.01             # a still moving at least this much a second (zoom or pan) counts as moving
LAG_BACK = 8.0            # a B-roll's trigger word is looked for up to this long before the B-roll starts


# ---------------------------------------------------------------- one video

def final_kinds(doc, labels):
    fixed = {int(s['i']): s for s in (labels or {}).get('shots', []) if 'i' in s}
    return [fixed[s['i']].get('kind', s['kind_auto']) if s['i'] in fixed else s['kind_auto'] for s in doc['shots']], fixed


def stretches(doc, kinds):
    """Runs of consecutive shots of one kind: [(kind, start, end, first shot index)]."""
    out = []
    for k, s in enumerate(doc['shots']):
        if out and out[-1][0] == kinds[k] and abs(out[-1][2] - s['start']) < 0.05:
            out[-1] = (out[-1][0], out[-1][1], s['end'], out[-1][3])
        else:
            out.append((kinds[k], s['start'], s['end'], k))
    return out


def _norm(t):
    return re.sub(r'[^0-9a-zऀ-ॿ]', '', str(t).lower())


def trigger_time(words, starts, trig, at):
    """When the trigger word was said: its own index, or the last time its text was said before `at`."""
    if not trig:
        return None
    if isinstance(trig.get('word'), int) and 0 <= trig['word'] < len(words):
        return words[trig['word']]['s']
    want = _norm(trig.get('text', ''))
    if not want:
        return None
    k = int(np.searchsorted(starts, at + 1.0)) - 1
    while k >= 0 and words[k]['s'] >= at - LAG_BACK:
        got = _norm(words[k]['w'])
        if got and (got.startswith(want[:max(3, len(want) - 2)]) or want.startswith(got) and len(got) >= 3):
            return words[k]['s']
        k -= 1
    return None


def _med(xs):
    xs = [x for x in xs if x is not None]
    return round(float(np.median(xs)), 3) if xs else None


def _p90(xs):
    return round(float(np.percentile(xs, 90)), 2) if xs else None


def video_numbers(doc, labels, words):
    """Every number of the card for one video."""
    kinds, fixed = final_kinds(doc, labels)
    shots = doc['shots']
    D = max(1.0, float(doc['duration']))
    lens = [s['end'] - s['start'] for s in shots]
    runs = stretches(doc, kinds)
    share = lambda ks: round(sum(l for l, k in zip(lens, kinds) if k in ks) / D, 4)  # noqa: E731
    starts = np.array([w['s'] for w in words]) if words else np.zeros(0)
    # named things: a B-roll run that a spoken name started
    lags, named_len = [], []
    k = 0
    while k < len(shots):
        lab = fixed.get(shots[k]['i'])
        trig = (lab or {}).get('trigger')
        if trig and kinds[k] != 'talking_head':
            t = trigger_time(words, starts, trig, shots[k]['start']) if words else None
            j = k
            while j + 1 < len(shots) and kinds[j + 1] != 'talking_head' and not (fixed.get(shots[j + 1]['i']) or {}).get('trigger'):
                j += 1
            if t is not None:
                lags.append(round(shots[k]['start'] - t, 2))
            named_len.append(shots[j]['end'] - shots[k]['start'])
            k = j + 1
        else:
            k += 1
    said, shown = (labels or {}).get('names_said'), (labels or {}).get('names_shown')
    memes = [b - a for kk, a, b, _ in runs if kk == 'meme_gif']
    punches = [s['punch_in'] for s in shots if s.get('punch_in')]
    stills = [s for s, kk in zip(shots, kinds) if kk in ('still', 'poster') and (s.get('motion') or {}).get('ok')]
    moving = [s for s in stills if abs(s['motion']['zoom_per_s']) >= MOVING or
              max(abs(x) for x in s['motion']['pan']) >= MOVING]
    pops, prev = [], None
    for s, kk in zip(shots, kinds):
        on = s['text']['area'] >= POPUP_AREA and bool(s['text']['words']) and kk not in FULL_TEXT
        if on and prev is not None and abs(prev[1] - s['start']) < 0.05:
            prev = (prev[0], s['end'])
            pops[-1] = prev
        elif on:
            prev = (s['start'], s['end'])
            pops.append(prev)
        else:
            prev = None
    entries = [k for k in range(1, len(shots)) if kinds[k] != 'talking_head' and kinds[k - 1] == 'talking_head']
    with_sfx = [k for k in entries if shots[k].get('sfx_at_start')]
    sfx_kinds = [s['sfx_at_start']['kind'] for s in shots if s.get('sfx_at_start')]
    audio = doc.get('audio') or {}
    face_runs = [b - a for kk, a, b, _ in runs if kk == 'talking_head']
    return {
        'duration': D,
        'shot_length_s': _med(lens),
        'cuts_per_min': round((len(shots) - 1) / D * 60, 2),
        'face_share': share(('talking_head',)) if doc.get('host_found', True) else None,
        'longest_face_s': _p90(face_runs) if doc.get('host_found', True) else None,
        'broll_share': {**{k: share((k,)) for k in BROLL}, 'pip_split': share(('pip', 'split'))},
        'named_thing': {'shown_share': round(shown / said, 3) if said and shown is not None else None,
                        'lag_s': _med(lags), 'length_s': _med(named_len)},
        'movie_clip_length_s': _med([b - a for kk, a, b, _ in runs if kk == 'movie_clip']),
        'still_length_s': _med([b - a for kk, a, b, _ in runs if kk in ('still', 'poster')]),
        'memes': {'per_min': round(len(memes) / D * 60, 3), 'length_s': _med(memes)},
        'zoom': {'punch_ins_per_min': round(len(punches) / D * 60, 3),
                 'scale': _med([max(r, 1 / r) for r in punches])},
        'still_motion': {'moving_share': round(len(moving) / len(stills), 3) if stills else None,
                         'zoom_per_s': _med([abs(s['motion']['zoom_per_s']) for s in moving])},
        'text_popups': {'per_min': round(len(pops) / D * 60, 3), 'length_s': _med([b - a for a, b in pops])},
        'sfx': {'on_broll_entry': round(len(with_sfx) / len(entries), 3) if entries else None,
                'per_min': audio.get('effects_per_min'),
                'kinds': {k: round(sfx_kinds.count(k) / len(sfx_kinds), 2) for k in sorted(set(sfx_kinds))} if sfx_kinds else {}},
        'music': {'under_speech': audio.get('music_under_speech'), 'below_voice_db': audio.get('music_below_voice_db'),
                  'changes_per_10_min': audio.get('music_changes_per_10_min')},
        'intro': {'length_s': (labels or {}).get('intro_ends_at'),
                  'hook_first': (labels or {}).get('hook_first')},
    }


# ---------------------------------------------------------------- many videos

def weighted_quantile(values, weights, q):
    v = np.asarray(values, float)
    w = np.asarray(weights, float)
    order = np.argsort(v)
    v, w = v[order], w[order]
    c = np.cumsum(w) - w / 2
    c /= w.sum()
    return float(np.interp(q, c, v))


def target(values, weights, channels=None):
    """{'target', 'range', 'videos'}: the target is the middle of the channels' own values (each channel counting
    once; inside a channel, its videos by length), the range the middle 80 % of all videos."""
    pairs = [(v, w, c) for v, w, c in zip(values, weights, channels or [None] * len(values))
             if v is not None and not isinstance(v, (bool, dict))]
    if not pairs:
        return None
    vs, ws = [p[0] for p in pairs], [p[1] for p in pairs]
    per = {}
    for v, w, c in pairs:
        per.setdefault(c, ([], []))
        per[c][0].append(v)
        per[c][1].append(w)
    mid = float(np.median([weighted_quantile(a, b, 0.5) for a, b in per.values()]))
    rng = [min(vs), max(vs)] if len(vs) < 3 else [weighted_quantile(vs, ws, 0.1), weighted_quantile(vs, ws, 0.9)]
    nd = 3 if max(abs(x) for x in vs) < 2 else 2
    return {'target': round(mid, nd), 'range': [round(rng[0], nd), round(rng[1], nd)], 'videos': len(vs)}


def paths(d, prefix=()):
    for k, v in d.items():
        if isinstance(v, dict) and k != 'kinds':
            yield from paths(v, prefix + (k,))
        else:
            yield prefix + (k,), v


def get(d, path):
    for k in path:
        d = (d or {}).get(k)
    return d


def put(d, path, v):
    for k in path[:-1]:
        d = d.setdefault(k, {})
    d[path[-1]] = v


def combine(per_video):
    """per_video: [(channel, numbers)] -> targets (each channel counting equally, by length inside a channel)."""
    tot = {}
    for ch, n in per_video:
        tot[ch] = tot.get(ch, 0.0) + n['duration']
    weights = [n['duration'] / tot[ch] for ch, n in per_video]
    out = {}
    for path, _ in paths(per_video[0][1]):
        if path == ('duration',):
            continue
        vals = [get(n, path) for _, n in per_video]
        if path[-1] == 'kinds':
            keys = sorted({k for v in vals if v for k in v})
            put(out, path, {k: round(float(np.mean([(v or {}).get(k, 0.0) for v in vals if v])), 2) for k in keys}
                if keys else {})
        elif path[-1] == 'hook_first':
            got = [v for v in vals if isinstance(v, bool)]
            put(out, ('intro', 'hook_first_share'), round(sum(got) / len(got), 2) if got else None)
        else:
            put(out, path, target(vals, weights, [c for c, _ in per_video]))
    return out


MAIN = ('face_share', 'shot_length_s', 'cuts_per_min', ('broll_share', 'movie_clip'), ('memes', 'per_min'),
        ('zoom', 'punch_ins_per_min'), ('sfx', 'per_min'), ('text_popups', 'per_min'))


def per_channel(per_video):
    out = {}
    for ch in dict.fromkeys(c for c, _ in per_video):
        mine = [n for c, n in per_video if c == ch]
        row = {}
        for m in MAIN:
            path = m if isinstance(m, tuple) else (m,)
            t = target([get(n, path) for n in mine], [n['duration'] for n in mine])
            row['.'.join(path)] = t['target'] if t else None
        out[ch] = row
    return out


# ---------------------------------------------------------------- the card

def load(nd):
    card = load_json(nd / 'style.json')
    if not card:
        die(f'no style card yet: python run.py style {nd.name} --card')
    return card


def make(nd, keep_videos=False):
    from .style import all_videos, sources
    src = sources(nd)
    per_video, habits, notes, missing = [], [], [], []
    minutes, shots_n = 0.0, 0
    for c, v in all_videos(src):
        wd = nd / 'work' / v['id']
        doc = load_json(wd / 'shots.json')
        if not doc:
            continue
        labels = load_json(wd / 'labels.json')
        if labels is None:
            missing.append(v['id'])
        bad = [s for s in (labels or {}).get('shots', []) if s.get('kind') not in __import__('editkaro.style', fromlist=['KINDS']).KINDS]
        if bad:
            die(f"{wd / 'labels.json'}: unknown kind(s) {sorted({s.get('kind') for s in bad})}")
        words = (load_json(wd / 'words.json', {}) or {}).get('words', [])
        per_video.append((c['slug'], video_numbers(doc, labels, words)))
        minutes += doc['duration'] / 60
        shots_n += len(doc['shots'])
        habits += [{'channel': c['slug'], 'text': h} for h in (labels or {}).get('habits', [])]
        if (labels or {}).get('notes'):
            notes.append({'channel': c['slug'], 'text': labels['notes']})     # (1.0.0: no video id on GitHub)
    if not per_video:
        die('nothing measured yet: run without --card first')
    if missing:
        print(f'   ! {len(missing)} video(s) without Claude\'s labels (the automatic first sort is used): {", ".join(missing)}')
    old = load_json(nd / 'style.json', {}) or {}
    card = {'version': CARD_V, 'niche': nd.name, 'made': datetime.date.today().isoformat(),
            'measured': {'channels': len({c for c, _ in per_video}), 'videos': len(per_video),
                         'minutes': round(minutes, 1), 'shots': shots_n, 'without_labels': missing,
                         'videos_from': 'most-viewed' if any(c.get('pick') == 'best' for c in
                                                             (load_json(nd / 'sources.json', {}) or {}).get('channels', []))
                         else 'latest'},
            'blend': 'all channels, equal weight',
            'targets': combine(per_video),
            'habits': old.get('habits') or [],
            'habits_seen': habits, 'notes_seen': notes,
            'per_channel': per_channel(per_video),
            'per_video': [{'channel': c, **{'duration': round(n['duration'], 1)},
                           'face_share': n['face_share'], 'shot_length_s': n['shot_length_s']} for c, n in per_video],
            'overrides': old.get('overrides') or [],
            'confirmed': None}
    for o in card['overrides']:                     # the owner's changes stay on top of new measurements
        t = get(card['targets'], tuple(o['field'].split('.')))
        if isinstance(t, dict):
            o['was'] = t.get('target')
            t['target'] = o['now']
    save_json(nd / 'style.json', card)
    (nd / 'style.md').write_text(render_md(card), encoding='utf-8')
    print(f'-> style card: {nd / "style.md"}')
    if not keep_videos:
        freed = 0
        for p in [q for pat in ('video_480p.mp4', 'audio16k.wav', 'voice16k.wav', 'rest16k.wav')
                  for q in (nd / 'work').glob(f'*/{pat}')]:
            freed += p.stat().st_size
            p.unlink()
        if freed:
            print(f'   the downloaded videos are deleted ({freed / 1e9:.1f} GB): only numbers, labels and sheets stay')
    print(render_md(card))
    return card


def _t(card, *path):
    v = get(card['targets'], path)
    return v.get('target') if isinstance(v, dict) else v


def _r(card, *path):
    v = get(card['targets'], path)
    return v.get('range') if isinstance(v, dict) else None


def render_md(card):
    m = card['measured']
    L = [f"# Style card: {card['niche']} (measured {card['made']} from {m['videos']} "
         f"{'most-viewed ' if m.get('videos_from') == 'most-viewed' else ''}videos, "
         f"{fmt_ts(m['minutes'] * 60).split('.')[0]})", '']
    def pct(x):
        return f'{x * 100:.0f} %' if isinstance(x, (int, float)) else '?'
    def rng(r, f=pct):
        return f' ({f(r[0])}-{f(r[1])})' if r else ''
    sec = lambda x: f'{x:.1f} s' if isinstance(x, (int, float)) else '?'  # noqa: E731
    fs = _t(card, 'face_share')
    if fs is not None:
        L.append(f"- The host's face is the picture about {pct(fs)} of the time{rng(_r(card, 'face_share'))}; the rest is B-roll.")
    sl = _t(card, 'shot_length_s')
    cpm = _t(card, 'cuts_per_min')
    L.append(f"- The picture changes about every {sec(sl)} ({f'{cpm:.0f}' if cpm is not None else '?'} cuts a minute).")
    lf = _t(card, 'longest_face_s')
    if lf:
        L.append(f'- The face rarely stays alone longer than about {lf:.0f} s.')
    bs = card['targets'].get('broll_share') or {}
    parts = sorted(((k, v['target']) for k, v in bs.items() if isinstance(v, dict) and v.get('target')),
                   key=lambda kv: -kv[1])
    if parts:
        L.append('- B-roll mix: ' + ', '.join(f'{k.replace("_", " ")} {pct(v)}' for k, v in parts if v >= 0.005) + '.')
    lag, ln = _t(card, 'named_thing', 'lag_s'), _t(card, 'named_thing', 'length_s')
    if lag is not None or ln is not None:
        sh = _t(card, 'named_thing', 'shown_share')
        when = ('right as the name is said' if lag is not None and abs(lag) < 0.15 else
                f'{sec(abs(lag))} before the name' if lag is not None and lag < 0 else f'{sec(lag)} after the name')
        L.append(f"- A named film or person gets {sec(ln)} of picture, starting {when}"
                 + (f' ({pct(sh)} of the names said are shown).' if sh is not None else '.'))
    mp = _t(card, 'memes', 'per_min')
    if mp is not None:
        L.append(f"- Memes: {mp:.1f} a minute" + (f", {sec(_t(card, 'memes', 'length_s'))} each." if _t(card, 'memes', 'length_s') else '.'))
    zp = _t(card, 'zoom', 'punch_ins_per_min')
    if zp is not None:
        sc = _t(card, 'zoom', 'scale')
        L.append(f"- Zoom cuts on the face: {zp:.1f} a minute" + (f', about {sc * 100:.0f} %.' if sc else '.'))
    ms = _t(card, 'still_motion', 'moving_share')
    if ms is not None:
        L.append(f'- Stills move (a slow zoom or pan) {pct(ms)} of the time.')
    tp = _t(card, 'text_popups', 'per_min')
    if tp is not None:
        L.append(f'- Text on screen (titles, names): {tp:.1f} a minute.')
    se, sp = _t(card, 'sfx', 'on_broll_entry'), _t(card, 'sfx', 'per_min')
    n_sfx = (get(card['targets'], ('sfx', 'per_min')) or {}).get('videos', 0)
    if sp is not None and n_sfx * 2 < m['videos']:            # measured on too few videos to stand for the channels
        L.append(f"- Sound effects: measured on only {n_sfx} of {m['videos']} videos (the voice separation is off: "
                 'settings.json "separate_voice"), so not used.')
        se = sp = None
    elif se is not None or sp is not None:
        kinds = (card['targets'].get('sfx') or {}).get('kinds') or {}
        L.append(f"- Short sound bursts (added effects, or the film's own hits played in): {sp if sp is not None else '?'} "
                 f"a minute; on {pct(se)} of the B-roll entries"
                 + (f" ({', '.join(f'{k} {pct(v)}' for k, v in kinds.items())})." if kinds else '.'))
    elif sp is None and not n_sfx:
        L.append('- Sound effects: not measured (under a voice they can only be heard with the voice separated: '
                 'settings.json "separate_voice", which needs about 9 GB of free memory).')
    mu, db = _t(card, 'music', 'under_speech'), _t(card, 'music', 'below_voice_db')
    if mu is not None:
        L.append(f'- Music under the voice {pct(mu)} of the time' + (f', about {abs(db):.0f} dB quieter (an estimate).' if db is not None else '.'))
    il = _t(card, 'intro', 'length_s')
    hf = get(card['targets'], ('intro', 'hook_first_share'))
    if il is not None or hf is not None:
        L.append(f"- The intro is about {sec(il)}" + (f'; {pct(hf)} of the videos open on a hook line before the greeting.' if hf is not None else '.'))
    if card.get('habits'):
        L += ['', '**Habits:**'] + [f'- {h}' for h in card['habits']]
    elif card.get('habits_seen'):
        L += ['', '**Habits seen (per video, to be summed up):**'] + [f"- {h['channel']}: {h['text']}" for h in card['habits_seen'][:20]]
    if card.get('per_channel'):
        L += ['', '**Per channel:**']
        for ch, row in card['per_channel'].items():
            def one(v):
                return f'{v:.1f}' if isinstance(v, (int, float)) else '?'
            L.append(f"- {ch}: face {pct(row.get('face_share'))}, a shot every {sec(row.get('shot_length_s'))}, "
                     f"memes {one(row.get('memes.per_min'))}/min, zoom cuts {one(row.get('zoom.punch_ins_per_min'))}/min")
    if card.get('overrides'):
        L += ['', '**Your changes:**'] + [f"- {o['field']}: {o['now']} (measured {o.get('was')}) — {o.get('why', '')} ({o['date']})"
                                          for o in card['overrides']]
    if m.get('without_labels'):
        L += ['', f"(Without Claude's labels: {', '.join(m['without_labels'])}; the automatic sort was used.)"]
    L += ['', 'Confirmed by you: ' + (card['confirmed'] or 'not yet (python run.py style ' + card['niche'] + ' --confirm)')]
    return '\n'.join(L) + '\n'


def override(nd, spec, why):
    card = load(nd)
    if '=' not in spec:
        die('--override needs FIELD=VALUE, for example memes.per_min=0.5')
    field, value = spec.split('=', 1)
    t = get(card['targets'], tuple(field.split('.')))
    if not isinstance(t, dict) or 'target' not in t:
        die(f'"{field}" is not a number on the card. Some fields: face_share, shot_length_s, memes.per_min, '
            'zoom.punch_ins_per_min, sfx.on_broll_entry, music.below_voice_db')
    now = json.loads(value)
    card['overrides'] = [o for o in card.get('overrides', []) if o['field'] != field] + [
        {'field': field, 'was': t['target'], 'now': now, 'why': why, 'date': datetime.date.today().isoformat()}]
    t['target'] = now
    card['confirmed'] = None
    save_json(nd / 'style.json', card)
    (nd / 'style.md').write_text(render_md(card), encoding='utf-8')
    print(f'-> {field}: {now} (measured {card["overrides"][-1]["was"]}); the card needs your --confirm again')


def confirm(nd):
    card = load(nd)
    card['confirmed'] = datetime.date.today().isoformat()
    save_json(nd / 'style.json', card)
    (nd / 'style.md').write_text(render_md(card), encoding='utf-8')
    print(f"-> the {card['niche']} card is confirmed ({card['confirmed']})")
