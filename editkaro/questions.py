"""EK-019 (the owner's review: a question came twice, with a time he could not play): every question he is asked about a
video, once, with the time in his own recording.

    python run.py questions <project>                          the questions asked so far, with his answers
    python run.py questions <project> --ask "sarcasm or praise?" --line L63
                                                               writes the question down and prints how to ask it ("At
                                                               1:41 in your 3:13 video ..."), or says it was asked already
    python run.py questions <project> --reply "his words"      his answer to what was asked last (--id Q3: to that one)

They are kept in output/<project>/questions.json. A question is done when he has replied to the message it was in, also
when he passed over it: then Claude decides, and says what it chose. `brief --check` writes the plan's questions down by
itself and refuses one that is done; `brief --approve --note` keeps his answer. A place is remembered by the recording's
file and its second there, so a passage moved to another place of the video is still the same place."""
import argparse
import datetime
import re
from pathlib import Path

from .common import die, load_json, norm_token, own_time, own_where, project_dir, save_json, sound_key

SAME_PLACE_S = 4.0           # two questions this close in one recording are about the same place ...
SAME_THERE = 0.5             # ... and one question when they share this much of the shorter one's words
SAME_ANYWHERE = 0.8          # no place, or another one: nearly the same words (at least SAME_WORDS of them)
SAME_WORDS = 3
SMALL = {sound_key(w) for w in ('a an the is are was were do does did you your i me my it its this that there here or and of in on at to '
                                'for with should shall want like say said line video keep hai hain ka ke ki ko kya ye yeh yah vo woh '
                                'mein main se aur ya').split()}


def path_of(pdir):
    return Path(pdir) / 'questions.json'


def load(pdir):
    return (load_json(path_of(pdir), {}) or {}).get('questions') or []


def _save(pdir, qs):
    save_json(path_of(pdir), {'questions': qs})


def _words(text):
    keys = {sound_key(norm_token(w)) for w in re.split(r'[\s/]+', str(text or ''))}
    return {k for k in keys if k} - SMALL


def _place(pdir, t):
    """Where second t of the recording is in his own file: {'file', 'at', 'where'}, or {}."""
    sources = (load_json(Path(pdir) / 'project.json', {}) or {}).get('sources') or []
    if t is None or not sources:
        return {}
    src, at = own_time(sources, t)
    return {'file': src.get('name') or Path(str(src.get('path') or '')).name, 'at': round(at, 2), 'where': own_where(sources, t)}


def same(q, text, place):
    """Is `text` (at `place`) the question q, maybe in other words?"""
    a, b = _words(q['q']), _words(text)
    if not a or not b:
        return norm_token(q['q']) == norm_token(text)
    share = len(a & b) / min(len(a), len(b))
    if place and q.get('file') == place['file'] and abs(q.get('at', -99) - place['at']) <= SAME_PLACE_S:
        return share >= SAME_THERE
    if place and q.get('file'):                         # two places: "sarcasm or praise?" may be asked at each
        return False
    return share >= SAME_ANYWHERE and len(a & b) >= min(SAME_WORDS, len(a), len(b))


def find(pdir, text, t=None):
    """The question asked before that this one is, or None. t: its place (recording seconds)."""
    place = _place(pdir, t)
    return next((q for q in load(pdir) if same(q, text, place)), None)


def note(pdir, text, t=None, stage='', quote='', options=()):
    """Write a question down (once) -> the stored question."""
    old = find(pdir, text, t)
    if old:
        return old
    qs = load(pdir)
    q = {'id': f'Q{len(qs) + 1}', 'q': str(text).strip(), 'stage': stage, **_place(pdir, t),
         'asked': datetime.datetime.now().isoformat(timespec='seconds')}
    if quote:
        q['quote'] = quote
    if options:
        q['options'] = list(options)
    _save(pdir, [*qs, q])
    return q


def reply(pdir, words, qid=None):
    """His words, kept with every question still open (or with qid) -> the ids that are done now."""
    qs = load(pdir)
    now = datetime.datetime.now().isoformat(timespec='seconds')
    done = [q for q in qs if (q['id'] == qid if qid else not q.get('replied'))]
    for q in done:
        q.update(reply=str(words or '').strip(), replied=now)
    if done:
        _save(pdir, qs)
    return [q['id'] for q in done]


def asked_line(q):
    """What to know about a question that was asked before."""
    if q.get('replied'):
        return (f"{q['id']} was asked on {q['asked'][:10]}"
                + (f"; his words: \"{q['reply']}\"" if q.get('reply') else '; he passed over it')
                + ". Don't ask it again: use his answer, or decide yourself and say what you chose")
    return f"{q['id']} was asked on {q['asked'][:10]}, no answer yet. Don't ask it again: decide yourself and say what you chose"


def ask_text(q):
    """The question as he reads it: the time in his own recording first."""
    where = f"At {q['where']}" if q.get('where') else ''
    if where and q.get('quote'):
        where += f" ({q['quote']})"
    return f"{where}: {q['q']}" if where else q['q']


def _line(pdir, line_id):
    """(the line's start in recording seconds, its first words in quotes)."""
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    n = int(re.sub(r'\D', '', str(line_id)) or 0)
    ln = next((x for x in load_json(Path(pdir) / 'transcript' / 'sentences.json') or [] if x['n'] == n), None)
    if not ln:
        die(f'no line {line_id} in {Path(pdir).name}')
    ws = [w['w'] for w in words[ln['i0']:ln['i1'] + 1]]
    return ln['s'], '"' + ' '.join(ws[:7]) + (' ...' if len(ws) > 7 else '') + '"'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--ask', metavar='QUESTION', help='write a question down and print how to ask it')
    ap.add_argument('--line', help='the line it is about (L63)')
    ap.add_argument('--at', type=float, help='or its second in the recording, as in takes.txt')
    ap.add_argument('--stage', default='', help='where in the edit it is asked (names, plan, storyboard ...)')
    ap.add_argument('--reply', metavar='WORDS', help='his answer, in his words, to every question still open')
    ap.add_argument('--id', help='with --reply: to this question only')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.ask:
        t, quote = _line(pdir, a.line) if a.line else (a.at, '')
        old = find(pdir, a.ask, t)
        if old:
            print(f'ALREADY ASKED: {asked_line(old)}.')
            return
        from . import autopilot
        if autopilot.on(pdir):                          # EK-042: his word "autopilot": decide, and tell him at the end
            print(f'AUTOPILOT: don\'t ask. Decide it yourself, then write it down: python run.py autopilot {pdir.name} --decided "<what>" '
                  f'--why "<why>" --step "{a.stage or "edit"}"' + (f' (it is about {quote})' if quote else ''))
            return
        q = note(pdir, a.ask, t, a.stage, quote)
        print(f"-> {q['id']}, ask him:  {ask_text(q)}\n   then: python run.py questions {pdir.name} --reply \"<his words>\"")
        return
    if a.reply is not None:
        if a.id and a.id not in {q['id'] for q in load(pdir)}:
            die(f'no question {a.id} in {pdir.name}')
        ids = reply(pdir, a.reply, a.id)
        print(f"-> his answer is kept with {', '.join(ids)}" if ids else '-> no question was open')
        return
    qs = load(pdir)
    if not qs:
        print('no question asked yet')
    for q in qs:
        print(f"{q['id']} [{q.get('stage') or '-'}] {ask_text(q)}\n     "
              + (f"his words: \"{q['reply']}\"" if q.get('reply') else 'he passed over it' if q.get('replied') else 'no answer yet')
              + '  (never ask it again)')


if __name__ == '__main__':
    main()
