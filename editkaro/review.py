"""review.md: what the clean cut took out, so you can check it in a few minutes. (`cut` writes it.)

  * the top: raw length -> clean length, how many of each kind were removed, the time saved by
    shortening pauses;
  * the UNSURE items first (yellow markers in Resolve), then every removal, numbered #1, #2 ...: its time
    in the raw recording and in the clean video, the words, the reason, and how to bring it back
    ("keep 4", or tell Claude "keep #4");
  * at the end, "please check by watching": the 3-5 riskiest cuts.
"""
from . import gamecut
from .common import fmt_ts, part_zero

KIND_NAMES = {'retake': 'repeated lines (retakes)', 'thought': 'the same thought said again in other words',
              'restart': 'restarted sentences', 'fumble': 'fumbles and stutters',
              'cue': 'talking to yourself', 'unclear': 'unclear mumbles', 'extra': 'other removals (setup chatter ...)',
              'shorter': 'taken out to make it shorter, on your yes',
              'manual': 'removed by hand', 'dead air': 'dead air at the start or end',
              'lone word': 'a lone "to"/"so" left by a removed take', **gamecut.KIND_NAMES}


def risk(r):
    """Higher = more worth a look: unsure first, then words that are not clearly said again, then long ones."""
    a, b = r['range']
    score = 0.0
    if not r.get('sure', True):
        score += 10
    score += (1 - r.get('said_again', 1.0)) * 5
    if r.get('said_once_ok') and r['kind'] not in ('manual', 'dead air'):
        score += 2
    score += min(3.0, (b - a) / 20)
    return score


def item(r, project):
    a, b = r['range']
    parts = project.get('sources') or []
    where = f'{fmt_ts(a)}-{fmt_ts(b)}'
    if len(parts) > 1:
        from .timeline import part_of
        k = part_of(parts, a)
        if any(s.get('in') for s in parts):         # 1.1.0: lines were moved: the file's own name and second
            where += f' ({parts[k]["name"]} at {fmt_ts(a - part_zero(parts[k]))})'
        else:
            where += f' (part {k + 1}: {fmt_ts(a - parts[k]["offset"])})'
    what = r['group'] or r['kind']
    if r.get('label'):
        what += f" take {r['label']}" if len(r['label']) == 1 and r['label'] != 'X' else f" {r['label']}"
    rows = [f"**#{r['num']}** {what} · raw {where} · clean video {fmt_ts(r['clean_at'])} · {b - a:.1f} s"]
    if r.get('text'):
        rows.append(f"> {r['text'][:400]}")
    elif r['kind'] == 'dead air':
        rows.append('> (silence)')
    why = r.get('reason') or ''
    if r.get('said_once_ok') and r['kind'] not in ('extra', 'shorter', 'manual', 'dead air'):
        why += f" (said only once, removed because: {r['said_once_ok']})"
    if why:
        rows.append(f'Why: {why}')
    if r['restored']:
        rows.append('Restored: it is back in the video.')
    else:
        rows.append(f"To restore: `python run.py keep {project.get('name')} {r['num']}` (or tell Claude \"keep #{r['num']}\")")
    return '\n'.join(rows)


def write(pdir, project, words, takes, cut, timeline, numbered):
    s = timeline['stats']
    raw, clean = s['raw'], s['clean']
    active = [r for r in numbered if not r['restored']]
    counts = {}
    for r in active:
        counts[r['kind']] = counts.get(r['kind'], 0) + 1
    unsure = [r for r in active if not r.get('sure', True)]
    unsure_kept = [d for d in cut.get('decisions') or [] if d.get('sure') is False
                   and not any(r.get('group') == d.get('group') for r in active)]
    rows = [f"# Review: {project.get('title') or project.get('name')}", '',
            f"**{fmt_ts(raw)} → {fmt_ts(clean)}** ({(raw - clean) / max(1e-6, raw):.0%} shorter). "
            f"{len(active)} removal(s), {s['pauses']} pause(s) shortened ({fmt_ts(s['pause_saved'])} saved)"
            + (f", {s['fillers']} um/uh cut" if s.get('fillers') else '') + '.', '']
    if counts:
        rows += ['| What was removed | How many | Time |', '|---|---|---|']
        for k, n in sorted(counts.items(), key=lambda x: -x[1]):
            t = sum(r['range'][1] - r['range'][0] for r in active if r['kind'] == k)
            rows.append(f'| {KIND_NAMES.get(k, k)} | {n} | {fmt_ts(t)} |')
        rows.append('')
    rows += ['Times: "raw" is the time in your recording, "clean video" the time in clean.mp4 and in the '
             'DaVinci Resolve timeline (red marker = removed, yellow = unsure, please check).', '']
    if cut.get('notes'):
        rows += ['## Notes from Claude', '', str(cut['notes']).strip(), '']
    rows += ['## Unsure: please check these first', '']
    if not unsure and not unsure_kept:
        rows += ['Nothing: every decision was clear.', '']
    for r in unsure:
        rows += [item(r, project), '']
    for d in unsure_kept:
        g = next((x for x in takes.get('groups', []) if x['id'] == d.get('group')), None)
        if g:
            rows += [f"**{g['id']}** kept as it is (unsure) · raw {fmt_ts(g['range'][0])}-{fmt_ts(g['range'][1])}",
                     f"Why: {d.get('reason', '')}",
                     f"To remove it: tell Claude \"remove {g['id']}\", or `python run.py remove {project.get('name')} "
                     f"{g['range'][0]:.2f}-{g['range'][1]:.2f}`", '']
    rows += ['## Every removal', '']
    for r in numbered:
        if r.get('sure', True) or r['restored']:
            rows += [item(r, project), '']
    risky = sorted((r for r in active if r['kind'] not in ('dead air', 'shorter')), key=risk, reverse=True)[:5]
    risky = [r for r in risky if risk(r) > 0.5][:5] or risky[:3]
    rows += ['## Please check by watching', '',
             'The cuts most worth a look in clean.mp4 (or in Resolve, at the markers):', '']
    for r in risky:
        rows.append(f"- **#{r['num']}** at {fmt_ts(r['clean_at'])} in the clean video: "
                    f"\"{(r.get('text') or '')[:90]}\"")
    if not risky:
        rows.append('- nothing stands out')
    rows += ['', '---', f"Made by EditKaro `cut` from cut.json and takes.json ({timeline['built']}).", '']
    path = pdir / 'review.md'
    path.write_text('\n'.join(rows), encoding='utf-8')
    return path
