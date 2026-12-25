"""EK-026 "Try the sample": a short made-up recording that comes with EditKaro, for whoever has no raw recording ready.

    python run.py sample                start it: the project "sample" (its words written down, its mistakes found)
       (Claude reads takes.txt and writes cut.json, then `cut`, as with any video: the edit-video skill)
    python run.py sample --check        how good the edit is, against the known answers: which mistakes went, which lines are whole
    python run.py sample --pictures     the four pictures that come with it, laid over the words they belong to (no search, no
                                        internet, no YouTube login)
    python run.py sample --again        start it from the beginning (the old one is kept aside)
    python run.py sample --again --listen   have your own processor write the words down, also when that takes many minutes

EditKaro's mascot speaks for a minute and a half, with mistakes made on purpose: a line said three times, a sentence that stops
halfway, "ek minute, phir se", a six-second pause, a stutter. sample/make_sample.py made it, so the right answers are known to the
hundredth of a second (sample/expected.json). `--check` compares by the sound: in the seconds of a mistake nothing may be heard any
more, in the seconds of a good line nothing may be missing (0.2 s either way). Before there is a cut it says which mistakes `takes`
found: that part needs no Claude, so the Windows check on GitHub runs it on every change.

Writing the words down takes a minute on an NVIDIA card. A processor took 3 min 15 s on a good laptop with nothing else running,
and 17 minutes on a busy one, with the smaller model, which hears where a word starts less exactly (5 of the 6 mistakes found). So
without a card the words that came with the sample are used (sample/words.json, heard on a card), and it says so.

The sample's project is marked as a test (project.json "test"): nothing in it is learned as a habit of yours.
Where every file of the sample comes from: sample/LICENCES.md. The way back: delete the folder sample/; nothing else needs it.
"""
import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

from .common import OUTPUT, ROOT, clock, die, fmt_ts, load_json, save_json, settings, update_project

FOLDER = ROOT / 'sample'
NAME = 'sample'
OTHER_NAME = 'editkaro-sample'          # when a project of yours is called "sample" already
SLACK_S = 0.2                           # this much of a mistake may still be heard, this much of a good line may be missing ...
SLACK_SHARE = 0.3                       # ... but never more than this share of it (a stutter is half a second long)
QUIET_DB = 24                           # quieter than the loud parts by this much: silence between the words
FOUND_SHARE = 0.5                       # `takes` found a mistake when one group covers this share of it
CLIP_S = (2.0, 7.0)                     # a picture stays at least and at most this long
NEEDED = ('raw.mp4', 'expected.json', 'mine')
WORDS = 'words.json'                    # what the speech model heard, for computers without an NVIDIA card


def missing(folder=None):
    """The parts of the sample that are not in this copy of EditKaro."""
    folder = Path(folder or FOLDER)
    return [n for n in NEEDED if not (folder / n).exists()]


def answers(folder=None):
    return load_json(Path(folder or FOLDER) / 'expected.json') or {}


def need_it():
    gone = missing()
    if gone:
        die(f"the sample is not in this copy of EditKaro (sample/{', sample/'.join(gone)} missing). Update EditKaro (\"update "
            'EditKaro\", or git pull), or try it with a short video of your own: edit this video: "<path>"')


def folder_for_it():
    """output/sample, or another name when that one is a project of your own."""
    p = OUTPUT / NAME
    theirs = load_json(p / 'project.json')
    return p if theirs is None or theirs.get('sample') else OUTPUT / OTHER_NAME


def the_project():
    p = folder_for_it()
    if not (load_json(p / 'project.json') or {}).get('sample'):
        die('the sample has not been started yet: python run.py sample')
    return p


# ---------------------------------------------------------------- starting it

def words_that_came_with_it(pdir):
    """No NVIDIA card here: the words the speech model heard on ours, instead of minutes on the processor."""
    from .transcribe import write_transcript
    came = load_json(FOLDER / WORDS) or {}
    if not came.get('words'):
        return
    project = update_project(pdir, {'language': 'hinglish', 'asr_model': came['model'], 'asr_device': 'came with the sample'})
    write_transcript(pdir, came['words'], project)
    print('-> no NVIDIA card is used here, so the words that came with the sample are used: a processor needs 3 to 15 minutes to\n'
          '   write them down. For your own video that wait is real: about twice as long as the video, more on a busy or older\n'
          '   computer. (to try it with the sample: python run.py sample --again --listen)', flush=True)


def start(again=False, lang='hinglish', device=None, listen=False):
    """The sample as a project of its own: its recording and pictures copied, its words written down, its mistakes found."""
    from . import gpu, ingest, takes, transcribe
    need_it()
    pdir = folder_for_it()
    if (pdir / 'project.json').exists() and not again:
        clock(project=str(pdir.resolve()))
        print(f'-> the sample is there already: output/{pdir.name} (from the beginning: python run.py sample --again)')
        print(f'next:    {where_it_stands(pdir)}')
        return pdir
    if pdir.exists() and any(pdir.iterdir()):
        aside = pdir.with_name(f"{pdir.name}-old-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
        try:
            pdir.rename(aside)
        except OSError:
            die(f'the old sample is open in another program (DaVinci Resolve?): close it, or delete {pdir}, and try again')
        print(f'-> the old one is kept in output/{aside.name} (delete it when you like)')
    pdir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(FOLDER / 'raw.mp4', pdir / 'raw.mp4')
    shutil.copytree(FOLDER / 'mine', pdir / 'mine', dirs_exist_ok=True)
    ingest.ingest([str(pdir / 'raw.mp4')], pdir.name)
    update_project(pdir, {'title': 'EditKaro sample', 'sample': True, 'test': True, 'genre': 'explainer', 'background_blur': False})
    clock(project=str(pdir.resolve()))
    if not listen and gpu.pick_device(device or settings().get('device', 'auto')) != 'cuda':
        words_that_came_with_it(pdir)
    transcribe.run(pdir, lang=lang, device=device)
    takes.run(pdir)
    print(f'\nproject: {pdir.name}\nnext:    {where_it_stands(pdir)}')
    return pdir


def where_it_stands(pdir):
    if not (pdir / 'timeline.json').exists():
        return f'Claude reads output/{pdir.name}/takes.txt and writes cut.json; then  python run.py cut {pdir.name}'
    if not (pdir / 'plan.json').exists():
        return 'python run.py sample --check   and then the pictures:  python run.py sample --pictures'
    return (f'python run.py export {pdir.name}   and then  python run.py resolve {pdir.name} --anyway   (the sample needs no storyboard; '
            f'a video file instead: python run.py render {pdir.name} --anyway)')


# ---------------------------------------------------------------- how good the edit is

def heard(wav):
    """-> (hundredths of a second in which the voice is heard, as a list of True/False)."""
    import numpy as np
    import soundfile as sf
    x, sr = sf.read(str(wav), dtype='float32')
    n = sr // 100
    x = x[:len(x) // n * n].reshape(-1, n)
    db = 10 * np.log10(np.mean(x ** 2, axis=1) + 1e-12)
    return db > np.percentile(db, 95) - QUIET_DB


def kept_mask(timeline, n):
    """Which hundredths of the recording still play somewhere in the edit."""
    import numpy as np
    on = np.zeros(n, bool)
    for it in timeline['tracks']['V1']:
        a, b = it['rec_range']
        on[max(0, round(a * 100)):max(0, round(b * 100))] = True
    return on


def compare(expected, voice, kept, max_pause):
    """[{'what': 'goes' | 'stays' | 'pause', 'ok', 'at', 'text', 'off', 'why'}]: `off` = the seconds that are wrong."""
    out = []
    for kind in ('goes', 'stays'):
        for x in expected[kind]:
            a, b = round(x['from'] * 100), round(x['to'] * 100)
            said = int(voice[a:b].sum()) / 100
            wrong = int((voice[a:b] & (kept[a:b] if kind == 'goes' else ~kept[a:b])).sum()) / 100
            out.append({'what': kind, 'ok': wrong <= min(SLACK_S, SLACK_SHARE * said) + 1e-9, 'at': [x['from'], x['to']],
                        'text': x['text'], 'off': wrong, 'why': x.get('why', '')})
    for p in expected['pauses']:
        left = int(kept[round(p['from'] * 100):round(p['to'] * 100)].sum()) / 100
        out.append({'what': 'pause', 'ok': left <= max_pause + SLACK_S, 'at': [p['from'], p['to']], 'text': '', 'off': left,
                    'why': f"a pause of {p['seconds']:g} s"})
    return out


def found(expected, takes):
    """Which of the mistakes `takes` lists: [(the mistake, the group's id and kind, or None)]. A cue ("ek minute, phir se") is
    a note of the group around it, not a take."""
    spans, cues = [], []
    for g in takes.get('groups') or []:
        for t in [*(g.get('takes') or {}).values(), *(g.get('options') or {}).values()]:
            if t.get('range'):
                spans.append((float(t['range'][0]), float(t['range'][1]), f"{g['id']} {g['kind']}"))
        if g.get('range') and any(str(n).startswith('cue ') for n in g.get('notes') or []):
            cues.append((float(g['range'][0]), float(g['range'][1]), f"{g['id']}'s note"))
    out = []
    for x in expected['goes']:
        best = max(spans + (cues if x.get('kind') == 'cue' else []), key=lambda s: min(s[1], x['to']) - max(s[0], x['from']), default=None)
        share = (min(best[1], x['to']) - max(best[0], x['from'])) / (x['to'] - x['from']) if best else 0
        out.append((x, best[2] if share >= FOUND_SHARE else None))
    return out


def check(pdir, folder=None):
    """Prints how the edit compares with the known answers. -> True when everything is right."""
    expected = answers(folder)
    takes = load_json(pdir / 'takes.json')
    if not takes:
        die(f'nothing to check yet: python run.py takes {pdir.name}')
    got = found(expected, takes)
    n = sum(1 for _, g in got if g)
    print(f'-> the sample: `takes` found {n} of the {len(got)} mistakes made on purpose')
    for x, g in got:
        print(f"   {'[ok]' if g else '[!!]'} {fmt_ts(x['from'])}  {x['why']}" + (f'  ({g})' if g else ': not found'))
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        print(f'   no cut yet, so that is all there is to compare. next: {where_it_stands(pdir)}')
        return n == len(got)
    voice = heard(pdir / 'audio16k.wav')
    rows = compare(expected, voice, kept_mask(timeline, len(voice)), float(settings().get('max_pause', 0.6)))
    of = lambda k: [r for r in rows if r['what'] == k]          # noqa: E731
    right = lambda k: sum(r['ok'] for r in of(k))               # noqa: E731
    print(f"-> the cut: {right('goes')} of {len(of('goes'))} mistakes gone, {right('stays')} of {len(of('stays'))} good lines whole, "
          f"the long pause {'shortened' if right('pause') == len(of('pause')) else 'still there'} "
          f"({fmt_ts(expected['seconds'])} recorded, {fmt_ts(float(timeline.get('duration') or 0))} left)")
    for r in rows:
        if not r['ok']:
            said = {'goes': f"still heard ({r['off']:.1f} s): {r['why']}", 'stays': f"{r['off']:.1f} s of a good line missing",
                    'pause': f"{r['off']:.1f} s left of {r['why']}"}[r['what']]
            print(f"   [!!] {fmt_ts(r['at'][0])}-{fmt_ts(r['at'][1])}  {said}" + (f'  "{r["text"]}"' if r['text'] else ''))
    good = all(r['ok'] for r in rows)
    print('   everything is as it should be' if good else
          f'   look at these in cut.json, then: python run.py cut {pdir.name}, and check again')
    return good


# ---------------------------------------------------------------- the pictures that come with it

def plan_items(expected, timeline, words, lines):
    """The B-roll plan for the pictures, as the planner would write it: each one on the first kept words of the lines it belongs
    to, until those lines end. Tied to words, so it holds whatever the speech model wrote."""
    from .broll import clean_at, word_kept
    out = []
    for k, p in enumerate(expected['pictures'], 1):
        idx = [i for i, w in enumerate(words) if p['from'] - 0.1 <= (w['s'] + w['e']) / 2 <= p['to'] + 0.1 and word_kept(timeline, w)]
        ln = next((x for x in lines if idx and x['i0'] <= idx[0] <= x['i1']), None)
        if not ln:
            continue
        say = ' '.join(words[i]['w'] for i in idx[:4] if i <= ln['i1'])
        a, b = clean_at(timeline, words[idx[0]]['s'] + 0.01), clean_at(timeline, words[idx[-1]]['e'] - 0.01)
        dur = round(min(CLIP_S[1], max(CLIP_S[0], (b or a) - a)), 2)
        out.append({'id': f'P{k}', 'type': 'broll', 'kind': 'still', 'anchor': {'line': f"L{ln['n']}", 'say': say}, 'lag': 0.0,
                    'what': p['what'][0].upper() + p['what'][1:], 'look_for': p['what'], 'subject': {'type': 'thing', 'title': p['what']},
                    'mine': p['file'], 'dur': dur, 'dur_range': [max(CLIP_S[0], round(dur - 1, 2)), round(dur + 0.5, 2)],
                    'priority': 1, 'sure': True})
    return out


def pictures(pdir):
    """The sample's four pictures on V2: the plan written here, then the usual B-roll steps (your own files: nothing is searched)."""
    from . import broll
    timeline = load_json(pdir / 'timeline.json') or die(f'the clean cut comes first: {where_it_stands(pdir)}')
    old = load_json(pdir / 'plan.json')
    if old and not old.get('sample'):
        die(f'output/{pdir.name}/plan.json is a plan of your own: `python run.py broll {pdir.name}` goes on with it')
    words = load_json(pdir / 'transcript' / 'words.json') or []
    lines = load_json(pdir / 'transcript' / 'sentences.json') or []
    items = plan_items(answers(), timeline, words, lines)
    if not items:
        die('none of the lines the pictures belong to is in the edit any more')
    save_json(pdir / 'plan.json', {'sample': True, 'items': items})
    broll.search_all(pdir)
    broll.place(pdir)
    print(f'next:    {where_it_stands(pdir)}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='compare the edit with the known answers')
    ap.add_argument('--pictures', action='store_true', help='lay the pictures that come with it over their words')
    ap.add_argument('--again', action='store_true', help='start it from the beginning')
    ap.add_argument('--device', default=None, help='auto, cuda or cpu (for the words)')
    ap.add_argument('--listen', action='store_true', help='write the words down on this computer, also without an NVIDIA card')
    a = ap.parse_args()
    if a.check or a.pictures:
        need_it()
        pdir = the_project()
        clock(project=str(pdir.resolve()))
        if a.check:
            sys.exit(0 if check(pdir) else 1)
        pictures(pdir)
    else:
        start(a.again, device=a.device, listen=a.listen)


if __name__ == '__main__':
    main()
