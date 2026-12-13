"""The language of the words on screen (1.7.0): asked once, then kept.

    python run.py brief <project> --screen-text hinglish     your answer, kept in settings.local.json (every video)
    python run.py brief <project> --screen-text hindi --this-video     one video only (project.json)

The text pop-ups and the moving graphics' words are written in one language, his choice:
  english    English (a Hindi phrase he says becomes English)
  hinglish   Hindi words in Roman letters, as he would type them ("bahut badiya"), English words in English
  hindi      Hindi in Devanagari letters (English names, film titles and numbers may stay as they are)
A full edit asks it once, with the plan (the full-edit skill); his answer is kept in settings.local.json and never
asked again (project.json "screen_text" for one video). Not asked yet: guessed from the recording's language (an
English recording: English; Hindi or Hinglish: Hinglish in Roman letters, as EditKaro wrote pop-ups before 1.7.0).
The polish input says it (ON-SCREEN TEXT), and `polish --check` stops Devanagari letters when his answer is Roman
letters (only a NOTE while it is a guess). Captions follow what he said, not this (settings "captions_script").
"""
import re
from pathlib import Path

from .common import has_devanagari, keep_local_setting, load_json, save_json, settings

CHOICES = {'english': 'English', 'hinglish': 'Hinglish in Roman letters', 'hindi': 'Hindi in Devanagari letters'}
ALIASES = {'en': 'english', 'eng': 'english', 'roman': 'hinglish', 'hinglish-roman': 'hinglish', 'hi': 'hindi',
           'devanagari': 'hindi'}
HOW = {'english': 'in English (a Hindi phrase he says becomes English; a famous line may stay as said, in Roman '
                  'letters)',
       'hinglish': 'with Hindi words in Roman letters as he would type them ("bahut badiya"), English words in '
                   'English; never Devanagari letters',
       'hindi': 'in Hindi, in Devanagari letters (हनुमान); English names, film titles and numbers may stay as they are'}
LATIN_WORD = re.compile(r'[A-Za-z]{3,}')
SKIP_WORDS = ('emoji',)            # a graphic's words that are not language (an emoji)


def normal(value):
    """'Hinglish' / 'roman' / 'hi' ... -> one of CHOICES, or None."""
    v = str(value or '').strip().lower()
    v = ALIASES.get(v, v)
    return v if v in CHOICES else None


def guess(pdir=None):
    """From the recording's language (project.json "language", set by the transcription)."""
    lang = str((load_json(Path(pdir) / 'project.json', {}) or {}).get('language') or '') if pdir else ''
    return 'english' if lang.lower().startswith('en') else 'hinglish'


def chosen(pdir=None):
    """-> (choice, where): this video's (project.json), his answer (settings), or a guess from the recording."""
    if pdir:
        v = normal((load_json(Path(pdir) / 'project.json', {}) or {}).get('screen_text'))
        if v:
            return v, 'this video'
    v = normal(settings().get('screen_text'))
    if v:
        return v, 'his answer'
    return guess(pdir), 'guessed'


def keep(pdir, value, this_video=False):
    """His answer: settings.local.json (every video), or project.json (this video, or when there is no private
    settings file). -> (where it was written, the choice)."""
    v = normal(value)
    if not v:
        raise SystemExit(f'"{value}" is not one of: {", ".join(CHOICES)}')
    path = None if this_video else keep_local_setting('screen_text', v)
    if path is None:
        pj = Path(pdir) / 'project.json'
        project = load_json(pj, {}) or {}
        project['screen_text'] = v
        save_json(pj, project)
        path = pj
    return path, v


def input_line(pdir):
    """The polish input's ON-SCREEN TEXT line."""
    v, where = chosen(pdir)
    told = {'this video': 'his choice for this video', 'his answer': 'his answer'}.get(
        where, 'not asked yet: a guess from the recording; the full edit asks once')
    return (f'ON-SCREEN TEXT: {CHOICES[v]} ({told}): write every pop-up and every graphic\'s words {HOW[v]}; a film\'s '
            'title as officially written.')


def ask_line(pdir):
    """brief --check's line when it hasn't been asked yet, or None."""
    v, where = chosen(pdir)
    if where != 'guessed':
        return None
    return (f'ASK ONCE (in the same question as the plan): "Which language for the words on screen (pop-ups and '
            f'graphics)?" English / Hinglish in Roman letters / Hindi in Devanagari letters (recommended: '
            f'{CHOICES[v]}, from the recording). His answer: python run.py brief {Path(pdir).name} --screen-text '
            'english|hinglish|hindi  (kept for every video; --this-video for this one only)')


def texts_of(plan):
    """[(name, kind, words)] of polish.json: each text pop-up and each graphic's words."""
    out = []
    for k, it in enumerate(plan.get('text') or []):
        if not it.get('dropped') and str(it.get('text') or '').strip():
            out.append((it.get('id') or f'text[{k}]', it.get('kind'), str(it['text'])))
    for k, g in enumerate(plan.get('graphics') or []):
        words = g.get('words') if isinstance(g.get('words'), dict) else {}
        for key, s in words.items():
            if key not in SKIP_WORDS and isinstance(s, str) and s.strip() and not g.get('dropped'):
                out.append((g.get('id') or f'graphics[{k}]', key, s))
    return out


def check(plan, pdir):
    """-> (problems, notes): words on screen in the wrong letters for his choice. Devanagari where he chose Roman
    letters is a PROBLEM once he answered (a NOTE while it is a guess); English letters where he chose Devanagari is
    only a NOTE (a name, a film's title or a number may stay as it is)."""
    v, where = chosen(pdir)
    problems, notes = [], []
    said = {'this video': 'his choice for this video', 'his answer': 'his answer'}.get(where, 'a guess: not asked yet')
    for name, kind, s in texts_of(plan):
        if v in ('english', 'hinglish') and has_devanagari(s):
            msg = (f'{name}: "{s}" is in Devanagari letters, but the words on screen are {CHOICES[v]} ({said}): '
                   'write it in Roman letters')
            (problems if where != 'guessed' else notes).append(msg)
        elif v == 'hindi' and not has_devanagari(s) and LATIN_WORD.search(s) and kind not in ('film_title', 'number'):
            notes.append(f'{name}: "{s}" is in English letters, but the words on screen are Hindi in Devanagari '
                         f'({said}): fine for a name or a title, otherwise write it in Devanagari')
    return problems, notes
