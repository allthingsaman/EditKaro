"""2.1.0 (vision 011, phase 3): lessons at every step.

Each helper's input file gets a short LESSONS part, chosen by code for this video and this helper's step:
  * only active rules (rules.md, the ones he said yes to) whose reach fits this video (its kind of video, the people in
    it) and whose kind of mistake belongs to this step (the take decider: the cut; the planner and the judge: B-roll;
    the researcher: the search; polish: the finishing touches; the critic: the whole edit);
  * ranked by how exactly the reach fits (this video, a person or film, this kind of video, every video), then by how
    often the mistake happened in his videos, then by how new the rule is;
  * at most 8 lines and about 400 tokens;
  * the researcher also gets a note about each person in the video, from earlier research kept in the library (what
    the library and the search memory already say about them is not repeated here);
  * the critic gets CHECK AGAIN: the kinds of mistakes made most in his last videos of this kind, only the kind and how
    often, never what was fixed: it stays blind.
It replaces the old RULES line (every rule to every helper) of the planner, the researcher, polish and the critic;
the judge and the take decider had no rules before. Settings "lessons_to_helpers": false gives exactly the old files.
Nothing is written to any database here; the test video's findings and research never count until he releases them.
"""
import re
from pathlib import Path

from . import findings
from .common import genre_of, load_json, settings

STEPS = ('cut', 'plan', 'research', 'judge', 'polish', 'critic')
MAX_LINES = 8
MAX_TOKENS = 400
RULE_CHARS = 600                   # one very long rule is cut here
NOTE_CHARS = 220
NOTE_PEOPLE = 3                    # a researcher has 3 subjects
CHECK_KINDS = 5
CHECK_VIDEOS = 5                   # the last videos of this kind that are looked at
CHECK_MIN_VIDEOS = 2               # a kind of mistake seen in one video is no pattern
NONE = '(none fit this video and this step yet)'
LEGACY = ('plan', 'research', 'polish', 'critic')        # the steps that had a RULES line before this phase

# what the critic can see in pictures and facts (its fixed list, and the kinds only code measures)
CRITIC_SEES = set('''wrong_subject black_or_empty card_left text_over_face text_cut_off face_on_punchline logo_or_other_film
hook_spoils mood_mismatch unrelated_clip repeat face_gone clip_too_short watermark title_without_clip retake_left slow_start random_zoom
sound_too_much effect_idea cut_in_word too_many_sounds music_too_loud nothing_new fumble_left join_heard too_much_broll
face_hidden_long clip_too_long layout_wanted low_quality made_up_reaction missed_reaction action_cut quiet_left
private_seen wrong_view covers_work film_not_named map_wrong'''.split())

TITLE = {
    'cut': 'LESSONS (the owner\'s own rules for this video\'s cut, strongest first; follow them)',
    'plan': 'LESSONS (the owner\'s own rules for this video\'s B-roll, strongest first; follow them always)',
    'research': 'LESSONS (the owner\'s own rules for this search and what is known about the people; follow them)',
    'judge': 'LESSONS (the owner\'s own rules for choosing clips for this video, strongest first; follow them)',
    'polish': 'LESSONS (the owner\'s own rules for the finishing touches of this video, strongest first; follow them)',
    'critic': 'LESSONS (the owner\'s own rules that fit this video; a picture against one is a finding)',
}


def on(cfg=None):
    return bool((settings() if cfg is None else cfg).get('lessons_to_helpers', True))


def tokens(text):
    """Rough token count: Roman text ~4 characters a token, Devanagari ~1.5 (as takes.est_tokens)."""
    dev = len(re.findall('[ऀ-ॿ]', text))
    return int((len(text) - dev) / 4 + dev / 1.5)


# ---------------------------------------------------------------- which rules

def steps_of(rule):
    """The steps a rule is for: its stage, else the step of its kind of mistake, else its section."""
    from . import rulefacts
    kind = rule.get('kind')
    if rule.get('stage') in STEPS and rule['stage'] != 'critic':
        got = {rule['stage']}
    elif kind in rulefacts.KIND_STEP:
        got = {rulefacts.KIND_STEP[kind]}
    elif kind:                                         # a B-roll kind the code does not run (wrong person, mood ...)
        got = {'plan', 'judge'}
    elif rule.get('section') == 'Clean cut':
        got = {'cut'}
    elif rule.get('section') == 'Polish':
        got = {'polish'}
    else:
        got = {'plan', 'research', 'judge'}
    if kind in ('wrong_subject', 'mood_mismatch'):     # the planner chooses, the judge picks: both
        got |= {'plan', 'judge'}
    return got


def _project_rules(path):
    from . import studio
    return [{'num': r['num'], 'text': r['text'], 'section': r['section'], 'reach': 'every video', 'kind': None,
             'stage': None, 'made': ''} for r in studio.read_rules(path) if not r['retired']]


def _counts():
    """How often each kind of mistake was found in his videos (the test video only after he releases it); {} with no
    library."""
    from . import library, rulefacts, usestory
    if not usestory.on():
        return {}
    try:
        with library.connect() as con:
            sql = 'SELECT kind, COUNT(*) FROM findings' + ('' if rulefacts.released(con) else ' WHERE test = 0') + ' GROUP BY kind'
            return {k: n for k, n in con.execute(sql)}
    except Exception as e:                                     # noqa: BLE001
        if e.__class__.__name__ == 'NotInTests':
            raise
        return {}


def chosen_rules(pdir, step):
    """The rules for this video and step, best first (nothing cut off yet): [{num, text, reach, kind, ...}]."""
    from . import rulefacts, studio
    pdir = Path(pdir)
    own = pdir / 'rules.md'
    try:
        rules = _project_rules(own) if own.exists() else rulefacts.active_rules(pdir)
    except OSError:
        return []
    keep = [r for r in rules if step == 'critic' and not steps_of(r) <= {'research'} or step in steps_of(r)]
    counts = _counts() if any(r.get('kind') for r in keep) else {}
    keep.sort(key=lambda r: (rulefacts.RANK[rulefacts.reach_type(r['reach'])], -counts.get(r.get('kind'), 0),
                             [-ord(c) for c in r.get('made') or ''] or [0], -r['num']))
    return keep


def _rule_line(r):
    t = ' '.join(str(r['text']).split())
    return f"- R{r['num']} " + (t if len(t) <= RULE_CHARS else t[:RULE_CHARS - 1].rstrip() + '…')


# ---------------------------------------------------------------- people

def person_notes(pdir, groups=None):
    """One line for each person or film (at most 3) with a note from earlier research kept in the library: [lines].
    `groups`: the subjects of one researcher file ([{'names': [...]}]); None: the plan's first three. The earlier
    research itself (best works, links, searches) is in ALREADY IN YOUR LIBRARY already; this is only its notes."""
    from . import libraryfirst, library, research, rulefacts, usestory
    if not usestory.on():
        return []
    pdir = Path(pdir)
    try:
        groups = research.subjects(pdir)[:NOTE_PEOPLE] if groups is None else groups[:NOTE_PEOPLE]
        out = []
        with library.connect() as con:
            allowed = rulefacts.released(con)
        for g in groups:
            names = g.get('names') or []
            if not names:
                continue
            for r in libraryfirst.earlier_research(names, skip_project=pdir.name):
                if not allowed and findings.is_test(Path(r['project'])):
                    continue
                note = ' '.join(str((r['data'] or {}).get('notes') or '').split())
                if note:
                    note = note if len(note) <= NOTE_CHARS else note[:NOTE_CHARS - 1].rstrip() + '…'
                    out.append(f"- about {names[0]} (from {r['project']}): {note}")
                    break
        return out
    except Exception as e:                                     # noqa: BLE001
        if e.__class__.__name__ == 'NotInTests':
            raise
        return []


# ---------------------------------------------------------------- CHECK AGAIN

def check_again(pdir):
    """The critic's CHECK AGAIN line: the 3-5 kinds of mistakes found most often in his last videos of this kind, with
    how many of those videos had each. Only kind and count, never what was done about it. [] with no kind of video,
    fewer than 2 earlier videos of it, or no kind seen in 2 of them."""
    from . import library, rulefacts, usestory
    genre = genre_of(pdir)
    if not genre or not usestory.on():
        return []
    pdir = Path(pdir)
    try:
        with library.connect() as con:
            test = '' if rulefacts.released(con) else ' AND test = 0'
            last = [r[0] for r in con.execute(
                'SELECT project FROM findings WHERE genre = ? AND project != ?' + test + ' GROUP BY project '
                'ORDER BY MAX(made) DESC, MAX(id) DESC LIMIT ?', (genre, pdir.name, CHECK_VIDEOS))]
            if len(last) < CHECK_MIN_VIDEOS:
                return []
            marks = ','.join('?' * len(last))
            rows = con.execute(
                "SELECT kind, COUNT(DISTINCT project), COUNT(*) FROM findings WHERE genre = ? AND project IN (" + marks +
                ") AND status != 'on purpose' GROUP BY kind", (genre, *last)).fetchall()
    except Exception as e:                                     # noqa: BLE001
        if e.__class__.__name__ == 'NotInTests':
            raise
        return []
    from .pictures import share_rule
    sees = CRITIC_SEES if share_rule() else CRITIC_SEES - {'face_gone'}      # EK-019: no fault by itself any more
    seen = sorted(((v, n, k) for k, v, n in rows if k in sees and v >= CHECK_MIN_VIDEOS), reverse=True)[:CHECK_KINDS]
    if not seen:
        return []
    return [f'CHECK AGAIN (the kinds of mistake that came up most in your last {len(last)} videos of this kind; look for '
            'these first, with the same care as the rest): ' + '; '.join(
                f"{findings.KINDS.get(k, k)} ({v} of {len(last)})" for v, n, k in seen)]


# ---------------------------------------------------------------- the block

def block(pdir, step, groups=None):
    """The LESSONS lines for one helper's input, under the cap: a title, then at most 8 lines (rules, then person notes
    for the researcher) in about 400 tokens; the critic's CHECK AGAIN line after it. Always at least a title line."""
    if step not in STEPS:
        raise ValueError(step)
    pdir = Path(pdir)
    body = [_rule_line(r) for r in chosen_rules(pdir, step)]
    notes = person_notes(pdir, groups) if step == 'research' else []
    room = MAX_LINES - len(notes)
    lines = body[:max(room, 0)] + notes
    title = TITLE[step]
    while lines and tokens('\n'.join([title] + lines)) > MAX_TOKENS:
        # the rules go first (the weakest, last in the list), then the notes
        i = max((k for k, ln in enumerate(lines) if ln not in notes), default=None)
        lines.pop(i if i is not None else -1)
    if not lines:
        if step not in LEGACY:                           # the judge and the take decider had no rules before: no empty part
            return []
        lines = [NONE]
    out = [title] + lines
    if step == 'critic':
        out += check_again(pdir)
    return out


def lines(pdir, step, groups=None):
    """What goes into the input file in place of the old RULES line: the LESSONS block when "lessons_to_helpers" is on;
    when it is off, exactly what the file had before (the RULES line for the planner, researcher, polish and critic;
    nothing for the judge and the take decider)."""
    if on():
        return block(pdir, step, groups)
    if step in LEGACY:
        from .studio import rules_line
        return [f'RULES: {rules_line(pdir)}']
    return []
