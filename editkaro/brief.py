"""The plan you approve before a full edit (1.3.0).

    python run.py brief <project> --check                  checks brief.json and prints the plan message for you
    python run.py brief <project> --approve --note "..."   your yes (your words kept): the direction and the opening
                                                           go into the edit; then `cut` again
    python run.py brief <project> --status
    python run.py brief <project> --screen-text hinglish   2.0.0: the language of the words on screen, asked once with
                                                           the plan (english | hinglish | hindi; --this-video: one video)

After the clean cut and the reader (`read`), the main Claude writes output/<project>/brief.json: what it understood,
the mood, how it will edit (the opening, the direction, how much of your face, the effects), where it will look for
clips, and what it is unsure about. `--check` prints it as a short message (about 15 lines, plain words) that Claude
shows you before the expensive part (the B-roll search, the downloads, the polish). Your yes, or your changes, are
kept in brief.json; the B-roll planner and polish read the approved plan and the line marks first.

It replaces the old "pick a direction, pick an opening" question. The way back: settings "plan_first": false (or "no
plan, just edit" in your message): the storyboard's directions and openings, as before 1.3.0.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path

from .common import die, load_json, own_clock, own_files, own_time, own_video, own_where, project_dir, save_json
from . import autopilot, questions
from .teaser import plan_line

MOODS = ('funny', 'playful', 'serious', 'emotional', 'informative', 'inspiring', 'angry', 'calm', 'hype')
MAX_QUESTIONS = 2
MAX_UNSURE = 3
MAX_HOW = 5
# he reads the plan in about a minute (about 15 lines): the first test plan was 4,600 letters on 29 lines
LIMITS = {'understood': 260, 'direction': 170, 'opening': 130, 'how': 160, 'effect': 100, 'where': 120, 'question': 150,
          'reference': 200}
MAX_EFFECTS = 4
SHOWN_SOURCES = 6                 # more are kept for the planners, and named in one line
MAX_MESSAGE = 2500                # 2200 before EK-019: "in your 18:11 video" at every question
# words an editor uses that a creator shouldn't have to learn (the plan is in plain words)
JARGON = ('density', 'visual language', 'narrative', 'hierarchy', 'cadence', 'a-roll', 'j-cut', 'l-cut', 'montage',
          'b-roll ratio', 'cutaway', 'insert shot', 'coverage')
APPROVAL_KEYS = ('approved', 'approved_sig', 'answers', 'by')


def path_of(pdir):
    return Path(pdir) / 'brief.json'


def sig(brief):
    """The plan's fingerprint without the approval: a change after the yes shows."""
    body = {k: v for k, v in (brief or {}).items() if k not in APPROVAL_KEYS}
    return hashlib.md5(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def _info(pdir):
    from .storyboard import _line_info
    timeline = load_json(Path(pdir) / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: run the clean cut first (python run.py cut {Path(pdir).name})')
    return _line_info(pdir, timeline)


def _num(x):
    from .storyboard import _num as n
    return n(x)


def check(pdir, brief=None, quiet=False):
    """-> (brief, problems, words, info)."""
    from .reader import MARKS
    from .storyboard import FIELDS, check_opening
    brief = brief if brief is not None else load_json(path_of(pdir))
    if not brief:
        die(f'no brief.json yet: after  python run.py read {Path(pdir).name} --check  Claude writes it (the full-edit skill)')
    words, info = _info(pdir)
    problems = []
    from .shorten import lines_out                       # EK-027: he let these lines go for the length: the plan may name them
    from .polish import shortened_lines
    out = lines_out(pdir) | shortened_lines(pdir, load_json(Path(pdir) / 'timeline.json') or {})

    def line_ok(x, what):
        if _num(x) in out and _num(x) not in info:
            return False
        if _num(x) not in info:
            problems.append(f'{what}: line {x} is not in the clean cut')
            return False
        return True
    if not str(brief.get('understood') or '').strip():
        problems.append('"understood" is missing: what the video is, in a sentence or two')
    if brief.get('mood') not in MOODS:
        problems.append(f"mood must be one of {', '.join(MOODS)}")
    d = brief.get('direction') or {}
    for f in ('name', 'what'):
        if not str(d.get(f) or '').strip():
            problems.append(f'direction: "{f}" is missing')
    for f, allowed in FIELDS.items():
        if d.get(f) is not None and d[f] not in allowed:
            problems.append(f"direction: {f} must be one of {', '.join(allowed)}")
    o = brief.get('opening')
    if not o:
        problems.append('"opening" is missing ({"kind": "as_recorded", "what": "..."} at least)')
    else:
        problems += check_opening(o, info, 'opening', words)
    fs = brief.get('face_share')
    if fs is not None and not (isinstance(fs, (int, float)) and 0.3 <= fs <= 0.95):
        problems.append('face_share is a share of the time, 0.3-0.95 (0.6 = your face 60 % of the time)')
    how = brief.get('how') or []
    if not 1 <= len(how) <= MAX_HOW:
        problems.append(f'"how": 1-{MAX_HOW} short points, please (there are {len(how)})')
    for e in brief.get('effects') or []:
        line_ok(e.get('line'), 'effect')
        if not str(e.get('what') or '').strip():
            problems.append(f"effect {e.get('line')}: \"what\" is missing")
    for s in brief.get('sources') or []:
        if not str(s.get('who') or '').strip() or not str(s.get('where') or '').strip():
            problems.append('every source needs "who" and "where"')
    unsure = brief.get('unsure') or []
    if len(unsure) > MAX_UNSURE:
        problems.append(f'at most {MAX_UNSURE} "unsure" points (there are {len(unsure)}): decide the rest yourself')
    for u in unsure:
        line_ok(u.get('line'), 'unsure')
        if not str(u.get('question') or '').strip():
            problems.append(f"unsure {u.get('line')}: the question is missing")
    qs = brief.get('questions') or []
    if len(qs) > MAX_QUESTIONS:
        problems.append(f'at most {MAX_QUESTIONS} questions besides "Does this plan look right?" (there are {len(qs)})')
    for q in qs:
        opts = q.get('options') or []
        if not str(q.get('q') or '').strip() or not 2 <= len(opts) <= 4:
            problems.append('a question needs "q" and 2-4 "options"')
    for m in brief.get('marks') or []:
        if line_ok(m.get('line'), 'marks') and m.get('mark') not in (*MARKS, 'when', 'none'):
            problems.append(f"marks {m.get('line')}: mark must be one of {', '.join(MARKS)} or none")
    text = ' '.join(str(x) for x in [brief.get('understood'), d.get('name'), d.get('what'), *how,
                                     *(u.get('question') for u in unsure), *(q.get('q') for q in qs),
                                     *(e.get('what') for e in brief.get('effects') or []), brief.get('reference')]).lower()
    for j in JARGON:
        if j in text:
            problems.append(f'"{j}": an editor\'s word; say it in plain words (the owner is a creator, not an editor)')
    def short(text, limit, what):
        if len(str(text or '')) > limit:
            problems.append(f'{what} is {len(str(text))} letters: at most {limit}, please (he reads the plan in a minute)')
    short(brief.get('understood'), LIMITS['understood'], '"understood"')
    short(d.get('what'), LIMITS['direction'], 'the direction\'s "what"')
    short((o or {}).get('what'), LIMITS['opening'], 'the opening\'s "what"')
    for k, h in enumerate(how, 1):
        short(h, LIMITS['how'], f'"how" point {k}')
    fx = brief.get('effects') or []
    if len(fx) > MAX_EFFECTS:
        problems.append(f'at most {MAX_EFFECTS} effects in the plan (there are {len(fx)}): the clearest ones')
    for e in fx:
        short(f"{e.get('what') or ''} {e.get('why') or ''}", LIMITS['effect'], f"the effect at {e.get('line')}")
    for x in brief.get('sources') or []:
        short(x.get('where'), LIMITS['where'], f"where to look for {x.get('who')}")
    for u in unsure:
        short(u.get('question'), LIMITS['question'], f"the question at {u.get('line')}")
    from .refclip import refs                            # 2.0.0: he pointed at a moment to copy: the plan says what
    if refs(pdir) and not str(brief.get('reference') or '').strip():
        problems.append('"reference" is missing: he gave a reference clip (python run.py refclip '
                        f'{Path(pdir).name}): say in a sentence what this edit copies from it')
    short(brief.get('reference'), LIMITS['reference'], '"reference"')
    if not (brief.get('approved') and brief.get('approved_sig') == sig(brief)):      # EK-019: a question is asked once
        for text, t in _questions(brief, words, info):
            old = questions.find(pdir, text, t)
            if old and old.get('replied'):
                problems.append(f'"{text}": {questions.asked_line(old)} (take it out of the plan)')
    look = plan_line(pdir, brief.get('opening'))
    size = 0 if problems else len(message(brief, words, info, look, _sources(pdir)))
    if size > MAX_MESSAGE:
        problems.append(f'the plan is {size} letters: at most {MAX_MESSAGE} (about 15 lines), '
                        'please: fewer, shorter points')
    if not quiet:
        for p in problems:
            print(f'PROBLEM {p}')
        for n in effect_notes(pdir, brief, words, info):
            print(f'NOTE {n}')
        for n in hook_end_warnings(brief, words, info):
            print(f'WARN {n}')
    return brief, problems, words, info


def _questions(brief, words, info):
    """What the plan asks him: [(the question, its second in the recording or None)]."""
    return ([(str(u['question']), words[info[_num(u.get('line'))][0]]['s']) for u in brief.get('unsure') or []
             if u.get('question') and _num(u.get('line')) in info]
            + [(str(q['q']), None) for q in brief.get('questions') or [] if q.get('q')])


def _bad_end(words, info, n, k=None):
    """(k: the word it ends on, when a hook plays only a piece of the line.) 2.1.0: why line n is a poor place for a hook to end, or '': its last word is a filler ("umm"), or, with no
    sentence end after it, a joining word ("toh", "ke") or a sentence that goes on into the next line."""
    from .common import is_filler, is_sentence_end
    from .takes import load_joining, loose
    w = words[info[n][1] if k is None else k]['w']
    shown = w.strip().strip('.,?!।')
    if is_filler(words[info[n][1] if k is None else k]):
        return f'a filler ("{shown}")'
    if is_sentence_end(w):                                  # a full stop, a ? or a danda: his sentence is finished
        return ''
    if loose(w) in load_joining():
        return f'a word a sentence does not end on ("{shown}")'
    if k is not None and k != info[n][1]:               # a piece of the line: chosen to end there
        return ''
    after = [m for m in sorted(info) if m > n]
    if after and info[after[0]][2] - info[n][3] < 0.6:
        return f'a sentence that is not finished ("{shown}")'
    return ''


def hook_end_warnings(brief, words, info):
    """2.1.0 (his lesson g): a cold open that ends on a filler or a sentence broken off feels like a mistake, not a
    teaser: a WARN (never a problem) naming the line and the nearest line before it that ends cleanly."""
    o = brief.get('opening') or {}
    if o.get('kind') != 'cold_open':
        return []
    from .storyboard import hook_parts, hook_span
    out, parts = [], hook_parts(o)
    for p in parts:
        a, b = _num(p.get('from')), _num(p.get('to', p.get('from')))
        if a not in info or b not in info or b < a:
            continue
        span = hook_span(p, info, words) if p.get('say') else None
        why = _bad_end(words, info, b, span[1] if span else None)
        if not why:
            continue
        better = next((m for m in range(b - 1, a - 1, -1) if m in info and not _bad_end(words, info, m)), None)
        tip = (f'; end on L{better} ("{" ".join(w["w"] for w in words[info[better][0]:info[better][1] + 1])[-60:]}") instead'
               if better is not None else '; pick a line that ends a sentence')
        out.append(f'the cold open ends on {why} at L{b}{tip}. If the mumble after it is on purpose ("keep the fumble"), '
                   'the cut\'s opening "tail" plays it at the end.' if p is parts[-1] else
                   f'a hook line of the cold open ends on {why} at L{b}{tip}.')
    return out


def effect_notes(pdir, brief, words, info):
    """1.6.0: a heart with his hands, a hand on his chest that code saw and the plan has no effect for: offered (a
    NOTE, never a problem: the reader and the owner decide)."""
    from .gestures import EFFECT_FOR, found, label
    planned = {_num(e.get('line')) for e in brief.get('effects') or []}
    out, sources = [], _sources(pdir)
    for m in found(pdir):
        if m['kind'] in EFFECT_FOR and not planned & set(m.get('lines') or []):
            line = f"L{m['line']}"
            out.append(f"code saw {label(m)} at {line} ({_at(words, info, line, sources)}): an effect ({EFFECT_FOR[m['kind']]}) "
                       "there? The plan has none")
    return out


def _sources(pdir):
    return (load_json(Path(pdir) / 'project.json', {}) or {}).get('sources') or []


def _at(words, info, line_id, sources=(), full=False):
    """EK-019: where a line is in the owner's own recording (never the cut's time, which he can't play): 1:05, and with
    more than one recording, or `full` (a question), "1:05 in your 3:13 video"."""
    n = _num(line_id)
    if n not in info:
        return '?'
    t = words[info[n][0]]['s']
    if not sources:
        return own_clock(t)
    if full or len(own_files(sources)) > 1:
        return own_where(sources, t)
    return own_clock(own_time(sources, t)[1])


def _quote(words, info, line_id, n_words=7, say=None):
    n = _num(line_id)
    if n not in info:
        return ''
    if say:                                             # a hook line that plays these words only
        ws = str(say).split()
        return '"' + ' '.join(ws[:n_words + 3]) + (' ...' if len(ws) > n_words + 3 else '') + '"'
    k0, k1 = info[n][0], info[n][1]
    ws = [words[k]['w'] for k in range(k0, min(k1, k0 + n_words - 1) + 1)]
    return '"' + ' '.join(ws) + (' ...' if k1 - k0 + 1 > n_words else '') + '"'


def message(brief, words, info, look='', sources=(), story=()):
    """The plan as the owner reads it: about 15 lines, Markdown. look: the line about a cold open's look (teaser.plan_line).
    sources: his recordings: every time is a time in them (EK-019). story: the offered story order (arrange.plan_lines)."""
    short_times = []

    def at(line, full=False):
        short_times.extend([] if full else [line])
        return _at(words, info, line, sources, full)
    d = brief.get('direction') or {}
    o = brief.get('opening') or {}
    L = [f"**What I understood:** {brief['understood'].strip()}", '', '**How I\'ll edit it:**']
    if o.get('kind') == 'cold_open':
        from .storyboard import hook_parts, hook_span
        parts = hook_parts(o)
        if len(parts) == 1:
            L.append(f"- Opening: {o.get('what')} ({_quote(words, info, parts[0].get('from'))}, from {at(parts[0].get('from'))})")
        else:                                           # several hook lines: how long together, then each, in order
            spans = [hook_span(p, info, words) for p in parts if _num(p.get('from')) in info]
            secs = sum(s[3] - s[2] for s in spans if s)
            L.append(f"- Opening: {o.get('what')} ({len(parts)} lines, about {secs:.0f} s, then the beep):")
            L += [f"  {k}. {_quote(words, info, p.get('from'), say=p.get('say'))} ({at(p.get('from'))})"
                  for k, p in enumerate(parts, 1)]
        L += [look] if look else []
    elif o.get('kind') == 'start_at':
        L.append(f"- Opening: {o.get('what')} (from {at(o.get('line'))})")
    else:
        L.append(f"- Opening: {o.get('what') or 'as you recorded it'}")
    L.append(f"- {d.get('name')}: {d.get('what')}")
    if brief.get('face_share'):
        L.append(f"- Your face on screen about {round(brief['face_share'] * 100):.0f} % of the time.")
    L += [f'- {h}' for h in brief.get('how') or []]
    if str(brief.get('reference') or '').strip():
        L.append(f"- From your reference clip: {brief['reference'].strip()}")
    fx = brief.get('effects') or []
    if fx:
        L.append('- Effects: ' + '; '.join(f"{e['what']} at {at(e['line'])}" + (f" ({e['why']})" if e.get('why') else '')
                                          for e in fx))
    if story:
        L += ['', *story]
    src = brief.get('sources') or []
    if src:
        L += ['', "**Where I'll look for clips:**"] + [f"- {s['who']}: {s['where']}" for s in src[:SHOWN_SOURCES]]
        if len(src) > SHOWN_SOURCES:
            L.append('- and ' + ', '.join(s['who'] for s in src[SHOWN_SOURCES:]) + ' (the same way)')
    un = brief.get('unsure') or []
    if un:
        L += ['', "**I'm not sure about:**"] + [f"- {at(u['line'], full=True)} {_quote(words, info, u['line'])}: {u['question']}"
                                                  for u in un]
    if short_times and len(own_files(sources)) == 1:
        L += ['', f'(The times are in {own_video(sources, sources[0])}.)']
    return '\n'.join(L)


def apply(pdir, brief, words, info, note=''):
    """The owner's yes: project.json "direction" and cut.json "opening" (as the storyboard's pick did), the yes kept."""
    from .storyboard import set_opening
    now = datetime.datetime.now().isoformat(timespec='seconds')
    project = load_json(Path(pdir) / 'project.json', {}) or {}
    project['direction'] = {**(brief.get('direction') or {}), 'id': 'plan', 'from': 'brief.json', 'picked': now[:10]}
    save_json(Path(pdir) / 'project.json', project)
    set_opening(pdir, brief['opening'], words, info)
    brief['approved'] = now
    brief['approved_sig'] = sig(brief)
    brief.pop('by', None)
    brief.update(autopilot.sign(pdir, note))             # EK-042: his yes, or EditKaro's own on autopilot
    if note:
        brief.setdefault('answers', []).append({'at': now, 'said': note})
    save_json(path_of(pdir), brief)


def approved(pdir):
    """The approved plan, or None (no plan, not approved yet, or changed after the yes)."""
    b = load_json(path_of(pdir), {}) or {}
    return b if b.get('approved') and b.get('approved_sig') == sig(b) else None


def plan_lines(pdir):
    """The planners' lines about the approved plan (B-roll planner, polish), or []."""
    b = approved(pdir)
    if not b:
        return []
    d = b.get('direction') or {}
    out = [f"THE PLAN ({'decided on autopilot' if b.get('by') == 'autopilot' else 'the owner approved it'} {b['approved'][:10]}; it comes before the style card's amounts and the "
           f"playbook's defaults): {b['understood'].strip()} Mood: {b.get('mood')}."
           + (f" His face on screen about {round(b['face_share'] * 100):.0f} % of the time." if b.get('face_share') else '')]
    out += [f'  - {h}' for h in b.get('how') or []]
    if b.get('reference'):
        out.append(f"  - from his reference clip (REFERENCE below): {b['reference']}")
    for e in b.get('effects') or []:
        out.append(f"  - effect: {e.get('what')} at {e.get('line')}" + (f" ({e['why']})" if e.get('why') else ''))
    for s in b.get('sources') or []:
        out.append(f"  - clips of {s['who']}: {s['where']}")
    for a in b.get('answers') or []:
        out.append(f"  - the owner said: \"{a.get('said')}\"")
    out.append(f"  (direction: {d.get('name')})")
    return out


def marks_line():
    """The planners' legend for the {mark} at the end of a line (the reader's, approved with the plan)."""
    from .reader import MARKS
    return ('MARKS at the end of a line ({mark}: the reader\'s, approved with the plan): '
            + '; '.join(f'{k}: {v}' for k, v in MARKS.items()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--check', action='store_true', help='check brief.json and print the plan message')
    ap.add_argument('--approve', action='store_true', help="the owner's yes")
    ap.add_argument('--note', default='', help="the owner's words with his yes (kept)")
    ap.add_argument('--status', action='store_true')
    ap.add_argument('--screen-text', help='2.0.0: his answer, the language of the words on screen: english, hinglish '
                                          '(Roman letters) or hindi (Devanagari)')
    ap.add_argument('--this-video', action='store_true', help='with --screen-text: for this video only')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.screen_text:
        from .screentext import CHOICES, keep
        where, v = keep(pdir, a.screen_text, a.this_video)
        print(f'-> the words on screen: {CHOICES[v]} (kept in {where})')
        return
    if a.status:
        b = load_json(path_of(pdir), {}) or {}
        if not b:
            print('no plan yet')
        elif approved(pdir):
            print(f"approved {b['approved']}")
        elif b.get('approved'):
            print('changed after his yes: show him what changed, then --approve again')
        else:
            print('written, not approved yet')
        return
    brief, problems, words, info = check(pdir)
    if problems:
        raise SystemExit(1)
    if a.approve:
        apply(pdir, brief, words, info, a.note)
        for text, t in [] if autopilot.on(pdir) and not a.note else _questions(brief, words, info):   # also when the plan was shown without --check before it
            questions.note(pdir, text, t, 'plan')
        done = questions.reply(pdir, a.note)
        if done:
            print(f"-> his answer is kept with {', '.join(done)}: never ask that again")
        print(f"-> approved: direction \"{brief['direction']['name']}\", opening: {brief['opening'].get('what')}")
        print(f'next: python run.py cut {pdir.name}   (the opening is part of the cut), then B-roll and polish')
        return
    from .arrange import plan_lines as story_lines       # EK-021: the offered story order, when he asked for it
    from .shorten import plan_lines as length_lines      # EK-027: what could go, when he asked for a length
    text = '\n\n'.join(x for x in (message(brief, words, info, plan_line(pdir, brief.get('opening')), _sources(pdir), story_lines(pdir)),
                                   '\n'.join(length_lines(pdir))) if x)
    (pdir / 'read').mkdir(exist_ok=True)
    (pdir / 'read' / 'plan.md').write_text(text + '\n', encoding='utf-8')
    print(text)
    if autopilot.on(pdir):                              # EK-042: nobody is asked
        print('\n-> AUTOPILOT: don\'t show it and don\'t ask. ' + (f"Answer its {len(_questions(brief, words, info))} question(s) yourself and take them out of the plan, each written "
              f'down: python run.py autopilot {pdir.name} --decided "<what>" --why "<why>" --step plan. ' if _questions(brief, words, info) else '')
              + f'Then: python run.py brief {pdir.name} --approve')
        return
    for q, t in _questions(brief, words, info):          # EK-019: written down, so none is asked a second time
        questions.note(pdir, q, t, 'plan')
    print('\n-> the plan is fine. Show it to the owner as it is, then ask "Does this plan look right?" '
          '(Yes, start editing / Change something)' + (f" and the {len(brief.get('questions') or [])} question(s) in "
                                                       'brief.json' if brief.get('questions') else '') + '.')
    if _questions(brief, words, info):
        print(f'   When he wants a change, first:  python run.py questions {pdir.name} --reply "<his words>"  (his yes: '
              '--approve --note keeps them). A question he has seen is not asked again, also when he passed over it.')
    if brief.get('approved') and brief.get('approved_sig') != sig(brief):
        print('   (it changed after his yes: tell him what changed and ask again)')
    from .screentext import ask_line                     # 2.0.0: once, then kept
    lang = 'Which language for the words on screen (pop-ups and graphics)?'
    if ask_line(pdir) and not (questions.find(pdir, lang) or {}).get('replied'):
        questions.note(pdir, lang, None, 'plan')
        print(ask_line(pdir))


if __name__ == '__main__':
    main()
