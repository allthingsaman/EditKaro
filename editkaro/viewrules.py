"""EK-035, phase 2: what a change of who is on screen means as a rule, in plain words, and what code then does by itself.

`viewlearn` tells what he changed; each change that says something about his taste is a finding with a kind (findings.KINDS) and a
`detail`: the reason or the direction ("smile", "listener:less", "corner:top left", "longer"). `rulefacts` counts the same detail in 2
videos or at 3 places and offers one rule; the opposite change speaks against it. Only his yes writes it. A rule from this table keeps
a small "set" beside its words (library.db, rules.follows), and the next video of that kind follows it by itself:

  faces_off, faces_more   his face never large (or always offered) for this reaction      gameviews.moments
  stay_s, move            how long it stays, how the picture gets there                   gameviews, facemoves.offer
  corner, corner_size     where he sits on his screen, how large                          twoviews.corners, lay
  hold_s, face_off        the shortest view, the parts that show his screen instead       twoviews.lay
  listener, both_off      the one who listens less or more often, no side by side there   whotalks.views

Each stays in its limits (LIMITS; never more than three large faces a minute, never a view under two seconds). What has no "set" is
a written rule for the helper: "Claude will watch for it". His own words for one place always win over a rule.
"""
import re

KINDS = ('made_up_reaction', 'missed_reaction', 'reaction_length', 'reaction_move', 'wrong_view', 'covers_work')
GENRES = ('gaming', 'tutorial', 'podcast')
LIMITS = {'stay_s': (1.0, 4.0), 'hold_s': (3.0, 8.0), 'corner_size': (0.2, 0.5)}
LISTENER_APART_S = {'less': 60.0, 'more': 10.0}         # one look at the listener in at most this long (whotalks: 20 s)

FOR = {'smile': 'a small smile', 'dry': 'a dry line', 'laugh': 'a laugh', 'shock': 'a shock', 'fail': 'a fail', 'cheer': 'both my hands up',
       'own': 'a moment nobody measured'}
A = {'smile': 'a smile', 'dry': 'a dry line', 'laugh': 'a laugh', 'shock': 'a shock', 'fail': 'a fail', 'cheer': 'both hands up',
     'own': 'a strong moment', 'asked': 'you had asked for it', 'nothing': 'nothing noticed there'}
MOVE = {'jump': 'Jump to my face (there in one picture)', 'glide': 'Glide to my face', 'creep': 'Creep slowly to my face',
        'large': 'Show my face big in the middle'}
BOTH = {'start': 'at the start', 'end': 'at the end', 'laugh': 'when both laugh', 'at_once': 'when both talk at once',
        'quick': 'when they answer each other quickly'}
FACE = {'opening': 'in the opening', 'goodbye': 'at the goodbye', 'joke': 'on a joke', 'sincere': 'when I mean something', 'cta': 'when I ask them something',
        'shows': 'when I show something to the camera', 'intro': 'when I introduce someone', 'opinion': 'when I say what I think',
        'quiet': 'while nothing happens on the screen'}
WHY = (                                                 # the reasons twoviews and whotalks write, to a short name
    (r'while .+ talks', 'listener'), (r'both laugh', 'laugh'), (r'both talk at once', 'at_once'), (r'answer each other', 'quick'),
    (r'^the start', 'start'), (r'^the end', 'end'), (r'could not be told', 'unknown'), (r'you asked for it', 'asked'), (r'not running here|not recorded here', 'missing'),
    (r'the opening', 'opening'), (r'the goodbye', 'goodbye'), (r'a joke|cheeky aside', 'joke'), (r'you mean it', 'sincere'), (r'you ask them', 'cta'),
    (r'you show something', 'shows'), (r'you introduce', 'intro'), (r'what you think', 'opinion'), (r'nothing happens on the screen', 'quiet'),
    (r'something happens on the screen', 'works'), (r'^you say "', 'points'), (r' talks\b', 'talks'))


def code(why):
    """The short name of a view's reason ('' when it is none of ours)."""
    return next((name for pat, name in WHY if re.search(pat, str(why or ''))), '')


# ---------------------------------------------------------------- a detail in words, and what code does

def about(kind, detail, value=None):
    """{'text': the rule in plain words, 'set': what code follows or None} of a kind and its detail; None when it is no rule."""
    d, _, rest = str(detail or '').partition(':')
    if not d:
        return None

    def rule(text, **follows):
        return {'text': text, 'set': follows or None}
    if kind == 'made_up_reaction' and d in FOR:
        return rule(f"Don't make my face large for {FOR[d]}", faces_off=[d])
    if kind == 'missed_reaction':
        if d == 'nothing':
            return rule('Make my face large more often, also where EditKaro noticed nothing')
        return rule(f'Make my face large for {FOR[d]}', **({} if d in ('dry', 'own') else {'faces_more': [d]})) if d in FOR else None
    if kind == 'reaction_length' and d in ('longer', 'shorter') and value:
        v = limited('stay_s', value)
        return rule(f'Let my large face stay about {_s(v)} seconds', stay_s=v)
    if kind == 'reaction_move' and rest in MOVE and d in FOR:
        return rule(f'{MOVE[rest]} for {FOR[d]}', **({} if rest == 'large' else {'move': {d: rest}}))
    if kind == 'covers_work' and d == 'corner':
        if rest in ('bigger', 'smaller') and value:
            v = limited('corner_size', value)
            return rule(f'Make me {rest} in the corner: about {v:.0%} of the picture\'s height', corner_size=v)
        if rest == 'none':
            return rule("Don't show me small over my screen", corner='none')
        if rest.split(' ')[0] in ('top', 'bottom') and len(rest.split(' ')) == 2:
            return rule(f'Put me in the {rest} corner', corner=rest)
    if kind == 'wrong_view':
        if d == 'listener' and rest in LISTENER_APART_S:
            return rule(f'Show the one who listens {rest} often', listener=rest)
        if d == 'both' and rest in BOTH:
            return rule(f'Not both of us side by side {BOTH[rest]}', both_off=[rest])
        if d == 'both' and rest == 'more':
            return rule('Show both of us side by side more often')
        if d == 'face' and rest in FACE:
            return rule(f'Show my screen {FACE[rest]}, not my face', face_off=[rest])
        if d == 'screen':
            return rule('Show my face more often while I work on my screen')
        if d == 'longer' and value:
            v = limited('hold_s', value)
            return rule(f'Let every view stay at least about {_s(v)} seconds', hold_s=v)
    return None


def _s(v):
    return f'{v:.1f}'.rstrip('0').rstrip('.')


def limited(key, value):
    lo, hi = LIMITS[key]
    return round(min(hi, max(lo, float(value))), 2)


def family(kind, detail):
    """(what it is about, which side): two sides of the same thing speak against each other. None: nothing does."""
    d, _, rest = str(detail or '').partition(':')
    if not d:
        return None
    if kind in ('made_up_reaction', 'missed_reaction'):
        return f'face {d}', kind
    if kind == 'reaction_length':
        return 'stay', d
    if kind == 'reaction_move':
        return f'move {d}', rest
    if kind == 'covers_work':
        return ('corner size' if rest in ('bigger', 'smaller') else 'corner'), rest
    if kind == 'wrong_view':                            # ("back:opening": his face again where a rule had shown the screen)
        if d in ('face', 'back'):
            return f'face in {rest}', d
        if d == 'both':
            return 'view both', 'more' if rest == 'more' else 'less'
        return f'view {d}', rest if d == 'listener' else ''
    return None


def outvoted(kind, detail, n, counts):
    """He did the opposite too: more than a third as often. counts: {(kind, detail): places}."""
    mine = family(kind, detail)
    if not mine:
        return False
    other = sum(c for (k, d), c in counts.items() if (f := family(k, d)) and f[0] == mine[0] and f[1] != mine[1])
    return other * 3 > n


def said_value(words, kind, detail):
    """The number in his own words for a rule that has one ("let my large face stay 2 seconds", "40 %"), or None."""
    d = str(detail or '')
    if kind == 'covers_work' and d in ('corner:bigger', 'corner:smaller'):
        m = re.search(r'(\d+(?:\.\d+)?)\s*(?:%|percent)', str(words or ''))
        return float(m.group(1)) / 100 if m else None
    if kind == 'reaction_length' or kind == 'wrong_view' and d == 'longer':
        m = re.search(r'(\d+(?:\.\d+)?)\s*-?\s*(?:s|sec|secs|seconds?)\b', str(words or ''), re.I)
        return float(m.group(1)) if m else None
    return None


# ---------------------------------------------------------------- the rules of a video together

def together(rules):
    """The "sets" of the rules that speak for a video, the strongest first ([(num, set)]), as one: {'faces_off': {'smile': 'R12'}, 'stay_s':
    (2.5, 'R13'), 'move': {'laugh': ('jump', 'R14')} ...}. The first one that says something about a thing wins."""
    out = {}
    for num, follows in rules:
        r = f'R{num}'
        for key, v in (follows or {}).items():
            if key in ('faces_off', 'faces_more', 'face_off', 'both_off'):
                other = {'faces_off': 'faces_more', 'faces_more': 'faces_off'}.get(key)
                for x in v:
                    if x not in out.get(other, {}):
                        out.setdefault(key, {}).setdefault(x, r)
            elif key == 'move':
                for x, how in v.items():
                    out.setdefault('move', {}).setdefault(x, (how, r))
            elif key in LIMITS:
                out.setdefault(key, (limited(key, v), r))
            else:
                out.setdefault(key, (v, r))
    return out


def number(rules, key, default):
    """The number a rule sets, else the default."""
    return (rules or {}).get(key, (default,))[0]


def no_face(units, rules):
    """twoviews: the parts of a tutorial where a rule of his wants the screen instead of his face."""
    off = (rules or {}).get('face_off') or {}
    for u in units if off else ():
        r = off.get(code(u.get('why'))) if u.get('want') == 'first' else None
        if r:
            u.update(want='screen', rule=r)
    return units


def held(rows, settle, default, follow, fps):
    """twoviews.settle with a rule's own shortest view: the views it changed say so."""
    s, rule = follow.get('hold_s') or (default, None)
    out = settle(rows, int(round(s * fps)))
    if rule and s != default:
        plain = {(c['f0'], c['f1'], c['view']) for c in settle(rows, int(round(default * fps)))}
        for c in out:
            if (c['f0'], c['f1'], c['view']) not in plain:
                c.setdefault('rule', rule)
    return out


def ends(rule):
    """The end of a storyboard line about something a rule decided: one ('R12') or several of them."""
    rules = [rule] if isinstance(rule, str) else sorted(set(rule or ()), key=lambda r: int(r[1:]))
    return f" (your rule{'s' if len(rules) > 1 else ''} {' and '.join(rules)})" if rules else ''
