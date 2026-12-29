"""Proof on screen (EK-025): a fact you state gets the page that proves it.

    python run.py proof <project>                         the facts of this video, each with its source and where it stands
    python run.py proof <project> --link "Beat 7" "<link, or the path of a file>"      the same as the box on the page
                                                          (also --link PR1 "...", --link P7 "..." for an ordinary place; a page
                                                          that failed before is told, and opened again only with --again)
    python run.py proof <project> --skip PR2              no proof card there: your face stays (--back PR2: again)
    python run.py proof <project> --search | --check      the facts without a link, for one helper; what it found
    python run.py proof <project> --make                  opens every page, marks its line, makes the moving clips for V2
         --quote PR1 "..."  --label PR1 "..."  --show PR1  --plain PR1  --card PR1  --fresh      (editkaro/proofpages.py)

The owner (25 Dec 2026): when he states a fact ("some movies cross this much in that days"), EditKaro notices it by itself;
the storyboard before B-roll shows a proof card for it with a box ("paste the link, or the path of a file on this
computer"); every other beat has the same box, for a clip or a picture he found.

How it goes: the reader marks the facts (mark `fact`: a number, a date, a record, a law, "they said ..."; never an
opinion), code keeps the strongest (about one a minute: `pick`) in proof/proof.json, each with an id (PR1) that stays;
`broll --check` puts them into plan.json as places of the type `proof` (`into_plan`), so the sketch, the storyboard and
`broll --place` lay them out like every other picture. What he pastes is kept by `take_answers`, after he has sent it.

Only what the real page says is ever shown. His words are never changed: a number that differs is shown to him.
Off: settings "proof_cards": false (no cards, no search for sources; the boxes stay and may stay empty).
"""
import argparse
import ipaddress
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from . import modes
from .common import die, fmt_ts, load_json, project_dir, save_json, settings, update_project

GREEN = (15, 118, 110)              # a proof card's own colour, beside the purple ones
PER_MIN = 1.0                       # about one proof card a minute, the strongest facts first ...
APART_S = 6.0                       # ... and none this close after another one
SHOW_S = (4.5, 9.0)                 # a page is on screen this long at least (it must be read) and at most
PDFS = ('.pdf',)
PICTURES = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff')
VIDEOS = ('.mp4', '.mov', '.mkv', '.webm', '.m4v', '.gif')
MOST_SOURCE = 2000                  # letters in a pasted link or path
PLACES = ('broll', 'insert', 'face_cover', 'gif_slot')
ID = re.compile(r'PR\d+$')
PAGE_FIELDS = ('state', 'why', 'near', 'his', 'theirs', 'who', 'when', 'title', 'said', 'url', 'page', 'small')     # what its page gave


def on(pdir=None):
    """Proof cards are used in this video: project.json "proof_cards" ("no proof cards" in a message), else the settings'
    (false = as before EK-025), or its mode. EK-048: basic mode makes none by itself, but a page he gave, and a card that was there before
    the mode changed, stay."""
    if wanted(pdir):
        return True
    return pdir is not None and modes.decided(pdir, 'proof_cards', settings())[1] == 'mode' and any(e.get('source') for e in load(pdir)['facts'])


def wanted(pdir=None):
    """Does EditKaro look for facts and their pages by itself in this video?"""
    return modes.value(pdir, 'proof_cards', settings()) is not False


def path_of(pdir):
    return Path(pdir) / 'proof' / 'proof.json'


def load(pdir):
    """{'version', 'next', 'facts': [entry]} of this project. An entry: id, line, say, claim, proof, number, strength;
    source and by ('you' | 'search') once there is one; skip; for an ordinary place with a document: place."""
    return load_json(path_of(pdir), None) or {'version': 1, 'next': 1, 'facts': []}


def save(pdir, doc):
    path_of(pdir).parent.mkdir(parents=True, exist_ok=True)
    save_json(path_of(pdir), doc)


def clear(e):
    """A new source for a fact: everything the old one gave goes."""
    for k in (*PAGE_FIELDS, 'source', 'quote', 'by', 'official', 'second', 'more', 'tried', 'none', 'anyway', 'plain', 'label', 'skip'):
        e.pop(k, None)


def entry(doc, pid):
    return next((e for e in doc['facts'] if e['id'] == str(pid).upper()), None)


# ---------------------------------------------------------------- the facts (the reader's marks)

def _num(line_id):
    m = re.fullmatch(r'\s*[Ll]?(\d+)\s*', str(line_id or ''))
    return int(m.group(1)) if m else None


def reader_line(pdir=None):
    """The reader's input: nothing to say, unless the cards are off."""
    return '' if wanted(pdir) else 'FACTS: proof cards are off: never use the mark `fact`'


def problems_of(doc):
    """What is wrong with the facts in read/reader.json (for `read --check`)."""
    out = []
    for x in doc.get('lines') or []:
        if x.get('mark') == 'fact':
            for f, why in (('claim', 'the fact in one line, as he states it'), ('proof', 'what would prove it')):
                if not str(x.get(f) or '').strip():
                    out.append(f"{x.get('line')}: a fact needs \"{f}\" ({why})")
    return out


def summary_lines(doc, pdir=None):
    return [f"FACT {x.get('line')}: {x.get('claim')} -> {x.get('proof')}" for x in doc.get('lines') or []
            if x.get('mark') == 'fact'] if on(pdir) else []


def marked(pdir):
    """Every fact of the video: the reader's, with the changes of the approved plan ("none" on a line takes its fact out;
    a `fact` there adds one)."""
    pdir = Path(pdir)
    reader = load_json(pdir / 'read' / 'reader.json', {}) or {}
    brief = load_json(pdir / 'brief.json', {}) or {}
    out = [x for x in reader.get('lines') or [] if x.get('mark') == 'fact' and _num(x.get('line')) is not None]
    for x in brief.get('marks') or []:
        n = _num(x.get('line'))
        if x.get('mark') in (None, '', 'none', 'plain'):
            out = [y for y in out if _num(y['line']) != n]
        elif x.get('mark') == 'fact' and n is not None:
            out = [y for y in out if _num(y['line']) != n] + [x]
    return [{'line': f"L{_num(x['line'])}", 'claim': str(x.get('claim') or x.get('note') or '').strip(),
             'proof': str(x.get('proof') or '').strip(), 'say': str(x.get('say') or '').strip(),
             'number': str(x.get('number') or '').strip(), 'strength': _strength(x)} for x in out
            if str(x.get('claim') or x.get('note') or '').strip()]


def show_s(spoken, said=''):
    """How long a page is on screen: as long as he says the fact, at least long enough to read the marked words (they are
    marked after about 2.4 s; 22 letters a second)."""
    return min(SHOW_S[1], max(SHOW_S[0], spoken, 2.4 + len(said or '') / 22))


def _strength(x):
    try:
        return min(3, max(1, int(x.get('strength') or 2)))
    except (TypeError, ValueError):
        return 2


def pick(facts, at, total):
    """(the facts that get a card, the ones left out): about one a minute, the strongest first, none right after another.
    at: {number in the list: its clean second} (a fact whose words were cut has none: it gets no card)."""
    most = max(1, int(round(total / 60.0 * PER_MIN)))
    order = sorted((k for k in range(len(facts)) if k in at), key=lambda k: (-facts[k]['strength'], at[k]))
    took = []
    for k in order:
        if len(took) < most and all(abs(at[k] - at[j]) >= APART_S for j in took):
            took.append(k)
    return [facts[k] for k in sorted(took, key=lambda k: at[k])], [facts[k] for k in range(len(facts)) if k not in took]


def _anchor(fact, words, lines, timeline):
    """(the words to start on, clean start, clean end) of a fact: its own words in the line ("say"), else the line's first
    kept words. None when the line was cut out."""
    from .broll import anchor_kept, find_words, word_kept, word_span
    ln = lines.get(fact['line'])
    if not ln:
        return None
    kept = [k for k in range(ln['i0'], ln['i1'] + 1) if word_kept(timeline, words[k])]
    if not kept:
        return None
    span = find_words(words, ln, fact['say'], kept=lambda i: word_kept(timeline, words[i])) if fact.get('say') else None
    if not span or not anchor_kept(timeline, words, span):
        span = [kept[0], kept[-1]]
    say = ' '.join(words[k]['w'] for k in range(span[0], min(span[1], span[0] + 5) + 1) if k in set(kept))
    a, b = word_span(timeline, words[span[0]])[0], word_span(timeline, words[span[1]])[1]
    return None if a is None or b is None else (say, a, b)


def sync(pdir, timeline=None):
    """proof.json brought up to date with the reader's facts: a fact keeps its id (and its source) as long as its line and
    claim stay, a new one gets the next id, one that is gone goes (never one with a link of his). -> the document."""
    pdir = Path(pdir)
    doc = load(pdir)
    timeline = timeline or load_json(pdir / 'timeline.json')
    if not on(pdir) or not timeline:
        return doc
    facts = marked(pdir)
    if not facts and not doc['facts']:
        return doc
    words = load_json(pdir / 'transcript' / 'words.json') or []
    lines = {f"L{ln['n']}": ln for ln in load_json(pdir / 'transcript' / 'sentences.json') or []}
    where = {k: _anchor(f, words, lines, timeline) for k, f in enumerate(facts)}
    took, left = pick(facts, {k: w[1] for k, w in where.items() if w}, float(timeline.get('duration') or 0))
    old, new = [e for e in doc['facts'] if not e.get('place')], []
    for f in took:
        same = next((e for e in old if e['line'] == f['line'] and e['claim'] == f['claim']), None) or \
            next((e for e in old if e['line'] == f['line'] and sum(x['line'] == f['line'] for x in took) == 1), None)
        if same:
            old.remove(same)
            new.append({**same, **f})
        else:
            new.append({'id': f"PR{doc['next']}", **f})
            doc['next'] += 1
    new += [e for e in old if e.get('by') == 'you' and e.get('source') and e['line'] in lines]
    new += [e for e in doc['facts'] if e.get('place')]
    doc['left_out'] = [{'line': f['line'], 'claim': f['claim']} for f in left]
    if new != doc['facts'] or not path_of(pdir).exists():
        doc['facts'] = new
        save(pdir, doc)
    return doc


# ---------------------------------------------------------------- the places in plan.json

def into_plan(pdir, plan, timeline=None):
    """The proof cards as places of plan.json (type `proof`), called by `broll --check` before its own checks: made again
    from proof.json each time, so the planners never write them. Off, or skipped: taken out again."""
    pdir = Path(pdir)
    items = plan.get('items') or []
    mine = [it for it in items if it.get('type') == 'proof']
    if not on(pdir) or not (mine or (pdir / 'read' / 'reader.json').exists() or path_of(pdir).exists()):
        plan['items'] = [it for it in items if it.get('type') != 'proof' or it.get('was')] if mine else items
        for it in plan['items']:
            _as_before(it)
        return plan
    timeline = timeline or load_json(pdir / 'timeline.json')
    doc = sync(pdir, timeline)
    documents = {e['place']: e for e in doc['facts'] if e.get('place') and not e.get('skip')}
    before = {it['id']: {k: it[k] for k in ('dropped', 'removed_by_you', 'mine_from') if k in it} for it in mine}
    keep = []
    for it in items:                                    # an ordinary place he gave a document: it shows that page
        if it.get('type') == 'proof' and not it.get('was'):
            continue
        if it.get('id') in documents:
            if it.get('type') != 'proof':
                it['was'], it['type'] = it.get('type'), 'proof'
        else:
            _as_before(it)
        keep.append(it)
    words = load_json(pdir / 'transcript' / 'words.json') or []
    lines = {f"L{ln['n']}": ln for ln in load_json(pdir / 'transcript' / 'sentences.json') or []}
    for e in doc['facts']:
        if e.get('place') or e.get('skip'):
            continue
        spot = _anchor(e, words, lines, timeline)
        if not spot:
            continue
        say, a, b = spot
        dur = round(show_s(b - a, e.get('said')), 2)
        keep.append({'id': e['id'], 'type': 'proof', 'anchor': {'line': e['line'], 'say': say}, 'lag': 0.0, 'dur': dur,
                     'dur_range': [round(max(3.5, dur - 1.0), 2), round(dur + 0.5, 2)], 'priority': 1, 'sure': True,
                     'layout': 'full', 'what': f"The page that proves it: {e['claim']}", 'claim': e['claim'],
                     'proof': e.get('proof') or '', **before.get(e['id'], {})})
    plan['items'] = keep
    return plan


def _as_before(it):
    if it.get('type') == 'proof' and it.get('was'):
        it['type'] = it.pop('was')


def searched(it):
    """Does the B-roll search look for this place? (A proof card's page comes from its own link.)"""
    return it.get('type') != 'proof'


# ---------------------------------------------------------------- the storyboard's card, words and box

def card_words(it):
    """(colour, head, text) of a proof card on the storyboard before B-roll."""
    if it.get('was'):
        return GREEN, f"{it['id']} · your document, about {float(it.get('dur') or 0):.1f} s", str(it.get('what') or '')
    return (GREEN, f"{it['id']} · proof, about {float(it.get('dur') or 0):.1f} s",
            f"You say: {it.get('claim') or ''}. To show: {it.get('proof') or 'the page that says it'}")


def beat_words(pdir, it, plan_item):
    """The storyboard's words for a proof place on V2, or None for any other picture."""
    p = plan_item or {}
    if p.get('type') != 'proof':
        return None
    secs = float(p.get('dur') or 0)
    if it.get('page'):
        from .proofpages import final_words
        return final_words(pdir, p)
    e = entry(load(pdir), p['id']) or next((x for x in load(pdir)['facts'] if x.get('place') == p['id']), {})
    if it.get('sketch'):
        got = f' {"Your" if e.get("by") == "you" else "Found"} {"file" if is_file(e["source"]) else "link"}: {e["source"]}.' if e.get('source') else ''
        if p.get('was'):
            return f"Your document {p['id']}: {p.get('what')} (full screen, {secs:.1f} s).{got}"
        return (f"Proof card {p['id']}: you say \"{p.get('claim')}\". I will show {p.get('proof') or 'the page that says it'}, "
                f'with that line highlighted (full screen, {secs:.1f} s).'
                + (got or ' No link from you: I look for the source myself, official ones first.'))
    return None


NO_PROOF = 'No proof here: my face stays.'              # what the button on a proof card writes in the feedback box
PROOF_FEEDBACK = 'Leave empty if it is fine. A change? "no proof here", "show another page", "mark the line about 1987"'


def box_hint(ids, b_roll):
    """(which kind of box, its name, what it says when empty) for the link box of one beat. ids: the beat's; b_roll: a
    picture is planned there."""
    if any(ID.match(str(i)) for i in ids):
        return 'proof', 'The page that proves it', "Paste the link, or a file's path (PDF, picture)"
    return 'own', 'Your link or file', "Found one yourself? Its link, or a file's path" if b_roll else "A link, or a file's path, for this moment"


def no_proof(pdir, r):
    """The proof card of an answer that says "no proof ..." and gives no link: its id, else None."""
    if r.get('source') or not re.match(r'\W*no proof\b', str(r.get('reply') or ''), re.I):
        return None
    doc = load(pdir)
    return next((i for i in r.get('ids') or [] if ID.match(str(i)) and entry(doc, i)), None)


BOX_HELP = ('A web address (https://...), or the whole path of a file on this computer: a PDF, a picture or a video (in the '
            'Explorer: right-click the file, "Copy as path"). Optional.')


def page_note(bs):
    """The line at the top of the storyboard before B-roll when it has proof cards ('' without)."""
    n = sum(1 for b in bs if any(ID.match(str(i)) for i in b['ids']))
    if not n:
        return ''
    return (f'<p><span class="chip" style="background:#{GREEN[0]:02x}{GREEN[1]:02x}{GREEN[2]:02x}">Green cards</span> are facts '
            f'you state ({n}): I show the real page that proves each one, with its line highlighted, the site and the date. '
            'Have the link (an article, a government page, a PDF on this computer)? Paste it in the lower box; an empty box '
            'means I look for it myself. <b>No proof wanted there?</b> Press "No proof here", or write what you want in the feedback '
            'box. A page that is blocked or behind a paywall is never shown: I tell you.</p>')


# ---------------------------------------------------------------- what he pastes

def is_file(source):
    return not re.match(r'https?://', str(source or ''), re.I)


def _private(host):
    host = (host or '').strip('[]').lower()
    if host in ('localhost', '') or host.endswith(('.localhost', '.local', '.internal', '.lan')):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return '.' not in host                          # (a name without a dot: a computer in your own network)
    return not ip.is_global


def check_source(text, local_ok=False):
    """What he pasted into a box: (the web address or the file's whole path, None), or (None, what is wrong with it, in
    simple words). Only http and https addresses; only a file that is there and is a PDF, a picture or a video. The file
    is not opened here. local_ok: an address on this computer too (the tests' own page)."""
    s = str(text or '').strip().strip('"“”\'').strip()
    if not s:
        return None, 'nothing in it'
    if len(s) > MOST_SOURCE or '\n' in s or '\x00' in s:
        return None, 'one link or one path, please'
    if re.match(r'[a-z][a-z0-9+.-]+:', s, re.I) and not re.match(r'[a-z]:[\\/]', s, re.I):
        if not re.match(r'https?://', s, re.I):
            return None, 'a link must start with https:// (or http://)'
    elif re.match(r'[\w-]+(\.[\w-]+)+(/|$)', s) and ('/' in s or Path(s).suffix.lower() not in PDFS + PICTURES + VIDEOS):
        s = 'https://' + s                              # "www.example.com/story", as he copies it
    if re.match(r'https?://', s, re.I):
        try:
            u = urlsplit(s)
            host, _port = u.hostname, u.port
        except ValueError:
            return None, 'this link is not complete'
        if not host or ' ' in s:
            return None, 'this link is not complete'
        if u.username or u.password:
            return None, 'a link with a name and password in it is not opened'
        if _private(host) and not local_ok:
            return None, 'this address is on your own network, not on the internet (give the file\'s path instead)'
        return s, None
    if s.startswith(('\\\\', '//')):
        return None, 'only a file on this computer (copy it here first)'
    p = Path(s).expanduser()
    if p.suffix.lower() not in PDFS + PICTURES + VIDEOS:
        return None, 'the file must be a PDF, a picture or a video'
    if not p.is_absolute():
        return None, 'the whole path, please (in the Explorer: right-click the file, "Copy as path")'
    if not p.is_file():
        return None, f'there is no file at {s}'
    return str(p), None


def _beat_ids(pdir, where, first=True):
    """The ids of "Beat 7" on the storyboard he answers (the first one, else the final one)."""
    m = re.fullmatch(r'(?:beat\s*)?(\d+)', str(where).strip(), re.I)
    if not m:
        return [str(where).strip().upper()]
    made = load_json(Path(pdir) / 'storyboard' / ('first.json' if first else 'beats.json'), {}) or {}
    b = next((b for b in made.get('beats') or [] if b['n'] == int(m.group(1))), None)
    if not b:
        die(f'there is no beat {m.group(1)} on that storyboard')
    return b['ids']


def _to_mine(pdir, pid, path):
    """His own picture or video for a place: mine/P7.<ext>, where `broll --place` takes it from by itself. -> what to say."""
    from .broll import YOURS, your_files
    path = Path(path)
    there = your_files(pdir)['by_id'].get(pid)
    if there and there.resolve() != path.resolve():
        if there.stat().st_size == path.stat().st_size and there.suffix.lower() == path.suffix.lower():
            return f'{pid}: your file is there already ({YOURS}/{there.name})'
        return f'{pid}: {YOURS}/{there.name} is there already and stays: take it away first if {path.name} should replace it'
    out = Path(pdir) / YOURS / f'{pid}{path.suffix.lower()}'
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        shutil.copy2(path, out)
    return f'{pid}: your file goes in there ({YOURS}/{out.name})'


def give(pdir, ids, source, again=False):
    """One checked link or path for a beat (its ids) -> what was done with it, in one line. On a proof card: its source. On
    an ordinary place: a link only for that place (project.json "references"), a file of his in mine/, a PDF as a moving
    page there. again: he knows that this page failed before, and wants it opened once more (EK-031)."""
    pdir = Path(pdir)
    doc = load(pdir)
    wrong = None if again else tried_before(pdir, source, ids)
    if wrong:
        return f"{(ids or ['?'])[0]}: NOT TAKEN: {wrong}. (He wants it opened once more? The same command with --again)"
    pid = next((i for i in ids if ID.match(str(i)) and entry(doc, i)), None)
    if pid:
        e = entry(doc, pid)
        if is_file(source) and Path(source).suffix.lower() in VIDEOS:
            return f'{pid}: ' + _to_mine(pdir, pid, source).split(': ', 1)[1] + ' (a video as proof: shown as it is)'
        if e.get('source') != source or again:
            clear(e)
        e.update(source=source, by='you')
        save(pdir, doc)
        return f'{pid}: your {"file" if is_file(source) else "link"} is kept as its source'
    plan = {it.get('id'): it for it in (load_json(pdir / 'plan.json', {}) or {}).get('items', [])}
    pid = next((i for i in ids if (plan.get(i) or {}).get('type') in PLACES or (plan.get(i) or {}).get('was')), None)
    if not pid:
        return None
    path = Path(urlsplit(source).path if not is_file(source) else source)
    if path.suffix.lower() in PDFS:
        e = next((x for x in doc['facts'] if x.get('place') == pid), None)
        if not e:
            e = {'id': f"PR{doc['next']}", 'place': pid}
            doc['next'] += 1
            doc['facts'].append(e)
        if e.get('source') != source:
            clear(e)
        e.update(source=source, by='you', line=str((plan[pid].get('anchor') or {}).get('line') or ''),
                 claim=str(plan[pid].get('what') or ''))
        save(pdir, doc)
        return f'{pid}: your document is shown there as a moving page ({e["id"]})'
    if is_file(source):
        return _to_mine(pdir, pid, source)
    project = load_json(pdir / 'project.json', {}) or {}
    refs = list(project.get('references') or [])
    if not any(isinstance(r, dict) and r.get('place') == pid and r.get('url') == source for r in refs):
        refs.append({'place': pid, 'url': source})
        update_project(pdir, {'references': refs})
    return f'{pid}: your link is looked at first for this place'


def tried_before(pdir, source, ids=()):
    """EK-031: what to tell him about a link that was opened already and did not work, else None."""
    from . import triedpages
    row = None if is_file(source) else triedpages.known(pdir, source, ids)
    return triedpages.warning(row) if row else None


def take_answers(pdir, rec, quiet=False):
    """The links and files of his answers (storyboard/first-replies.json, after he pressed a button), each put where it
    belongs; "no proof here" on a proof card takes the card out. -> the lines said."""
    out = []
    for r in (rec or {}).get('replies') or []:
        pid = no_proof(pdir, r)
        if pid:
            change(pdir, pid, skip=True)
            out.append(f"Beat {r.get('n')}: {pid}: no proof card there, the picture stays as it was (python run.py broll {Path(pdir).name} --check "
                       'takes it out of the plan)')
        if not r.get('source'):
            continue
        said = give(pdir, r.get('ids') or [], r['source'], again=bool(r.get('again')))
        out.append(f"Beat {r.get('n')}: " + (said or f"{r['source']}: no picture is planned at this beat, so nothing was done "
                                             'with it yet: add a place there (plan.json), then  python run.py proof '
                                             f'{Path(pdir).name} --link <its id> "<the link>"'))
    if not quiet:
        for ln in out:
            print('   ' + ln)
    return out


def replies_note(r):
    """The end of one answer's line for Claude ("| his link: ...")."""
    return (f" | his {'file' if is_file(r['source']) else 'link'}: {r['source']}" + (' (it failed before; he wants it opened once more)' if r.get('again') else '')
            if r.get('source') else '')


# ---------------------------------------------------------------- the command

def state_words(e):
    if e.get('skip'):
        return 'no proof card (the picture stays as it was)'
    if e.get('source'):
        return f"{'your' if e.get('by') == 'you' else 'found'} {'file' if is_file(e['source']) else 'link'}: {e['source']}"
    return 'no source yet'


def report(pdir):
    from . import proofpages
    doc = sync(pdir)
    if not on(pdir):
        print(f'-> proof cards are off ({modes.why(pdir, "proof_cards")})')
        return doc
    if not doc['facts']:
        print('-> no facts to prove in this video (the reader marks them: python run.py read)')
        return doc
    print(f"-> {len(doc['facts'])} fact{'s' if len(doc['facts']) != 1 else ''} with a proof card")
    for e in doc['facts']:
        print(f"   {e['id']} {e.get('line') or ''} {'(' + e['place'] + ') ' if e.get('place') else ''}\"{e.get('claim')}\": {state_words(e)}")
        if e.get('source') and not e.get('skip'):
            print('\n'.join('      ' + ln for ln in proofpages.told(pdir, e)))
    if doc.get('left_out'):
        print(f"   left out (about one a minute, the strongest first): "
              + '; '.join(f"{x['line']} {x['claim'][:60]}" for x in doc['left_out']))
    next_step(pdir, doc)
    return doc


def next_step(pdir, doc=None):
    from . import proofpages
    doc, name = doc or load(pdir), Path(pdir).name
    live = [e for e in doc['facts'] if not e.get('skip')]
    if proofpages.open_facts(doc) and not any(e.get('none') for e in proofpages.open_facts(doc)):
        print(f'next: python run.py proof {name} --search  (after his yes to the first storyboard), then one editkaro-fact-finder helper')
    elif any(e.get('source') and not e.get('state') for e in live):
        print(f'next: python run.py proof {name} --make')
    elif any(e.get('state') in ('ready', 'card') for e in live):
        print(f'next: python run.py broll {name} --place  (the pages go in with the clips)')


def change(pdir, pid, **fields):
    doc = load(pdir)
    e = entry(doc, pid)
    if not e:
        die(f'no fact {pid} in this video: python run.py proof {Path(pdir).name}')
    for k, v in fields.items():
        if v is None:
            e.pop(k, None)
        else:
            e[k] = v
    save(pdir, doc)
    return e


def main():
    from . import proofpages
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--link', nargs=2, metavar=('BEAT', 'LINK'), help='a link, or the path of a file, for a beat or an id')
    ap.add_argument('--again', action='store_true', help='--link: open it although it failed before (only when he says so)')
    ap.add_argument('--final', action='store_true', help='--link: the beat is one of the final storyboard')
    ap.add_argument('--skip', metavar='PR2', help='no proof card there')
    ap.add_argument('--back', metavar='PR2', help='the proof card again')
    ap.add_argument('--search', action='store_true', help='the facts without a link: the input for one editkaro-fact-finder helper')
    ap.add_argument('--check', action='store_true', help='what the helper found (proof/found.json), checked and kept')
    ap.add_argument('--make', action='store_true', help='open every page, mark its line, compare the numbers, make the clips')
    ap.add_argument('--fresh', action='store_true', help='--make: open every page again')
    ap.add_argument('--quote', nargs=2, metavar=('PR1', 'WORDS'), help='the words to mark, as the page has them')
    ap.add_argument('--label', nargs=2, metavar=('PR1', 'WORDS'), help='where a file of his is from ("The Hindu, 3 Dec 2026")')
    ap.add_argument('--show', metavar='PR1', help='show it although the numbers differ (only after his yes)')
    ap.add_argument('--plain', metavar='PR1', help='the page without a marked line (only after his yes)')
    ap.add_argument('--card', metavar='PR1', help='a plain card with the source\'s name (only after his yes)')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    one = None
    if a.link:
        source, wrong = check_source(a.link[1])
        if wrong:
            die(f'{a.link[0]}: {wrong}')
        said = give(pdir, _beat_ids(pdir, a.link[0], first=not a.final), source, a.again)
        print('-> ' + (said or f'{a.link[0]}: no picture is planned there: add a place to plan.json first'))
        if said and 'NOT TAKEN' in said:
            raise SystemExit(1)
    elif a.skip or a.back:
        e = change(pdir, a.skip or a.back, skip=True if a.skip else None)
        print(f"-> {e['id']} ({e['line']} at \"{e['claim'][:60]}\"): {state_words(e)}. next: python run.py broll {pdir.name} --check")
    elif a.search:
        path, n = proofpages.search_input(pdir)
        print(f'-> {path} ({n} fact{"s" if n != 1 else ""}). next: ONE editkaro-fact-finder helper with that path, then '
              f'python run.py proof {pdir.name} --check' if n else '-> every fact has a source (or none is needed): nothing to search')
    elif a.check:
        said, bad = proofpages.take_found(pdir)
        print('\n'.join([f'   {x}' for x in said] + [f'   PROBLEM {x}' for x in bad]) or '   nothing in it')
        if bad:
            raise SystemExit(1)
        next_step(pdir)
    elif a.card:
        e = change(pdir, a.card)
        if not e.get('source'):
            die(f"{e['id']} has no source yet")
        change(pdir, a.card, state='card')
        print(f"-> {proofpages.card(pdir, e)}: a plain card with the source's name. next: python run.py broll {pdir.name} --place")
    elif a.quote or a.label or a.show or a.plain:
        one = (a.quote or a.label or [a.show or a.plain])[0]
        change(pdir, one, **({'quote': a.quote[1].strip(), 'plain': None, 'anyway': None} if a.quote else {'label': a.label[1].strip()} if a.label
                             else {'anyway': True} if a.show else {'plain': True, 'quote': None}))
    if a.make or one:
        proofpages.make_all(pdir, only=one, fresh=a.fresh)
        next_step(pdir)
    elif not any((a.link, a.skip, a.back, a.search, a.check, a.card)):
        report(pdir)


if __name__ == '__main__':
    main()
