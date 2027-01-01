"""EK-053: what a video lives from is written down before anybody writes a joke, and the jokes are made of that.

    python run.py fun <project> --tone                                 what it lives from, and which of its jokes are made of it
    python run.py fun <project> --tone adult roast --why "he flirts with the landlord's daughter from start to end" --lines L12 L40
    python run.py fun <project> --tone none                            forget it again

A video about a flirt got jokes about a cigar and a phone: the editor saw the theme, and nothing asked for it. So the tone comes first: one to three words
of TONES, why, and the lines that show it (polish/fun/tone.json). The editor's input begins with it, one of three ideas for a joke is made of it, and
`polish --check` says when nothing is.

Cheeky, double-meaning and controversial jokes, clips and sounds are jokes like any other (the owner, 1 January 2027: "don't treat them different like they are
some taboo thing to add. We are not making videos for child"). The one question is whether it is funny here. His three limits hold in every video: nobody
fully naked, nothing pornographic, nobody under 18 in such a way. settings "adult_humour": false (or in a video's project.json) = EditKaro adds none.
The whole rule stands in docs/knowledge/gaming.md, "Cheeky, double meanings, controversial"; RULE below is its short form for the editor's input.
"""
import datetime
from pathlib import Path

from .common import die, load_json, project_dir, save_json, settings

TONES = {'adult': 'flirting, double meanings, bodies, somebody caught in the act',
         'roast': 'somebody is made fun of: a friend, the game, he himself',
         'chaos': 'everything goes wrong, and faster',
         'rage': 'he is angry, at the game or at himself',
         'fear': 'something is behind him, and he knows it',
         'absurd': 'none of it can be: the world of the game is the joke',
         'controversial': 'politics, religion, money, society: he says what others only think',
         'skill': 'he is good, and it looks good',
         'story': 'one wants to see how it ends'}
MOST = 3
CHEEKY = ('adult', 'double')       # the marks of a cheeky thing in the library
SHARE = 3                          # one written joke in so many has an idea made of the tone
LIMITS = 'nobody fully naked, nothing pornographic, nobody under 18 in such a way'
RULE = ('Cheeky, double-meaning and controversial jokes, clips, songs and sounds are jokes like any other: look for them where the moment offers one; the one question is whether it is funny HERE. '
        f'Three limits: {LIMITS}. And nothing YOU add shows a real person\'s death or a real child who is hurt or laughed at, or is hate against people for their religion or caste.')
NONE = ('He wants no cheeky jokes from EditKaro in this video ("adult_humour": false): what he and his friends say stays, what YOU add is not about bodies, flirting or a double meaning, shows no real person\'s death and no real child '
        'who is hurt or laughed at, and is no hate against people for their religion or caste.')


def path_of(pdir):
    return Path(pdir) / 'polish' / 'fun-tone.json'       # (beside polish/fun/, which a build empties)


def of(pdir):
    """{'tones': [...], 'why', 'lines': [...]}, {} when nobody wrote it down."""
    d = load_json(path_of(pdir), {}) or {}
    return {**d, 'tones': [t for t in d.get('tones') or [] if t in TONES]} if isinstance(d, dict) and d.get('tones') else {}


def welcome(pdir=None):
    """May EditKaro add cheeky things to this video? (project.json first, then the settings)"""
    own = (load_json(Path(pdir) / 'project.json', {}) or {}).get('adult_humour') if pdir is not None else None
    return (settings().get('adult_humour', True) if own is None else own) is not False


def for_adults(pdir):
    """EK-054: does he call this video 18+ ("adult_humour": "18+" in its project.json, or in his settings)? Then a flirty moment looks for a bold line first."""
    own = (load_json(Path(pdir) / 'project.json', {}) or {}).get('adult_humour') if pdir is not None else None
    return str(settings().get('adult_humour', True) if own is None else own).replace(' ', '') in ('18+', '18')


def adult(pdir):
    """Does this video live from it?"""
    return welcome(pdir) and ('adult' in of(pdir).get('tones', ()) or for_adults(pdir))


def rule(pdir=None):
    return RULE if welcome(pdir) else NONE


def cheeky(row):
    """Is this clip, song or sound of the library a cheeky one?"""
    return bool(row) and (row.get('feeling') == 'cheeky' or any(t in CHEEKY for t in row.get('tags') or []))


def shelf_for(pdir, rows):
    """The library as this video gets it: without the cheeky ones when he wants none."""
    return rows if welcome(pdir) else [r for r in rows if not cheeky(r)]


def write(pdir, tones, why, lines=()):
    tones = [str(t).strip().lower().strip(',') for t in tones]
    wrong = [t for t in tones if t not in TONES]
    if wrong or not 1 <= len(tones) <= MOST:
        die(f"one to {MOST} of: {', '.join(TONES)}" + (f' (not: {", ".join(wrong)})' if wrong else ''))
    if len(str(why or '').split()) < 4:
        die('--why "what this video lives from, in one sentence, from what happens in it"')
    doc = {'tones': list(dict.fromkeys(tones)), 'why': ' '.join(why.split()), 'lines': [str(x) for x in lines or ()], 'day': datetime.date.today().isoformat()}
    path_of(pdir).parent.mkdir(parents=True, exist_ok=True)
    save_json(path_of(pdir), doc)
    return doc


# ---------------------------------------------------------------- what the editor reads

HOW = {'adult': ('  How such a joke is made: the innocent word that stands in the scene already (a pipe, a leak, a tool, "andar", "khol do") is heard the other way, and the joke lets the viewer finish the thought: half a sentence, a film line, '
                 'a song\'s one line, a look, a cut to black. Said out loud it is only dirty; hinted it is funny. Where it is best: a word with two meanings right after it was said; a face that looks one second too long; somebody who walks in; what the '
                 'neighbour must think; the bill after it. A clip, song line or sound (feeling "cheeky") goes in when it says what nobody has said yet, not because everybody knows it.'),
       'controversial': '  How such a joke is made: his own sentence whole, then one famous line or a dry card that says what everybody thinks now. One, and it bites; never explained.',
       'roast': '  How such a joke is made: agree with the insult and take it one step further, in a famous line; the one who is hit gets his name on it.'}


def lines(pdir):
    """The first lines of THE FUN in polish-input.txt."""
    d, name = of(pdir), Path(pdir).name
    if not d:
        return ['FIRST OF ALL, THE TONE: what does this video live from? Read all of it, then write it down before the first joke: python run.py fun ' + f'{name} --tone <one to {MOST} words> --why "<one sentence>" --lines L12 L40. The words: '
                + '; '.join(f'{k} ({v})' for k, v in TONES.items()) + '. Then make this input again (python run.py polish ' + name + '): what it lives from decides what is offered first.']
    L = [f"THE TONE of this video: {' + '.join(d['tones'])}. {d['why']}" + (f" ({', '.join(d['lines'])})" if d['lines'] else ''),
         f'  So the jokes are made of THAT: of three ideas for a written joke at least one is, and it says so ("tone": "{d["tones"][0]}"); the strongest moments of it get the best clip there is. A joke about something beside it (a thing that lies there, a date on '
         'a photo) is weaker even when it is clever.']
    if for_adults(pdir):
        L.insert(1, f'  THIS VIDEO IS 18+ (his words): at every flirt and double meaning the bolder joke first, when it is the funnier one. The limits stay: {LIMITS}.')
    return L + [HOW[t] for t in d['tones'] if t in HOW and (t != 'adult' or welcome(pdir))]


# ---------------------------------------------------------------- polish --check

def _ideas(x):
    return [{**x, **v} for v in x['versions'] if isinstance(v, dict)] if isinstance(x.get('versions'), list) else [x]


def made_of(items, rows, tone):
    """(written jokes with an idea of this tone, written jokes in all, clips and sounds of it): what the plan does with the tone."""
    from .funjokes import KINDS
    written = [x for x in items if isinstance(x, dict) and (x.get('kind') in KINDS) and x.get('kind') not in ('title', 'endcard')]
    by = {r['id']: r for r in rows}
    return (sum(any(v.get('tone') == tone for v in _ideas(x)) for x in written), len(written),
            sum(x.get('tone') == tone or tone == 'adult' and cheeky(by.get(x.get('item'))) for x in items if isinstance(x, dict) and x not in written))


def check(pdir, plan, rows):
    """`polish --check`: (problems, notes)."""
    d, name, items = of(pdir), Path(pdir).name, plan.get('fun') or []
    by = {r['id']: r for r in rows}
    problems = [] if welcome(pdir) else [f"{x.get('id')}: {i} is a cheeky one, and he wants none in this video (\"adult_humour\": false)" for x in items if isinstance(x, dict) for v in _ideas(x) if cheeky(by.get(i := v.get('item')))]
    if not d:
        return problems, [f'nobody wrote down what this video lives from: python run.py fun {name} --tone <{"|".join(TONES)}> --why "<one sentence>": jokes beside the theme are weak jokes']
    notes, tone = [], d['tones'][0]
    n, of_all, clips = made_of(items, rows, tone)
    if of_all >= SHARE and n * SHARE < of_all:
        notes.append(f'this video lives from "{tone}" ({d["why"]}), but only {n} of {of_all} written jokes have an idea made of it ("tone": "{tone}"): at least one in {SHARE}')
    if tone == 'adult' and welcome(pdir) and not clips:
        notes.append('this video lives from flirting and double meanings, and not one clip, song or sound is a cheeky one: python run.py fun --find cheeky')
    return problems, notes


def command(a):
    """`run.py fun <project> --tone ...`"""
    pdir = project_dir(a.project or die('which video? python run.py fun <project> --tone'))
    if a.tone == ['none']:
        path_of(pdir).unlink(missing_ok=True)
        print('-> forgotten')
        return
    if a.tone:
        d = write(pdir, a.tone, a.why, a.lines)
        print(f"-> this video lives from {' + '.join(d['tones'])}: {d['why']}")
        if 'adult' in d['tones'] and welcome(pdir):
            from . import funfill
            if funfill.cheeky_due():
                funfill.start_process('--cheeky')
                print('   (a set of cheeky clips, songs and sounds is collected beside this, once: about 15 minutes; python run.py fun --fill --status)')
        print(f'next: python run.py polish {pdir.name}  (its input begins with the tone now)')
        return
    d = of(pdir)
    if not d:
        print('\n'.join(lines(pdir)))
        return
    from .fun import shelf
    plan = load_json(pdir / 'polish.json', {}) or {}
    print(f"THE TONE: {' + '.join(d['tones'])}: {d['why']}" + (f" ({', '.join(d['lines'])})" if d['lines'] else ''))
    for t in d['tones']:
        n, of_all, clips = made_of(plan.get('fun') or [], shelf(True), t)
        print(f'   {t}: {n} of {of_all} written jokes, {clips} clips, songs and sounds')
