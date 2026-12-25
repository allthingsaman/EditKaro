"""Phase 5: the review studio. Every decision EditKaro made, on a page on your own laptop: play it, then approve it,
swap it or remove it; Apply writes your changes into EditKaro's files and builds the video again. Undo is one click.

    python run.py studio <project>                     the page (127.0.0.1 only) opens in your browser
    python run.py studio <project> --port 8765         a fixed port
    python run.py studio <project> --abtest punch-ins --a jump_zoom=true --b jump_zoom=false
                                                       a blind A/B test of two settings (on the page)
    python run.py studio <project> --shorts [--final "<your final video>"]
                                                       shorts-hints.md and the command for ClipKaro
    python run.py studio <project> --corrections       your corrections, one line each (for Claude's rules)
    python run.py studio --rules                       rules.md

The studio never calls Claude. What needs Claude (a new B-roll you wish for, rule proposals) waits in
studio/for-claude.json and is done in your next Claude session.

Files (output/<project>/studio/): proxy.mp4 / proxy.webm (a small copy for the browser), strip-NNN.jpg and strip.json
(a thumbnail every 2 s), changes.json (the last apply), history/<time>/ (the files before each apply: undo),
corrections.jsonl (every change you made, with its context, kept for learning), for-claude.json.
"""
import argparse
import datetime
import re
import hashlib
import json
import random
import shutil
import subprocess
import sys
import threading
import time
from fractions import Fraction
from pathlib import Path

from .common import OUTPUT, ROOT, die, fmt_ts, load_json, project_dir, rate, save_json

EVERY = 2.0                     # a thumbnail every 2 s of the clean video
PER_STRIP = 50                  # thumbnails per strip picture
TW, TH = 160, 90                # one thumbnail
PROXY_H = 540
FILES = {'cut': 'cut.json', 'plan': 'plan.json', 'picks': 'broll/owner-picks.json', 'polish': 'polish.json',
         'approved': 'studio/approved.json'}       # (approvals come back with an undo too)
RULES = ROOT / 'rules.md'
RULE_SECTIONS = ('Clean cut', 'B-roll and GIFs', 'Polish')
ACTIONS = {                     # what each kind of decision allows (docs/phase-5-review-studio.md, 2.4)
    'removal': ('approve', 'restore', 'remove'),
    'take': ('approve', 'swap'),
    'broll': ('approve', 'swap', 'trim', 'remove'),
    'wish': ('wish',),
    'gif_slot': ('approve', 'swap', 'remove'),
    'sfx': ('approve', 'swap', 'remove'),
    'zoom': ('approve', 'remove'),
    'text': ('approve', 'edit', 'remove'),
    'music': ('approve', 'swap', 'remove'),
    'transition': ('approve', 'remove'),
}
EMOTIONS = ('facepalm', 'shocked', 'laughing', 'slow-clap', 'cringe', 'angry', 'sad', 'confused', 'mind-blown', 'celebrate')


class StudioError(Exception):
    pass


# ---------------------------------------------------------------- helpers

def sig(path):
    path = Path(path)
    return ('sha1:' + hashlib.sha1(path.read_bytes()).hexdigest()[:16]) if path.exists() else None


def base(pdir):
    """A fingerprint of each decision file, as the page loaded them."""
    return {k: sig(pdir / v) for k, v in FILES.items()}


def clean_time(timeline, t_rec):
    """Recording second -> clean second; a moment that was cut out -> where the cut is."""
    v1 = timeline['tracks']['V1']
    for it in v1:
        a, b = it['rec_range']
        if a - 1e-3 <= t_rec <= b + 1e-3:
            return it['rec_in'] + (t_rec - a)
    for it in v1:
        if it['rec_range'][0] > t_rec:
            return it['rec_in']
    return float(timeline['duration'])


def _lines(pdir):
    return {f"L{ln['n']}": ln for ln in load_json(pdir / 'transcript' / 'sentences.json', []) or []}


def line_at(pdir, timeline, t_clean, near=2.0):
    """The line (sentence) said at a clean time, else the nearest one within `near` seconds: (id, text)."""
    words = load_json(pdir / 'transcript' / 'words.json', []) or []
    best, best_d = None, near
    for lid, ln in _lines(pdir).items():
        a = clean_time(timeline, words[ln['i0']]['s'])
        b = clean_time(timeline, words[ln['i1']]['e'])
        dist = 0.0 if a - 0.3 <= t_clean <= b + 0.3 else min(abs(t_clean - a), abs(t_clean - b))
        if dist <= best_d:
            best, best_d = (lid, ' '.join(w['w'] for w in words[ln['i0']:ln['i1'] + 1])[:160]), dist
            if dist == 0.0:
                break
    return best or (None, '')


# ---------------------------------------------------------------- every decision, in one list

def decisions(pdir):
    """Every decision from every file, as the page shows it: [{id, kind, target, t, len, label, detail, why, state,
    color, actions}] in time order; `state`: unsure / missing / weak / done / restored / approved."""
    tl = load_json(pdir / 'timeline.json')
    if not tl:
        raise StudioError(f'no timeline.json in {pdir.name}: run the clean cut first')
    fps = rate(tl['fps'])
    approved = set((load_json(pdir / 'studio' / 'approved.json', {}) or {}).get('ids', []))
    out = []

    def add(**d):
        d.setdefault('actions', list(ACTIONS[d['kind']]))
        if d['id'] in approved and d.get('state') in ('done', 'unsure'):
            d['state'] = 'approved'
        out.append(d)

    # Phase 1: removals and take choices
    for r in load_json(pdir / 'removals.json', []) or []:
        unsure = not r.get('sure', True)
        add(id=f"R{r['num']}", kind='removal', target=f"#{r['num']}", t=round(r.get('clean_at') or 0.0, 3),
            len=round(r['range'][1] - r['range'][0], 2), label=f"#{r['num']} {r.get('label') or r['kind']}",
            detail=r.get('text') or '(silence)', why=r.get('reason', ''),
            state='restored' if r.get('restored') else 'unsure' if unsure else 'done',
            color='yellow' if unsure else 'red', actions=['remove'] if r.get('restored') else ['approve', 'restore'])
    takes = {g['id']: g for g in (load_json(pdir / 'takes.json', {}) or {}).get('groups', [])}
    for d in (load_json(pdir / 'cut.json', {}) or {}).get('decisions', []):
        g = takes.get(d.get('group'))
        if not g:
            continue
        keep, remove = d.get('keep'), d.get('remove')
        kept = ('all' if keep in (None, 'all') and not remove else
                f"removes {', '.join(remove if isinstance(remove, list) else [remove])}" if remove else
                f"keeps {', '.join(keep)} of {len(g.get('takes', {}))}")
        options = ['all'] + [f'keep:{lb}' for lb in g.get('takes', {}) if lb != 'X'] + \
                  [f'remove:{lb}' for lb in {**g.get('takes', {}), **g.get('options', {})} if lb == 'X' or g['kind'] != 'RETAKE']
        add(id=g['id'], kind='take', target=g['id'], t=round(clean_time(tl, g['range'][0]), 3),
            len=round(g['range'][1] - g['range'][0], 2), label=f"{g['id']} {g['kind'].lower()}: {kept}",
            detail=' | '.join(f"{lb}: {t['text'][:70]}" for lb, t in g.get('takes', {}).items()), why=d.get('reason', ''),
            state='unsure' if d.get('sure') is False else 'done', color='yellow' if d.get('sure') is False else 'grey',
            options=options, current='all' if kept == 'all' else (f"keep:{keep[0]}" if isinstance(keep, list) and len(keep) == 1
                                                                 else f"remove:{(remove if isinstance(remove, list) else [remove])[0]}" if remove else None))
    # Phase 3: B-roll on V2, what is still missing, GIF slots
    plan = load_json(pdir / 'plan.json', {}) or {}
    items = {it['id']: it for it in plan.get('items', [])}
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    placed = {}
    for it in tl['tracks'].get('V2') or []:
        if it.get('view'):                               # (EK-028: the blurred game behind his face)
            continue
        t0 = float(Fraction(it['rec_f']) / fps)
        placed[it.get('plan')] = (t0, float(Fraction(it['len_f']) / fps))
    for iid, (t0, ln) in placed.items():
        p = items.get(iid, {})
        add(id=iid, kind='broll', target=iid, t=round(t0, 3), len=round(ln, 2), label=f"{iid} B-roll{' (side)' if any(v.get('plan') == iid and v.get('layout') == 'side' for v in tl['tracks']['V2']) else ''}",
            detail=p.get('what', ''), why=p.get('reason', ''), state='done', color='green',
            candidates=len((finds.get(iid) or {}).get('candidates') or []))
    for m in tl['markers']:
        if m.get('by') != 'broll' or not m.get('id') or m['id'] in placed:
            continue
        p = items.get(m['id'], {})
        if m['color'] == 'blue':
            add(id=m['id'], kind='gif_slot', target=m['id'], t=round(m['at'], 3), len=float(m.get('dur') or 1.5),
                label=f"{m['id']} GIF slot: {p.get('emotion', '')}", detail=p.get('describe', ''), why=p.get('reason', ''),
                state='done', color='blue', options=list(EMOTIONS))
        elif m['color'] == 'purple':
            n = len((finds.get(m['id']) or {}).get('candidates') or [])
            add(id=m['id'], kind='broll', target=m['id'], t=round(m['at'], 3), len=float(m.get('dur') or 3.0),
                label=f"{m['id']} B-roll still needed", detail=p.get('what', ''), why=m.get('note', ''),
                state='weak' if m.get('waiting') else 'missing', color='purple', candidates=n,
                actions=['swap', 'remove'] if n else ['remove'])
    # Phase 4: sounds, punch-ins, text, music, transitions
    pol = load_json(pdir / 'polish.json', {}) or {}
    for it in tl['tracks'].get('A3') or []:
        t0 = float(Fraction(it['rec_f']) / fps)
        add(id=it['id'], kind='sfx', target=it['id'], t=round(t0, 3), len=round(float(Fraction(it['len_f']) / fps), 2),
            label=f"{it['id']} sound: {it.get('mood')}", detail=it.get('source', ''), why=next((s.get('why', '') for s in pol.get('sfx') or []
                                                                                                  if s.get('id') == it['id']), 'B-roll entry'),
            state='done', color='cyan')
    punches = {}
    for z in tl.get('zooms') or []:
        if z['kind'] == 'punch' and z.get('beat') is not None:
            punches.setdefault(z['beat'], []).append(z)
    for k, z in enumerate(pol.get('zooms') or []):
        zs = punches.get(k)                             # the punch-in polish --build laid for polish.json's zoom k
        if not zs:
            continue
        add(id=f'Z{k + 1}', kind='zoom', target=f'Z{k + 1}', t=round(zs[0]['f0'] / float(fps), 3),
            len=round((zs[-1]['f1'] - zs[0]['f0']) / float(fps), 2), label=f"Z{k + 1} punch-in {zs[0]['scale']:.0%}",
            detail=(z.get('anchor') or {}).get('say', ''), why=z.get('why', ''), state='done', color='orange')
    for it in tl['tracks'].get('V3') or []:
        add(id=it['id'], kind='text', target=it['id'], t=round(float(Fraction(it['rec_f']) / fps), 3),
            len=round(float(Fraction(it['len_f']) / fps), 2), label=f"{it['id']} text", detail=it.get('text', ''),
            why=next((x.get('why', '') for x in pol.get('text') or [] if x.get('id') == it['id']), ''), state='done', color='white')
    from .polish import music_tracks
    words = load_json(pdir / 'transcript' / 'words.json', []) or []
    lines = _lines(pdir)
    for k, s in enumerate(pol.get('sections') or []):
        ln = lines.get(s.get('from'))
        t0 = clean_time(tl, words[ln['i0']]['s']) if ln else 0.0
        add(id=f'M{k + 1}', kind='music', target=f'section {k + 1}', t=round(t0, 3), len=0.0,
            label=f"M{k + 1} music: {s.get('music') or 'none'}", detail=s.get('name', ''), why='', state='done', color='pink',
            options=sorted(music_tracks()))
    for k, d in enumerate(tl.get('transitions') or []):
        add(id=f'X{k + 1}', kind='transition', target=f'X{k + 1}', t=d['t'], len=d.get('dur', 0.4), label=f"X{k + 1} {d['kind']}",
            detail='', why='', state='done', color='green')
    order = {'unsure': 0, 'missing': 1, 'weak': 1}
    out.sort(key=lambda d: (order.get(d['state'], 2), d['t']))
    return out


def candidates(pdir, did):
    """What a decision can be swapped to: [{value, label, detail}]."""
    d = next((x for x in decisions(pdir) if x['id'] == did), None)
    if not d:
        raise StudioError(f'no decision {did}')
    if d['kind'] == 'take':
        takes = {g['id']: g for g in (load_json(pdir / 'takes.json', {}) or {}).get('groups', [])}
        g = takes[did]
        out = []
        for v in d['options']:
            if v == 'all':
                out.append({'value': 'all', 'label': 'keep everything', 'detail': ''})
            else:
                how, lb = v.split(':', 1)
                t = {**g.get('takes', {}), **g.get('options', {})}.get(lb, {})
                out.append({'value': v, 'label': f"{'only take' if how == 'keep' else 'remove'} {lb}", 'detail': t.get('text', '')[:120]})
        return out
    if d['kind'] == 'broll':
        f = (load_json(pdir / 'broll' / 'finds.json', {}) or {}).get(did) or {}
        return [{'value': c['c'], 'label': f"{c['c']} {'picture' if c.get('still') else fmt_ts(c.get('in', 0))}",
                 'detail': (c.get('title') or '')[:100] + ('' if c.get('official') else ' (not official)')}
                for c in f.get('candidates') or []]
    if d['kind'] == 'sfx':
        from .polish import sound_catalog
        tl = load_json(pdir / 'timeline.json')
        mood = next((it.get('mood') for it in tl['tracks'].get('A3') or [] if it.get('id') == did), None)
        cat = sound_catalog()
        same = [{'value': f"file:{Path(it['path']).name}", 'label': Path(it['path']).name, 'detail': mood} for it in cat if it['mood'] == mood]
        other = [{'value': f'mood:{m}', 'label': f'a {m} sound', 'detail': ''} for m in sorted({it['mood'] for it in cat} - {mood, 'whoosh'})]
        return same + other
    if d['kind'] in ('music', 'gif_slot'):
        return [{'value': o, 'label': o, 'detail': ''} for o in d.get('options') or []]
    return []


# ---------------------------------------------------------------- apply

def said_once_share(pdir, a, b):
    """For a new removal [a, b] (recording seconds): the share of its words said again nearby (cut's rule)."""
    from . import cut as cutlib
    from .common import settings
    words = load_json(pdir / 'transcript' / 'words.json', []) or []
    cut = load_json(pdir / 'cut.json', {}) or {}
    takes = load_json(pdir / 'takes.json', {}) or {}
    project = load_json(pdir / 'project.json', {}) or {}
    removals, _, _ = cutlib.removals_of(cut, takes, project.get('duration') or (words[-1]['e'] if words else b))
    new = removals + [{'range': [a, b]}]
    cov = cutlib.said_once(words, new, float(settings().get('retake_window', 180)), cutlib.cue_keys())
    return cov.get(len(new) - 1, (1.0, []))[0]


def rec_range(pdir, a_clean, b_clean):
    """A stretch of the clean video -> recording seconds (within one kept piece)."""
    tl = load_json(pdir / 'timeline.json')
    for it in tl['tracks']['V1']:
        s0 = it['rec_in']
        s1 = s0 + (it['rec_range'][1] - it['rec_range'][0])
        if s0 - 1e-3 <= a_clean < s1:
            a = it['rec_range'][0] + (a_clean - s0)
            return round(a, 3), round(min(it['rec_range'][1], a + (b_clean - a_clean)), 3)
    raise StudioError(f'{fmt_ts(a_clean)} is not in the clean video')


def validate(pdir, req):
    """Checks before anything is written: the files didn't change since the page loaded; every target exists; a new
    removal of words said only once needs your confirmation (warn, never block). -> warnings."""
    now = base(pdir)
    for k, v in (req.get('base') or {}).items():
        if k in now and now[k] != v:
            raise StudioError(f'{FILES[k]} changed since the page was loaded (Claude or another window?): reload first')
    known = {d['id']: d for d in decisions(pdir)}
    warns = []
    for c in req.get('changes') or []:
        if c.get('action') == 'wish':
            if c.get('at_line') not in _lines(pdir) or not str(c.get('what', '')).strip():
                raise StudioError(f"{c.get('id')}: a wish needs a line and a few words about what to show")
            continue
        if c.get('kind') == 'removal' and c.get('target') == 'new':
            a, b = rec_range(pdir, *c['range'])
            share = said_once_share(pdir, a, b)
            from .cut import SAID_ONCE_COVER
            if share < SAID_ONCE_COVER and not c.get('confirmed'):
                warns.append({'id': c.get('id'), 'text': f"{fmt_ts(c['range'][0])}-{fmt_ts(c['range'][1])}: these words are "
                              f"said only here ({share:.0%} found again nearby). Remove anyway?"})
            continue
        d = known.get(c.get('target_id') or c.get('target'))
        if not d:
            raise StudioError(f"{c.get('id')}: there is no decision {c.get('target')}")
        if c.get('action') not in d['actions']:
            raise StudioError(f"{c.get('id')}: {d['id']} can't be '{c.get('action')}' (it can: {', '.join(d['actions'])})")
    return warns


def write_changes(pdir, changes):
    """Your changes, written into EditKaro's decision files (mechanical; no Claude). -> {file: True} changed."""
    cut = load_json(pdir / 'cut.json', {}) or {}
    plan = load_json(pdir / 'plan.json', {}) or {}
    pol = load_json(pdir / 'polish.json', {}) or {}
    mine = load_json(pdir / FILES['picks'], {}) or {'version': 1, 'items': {}}
    approved = load_json(pdir / 'studio' / 'approved.json', {}) or {'ids': []}
    removals = {f"#{r['num']}": r for r in load_json(pdir / 'removals.json', []) or []}
    items = {it['id']: it for it in plan.get('items', [])}
    changed = set()
    words = load_json(pdir / 'transcript' / 'words.json', []) or []
    for c in changes:
        kind, act, tgt = c['kind'], c['action'], c.get('target_id') or c.get('target')
        if act == 'approve':
            approved['ids'] = sorted(set(approved['ids']) | {tgt})
            if kind == 'take':                          # an unsure take decision you agree with: its yellow marker goes
                for d in cut.get('decisions', []):
                    if d.get('group') == tgt and d.get('sure') is False:
                        d['sure'] = True
                        d['reason'] = (d.get('reason', '') + ' (checked by you)').strip()
                        changed.add('cut')
            if kind == 'removal':
                r = removals.get(c.get('target'))
                if r and not r.get('sure', True):
                    for d in cut.get('decisions', []):
                        if d.get('group') == r.get('group'):
                            d['sure'] = True
                            changed.add('cut')
            continue
        if kind == 'removal':
            if act == 'restore':
                r = removals[c['target']]
                cut.setdefault('restored', []).append({'num': r['num'], 'range': r['range'], 'what': r.get('group') or r['kind'],
                                                       'text': (r.get('text') or '')[:120], 'at': _now(), 'by': 'studio'})
            elif act == 'remove' and c.get('target') == 'new':
                a, b = rec_range(pdir, *c['range'])
                text = ' '.join(w['w'] for w in words if w['e'] > a and w['s'] < b)
                cut.setdefault('manual_removals', []).append({'range': [a, b], 'reason': c.get('note') or 'removed by you (studio)',
                                                              'text': text[:200]})
            elif act == 'remove':                       # a restored removal goes again
                n = int(str(c['target']).lstrip('#'))
                cut['restored'] = [x for x in cut.get('restored') or [] if x.get('num') != n]
            changed.add('cut')
        elif kind == 'take' and act == 'swap':
            d = next(x for x in cut.get('decisions', []) if x.get('group') == tgt)
            to = c['to']
            d.pop('keep', None)
            d.pop('remove', None)
            if to == 'all':
                d['keep'] = 'all'
            elif to.startswith('keep:'):
                d['keep'] = [to[5:]]
            else:
                d['remove'] = [to[7:]]
            d['sure'] = True
            d['reason'] = f"your choice in the studio{': ' + c['note'] if c.get('note') else ''}"
            changed.add('cut')
        elif kind == 'broll':
            if act == 'swap':
                mine['items'][tgt] = {'pick': c['to'], 'why': c.get('note') or 'your choice (studio)'}
                items.get(tgt, {}).pop('removed_by_you', None)
            elif act == 'trim':
                cur = mine['items'].get(tgt) or {'pick': _current_pick(pdir, tgt)}
                mine['items'][tgt] = {**cur, 'in': float(c['in']), 'out': float(c['out'])}
            elif act == 'remove':
                if tgt in items:
                    items[tgt]['removed_by_you'] = c.get('note') or True
                    changed.add('plan')
                mine['items'].pop(tgt, None)
            changed.add('picks')
        elif kind == 'wish':
            n = 1 + max([int(i[1:]) for i in items if i.startswith('W') and i[1:].isdigit()] or [0])
            ln = _lines(pdir)[c['at_line']]
            first = next((w['w'] for w in words[ln['i0']:ln['i1'] + 1]), '')
            plan.setdefault('items', []).append({
                'id': f'W{n}', 'type': 'broll', 'anchor': {'line': c['at_line'], 'say': first}, 'dur': 3.0, 'dur_range': [2.0, 4.0],
                'kind': 'still', 'what': c['what'], 'look_for': [c['what']], 'subject': {'type': 'thing', 'title': c['what']},
                'search': [c['what']], 'priority': 1, 'sure': True, 'wish': True, 'reason': f"your wish (studio){': ' + c['note'] if c.get('note') else ''}"})
            changed.add('plan')
        elif kind == 'gif_slot':
            it = items.get(tgt)
            if act == 'remove':
                it['removed_by_you'] = c.get('note') or True
            elif act == 'swap':
                it['emotion'] = c['to']
            changed.add('plan')
        elif kind in ('sfx', 'zoom', 'text', 'music', 'transition'):
            _polish_change(pol, kind, act, tgt, c)
            changed.add('polish')
    if 'cut' in changed:
        save_json(pdir / 'cut.json', cut)
    if 'plan' in changed:
        save_json(pdir / 'plan.json', plan)
    if 'picks' in changed:
        save_json(pdir / FILES['picks'], mine)
    if 'polish' in changed:
        save_json(pdir / 'polish.json', pol)
    save_json(pdir / 'studio' / 'approved.json', approved)
    return changed


def _current_pick(pdir, iid):
    from .broll import merge_picks
    return next((p.get('pick') for p in merge_picks(pdir)['picks'] if p.get('item') == iid), None)


def _polish_change(pol, kind, act, tgt, c):
    if kind == 'sfx':
        lst = pol.setdefault('sfx', [])
        it = next((x for x in lst if x.get('id') == tgt), None)
        if act == 'remove':
            if it:
                lst.remove(it)
            else:                                       # a routine whoosh: skipped from now on
                pol['skip'] = sorted(set(pol.get('skip') or []) | {tgt})
        elif act == 'swap' and it:
            to = c['to']
            if to.startswith('file:'):
                it['file'] = to[5:]
            else:
                it['mood'], it['file'] = to[5:], None
    elif kind == 'zoom':
        k = int(tgt[1:]) - 1
        zs = pol.get('zooms') or []
        if 0 <= k < len(zs):
            zs[k]['removed'] = True
        pol['zooms'] = [z for z in zs if not z.get('removed')]
    elif kind == 'text':
        lst = pol.get('text') or []
        it = next((x for x in lst if x.get('id') == tgt), None)
        if it and act == 'remove':
            lst.remove(it)
        elif it and act == 'edit':
            it['text'] = str(c['text']).strip()[:48]
    elif kind == 'music':                               # "M2" or "section 2"
        k = int(re.sub(r'\D', '', tgt)) - 1
        s = (pol.get('sections') or [])[k]
        s['music'] = None if act == 'remove' else c['to']
    elif kind == 'transition':
        k = int(tgt[1:]) - 1
        lst = pol.get('transitions') or []
        if 0 <= k < len(lst):
            lst.pop(k)


def _now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def snapshot(pdir):
    """The decision files as they are now -> studio/history/<time>/ (for undo)."""
    h = pdir / 'studio' / 'history' / datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    h.mkdir(parents=True)
    have = {}
    for k, v in FILES.items():
        src = pdir / v
        have[k] = src.exists()
        if src.exists():
            (h / k).with_suffix('.json').write_bytes(src.read_bytes())
    save_json(h / 'files.json', have)
    return h


def restore(pdir, h):
    have = load_json(h / 'files.json', {}) or {}
    for k, v in FILES.items():
        dst = pdir / v
        if have.get(k):
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(((h / k).with_suffix('.json')).read_bytes())
        else:
            dst.unlink(missing_ok=True)


def record(pdir, changes, apply_id=None):
    """One line per change, with what EditKaro had decided and the words around it (kept forever, for learning)."""
    tl = load_json(pdir / 'timeline.json')
    known = {d['id']: d for d in decisions(pdir)}
    with open(pdir / 'studio' / 'corrections.jsonl', 'a', encoding='utf-8') as f:
        for c in changes:
            d = known.get(c.get('target_id') or c.get('target')) or {}
            t = d.get('t', (c.get('range') or [0])[0])
            lid, text = line_at(pdir, tl, t)
            f.write(json.dumps({'when': _now(), 'project': pdir.name, 'kind': c['kind'], 'action': c['action'],
                                'target': c.get('target'), 'to': c.get('to') or c.get('text'),
                                'had': {k: d.get(k) for k in ('label', 'detail', 'why') if d.get(k)},
                                'context': {'line': lid, 'say': text, 'at': fmt_ts(t)}, 'note': c.get('note', ''),
                                'apply': apply_id},
                               ensure_ascii=False) + '\n')
    wishes = [c for c in changes if c.get('action') == 'wish']
    if wishes:
        fc = load_json(pdir / 'studio' / 'for-claude.json', {}) or {'wishes': [], 'rules': 'pending'}
        fc['wishes'] += [{'line': c['at_line'], 'what': c['what'], 'note': c.get('note', ''), 'when': _now()} for c in wishes]
        save_json(pdir / 'studio' / 'for-claude.json', fc)


def steps_for(pdir, changed):
    """The commands that build the video again, only those needed."""
    tl = load_json(pdir / 'timeline.json') or {}
    polished = (pdir / 'polish.json').exists() and bool(tl.get('polish'))
    has_broll = (pdir / 'plan.json').exists()
    steps = []
    if 'cut' in changed:
        steps += [['cut', '--check'], ['cut']]
    if has_broll and (changed & {'cut', 'plan', 'picks'}):
        steps.append(['broll', '--place'])
    if polished and (changed & {'cut', 'plan', 'picks', 'polish'}):
        steps.append(['polish', '--build'])
    if changed:
        steps += [['render', '--size', str(PROXY_H), '--anyway'], ['export'], ['qa']]
    return steps


def apply(pdir, req):
    """Checks, history, the changes, the corrections; -> {'warnings'} (nothing written) or {'steps', 'history'}."""
    (pdir / 'studio').mkdir(exist_ok=True)
    warns = validate(pdir, req)
    if warns:
        return {'warnings': warns}
    changes = req.get('changes') or []
    save_json(pdir / 'studio' / 'changes.json', {'version': 1, 'project': pdir.name, 'made': _now(),
                                                   'base': req.get('base'), 'changes': changes})
    h = snapshot(pdir)
    record(pdir, changes, h.name)               # (before writing: the context is what you saw)
    changed = write_changes(pdir, changes)
    save_json(h / 'changed.json', sorted(changed))
    return {'steps': steps_for(pdir, changed), 'history': h.name, 'changed': sorted(changed)}


def undo(pdir):
    """The files as they were before the last apply; -> the steps to build again."""
    hist = sorted((pdir / 'studio' / 'history').glob('*'))
    if not hist:
        raise StudioError('nothing to undo')
    h = hist[-1]
    restore(pdir, h)
    changed = set(load_json(h / 'changed.json', []) or FILES)
    shutil.rmtree(h)
    with open(pdir / 'studio' / 'corrections.jsonl', 'a', encoding='utf-8') as f:   # those corrections were taken back
        f.write(json.dumps({'when': _now(), 'undo': h.name}) + '\n')
    return {'steps': steps_for(pdir, changed), 'undone': h.name}


# ---------------------------------------------------------------- the background job (one at a time)

class Jobs:
    """Runs EditKaro's own commands one after another, never two heavy jobs at once."""

    def __init__(self, pdir, runner=None):
        self.pdir, self.lock, self.state = pdir, threading.Lock(), {'running': False, 'log': [], 'done': None}
        self.runner = runner or self._run

    def _run(self, args):
        r = subprocess.run([sys.executable, str(ROOT / 'run.py'), args[0], self.pdir.name if self.pdir.parent == OUTPUT
                            else str(self.pdir), *args[1:]],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        return r.returncode, (r.stdout + r.stderr).strip()

    def start(self, steps, on_fail=None, after=None):
        if not self.lock.acquire(blocking=False):
            raise StudioError('EditKaro is still building the last change: wait for it to finish')
        name = (lambda s: 'the browser copy' if callable(s) else ' '.join(s))
        self.state = {'running': True, 'log': [], 'done': None, 'steps': [name(s) for s in steps], 'at': 0}

        def go():
            try:
                for k, s in enumerate(steps):
                    self.state['at'] = k
                    try:
                        code, out = s() if callable(s) else self.runner(s)
                    except Exception as e:              # (a failed ffmpeg run, a missing preview ...)
                        code, out = 1, f'{type(e).__name__}: {e}'
                    self.state['log'].append({'step': name(s), 'ok': code == 0, 'out': out[-1500:]})
                    if code != 0:
                        self.state['done'] = 'failed'
                        if on_fail:
                            self.state['log'].append({'step': 'undo', 'ok': True, 'out': on_fail()})
                        return
                if after:
                    try:
                        after()
                    except Exception as e:              # the browser copy failed: the build itself is done
                        self.state['log'].append({'step': 'the browser copy', 'ok': False, 'out': f'{type(e).__name__}: {e}'})
                self.state['done'] = 'ok'
            finally:
                self.state['running'] = False
                self.lock.release()
        threading.Thread(target=go, daemon=True).start()
        return self.state


# ---------------------------------------------------------------- the browser copy and the thumbnails

def source_video(pdir):
    for name in ('preview.mp4', 'clean.mp4'):
        if (pdir / name).exists():
            return pdir / name
    raise StudioError(f'no preview yet: python run.py render {pdir.name}')


def cold_open_skip(pdir, src):
    """['-ss', seconds] when `src` is a preview that starts with the cold open: the page's copy and thumbnails leave it
    out, so every time on the page is the clean video's time."""
    tl = load_json(pdir / 'timeline.json', {}) or {}
    co = tl.get('cold_open')
    if not co or Path(src).name != 'preview.mp4':
        return []
    from .common import rate
    from .timeline import front_frames
    return ['-ss', f"{float(front_frames(tl)) / float(rate(tl['fps'])):.3f}"]


def make_proxy(pdir, fmt='mp4'):
    """A small copy (540p) the browser plays: H.264 MP4, or VP9 WebM when the browser can't play H.264."""
    src = source_video(pdir)
    out = pdir / 'studio' / f'proxy.{fmt}'
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return out
    out.parent.mkdir(exist_ok=True)
    tmp = out.with_name(f'proxy.tmp.{fmt}')
    v = (['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '26', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k',
          '-movflags', '+faststart'] if fmt == 'mp4' else
         ['-c:v', 'libvpx-vp9', '-b:v', '0', '-crf', '36', '-deadline', 'realtime', '-cpu-used', '8', '-row-mt', '1',
          '-c:a', 'libopus', '-b:a', '96k'])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *cold_open_skip(pdir, src), '-i', str(src), '-vf', f'scale=-2:{PROXY_H}',
                    *v, str(tmp)], capture_output=True, check=True)
    tmp.replace(out)
    return out


def make_strips(pdir):
    """A thumbnail every 2 s, PER_STRIP to a picture: strip-NNN.jpg and strip.json."""
    src = source_video(pdir)
    d = pdir / 'studio'
    meta = load_json(d / 'strip.json', {}) or {}
    if meta.get('source_mtime') == src.stat().st_mtime and all((d / f).exists() for f in meta.get('files', [])):
        return meta
    for old in d.glob('strip-*.jpg'):
        old.unlink()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *cold_open_skip(pdir, src), '-i', str(src), '-vf',
                    f'fps=1/{EVERY},scale={TW}:{TH}:force_original_aspect_ratio=decrease,pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2,'
                    f'tile={PER_STRIP}x1', '-q:v', '5', str(d / 'strip-%03d.jpg')], capture_output=True, check=True)
    files = sorted(p.name for p in d.glob('strip-*.jpg'))
    meta = {'every': EVERY, 'per_strip': PER_STRIP, 'w': TW, 'h': TH, 'files': files, 'source_mtime': src.stat().st_mtime}
    save_json(d / 'strip.json', meta)
    return meta


# ---------------------------------------------------------------- the page's summary of the project

def project_info(pdir):
    tl = load_json(pdir / 'timeline.json') or {}
    project = load_json(pdir / 'project.json', {}) or {}
    phases = [n for n, ok in ((1, bool(tl)), (3, bool(tl.get('tracks', {}).get('V2')) or (pdir / 'plan.json').exists()),
                              (4, bool(tl.get('polish')))) if ok]
    hist = sorted((pdir / 'studio' / 'history').glob('*'))
    corr = pdir / 'studio' / 'corrections.jsonl'
    n_corr = sum(1 for ln in open(corr, encoding='utf-8') if ln.strip() and '"undo"' not in ln) if corr.exists() else 0
    return {'name': pdir.name, 'raw': project.get('duration'), 'clean': tl.get('duration'), 'phases': phases,
            'base': base(pdir), 'undo': len(hist), 'corrections': n_corr,
            'per_10_min': round(n_corr / max(1e-6, (tl.get('duration') or 1) / 600), 1),
            'for_claude': load_json(pdir / 'studio' / 'for-claude.json', {}) or {}}


# ---------------------------------------------------------------- learning: corrections and rules

def corrections_text(pdir, since=None):
    """Your corrections, one compact line each, for Claude to read (and propose rules from)."""
    path = pdir / 'studio' / 'corrections.jsonl'
    if not path.exists():
        return 'no corrections yet'
    out = []
    rows = [json.loads(ln) for ln in path.read_text(encoding='utf-8').splitlines() if ln.strip()]
    undone = {c['undo'] for c in rows if c.get('undo')}
    for c in rows:
        if c.get('undo') or (since and c['when'] < since):
            continue
        had = c.get('had') or {}
        out.append(('(undone) ' if c.get('apply') in undone else '') + f"{c['when'][:16]} {c['kind']} {c['action']} {c.get('target') or ''}"
                   + (f" -> {c['to']}" if c.get('to') else '')
                   + f" | had: {had.get('label', '')} {had.get('detail', '')[:60]}"
                   + f" | {c['context'].get('line') or ''} \"{c['context'].get('say', '')[:80]}\""
                   + (f" | note: {c['note']}" if c.get('note') else ''))
    return '\n'.join(out)


def read_rules(path=None):
    """[{num, section, text, origin, retired}] from rules.md."""
    import re
    path = path or RULES                  # 2.1.0: looked up when called (a test points RULES at a file of its own)
    if not Path(path).exists():
        return []
    out, section = [], None
    for ln in Path(path).read_text(encoding='utf-8').splitlines():
        if ln.startswith('## '):
            section = ln[3:].strip()
        m = re.match(r'^- (~~)?\*\*R(\d+)\*\* (.+?)(~~)?(?: \((\d{4}-\d\d-\d\d.*)\))?$', ln.strip())
        if not (m and m.group(5)):            # 2.0.0: the dated origin first (a rule may end in brackets itself)
            m = re.match(r'^- (~~)?\*\*R(\d+)\*\* (.+?)(~~)?(?: \((.*)\))?$', ln.strip())
        if m:
            out.append({'num': int(m.group(2)), 'section': section, 'text': m.group(3).strip(), 'origin': m.group(5) or '',
                        'retired': bool(m.group(1)) or section == 'Retired'})
    return out


def rules_line(pdir=None):
    """The active rules for a planner's RULES line (a project's own rules.md first, else EditKaro's); retired ones
    left out."""
    path = (Path(pdir) / 'rules.md') if pdir and (Path(pdir) / 'rules.md').exists() else RULES
    active = [r for r in read_rules(path) if not r['retired']]
    return ' '.join(f"R{r['num']} {r['text']}" for r in active) or '(none yet)'


def write_rules(rules, path=None, head=None):
    """head: the first lines (2.0.0: the rules `learn` keeps aside have their own)."""
    path = path or RULES
    head = head or ['# Rules EditKaro learned from you',
                    'Claude reads these before every decision. Edit freely: plain words are enough.', '']
    body = []
    for sec in RULE_SECTIONS:
        rs = [r for r in rules if r['section'] == sec and not r['retired']]
        if rs:
            body += [f'## {sec}'] + [f"- **R{r['num']}** {r['text']}" + (f" ({r['origin']})" if r['origin'] else '') for r in rs] + ['']
    old = [r for r in rules if r['retired']]
    if old:
        body += ['## Retired'] + [f"- ~~**R{r['num']}** {r['text']}~~" + (f" ({r['origin']})" if r['origin'] else '') for r in old] + ['']
    Path(path).write_text('\n'.join(head + body), encoding='utf-8')


def add_rule(text, section, origin, path=None, head=None):
    """A rule you approved: the next number, the date and where it came from. -> its number."""
    if section not in RULE_SECTIONS:
        raise StudioError(f'section must be one of: {", ".join(RULE_SECTIONS)}')
    path = path or RULES
    rules = read_rules(path)
    num = 1 + max([r['num'] for r in rules] or [0])        # retired numbers are never used again
    rules.append({'num': num, 'section': section, 'text': text.strip(), 'origin': f"{datetime.date.today()}, {origin}",
                  'retired': False})
    write_rules(rules, path, head)
    return num


def retire_rule(num, why, path=None):
    path = path or RULES
    rules = read_rules(path)
    r = next((x for x in rules if x['num'] == num), None)
    if not r:
        raise StudioError(f'there is no rule R{num}')
    r['retired'] = True
    r['origin'] = f"{r['origin']}; retired {datetime.date.today()}: {why}".strip('; ')
    write_rules(rules, path)


# ---------------------------------------------------------------- blind A/B tests

def ab_excerpts(diff, total, n=5, lo=45.0, hi=90.0):
    """About n stretches of 45-90 s where versions A and B differ most. diff: [(t, weight)] differences in time."""
    if total <= hi:
        return [(0.0, round(total, 3))]
    length = min(hi, max(lo, total / (n * 2)))
    starts = [k * 5.0 for k in range(int((total - length) / 5.0) + 1)]
    scored = sorted(((sum(w for t, w in diff if s <= t < s + length), s) for s in starts), reverse=True)
    out = []
    for score, s in scored:
        if len(out) >= n:
            break
        if all(s + length <= a or s >= b for a, b in out):
            out.append((s, s + length))
    return sorted((round(a, 3), round(b, 3)) for a, b in out)


def ab_make(pdir, name, a_set, b_set, render=None, seed=None):
    """Two versions of the project, each built with its settings into abtest/<name>/a and /b (540p), and the
    excerpts where they differ most, each shown as "1" and "2" in a hidden random order."""
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,60}', name):
        raise StudioError(f'"{name}": an A/B test name is one word (letters, digits, - or _)')
    d = pdir / 'abtest' / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    render = render or _ab_render
    out = {}
    for lab, st in (('a', a_set), ('b', b_set)):
        vdir = d / lab
        vdir.mkdir()
        for f in ('project.json', 'timeline.json', 'cut.json', 'takes.json', 'plan.json', 'polish.json', 'removals.json'):
            if (pdir / f).exists():
                shutil.copyfile(pdir / f, vdir / f)
        tl_v = load_json(vdir / 'timeline.json', {}) or {}
        if tl_v.pop('cold_open', None):                 # A/B compares settings, not openings: excerpts at clean times
            save_json(vdir / 'timeline.json', tl_v)
        for sub in ('transcript', 'broll'):
            if (pdir / sub).exists():
                shutil.copytree(pdir / sub, vdir / sub, ignore=shutil.ignore_patterns('sheets', 'parts'))
        cfg = d / f'{lab}-settings.json'
        save_json(cfg, st)
        out[lab] = render(vdir, cfg)
    ta, tb = (load_json(d / x / 'timeline.json') for x in 'ab')
    total = float(ta['duration'])
    diff = _ab_diff(ta, tb)
    rnd = random.Random(seed)
    excerpts = []
    for k, (s, e) in enumerate(ab_excerpts(diff, total), 1):
        first = rnd.choice('ab')
        excerpts.append({'n': k, 'clean': [s, e], 'shown_as': {'1': first, '2': 'b' if first == 'a' else 'a'}, 'choice': None, 'note': ''})
    test = {'name': name, 'made': str(datetime.date.today()), 'a': {'label': _ab_label(a_set), 'settings': a_set},
            'b': {'label': _ab_label(b_set), 'settings': b_set}, 'excerpts': excerpts, 'result': None, 'revealed': False}
    save_json(d / 'abtest.json', test)
    return test


def _ab_label(st):
    return ', '.join(f'{k} = {v}' for k, v in st.items())


def _ab_diff(ta, tb):
    """Where two timelines differ: zooms, text, sounds, B-roll (each change counts once, at its time)."""
    fps = float(rate(ta['fps']))
    out = []

    def keyset(t):
        ks = {('z', z['f0'], z['f1'], z['scale']) for z in t.get('zooms') or []}
        for tr in ('V2', 'V3', 'A2', 'A3'):
            ks |= {(tr, it['rec_f'], it['len_f']) for it in t['tracks'].get(tr) or []}
        return ks
    for k in keyset(ta) ^ keyset(tb):
        out.append((k[1] / fps, 1.0))
    return out


def _ab_render(vdir, cfg):
    env = {**__import__('os').environ, 'EDITKARO_SETTINGS': str(cfg)}
    for args in (['polish', '--build'] if (vdir / 'polish.json').exists() else [], ['render', '--size', str(PROXY_H), '--anyway']):
        if args:
            r = subprocess.run([sys.executable, str(ROOT / 'run.py'), args[0], str(vdir), *args[1:]], env=env,
                               capture_output=True, text=True, encoding='utf-8', errors='replace')
            if r.returncode != 0:
                raise StudioError(f'version {vdir.name}: {args[0]} failed:\n' + (r.stdout + r.stderr)[-800:])
    return vdir / ('preview.mp4' if (vdir / 'preview.mp4').exists() else 'clean.mp4')


def ab_view(test):
    """What the page may see: no A/B labels until every excerpt is judged."""
    if test.get('revealed'):
        return test
    return {**test, 'a': None, 'b': None, 'excerpts': [{k: v for k, v in e.items() if k != 'shown_as'} for e in test['excerpts']]}


def ab_judge(pdir, name, n, choice, note=''):
    path = pdir / 'abtest' / name / 'abtest.json'
    test = load_json(path)
    if choice not in ('1', '2', 'same'):
        raise StudioError('choose 1, 2 or same')
    e = next(x for x in test['excerpts'] if x['n'] == n)
    e['choice'], e['note'] = choice, note
    if all(x['choice'] for x in test['excerpts']):
        res = {'a': 0, 'b': 0, 'same': 0}
        for x in test['excerpts']:
            res['same' if x['choice'] == 'same' else x['shown_as'][x['choice']]] += 1
        test['result'], test['revealed'] = res, True
    save_json(path, test)
    return ab_view(test)


# ---------------------------------------------------------------- the hand-off to ClipKaro

def shorts(pdir, final=None):
    """shorts-hints.md (the strongest moments EditKaro knows of) and the command for ClipKaro. -> (hints path, command)."""
    import os
    src = Path(final) if final else source_video(pdir)
    tl = load_json(pdir / 'timeline.json')
    pol = load_json(pdir / 'polish.json', {}) or {}
    plan = load_json(pdir / 'plan.json', {}) or {}
    lines = []
    for z in pol.get('zooms') or []:
        if z.get('at'):
            lines.append((z['at']['t'], f"a punch-in: \"{(z.get('anchor') or {}).get('say', '')}\" ({z.get('why', '')})"))
    for s in pol.get('sfx') or []:
        if s.get('at') and s.get('mood') in ('funny', 'shock', 'reveal', 'hype'):
            lines.append((s['at']['t'], f"a {s['mood']} moment: \"{(s.get('anchor') or {}).get('say', '')}\""))
    for it in plan.get('items', []):
        if it.get('priority') == 1 and it.get('type') == 'broll' and 'at' in it and not it.get('dropped'):
            lines.append((it['at'], f"a named film or person: {it.get('what', '')[:80]}"))
    lines.sort()
    note = ('Times are in the clean cut (EditKaro\'s preview). Your final render from Resolve may differ where you '
            'changed things there: ClipKaro finds the moments by their words anyway.') if not final else \
        'Times are in the clean cut; your final video follows it unless you changed the cut in Resolve.'
    md = [f'# Shorts hints: {pdir.name}', '', f'For ClipKaro, made by EditKaro on {datetime.date.today()}. {note}', '',
          f'Video: {src}', ''] + [f'- {fmt_ts(t)} {what}' for t, what in lines]
    path = pdir / 'shorts-hints.md'
    path.write_text('\n'.join(md) + '\n', encoding='utf-8')
    return path, clipkaro_command(str(final) if final else str(src), os.name == 'nt')


def clipkaro_command(video, windows):
    """ClipKaro's fetch command for a video, quoted for the system (Windows: double quotes; macOS / Linux: single
    quotes, a ' inside written as '\\'')."""
    if windows:
        return f'python run.py fetch "{video}"'
    return "python3 run.py fetch '" + video.replace("'", "'\\''") + "'"


# ---------------------------------------------------------------- the command

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--port', type=int, default=0)
    ap.add_argument('--no-browser', action='store_true')
    ap.add_argument('--abtest', metavar='NAME')
    ap.add_argument('--a', nargs='*', default=[], metavar='KEY=VALUE')
    ap.add_argument('--b', nargs='*', default=[], metavar='KEY=VALUE')
    ap.add_argument('--shorts', action='store_true')
    ap.add_argument('--final', default=None, help='--shorts: your final video (from Resolve)')
    ap.add_argument('--corrections', action='store_true')
    ap.add_argument('--rules', action='store_true', help='show rules.md (with --add / --retire: change it)')
    ap.add_argument('--add', metavar='TEXT', help='--rules: a rule you approved, in plain words')
    ap.add_argument('--section', default='B-roll and GIFs', help=f'--add: one of {", ".join(RULE_SECTIONS)}')
    ap.add_argument('--origin', default='', help='--add: where it came from ("ramayana-review; you removed 4 of 5 memes")')
    ap.add_argument('--retire', type=int, metavar='N', help='--rules: retire rule N (kept, never proposed again)')
    ap.add_argument('--why', default='you changed your mind', help='--retire: why')
    a = ap.parse_args()
    if a.rules:
        try:
            if a.add:
                print(f'-> R{add_rule(a.add, a.section, a.origin or "approved by you")} added to {RULES}')
            if a.retire:
                retire_rule(a.retire, a.why)
                print(f'-> R{a.retire} retired')
        except StudioError as e:
            die(str(e))
        print(RULES.read_text(encoding='utf-8') if RULES.exists() else f'no rules yet ({RULES})')
        from . import rulefacts                    # 2.1.0: each rule's reach and record, from the library
        facts = rulefacts.facts_lines()
        if facts:
            print('\nreach and record (held / broke), from the library:\n  ' + '\n  '.join(facts))
        return
    if not a.project:
        die('which project? python run.py studio <project>')
    pdir = project_dir(a.project)
    if a.corrections:
        print(corrections_text(pdir))
        try:                                       # 2.1.0 (vision 011): the rules patterns offer (only your yes writes one)
            from . import findings, rulefacts
            findings.collect_safe(pdir)
            print('\n' + rulefacts.offers_text())
        except Exception as e:                     # noqa: BLE001 (the corrections above are what matters)
            print(f'\n(the rules to offer could not be read: {e})')
        return
    if a.shorts:
        path, cmd = shorts(pdir, a.final)
        print(f'-> {path}\nIn your ClipKaro folder, run:\n   {cmd}\nor tell Claude there: "make shorts from {a.final or source_video(pdir)}; '
              f'the hints are in {path}"')
        return
    if a.abtest:
        def parse(kv):
            out = {}
            for x in kv:
                k, _, v = x.partition('=')
                out[k] = json.loads(v) if v.strip() in ('true', 'false', 'null') or v.replace('.', '', 1).isdigit() else v
            return out
        print(f'-> A/B test "{a.abtest}": building both versions (540p; a few minutes each) ...', flush=True)
        test = ab_make(pdir, a.abtest, parse(a.a), parse(a.b))
        print(f"   {len(test['excerpts'])} excerpt(s) ready: judge them on the page (python run.py studio {pdir.name})")
        return
    from .studio_server import serve
    serve(pdir, a.port, open_browser=not a.no_browser)


if __name__ == '__main__':
    main()
