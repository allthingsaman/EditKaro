"""Phase 4: polish. The finishing touches, matched to your style card, laid on the timeline.

    python run.py polish <project>            polish/polish-input.txt for Claude (who writes polish.json)
    python run.py polish <project> --check    check polish.json: anchors, moods with files, text that fits
    python run.py polish <project> --build    lay it all on the timeline (no Claude): zooms on V1, text on V3,
                                              the logo on V4, sound effects on A3, the music bed on A2, still
                                              pictures moving, side pictures, transitions, the outro
    python run.py polish <project> --style    the style check only -> style-check.txt
then  python run.py export <project>  and  python run.py resolve <project>  (DaVinci Resolve; 0.11.0: preview.mp4 with
`render` only when the owner asks to save the video).

What Claude decides (polish.json) and what code does:
- zooms: Claude marks the words worth a punch-in; code cuts in on that word, at the card's zoom (at most
  `max_zoom` for the source's size), centred on your face, until the sentence ends (1-5 s). Jump cuts get the
  gentle alternating zoom (settings "jump_zoom"). A punch-in is a fixed zoom per piece, cut in on the word: the
  way these channels do it, and the one form that travels into DaVinci Resolve.
- text: Claude writes each pop-up's exact text; code draws it (Montserrat / Poppins for Hindi letters) as a
  see-through picture the size of the frame, in the lower left (right when your face is there), for the
  card's length.
- sfx: Claude marks the jokes, shocks and reveals with a mood; code picks a sound of that mood from your
  sounds folder (never the same file twice in a row), puts its loudest point on the word, at the mood's level
  (ClipKaro's levels), at most 2.5 s, never two within 0.5 s. Whooshes on B-roll entries only as often as the
  card shows.
- music: Claude gives each big section a mood (or none); code plays tracks of that mood from your music folder
  (never one twice), crossfades between sections, sets the level from the card and ducks it under your voice
  (ClipKaro's sidechain settings), as one file: polish/music/bed.wav.
- still pictures move slowly (Ken Burns) only if the card's channels do it or settings "still_motion" says so;
  "side" pictures sit in a box beside your face; "dip_to_black" between big sections; your logo (70 % visible, made
  round when its background fills its square) and outro (at most 20 s) from the video's brand (1.0.0, editkaro/brand.py:
  brand/logo.png, or one folder per channel as ClipKaro keeps them, brand/<name>/logo.png).
- effects (1.1.3): a small animation over the picture (hearts out of your hands) on V5, where your hands are in the
  recording ("where"), following a zoom (editkaro/effects.py); its sound is an sfx item with "start": "<effect id>".
- voice (1.1.3): your voice turned down from a word to the end (or to an "until" word), e.g. under a shock sound at
  the end; sounds are not ducked under it there.
- sound effects (1.3.0, ClipKaro's timing): a sound starts on its word, at most 0.1 s early, so a slow one never gives a
  joke away; whooshes (and "align": "peak") peak just before their word (settings "sound_onset": "peak" = all of them).
- a sound that starts on its word ("align": "start": music, a meme song) and plays whole ("whole": true, at most
  20 s), and the last frame held until it has played ("hold_end": {"until": "S10"}): the end of the video freezes
  while the song ends (1.1.4).
- graphics (2.0.0): moving graphics on V6 ("Graphics"): a subscribe or like button that gets clicked (with a click
  sound), a title card, a name tag, a list's number, a number that counts up, a quote, a topic tag for a whole part,
  a mark on something, an emoji beside your face, a band for a new part (editkaro/graphics.py: drawn in the video's
  colours and font by the graphics engine, away from your face; kept from the last build when nothing changed).
- sound and pace (2.0.0): about 3 sounds a minute at most across the video (settings "sounds_per_min"; a button's
  clicks are one, a song played whole none): routine whooshes are left out first, and --check stops more of Claude's
  own; "drop": true on a reveal's sound stops the music just before its hit (once or twice a video); the same sound
  used again plays slightly higher or lower and quieter ("vary_repeats"); --check notes 45 s with nothing new on
  screen ("still_note_s"); the words on screen are in the language he chose once (editkaro/screentext.py).
Everything is tied to words, so after a change to the cut, `polish --build` lays it all again for free.

Folders (settings.json, or found by themselves): "sounds_folder", "music_folder", "brand_folder". Without
them, EditKaro's own sounds/, music/ and brand/ are used; when those are empty and ClipKaro sits next to
EditKaro, ClipKaro's folders are used (one set of sounds for both tools).
"""
import argparse
import datetime
import hashlib
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from .broll import anchor_kept, find_words, word_kept, word_span
from .common import (CACHE, ROOT, die, film_of, fmt_ts, has_devanagari, load_json, name_by_content, named_by_content, probe,
                     project_dir, rate, save_json, settings)
from .pictures import small_by_polish

SR = 48000
AUDIO_EXTS = ('.mp3', '.wav', '.ogg', '.m4a', '.flac', '.aac')
# zooms (ClipKaro's camera: wide levels and rotating punch levels; the card's measured zoom sets the punch)
WIDE = (1.0, 1.04, 1.02)
PUNCH_DEFAULT = 1.20
PUNCH_VARY = (0.0, -0.04, 0.03, -0.02)   # rotation, so two punch-ins in a row never look the same
PUNCH_MIN_S, PUNCH_MAX_S = 1.0, 5.0      # a punch-in holds until the sentence ends, within these
FACE_Y_LIFT = 0.04                       # the zoom centres a little above the face's middle (head room)
# sound effects (ClipKaro's sfx.py levels: dB after the file's peak is set to 0 dB)
GAIN = {'shock': -11, 'funny': -12, 'fail': -12, 'money': -12, 'hype': -13, 'attention': -14, 'reveal': -14,
        'fear': -15, 'sad': -16, 'whoosh': -18}
SFX_MAX_S, SFX_MIN_GAP = 2.5, 0.5
SFX_LEAD = 0.15                          # a whoosh's loudest point this long BEFORE its word, never inside it (a whoosh
                                         # peaking in a word swallows it: docs/ideas-from-ai-editor-guide.md, B5)
SFX_ONSET_LEAD = 0.1                     # 1.3.0, ClipKaro's timing (its v2.7): a mood sound STARTS at most this long
                                         # before its word; lining up its loudest point made a slow sound start early (a
                                         # trombone 1 s, a cheer 2.8 s) and gave a joke away. settings "sound_onset":
                                         # "peak" = the old timing
VOICE_LUFS = -14.0                       # the voice after the mix; effects are set by loudness relative to it
SFX_REL = {'whoosh': -11, 'sad': -8, 'fear': -8,   # LU under the voice (whooshes 8-14, impacts 4-8: knowledge/sound.md S1)
           'click': -22}  # 2.0.0: a graphic's button press: a 0.1 s click's average sits ~27 dB under its peak, so
                          # -22 puts its peak near -9 dBFS (about -15 under words): heard, never over his voice
SFX_REL_DEFAULT = -6
SFX_DUCK_DB = 6.0                        # where an effect overlaps a word, it goes this much lower (sound.md S3)
SFX_DUCK_MOOD = {'click': 3.0}            # 2.0.0: a 0.1 s click hardly covers a word: dipped less, still heard
SFX_PEAK_MAX_DB = -3.0                   # never louder than this peak, whatever the loudness asks
VOICE_DB = (-30.0, 6.0)                  # 1.1.3: how far "voice" may turn your voice down or up
VOICE_DUCK_FREE = -6.0                   # where your voice is turned down at least this much, sounds aren't ducked
SFX_WHOLE_MAX = 20.0                     # 1.1.4: a sound played whole ("whole": true) is cut at this length
SONG_REL = -1.0                          # 1.1.5: a song played whole is heard, not felt: 1 LU under the voice
SONG_PEAK_DB = -1.5                      # 1.1.5: its peaks held under this by a limiter (not by turning it down)
HOLD_MAX_S = 15.0                        # 1.1.4: the longest the last frame is held ("hold_end")
WHOOSH_WORDS = ('whoosh', 'swoosh', 'swish', 'swipe')
# 2.0.0, sound and knowledge (docs/knowledge/sound.md S3-S5; playbook rules 38-40)
SOUNDS_PER_MIN = 3.0                     # designed sounds a minute at most across the video (the guide's study of 39
                                         # motion videos: a median of 2.5); settings "sounds_per_min"
SOUNDS_BUSY = 5                          # ... and never more than this in any one minute (one every 12 s)
SOUND_WINDOW_S = 60.0
DROP_S, DROP_RANGE = 0.3, (0.15, 0.5)    # "drop then hit": the music stops this long before a reveal's hit
DROPS_MAX = 2                            # ... once or twice a video: it only works when it is rare
DROP_FADE_S, DROP_BACK_S = 0.04, 0.01    # the music fades out this fast, and comes back with the hit
VARY_RATE = (1.03, 0.97, 1.045, 0.955)   # a sound used again: about half a semitone up or down, then a little more
VARY_DB = (-1.0, -0.5, -1.5, -0.5)       # ... and a little quieter (never louder: its peak limit stays)
STILL_NOTE_S = 45.0                      # nothing new on screen this long on a talking stretch: a NOTE (the guide: 30-45 s)
# music (ClipKaro's music bed and ducking)
BED_LUFS_DEFAULT = -21.0
DUCK = 'threshold=0.03:ratio=4:attack=40:release=400'
MUSIC_XFADE = 2.0
# text pop-ups
TEXT_KINDS = ('film_title', 'character_name', 'number', 'quote', 'other')
TEXT_LEN_DEFAULT, TEXT_MIN_S = 3.0, 1.5
TEXT_QUICK_S = 0.8                       # a title in a quick montage of films may be this short
TEXT_MAX_CHARS = 48
# 1.1.0 (the owner's review): a film or show title names the footage on screen: it comes and goes with that footage
TITLE_LOOK_BEFORE, TITLE_LOOK_AFTER = 1.5, 6.0   # its footage starts this close to the title's words
TITLE_MIN_S = 1.0                                # shorter footage (a flash) gets no title: too quick to read
SAFE = 0.05                              # a margin from the frame's edges, as a share of its width / height
# brand (ClipKaro's brand kit: 70 % visible; outros longer than this get a warning)
LOGO_ALPHA, OUTRO_MAX_S = 0.7, 20.0
KB_ZOOM_PER_S = 0.03                     # still-picture motion when switched on without a card value
DIP_S = 0.4                              # a dip to black: 0.2 s out, 0.2 s in
PIP_SCALE = 0.40
# vertical videos (0.9.0): the apps (Shorts, Reels) cover the right edge (buttons), the bottom (names, captions) and
# the top bar; on 1080 x 1920 the clear area is about x 90-930, y 200-1560
V_SAFE_X, V_SAFE_Y = (90 / 1080, 930 / 1080), (200 / 1920, 1560 / 1920)
V_TEXT_Y = 0.16                          # pop-ups: high up, under the top bar
# a landscape clip as a band: at the top of the clear area, or ending at its bottom (the half away from the face)


# ---------------------------------------------------------------- folders and sounds

def _has_files(p, exts=AUDIO_EXTS + ('.png', '.mp4', '.mov')):
    return p.exists() and any(f.suffix.lower() in exts for f in p.rglob('*'))


def folder(kind):
    """Where sounds / music / brand files are: settings.json, else EditKaro's own folder, else ClipKaro's next
    to EditKaro (when EditKaro's is empty); for sounds, last of all the built-in ones made by code (synth.py)."""
    s = settings().get(f'{kind}_folder')
    if s:
        return Path(s).expanduser()
    own = ROOT / kind
    exts = (AUDIO_EXTS + ('.png', '.jpg', '.jpeg', '.webp', '.mp4', '.mov', '.ttf', '.otf') if kind == 'brand' else
            AUDIO_EXTS + ('.png', '.mp4', '.mov'))
    if _has_files(own, exts):
        return own
    for sib in ('Claude_Clipper', 'ClipKaro', 'clipkaro'):
        p = ROOT.parent / sib / kind
        if _has_files(p, exts):
            return p
    if kind == 'sounds' and settings().get('builtin_sounds', True):   # 0.9.0: simple sounds made by code
        from .synth import folder as builtin
        return builtin()
    return own


def _decode(path, mono=True):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1' if mono else '2', '-ar', str(SR),
                        '-f', 'f32le', '-'], capture_output=True)
    x = np.frombuffer(r.stdout, dtype=np.float32)
    return x if mono else x[:len(x) // 2 * 2].reshape(-1, 2)


def sound_catalog():
    """Every sound in the sounds folder: [{path, mood, length, peak, norm_db}]; the mood is its folder's name
    (or 'whoosh' for a whoosh anywhere). Cached by the files' sizes. 1.0.0: a mood the folder has no sound for (often
    the whoosh: ClipKaro's sounds/ has none) gets the simple built-in one (settings "builtin_sounds"); yours win."""
    root = folder('sounds')
    found = sorted(p for p in root.rglob('*') if p.suffix.lower() in AUDIO_EXTS) if root.exists() else []
    if settings().get('builtin_sounds', True):
        from .synth import folder as builtin
        broot = builtin()
        if broot != root:
            moods = {('whoosh' if any(w in p.stem.lower() for w in WHOOSH_WORDS) else p.parent.name.lower())
                     for p in found if p.parent != root}
            found += sorted(p for p in broot.rglob('*') if p.suffix.lower() in AUDIO_EXTS and
                            p.parent.name.lower() not in moods)
    sig = [[str(p), p.stat().st_size] for p in found]
    cache = CACHE / 'sounds-catalog.json'
    cat = load_json(cache, {}) or {}
    if cat.get('sig') == sig and all('max_m' in it for it in cat.get('items', [])):
        return cat['items']
    items = []
    for p in found:
        mood = p.parent.name.lower() if p.parent != root else None
        if any(w in p.stem.lower() for w in WHOOSH_WORDS):
            mood = 'whoosh'
        if not mood:
            continue
        x = _decode(p)
        if not len(x):
            continue
        amp = float(np.abs(x).max() or 1e-6)
        items.append({'path': str(p), 'mood': mood, 'length': round(len(x) / SR, 3),
                      'peak': round(int(np.argmax(np.abs(x))) / SR, 3), 'norm_db': round(-20 * np.log10(amp), 2),
                      'max_m': max_momentary(p, 0.0, SFX_MAX_S)})
    CACHE.mkdir(parents=True, exist_ok=True)
    save_json(cache, {'sig': sig, 'items': items})
    return items


def max_momentary(path, offset=0.0, length=None):
    """A sound's loudest momentary loudness (EBU R128, 400 ms windows), in LUFS; None when it can't be measured.
    (Peaks treat a 5 ms click and a 1 s whoosh alike; loudness doesn't: knowledge/sound.md S1.)"""
    import re
    # ('-loglevel verbose': ffmpeg prints the per-moment loudness lines only then)
    cmd = ['ffmpeg', '-hide_banner', '-nostats', '-loglevel', 'verbose', '-ss', f'{offset:.3f}'] + (['-t', f'{length:.3f}'] if length else []) + \
          ['-i', str(path), '-af', 'aresample=48000,apad=pad_dur=0.5,ebur128=framelog=verbose', '-f', 'null', '-']
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    vals = [float(v) for v in re.findall(r'M:\s*(-?\d+(?:\.\d+)?)', r.stderr) if float(v) > -70]
    return round(max(vals), 2) if vals else None


def music_tracks():
    """{mood: [paths]} of the music folder (one folder per mood)."""
    root = folder('music')
    out = {}
    if root.exists():
        for d in sorted(x for x in root.iterdir() if x.is_dir() and not x.name.startswith('.')):
            files = [p for p in sorted(d.rglob('*')) if p.suffix.lower() in AUDIO_EXTS]
            if files:
                out[d.name.lower()] = files
    return out


def moods_line():
    by = {}
    for it in sound_catalog():
        by[it['mood']] = by.get(it['mood'], 0) + 1
    mus = music_tracks()
    s = ' '.join(f'{m}({n})' for m, n in sorted(by.items())) or 'none'
    m = ' '.join(f'{k}({len(v)})' for k, v in sorted(mus.items())) or 'none (no music this time)'
    return f'MOODS with files: sounds: {s} | music: {m}'


def sounds_line(total, per_min=None):
    """2.0.0: the polish input's SOUNDS line: this video's budget, "drop then hit", a sound the owner asked for."""
    per_min = float(settings().get('sounds_per_min', SOUNDS_PER_MIN) or 0) if per_min is None else per_min
    budget = (f'about {per_min:g} a minute at most across the video (here at most '
              f'{max(2, int(round(per_min * total / 60.0)))} of yours; a button\'s clicks and the graphics\' whooshes '
              'come with them, and routine whooshes are left out first)') if per_min > 0 and total else 'no cap (settings)'
    return (f'SOUNDS: {budget}, each on a joke landing or on something seen; fewer is better. "drop": true on one or '
            f'two real reveals (the music stops {DROP_S} s before the hit, no other sound in that gap). A sound the owner '
            'asked for: "asked": true (never counted). The same sound used again is varied by code.')


# ---------------------------------------------------------------- the card

def card(pdir=None):
    """The style card's targets, when the card speaks for this kind of video; else {} (the playbook's numbers)."""
    from . import stylekinds
    from .common import card_fits, card_for, genre_of
    niche = card_for(genre_of(pdir) if pdir is not None else None, settings(), pdir)
    if niche in stylekinds.KINDS and (pdir is None or genre_of(pdir) == niche):      # EK-037: its numbers are no targets of this kind
        return {}, f'{niche} (its own card)' if stylekinds.in_use(niche, pdir, settings()) else f'{niche} (no style card)'
    if pdir is not None and not card_fits(niche, genre_of(pdir)):
        return {}, f'{genre_of(pdir)} (no style card)'
    full = load_json(ROOT / 'styles' / niche / 'style.json') or {}
    return full.get('targets') or {}, niche


def _t(c, *path, default=None):
    v = c
    for k in path:
        v = (v or {}).get(k) if isinstance(v, dict) else None
    if isinstance(v, dict) and 'target' in v:
        v = v['target']
    return default if v is None else v


def card_lines(c, niche):
    if not c and niche.endswith('(its own card)'):
        return f'STYLE {niche}: the numbers he said yes to stand with the gaming lines below; for the rest the playbook (data/editing-playbook.md)'
    if not c:
        return (f'STYLE {niche}: no style card for this kind of video: the playbook\'s numbers apply '
                '(data/editing-playbook.md); built-in defaults: punch-ins at 120 % at most, text 3 s, no music unless asked')
    return (f"STYLE {niche}: punch-ins {_t(c, 'zoom', 'punch_ins_per_min', default=1):.1f}/min at "
            f"{_t(c, 'zoom', 'scale', default=PUNCH_DEFAULT):.0%}; text pop-ups {_t(c, 'text_popups', 'per_min', default=1):.1f}/min, "
            f"{_t(c, 'text_popups', 'length_s', default=TEXT_LEN_DEFAULT):.1f} s each; sound effects on "
            f"{_t(c, 'sfx', 'on_broll_entry', default=0):.0%} of B-roll entries; music under "
            f"{_t(c, 'music', 'under_speech', default=0):.0%} of the speech; still pictures moving: "
            f"{_t(c, 'still_motion', 'moving_share', default=0):.0%}; intro {_t(c, 'intro', 'length_s', default=30):.0f} s, hook first.")


# ---------------------------------------------------------------- input for Claude

def _lines(pdir, timeline):
    words = load_json(pdir / 'transcript' / 'words.json') or []
    sents = load_json(pdir / 'transcript' / 'sentences.json') or []
    rows = []
    for ln in sents:
        ws = [k for k in range(ln['i0'], ln['i1'] + 1) if word_kept(timeline, words[k])]
        if ws:
            rows.append((ln, ws, word_span(timeline, words[ws[0]])[0], word_span(timeline, words[ws[-1]])[1]))
    return words, rows


def shortened_lines(pdir, timeline):
    """{number} of the lines that are heard in the clean cut although no word of them is there whole: a small cut in front of it took the beginning of its
    only word (31 Dec 2026: the checks called such a line "not in the clean cut")."""
    from .broll import clean_at
    words, sents = (load_json(Path(pdir) / 'transcript' / f) or [] for f in ('words.json', 'sentences.json'))
    return {ln['n'] for ln in sents if any(clean_at(timeline, (w['s'] + w['e']) / 2) is not None for w in words[ln['i0']:ln['i1'] + 1])}


POLISH_TYPES = ('zoom', 'text', 'sound', 'music', 'note')   # spoken instructions polish acts on


def make_input(pdir, quiet=False):
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: run the clean cut first (python run.py cut {pdir.name})')
    c, niche = card(pdir)
    plan = load_json(pdir / 'plan.json', {}) or {}
    items = {it['id']: it for it in plan.get('items', [])}
    fps = rate(timeline['fps'])
    v2 = []
    from . import gameviews
    for it in gameviews.broll_tracks(timeline).get('V2') or []:
        t0 = float(Fraction(it['rec_f']) / fps)
        v2.append((t0, t0 + float(Fraction(it['len_f']) / fps), it.get('plan'), (items.get(it.get('plan')) or {}).get('what', '')))
    gifs = [(m['at'], m.get('id'), m.get('what') or '') for m in timeline['markers'] if m.get('by') == 'broll' and m['color'] == 'blue']
    from . import lessons
    rule_rows = lessons.lines(pdir, 'polish')           # your learned rules that fit this video (LESSONS), or all (RULES)
    project = load_json(pdir / 'project.json', {}) or {}
    film = film_of(project)
    words, rows = _lines(pdir, timeline)
    from .common import kind_line
    from .screentext import input_line as text_line
    total = float(Fraction(timeline['frames']) / fps) if timeline.get('frames') else 0.0
    from .voiceonly import polish_line                  # EK-032
    voice_line = polish_line(timeline)
    out = [kind_line(pdir), card_lines(c, niche), *rule_rows, moods_line(),
           sounds_line(total, gameviews.sounds_per_min(timeline, settings(), SOUNDS_PER_MIN)),
           text_line(pdir), *([voice_line] if voice_line else []),
           f"FILM: {film.get('title') or '(none set)'}{' (' + str(film['year']) + ')' if film.get('year') else ''}",
           'LINES (clean time) | B-ROLL on V2 / GIF slots in that line']
    from .broll import instruction_lines, spoken_instructions
    from .common import direction_line
    from .look import line_for_planners
    from .brief import marks_line, plan_lines
    from .reader import line_marks
    if direction_line(pdir):
        out.insert(2, direction_line(pdir))
    for k, row in enumerate(plan_lines(pdir)):          # 1.3.0: the plan he approved
        out.insert(2 + k, row)
    if line_for_planners(pdir):
        out.insert(-1, line_for_planners(pdir))
    mk = line_marks(pdir)
    if mk:
        out.insert(-1, marks_line())
    from .gestures import hands_line                    # 1.6.0: where your hands made a heart, rested on your chest
    if hands_line(pdir):
        out.insert(-1, hands_line(pdir))
    for row in instruction_lines(spoken_instructions(pdir, timeline), POLISH_TYPES):
        out.insert(-1, row)
    from .graphics import input_line                    # 2.0.0: the moving graphics this computer can draw
    out.insert(-1, input_line(pdir))
    from .whenwhere import polish_line as dates_line    # EK-032: a documentary's dates and places
    if dates_line(pdir):
        out.insert(-1, dates_line(pdir))
    from .refclip import lines as reference_lines       # 2.0.0: a moment he pointed at, and what to copy from it
    for row in reference_lines(pdir, 'polish'):
        out.insert(-1, row)
    for row in gameviews.polish_lines(pdir, timeline) if gameviews.on(timeline) else []:      # EK-028
        out.insert(-1, row)
    from .twoviews import polish_lines                  # EK-029
    for row in polish_lines(timeline):
        out.insert(-1, row)
    for ln, ws, a, b in rows:
        text = ' '.join(words[k]['w'] for k in ws)
        extra = [f'{p} {fmt_ts(x)} {w[:50]}' for x, y, p, w in v2 if a - 0.2 <= x < b + 0.2]
        extra += [f'{g} {fmt_ts(x)} GIF {w[:30]}' for x, g, w in gifs if a - 0.2 <= x < b + 0.2]
        m = mk.get(ln['n'])
        out.append(f"L{ln['n']:<4} {fmt_ts(a)}-{fmt_ts(b)}  \"{text}\"" + (f"   [{'; '.join(extra)}]" if extra else '')
                   + (f"  {{{m[0]}{': ' + m[1] if m[1] else ''}}}" if m else ''))
    (pdir / 'polish').mkdir(exist_ok=True)
    path = pdir / 'polish' / 'polish-input.txt'
    path.write_text('\n'.join(out) + '\nWRITE: polish.json (in the project folder)\n', encoding='utf-8')
    if not quiet:
        print(f'-> {path}  ({len(rows)} lines)')
        print(f'next: Claude writes polish.json (the edit-video skill, "polish"), then  python run.py polish {pdir.name} --check')
    return path


# ---------------------------------------------------------------- 2.0.0: the pace and the sounds a minute

def change_times(timeline, plan=None):
    """The moments something new shows (seconds of the clean video): a B-roll clip coming and going, a pop-up, a
    punch-in and its end, a graphic, an effect, a dip to black. From the built timeline, or (plan: polish.json with
    its anchors resolved) from the plan's items and the B-roll on V2. Jump cuts and their small zoom don't count:
    they keep the same picture of him."""
    fps = rate(timeline['fps'])
    sec = lambda f: float(Fraction(f) / fps)
    out = []
    for it in timeline['tracks'].get('V2') or []:
        out += [sec(it['rec_f']), sec(it['rec_f'] + it['len_f'])]
    if plan is None:
        for tr in ('V3', 'V5'):
            out += [sec(it['rec_f']) for it in timeline['tracks'].get(tr) or []]
        first = {}
        for it in timeline['tracks'].get('V6') or []:
            first[it.get('id')] = min(first.get(it.get('id'), it['rec_f']), it['rec_f'])
        out += [sec(f) for f in first.values()]
        for z in timeline.get('zooms') or []:
            if z.get('kind') == 'punch':
                out += [sec(z['f0']), sec(z['f1'])]
        out += [float(x['t']) for x in timeline.get('transitions') or []]
        from .twoviews import changes                   # EK-029: another view, the screen closer
        return sorted(out + changes(timeline))
    for z in plan.get('zooms') or []:
        if z.get('at'):
            t0 = z['at']['t']
            out += [t0, min(max(z['at']['t_end'], t0 + PUNCH_MIN_S), t0 + PUNCH_MAX_S)]
    for key in ('text', 'effects'):
        out += [x['at']['t'] for x in plan.get(key) or [] if x.get('at')]
    from .graphics import KINDS, span
    out += [span(g)[0] for g in plan.get('graphics') or [] if g.get('at') and g.get('kind') in KINDS]
    return sorted(out)


def still_stretches(times, total, most):
    """[(from, to)]: the stretches longer than `most` seconds with none of these moments in them."""
    pts = [0.0] + sorted(t for t in times if 0.0 < t < total) + [float(total)]
    return [(a, b) for a, b in zip(pts, pts[1:]) if b - a > most]


def still_notes(times, total, most):
    """The NOTE lines for still_stretches (polish --check and the build's report)."""
    if not most or most <= 0:
        return []
    return [f'{fmt_ts(a)}-{fmt_ts(b)}: {b - a:.0f} s with nothing new on screen (no clip, pop-up, punch-in or graphic; '
            'jump cuts don\'t count): a punch-in on its strongest line, a pop-up or a topic tag there? (playbook rule '
            '37; leave it when only your face should speak there)' for a, b in still_stretches(times, total, most)]


def own_sounds(plan, catalog_moods):
    """2.0.0: the sounds of polish.json that only Claude can take out (the build never leaves them out): [(t, id,
    kind)], one per moment: 'sfx' for each sound effect with a mood that has files (not a song played whole, not one
    the owner asked for: "asked": true), 'button' for each subscribe / like button (its clicks are one moment)."""
    from .graphics import KINDS, span
    out = []
    for it in plan.get('sfx') or []:
        if it.get('at') and not it.get('whole') and not it.get('asked') and it.get('mood') in catalog_moods:
            out.append((it['at']['t'], it.get('id') or 'a sound', 'sfx'))
    for g in plan.get('graphics') or []:
        K = KINDS.get(g.get('kind')) or {}
        if g.get('at') and K.get('cta') and K.get('sounds'):
            out.append((span(g)[0], g.get('id') or g['kind'], 'button'))
    return sorted(out)


def sound_lines(plan, catalog_moods, total, per_min):
    """-> (problems, notes) about the sounds a minute and "drop then hit". More sound effects than the cap allows is a
    PROBLEM (Claude chose each); a minute with more than SOUNDS_BUSY moments, buttons included, a NOTE (the buttons
    have their own note: graphics.check)."""
    problems, notes = [], []
    own = own_sounds(plan, catalog_moods)
    if per_min and per_min > 0 and total:
        allowed = max(2, int(round(per_min * total / 60.0)))
        mine = [x for x in own if x[2] == 'sfx']
        if len(mine) > allowed:
            problems.append(f'sounds: {len(mine)} in {total / 60:.1f} minutes, more than {per_min:g} a minute on average '
                            f'(at most {allowed} here; playbook rule 40: each tied to a joke landing or something seen): '
                            'keep the strongest. A sound the owner asked for: "asked": true (never counted)')
        n, a, b = busiest([t for t, _, _ in own])
        if n > SOUNDS_BUSY:
            ids = [i for t, i, _ in own if a - 1e-9 <= t <= b + 1e-9]
            notes.append(f'sounds: {n} within a minute ({fmt_ts(a)}-{fmt_ts(b)}: {", ".join(ids)}): more than '
                         f'{SOUNDS_BUSY} feels busy; the weakest out?')
    drops = [it for it in plan.get('sfx') or [] if it.get('drop') and it.get('at')]
    if len(drops) > DROPS_MAX:
        notes.append(f'"drop": {len(drops)} drops ({", ".join(str(it.get("id")) for it in drops)}): once or twice a '
                     'video, on the biggest reveals; more and they stop working')
    return problems, notes


# ---------------------------------------------------------------- the plan's check

def _anchor(an, words, lines, timeline):
    """{'words': [i0, i1], 't': clean start, 't_end': clean end of the line} or a problem string."""
    ln = lines.get(str((an or {}).get('line', '')).strip())
    if not ln:
        return f"line {(an or {}).get('line')} doesn't exist"
    span = (find_words(words, ln, an.get('say', ''), kept=lambda i: word_kept(timeline, words[i]))
            if an.get('say') else [ln['i0'], ln['i0']])
    if not span:
        return f"\"{an.get('say')}\" is not said in {an.get('line')}"
    if not anchor_kept(timeline, words, span):
        return None                                   # cut out of the clean video: dropped (check() says so)
    kept = [k for k in range(ln['i0'], ln['i1'] + 1) if word_kept(timeline, words[k])]
    return {'words': span, 't': round(word_span(timeline, words[span[0]])[0], 3),
            't_word_end': round(word_span(timeline, words[span[1]])[1], 3),
            't_end': round(word_span(timeline, words[kept[-1]])[1], 3)}


def check(pdir, quiet=False):
    """-> (plan with every anchor resolved, problems, notes)."""
    from .fixword import still
    again = still(pdir)                                  # EK-033: a text planned with a word he corrected since
    plan = load_json(pdir / 'polish.json')
    if not plan:
        die(f'no polish.json yet: python run.py polish {pdir.name}  (then Claude writes it)')
    timeline = load_json(pdir / 'timeline.json')
    words = load_json(pdir / 'transcript' / 'words.json') or []
    lines = {f"L{ln['n']}": ln for ln in load_json(pdir / 'transcript' / 'sentences.json') or []}
    moods = {it['mood'] for it in sound_catalog()}
    tracks = music_tracks()
    problems, notes = [], []
    if again:
        notes.append('EK-033: a word he corrected is right in the plan now too: ' + ', '.join(again))
    for key in ('zooms', 'sfx', 'text', 'effects', 'voice', 'graphics'):
        for k, it in enumerate(plan.get(key) or []):
            name = it.get('id') or f'{key}[{k}]'
            got = _anchor(it.get('anchor'), words, lines, timeline)
            if isinstance(got, str):
                problems.append(f'{name}: {got}')
            elif got is None:
                it['dropped'] = 'its words were cut out of the clean video'
                notes.append(f"{name}: \"{(it.get('anchor') or {}).get('say')}\" was cut out of the clean video: skipped "
                             f"(anchor it on words that stay)")
            else:
                it['at'] = got
    from .effects import DUR_RANGE, KINDS
    from .gestures import found, where_for
    effect_ids = set()
    hands = found(pdir) if plan.get('effects') else []
    for it in plan.get('effects') or []:
        name = it.get('id') or 'an effect'
        effect_ids.add(it.get('id'))
        if it.get('kind') not in KINDS:
            problems.append(f"{name}: kind must be one of {', '.join(KINDS)}")
        if it.get('where') is None and where_for(it, hands):      # 1.6.0: from your hands, as code saw them
            it['where'], m = where_for(it, hands)
            notes.append(f"{name}: \"where\" {it['where']} from your hands ({m['kind']} at {fmt_ts(m['peak'])})")
        w = it.get('where')
        if not (isinstance(w, (list, tuple)) and len(w) == 2 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in w)):
            problems.append(f'{name}: "where" must be [x, y], shares of the picture (0-1): the spot in the recording')
        if it.get('dur') is not None and not DUR_RANGE[0] <= float(it['dur']) <= DUR_RANGE[1]:
            problems.append(f'{name}: dur must be {DUR_RANGE[0]}-{DUR_RANGE[1]} s')
    for it in plan.get('voice') or []:
        name = it.get('id') or 'a voice change'
        if not isinstance(it.get('db'), (int, float)) or not VOICE_DB[0] <= it['db'] <= VOICE_DB[1]:
            problems.append(f'{name}: "db" must be a number from {VOICE_DB[0]} to {VOICE_DB[1]} (how much lower or louder)')
        if it.get('until') and it.get('at'):
            got = _anchor({'line': it['until'].get('line') or it['anchor'].get('line'), 'say': it['until'].get('say')},
                          words, lines, timeline)
            if isinstance(got, str):
                problems.append(f'{name}: "until" {got}')
            elif got:
                it['until_t'] = got['t_word_end']
    for it in plan.get('graphics') or []:                # 2.0.0: a topic tag stays until a place
        if it.get('until') and it.get('at') and isinstance(it['until'], dict):
            got = _anchor({'line': it['until'].get('line') or it['anchor'].get('line'), 'say': it['until'].get('say')},
                          words, lines, timeline)
            if isinstance(got, str):
                problems.append(f"{it.get('id', 'a graphic')}: \"until\" {got}")
            elif got:
                it['until_t'] = got['t_word_end']
    from .graphics import on as graphics_on
    if plan.get('graphics') and not graphics_on(pdir):
        notes.append(f"moving graphics are off for this video (\"graphics\": false): the {len(plan['graphics'])} in "
                     'polish.json are left out (take them out, or he turns them on again)')
    elif plan.get('graphics'):
        from .graphics import check as check_graphics
        total = float(Fraction(timeline['frames']) / rate(timeline['fps'])) if timeline.get('frames') else None
        from .whenwhere import Said                     # EK-032: a date or a place on screen is one he says
        more = check_graphics(plan, total, covered_fn(timeline) if timeline.get('fps') else None, Said(pdir)
                              if any(g.get('kind') in ('when', 'years') for g in plan['graphics'] if isinstance(g, dict)) else None)
        problems += more[0]
        notes += more[1]
    for it in plan.get('sfx') or []:
        if it.get('start') and it['start'] not in effect_ids:
            problems.append(f"{it.get('id', 'a sound')}: \"start\" names no effect ({it['start']})")
        if it.get('align') not in (None, 'start', 'peak'):
            problems.append(f"{it.get('id', 'a sound')}: \"align\" must be \"start\" (the sound starts exactly on its "
                            f"word) or \"peak\" (its loudest point just before the word: a whoosh, a riser); without it "
                            f"a sound starts on its word, at most {SFX_ONSET_LEAD} s early")
        if it.get('whole') not in (None, True, False):
            problems.append(f"{it.get('id', 'a sound')}: \"whole\" must be true or false")
        d = it.get('drop')                               # 2.0.0: "drop then hit"
        if d not in (None, False, True) and not (isinstance(d, (int, float)) and DROP_RANGE[0] <= d <= DROP_RANGE[1]):
            problems.append(f"{it.get('id', 'a sound')}: \"drop\" must be true ({DROP_S} s) or the seconds the music "
                            f"stops before the hit, {DROP_RANGE[0]}-{DROP_RANGE[1]}")
        elif d and it.get('whole'):
            problems.append(f"{it.get('id', 'a sound')}: a song played whole has no \"drop\" (that is for a reveal's hit)")
        if it.get('asked') not in (None, True, False):
            problems.append(f"{it.get('id', 'a sound')}: \"asked\" must be true (the owner asked for this sound) or false")
    hold = plan.get('hold_end')
    if hold is not None:
        if not isinstance(hold, dict) or not (hold.get('until') or hold.get('s')):
            problems.append('hold_end: {"until": "<a sound\'s id>"} (the last frame held until that sound ends) or '
                            '{"s": seconds}')
        elif hold.get('until') and hold['until'] not in {x.get('id') for x in plan.get('sfx') or []}:
            problems.append(f"hold_end: \"until\" names no sound ({hold['until']})")
        elif hold.get('s') is not None and not (isinstance(hold['s'], (int, float)) and 0.2 <= hold['s'] <= HOLD_MAX_S):
            problems.append(f'hold_end: "s" must be 0.2-{HOLD_MAX_S:.0f} seconds')
    for it in plan.get('sfx') or []:
        if it.get('mood') and it['mood'] not in moods and not it.get('dropped'):
            notes.append(f"{it.get('id', 'a sound')}: no sounds in the mood \"{it['mood']}\" (add some to "
                         f"{folder('sounds')}/{it['mood']}/): skipped")
    for it in plan.get('text') or []:
        if it.get('kind') not in TEXT_KINDS:
            problems.append(f"{it.get('id', 'a text')}: kind must be one of {', '.join(TEXT_KINDS)}")
        if not str(it.get('text', '')).strip():
            problems.append(f"{it.get('id', 'a text')}: no text")
        elif len(it['text']) > TEXT_MAX_CHARS:
            problems.append(f"{it.get('id')}: \"{it['text']}\" is longer than {TEXT_MAX_CHARS} letters (shorten it)")
    for k, s in enumerate(plan.get('sections') or []):
        for edge in ('from', 'to'):
            if s.get(edge) not in lines:
                problems.append(f"section {k + 1}: line {s.get(edge)} doesn't exist")
        if s.get('music') and s['music'] not in tracks:
            notes.append(f"section {s.get('name') or k + 1}: no music in the mood \"{s['music']}\" "
                         f"(add tracks to {folder('music')}/{s['music']}/): no music there")
    v2 = {it.get('plan') for it in timeline['tracks'].get('V2') or []}
    was_side = {it.get('plan') for it in timeline['tracks'].get('V2') or [] if it.get('side_by') == 'polish'}
    for p in plan.get('pip') or []:
        if p.get('plan') not in v2:
            notes.append(f"pip {p.get('plan')}: not on V2 (not placed): skipped")
        elif not small_by_polish(p, was_side):          # EK-019: B-roll is full screen
            notes.append(f"pip {p.get('plan')}: stays full screen (he asked for a box beside his face? \"asked\": true on it)")
    for tr in plan.get('transitions') or []:
        if (tr.get('at') or {}).get('line') not in lines:
            problems.append(f"transition at {(tr.get('at') or {}).get('line')}: that line doesn't exist")
    # 2.0.0: the sounds a minute, "drop then hit", the pace, the language of the words on screen
    cfg = settings()
    from . import gameviews
    if gameviews.on(timeline):                           # EK-028: his face large, the game closer, the tries
        more = gameviews.check(pdir, timeline, plan, lambda a: _anchor(a, words, lines, timeline))
        problems += more[0]
        notes += more[1]
    if plan.get('fun'):                                  # EK-040
        from . import fun
        more = fun.check(pdir, plan, timeline, lambda a: _anchor(a, words, lines, timeline), words)
        problems += more[0]
        notes += more[1]
    if plan.get('look_first'):                           # EK-041
        from .lookfirst import of_plan
        problems += of_plan(plan['look_first'], lambda a: _anchor(a, words, lines, timeline))[1]
    total = float(Fraction(timeline['frames']) / rate(timeline['fps'])) if timeline.get('frames') else 0.0
    more = sound_lines(plan, moods, total, gameviews.sounds_per_min(timeline, cfg, SOUNDS_PER_MIN))
    problems += more[0]
    notes += more[1]
    if total and timeline.get('fps') and not gameviews.on(timeline):      # (a game moves by itself)
        notes += still_notes(change_times(timeline, plan), total, float(cfg.get('still_note_s', STILL_NOTE_S) or 0))
    from .proofpages import over_a_page                 # EK-025
    notes += over_a_page(timeline, plan)
    from .screentext import check as check_text
    more = check_text(plan, pdir)
    problems += more[0]
    notes += more[1]
    if not quiet:
        for p in problems:
            print('   PROBLEM ' + p)
        for n in notes:
            print('   NOTE ' + n)
        if not problems:
            print(f'   polish.json is good. next: python run.py polish {pdir.name} --build')
    return plan, problems, notes


# ---------------------------------------------------------------- zooms

def max_zoom(timeline):
    s = settings().get('max_zoom')
    if s:
        return float(s)
    h = max((m.get('height') or 0) for m in timeline['media'].values() if m.get('kind') in (None, 'raw')) or 1080
    return 1.5 if h >= 2000 else 1.25 if h >= 1400 else 1.2


def face_centres(pdir, timeline):
    """{V1 index: (cx, cy)} the face's centre in each piece (YuNet on its middle frame), cached."""
    from .common import imread
    from .vision import faces
    cache_path = pdir / 'polish' / 'faces.json'
    cache = load_json(cache_path, {}) or {}
    out, work = {}, pdir / 'polish' / '.frames'
    for k, it in enumerate(timeline['tracks']['V1']):
        m = timeline['media'][it['media']]
        if m.get('side'):                               # EK-036: his camera was off there: the other recording, no face to centre
            out[k] = None
            continue
        t = round((it['src_in'] + it['src_out']) / 2, 2)
        key = f"{it['media']}@{t}"
        if key not in cache:
            work.mkdir(parents=True, exist_ok=True)
            jpg = work / 'f.jpg'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', m['path'], '-frames:v', '1',
                            '-vf', 'scale=640:-2', str(jpg)], capture_output=True)
            img = imread(jpg) if jpg.exists() else None
            f = faces(img) if img is not None else []
            cache[key] = [round(f[0][0], 3), round(f[0][1], 3)] if f else None
        out[k] = tuple(cache[key]) if cache[key] else None
    shutil.rmtree(work, ignore_errors=True)
    save_json(cache_path, cache)
    return out


def zoom_centre(face, scale):
    """The point the zoom centres on (shares of the frame), kept so the zoomed picture stays inside the frame."""
    cx, cy = face if face else (0.5, 0.42 + FACE_Y_LIFT)
    cy -= FACE_Y_LIFT
    half = 0.5 / scale
    lo, hi = np.ceil(half * 1e4) / 1e4, np.floor((1 - half) * 1e4) / 1e4      # rounded towards the inside
    return float(min(max(round(cx, 4), lo), hi)), float(min(max(round(cy, 4), lo), hi))


# 2.1.2 (the owner, 2026-12-23: "Try to keep my face on middle ... I tilted towards right, which doesn't look good. So
# you have to manage these things on your own, and also remember that from next time"): a recording is rarely framed
# exactly. A small zoom leaves room to move the picture, so the face sits in the middle.
CENTER_TOL = 0.015                       # this close to the middle (a share of the width) is the middle
CENTER_MAX = 1.25                        # the most this zoom goes in (before the jump zoom)
CENTER_SIDE = 0.17                       # further off than this for a whole recording: you sit at the side on purpose
CENTER_SAME = 0.02                       # two stretches of a piece this alike keep one position (no cut between them)


def center_need(cx):
    """The zoom that lets a face at cx (a share of the width) come to the middle of the picture, within CENTER_TOL."""
    off = abs(cx - 0.5)
    return 1.0 if off <= CENTER_TOL else 0.5 / (0.5 - off + CENTER_TOL)


def face_samples(pdir):
    """{recording file name: ([seconds], [(cx, cy)])}: your face as `read` saw it, 5 times a second ({} without it)."""
    out = {}
    for p in (load_json(Path(pdir) / 'read' / 'face-hands.json', {}) or {}).get('pieces') or []:
        name = str(p.get('key') or '').rsplit('|', 2)[0]
        for s in p.get('samples') or []:
            f = s.get('face')
            if f:
                out.setdefault(name, []).append((float(s['f']), (f[0] + f[2] / 2, f[1] + f[3] / 2)))
    return {k: ([t for t, _ in sorted(v)], [c for _, c in sorted(v)]) for k, v in out.items()}


def face_in(samples, path, a, b):
    """The face's usual place in seconds a-b of a recording: the median (cx, cy), or None (fewer than 2 looks)."""
    import bisect
    ts, cs = samples.get(Path(path).name) or ([], [])
    got = cs[bisect.bisect_left(ts, a):bisect.bisect_right(ts, b)]
    return (float(np.median([c[0] for c in got])), float(np.median([c[1] for c in got]))) if len(got) > 1 else None


def center_plan(timeline, centres, samples, split=True):
    """{V1 index: [(f0, f1, scale, (cx, cy))]}: how each piece is moved so your face is in the middle: one zoom for a
    whole recording (what most of it needs), more only where a stretch needs more. A piece changes its position only in
    the middle of a full-screen clip, where nobody sees it (split=False: one position a piece). A recording where you sit at
    the side on purpose is left out."""
    fps = rate(timeline['fps'])
    full = sorted((v['rec_f'], v['rec_f'] + v['len_f']) for v in timeline['tracks'].get('V2') or []
                  if v.get('layout', 'full') == 'full' and not v.get('ring')) if split else []
    seen, by_file = {}, {}
    for k, it in enumerate(timeline['tracks']['V1']):
        path = timeline['media'][it['media']]['path']
        a, b = it['rec_f'], it['rec_f'] + it['len_f']
        bits, x = [], a                                 # where your face shows in this piece
        for p, q in full:
            if q > x and p < b:
                if p > x:
                    bits.append([x, p])
                x = max(x, q)
        if x < b:
            bits.append([x, b])
        got = []                                        # [first frame, last, weight, face]
        for x, y in bits or [[a, b]]:
            s0 = float(it['src_in']) + float(Fraction(x - a) / fps)
            face = face_in(samples, path, s0, s0 + float(Fraction(y - x) / fps)) or centres.get(k)
            if not face:
                continue
            if got and abs(got[-1][3][0] - face[0]) < CENTER_SAME and abs(got[-1][3][1] - face[1]) < 2 * CENTER_SAME:
                w0, w1 = got[-1][2], y - x
                got[-1][3] = tuple((u * w0 + v * w1) / (w0 + w1) for u, v in zip(got[-1][3], face))
                got[-1][1], got[-1][2] = y, w0 + w1
            else:
                got.append([x, y, y - x, face])
        for g in got:
            by_file.setdefault(path, []).append((g[3][0], g[2]))
        for g, h in zip(got, got[1:]):                  # the change of position: in the middle of the clip between them
            g[1] = h[0] = (g[1] + h[0]) // 2
        if got:
            got[0][0], got[-1][1] = a, b
            seen[k] = got
    base = {}
    for path, faces in by_file.items():
        faces.sort()
        total, run, mid = sum(w for _, w in faces), 0, faces[-1][0]
        for cx, w in faces:
            run += w
            if run >= total / 2:
                mid = cx
                break
        if abs(mid - 0.5) > CENTER_SIDE:
            continue
        run = 0
        for need, w in sorted((center_need(cx), w) for cx, w in faces):
            run += w
            if run >= 0.85 * total:
                break
        base[path] = min(CENTER_MAX, need)
    out = {}
    for k, got in seen.items():
        b = base.get(timeline['media'][timeline['tracks']['V1'][k]['media']]['path'])
        if b:
            out[k] = [(x, y, round(max(b, min(CENTER_MAX, center_need(face[0]))), 3), face) for x, y, _, face in got]
    return out


def routine_zooms(pdir, timeline):
    """The zooms of an edit without polish: your face in the middle and the jump zoom, one zoom a piece. None when settings
    "center_face" is off, or polish laid its own (then those count)."""
    cfg = settings()
    if timeline.get('zooms') is not None or not cfg.get('center_face', True) or not cfg.get('jump_zoom_resolve', True) \
            or not timeline['tracks']['V1'] or timeline.get('gaming') or timeline.get('voice_only'):   # (a game; only a voice)
        return None
    centres = face_centres(Path(pdir), timeline)
    return plan_zooms(timeline, [], centres, {}, lambda a, b: 0.0,
                      centred=center_plan(timeline, centres, face_samples(pdir), split=False))


def center_tails(timeline, samples):
    """The same for the bits of the recording only the opening plays (timeline.cold_open_tails): each gets its zoom."""
    from .timeline import cold_open_parts, cold_open_tails
    co = timeline.get('cold_open')
    cfg = settings()
    scales = {}
    for z in timeline.get('zooms') or []:
        if z['kind'] == 'jump':
            it = next((i for i in timeline['tracks']['V1'] if i['rec_f'] <= z['f0'] < i['rec_f'] + i['len_f']), None)
            if it:
                scales.setdefault(timeline['media'][it['media']]['path'], []).append(z['scale'])
    jump = float(cfg.get('jump_zoom_scale', 1.08)) if cfg.get('jump_zoom', True) else 1.0
    for part, tail in zip(cold_open_parts(co), cold_open_tails(co)):
        before = next((z['scale'] for z in timeline.get('zooms') or [] if z['f0'] < int(part['f1']) <= z['f1']), 1.0)
        for p in tail:
            path = timeline['media'][p['media']]['path']
            face = face_in(samples, path, float(p['src_in']), float(p['src_out']))
            low = min(scales.get(path) or [1.0])        # the recording's own zoom, without the jump zoom
            if face:
                s = max(low, min(CENTER_MAX, center_need(face[0])))
                s = round(s * (jump if before < s * (1 + (jump - 1) / 2) else 1.0), 3)     # (a new take: another size)
                cx, cy = zoom_centre(face, s)
                p['zoom'] = {'scale': s, 'cx': cx, 'cy': cy, 'kind': 'jump', 'why': 'your face in the middle'}
                before = s


def plan_zooms(timeline, beats, centres, c, covered, jump_on=None, jump_scale=None, centred=None):
    """The zoom stretches [{f0, f1, scale, cx, cy, kind, why}] over the whole timeline (scale 1 is left out).
    beats: [(t_start, t_end_of_line, why)] from polish.json; covered(t0, t1) -> share hidden by full-screen B-roll.
    centred (2.1.2): center_plan's stretches: every zoom goes in from there, on the face of that stretch."""
    cfg = settings()
    fps = rate(timeline['fps'])
    v1 = timeline['tracks']['V1']
    jump_on = cfg.get('jump_zoom', True) if jump_on is None else jump_on
    jump_scale = float(cfg.get('jump_zoom_scale', 1.08)) if jump_scale is None else jump_scale
    top = max_zoom(timeline)
    base = min(top, max(1.08, float(_t(c, 'zoom', 'scale', default=PUNCH_DEFAULT))))
    centred = centred or {}
    frame_zoom = []                                      # per V1 piece: the routine (jump) zoom, and your face's place
    for k, it in enumerate(v1):
        s = jump_scale if jump_on and k % 2 == 1 else 1.0
        whole = [(it['rec_f'], it['rec_f'] + it['len_f'], 1.0, centres.get(k))]
        for x, y, own, face in centred.get(k) or whole:
            frame_zoom.append((x, y, round(min(top, s * own), 3), face, 'hides a jump cut' if s > 1.0 else
                               'your face in the middle'))
    punches = []
    n = 0
    for beat in sorted(beats, key=lambda b: b[0]):
        t0, t_end, why = beat[:3]
        k_beat = beat[3] if len(beat) > 3 else None     # which zoom of polish.json (the review studio's Z1, Z2 ...)
        t1 = min(max(t_end, t0 + PUNCH_MIN_S), t0 + PUNCH_MAX_S)
        if covered(t0, t1) > 0.8:                        # hidden under full-screen B-roll: no use
            continue
        f0 = int(round(Fraction(t0).limit_denominator(100000) * fps))
        f1 = int(round(Fraction(t1).limit_denominator(100000) * fps))
        if punches and f0 < punches[-1][1]:              # overlapping beats: the earlier one ends here
            punches[-1] = (punches[-1][0], f0, *punches[-1][2:])
            if punches[-1][1] - punches[-1][0] < int(float(fps) * PUNCH_MIN_S * 0.5):
                punches.pop()
        scale = round(min(top, base + PUNCH_VARY[n % len(PUNCH_VARY)]), 3)
        punches.append((f0, f1, scale, why, k_beat))
        n += 1
    out = []
    for a, b, s, face, why in frame_zoom:                # the routine zoom, cut where a punch-in takes over
        cuts = [(a, b)]
        for p0, p1, *_ in punches:
            nxt = []
            for x, y in cuts:
                if p1 <= x or p0 >= y:
                    nxt.append((x, y))
                    continue
                if x < p0:
                    nxt.append((x, p0))
                if p1 < y:
                    nxt.append((p1, y))
            cuts = nxt
        for x, y in cuts:
            if s > 1.0 and y > x:
                cx, cy = zoom_centre(face, s)
                out.append({'f0': x, 'f1': y, 'scale': s, 'cx': cx, 'cy': cy, 'kind': 'jump', 'why': why})
    for p0, p1, s, why, k_beat in punches:               # a punch-in may span a V1 cut: split it per piece
        for k, it in enumerate(v1):
            x, y = max(p0, it['rec_f']), min(p1, it['rec_f'] + it['len_f'])
            for p, q, own, face in (centred.get(k) or [(x, y, 1.0, centres.get(k))]) if y > x else []:
                u, v = max(x, p), min(y, q)
                if v > u:                                # as much closer than the picture around it as before
                    far = round(min(top, s * own), 3)
                    cx, cy = zoom_centre(face, far)
                    out.append({'f0': u, 'f1': v, 'scale': far, 'cx': cx, 'cy': cy, 'kind': 'punch', 'why': why,
                                **({'beat': k_beat} if k_beat is not None else {})})
    return sorted(out, key=lambda z: z['f0'])


def covered_fn(timeline):
    fps = rate(timeline['fps'])
    spans = [(float(Fraction(it['rec_f']) / fps), float(Fraction(it['rec_f'] + it['len_f']) / fps))
             for it in timeline['tracks'].get('V2') or [] if it.get('layout', 'full') == 'full']
    from .twoviews import hides_you                      # EK-029: where the other recording is seen
    spans += [(float(Fraction(a) / fps), float(Fraction(b) / fps)) for a, b in hides_you(timeline)]

    def covered(t0, t1):
        if t1 <= t0:
            return 0.0
        return sum(max(0.0, min(b, t1) - max(a, t0)) for a, b in spans) / (t1 - t0)
    return covered


# ---------------------------------------------------------------- text pop-ups and the logo (pictures on V3 / V4)

FONT_EXT = ('.ttf', '.otf')


_FONT_DIRS = []      # 1.0.0: the fonts/ folders of the brand being built (set by build), looked at first
_COLOURS = None      # 2.0.0: the video's colours (colours.palette: background, text, accent ...), set by build


def brand_font():
    """Your font for the pop-ups: settings.json "brand_font" (a file), else the first .ttf / .otf in the video's
    brand's fonts/ (1.0.0), then in the brand folder's own fonts/ (a Bold / Black / Heavy one first), else None
    (EditKaro's own fonts)."""
    s = settings().get('brand_font')
    if s:
        p = Path(s).expanduser()
        return p if p.is_file() else None
    for d in [*_FONT_DIRS, folder('brand') / 'fonts']:
        fonts = sorted(f for f in d.iterdir() if f.suffix.lower() in FONT_EXT) if d.is_dir() else []
        strong = [f for f in fonts if any(w in f.stem.lower() for w in ('extrabold', 'black', 'heavy', 'bold'))]
        if strong or fonts:
            return (strong or fonts)[0]
    return None


_COVER = {}


def font_covers(path, text):
    """True when the font draws every non-English letter of `text` itself (not the empty box of a missing letter)."""
    from PIL import Image, ImageDraw, ImageFont
    letters = {c for c in text if ord(c) > 127 and not c.isspace()}
    if not letters:
        return True
    try:
        f = ImageFont.truetype(str(path), 40)
    except OSError:
        return False

    def pic(ch):
        img = Image.new('L', (90, 70))
        ImageDraw.Draw(img).text((10, 5), ch, font=f, fill=255)
        return img.tobytes()
    missing = _COVER.setdefault((str(path), None), pic('\uffff'))
    return all(_COVER.setdefault((str(path), c), pic(c) != missing) for c in letters)


def font_for(text, size):
    """Your brand font (when it has the letters: Hindi text needs a font with Devanagari), else Montserrat, or
    Poppins for Devanagari."""
    from PIL import ImageFont
    mine = brand_font()
    if mine and font_covers(mine, text):
        try:
            return ImageFont.truetype(str(mine), size)
        except OSError:
            pass
    name = 'Poppins-ExtraBold.ttf' if has_devanagari(text) else 'Montserrat-ExtraBold.ttf'
    try:
        return ImageFont.truetype(str(ROOT / 'assets' / 'fonts' / name), size)
    except OSError:
        from .preview import _font
        return _font(size)


def text_png(path, text, W, H, side='left', kind='other', colours=None):
    """A see-through picture the size of the frame with a lower-third pop-up: bold words on a box with an accent
    bar, inside the safe area, in the video's colours (2.0.0: colours.palette; EditKaro's own are the white words,
    dark box and yellow bar of before). -> the box (x, y, w, h) in pixels."""
    from PIL import Image, ImageDraw
    from . import textdraw                              # 1.0.0: Hindi letters joined on Windows too
    from .colours import BOX_ALPHA, EDITKARO, to_rgb
    c = {r: to_rgb(v) for r, v in EDITKARO.items()}
    c.update({r: tuple(v) for r, v in (colours or _COLOURS or {}).items() if r in c and v})
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tall = H > W
    x_lo, x_hi = (int(W * V_SAFE_X[0]), int(W * V_SAFE_X[1])) if tall else (int(W * SAFE), int(W * (1 - SAFE)))
    size = max(24, int((W * 0.055) if tall else H * (0.052 if kind in ('film_title', 'number') else 0.045)))
    font = font_for(text, size)
    tw = textdraw.length(d, text, font)
    while tw > (x_hi - x_lo) * 0.9 - size and size > 18:
        size = int(size * 0.9)
        font = font_for(text, size)
        tw = textdraw.length(d, text, font)
    asc, desc = font.getmetrics()
    pad, bar = int(size * 0.45), max(4, int(size * 0.14))
    bw, bh = int(tw + 2 * pad + bar), int(asc + desc + 1.2 * pad)
    if tall:                                            # a vertical video: high up and centred, clear of the apps'
        x, y = (x_lo + x_hi - bw) // 2, int(H * V_TEXT_Y)  # buttons (right, bottom) and captions (lower middle)
    else:
        x = x_lo if side == 'left' else x_hi - bw
        y = int(H * (1 - SAFE * 1.6) - bh)
    d.rounded_rectangle([x, y, x + bw, y + bh], radius=int(size * 0.18), fill=c['background'][:3] + (BOX_ALPHA,))
    d.rectangle([x, y + int(bh * 0.18), x + bar, y + bh - int(bh * 0.18)], fill=c['accent'][:3] + (255,))
    textdraw.text(img, (x + bar + pad, y + (bh - asc - desc) / 2), text, font, c['text'][:3] + (255,))
    img.save(path)
    return x, y, bw, bh


def _plain_background(img):
    """The colour around a logo with no transparency, if its corners agree (ClipKaro's brandkit, MIT)."""
    a = np.asarray(img.convert('RGB')).astype(int)
    h, w = a.shape[:2]
    k = max(2, min(h, w) // 20)
    corners = np.concatenate([a[:k, :k].reshape(-1, 3), a[:k, -k:].reshape(-1, 3), a[-k:, :k].reshape(-1, 3),
                              a[-k:, -k:].reshape(-1, 3)])
    med = np.median(corners, axis=0)
    return tuple(int(v) for v in med) if np.abs(corners - med).max() < 24 else None


def logo_png(src, path, W, H, corner='bottom-right'):
    """The logo in a corner of a see-through frame-sized picture, 70 % visible (built into the picture). A logo whose
    own background fills its square (a channel picture, a photo) is made round (1.0.0, as ClipKaro 2.17; settings
    "logo_shape": "square" leaves it)."""
    from PIL import Image
    from .brand import fills_its_box, round_it, round_off
    lg = Image.open(src).convert('RGBA')
    a = np.asarray(lg).copy()
    if a[..., 3].min() == 255:                          # no transparency: a plain background is made see-through
        bg = _plain_background(lg)
        if bg is not None:
            near = np.abs(a[..., :3].astype(int) - np.array(bg)).max(axis=2) < 30
            a[near, 3] = 0
    if round_it() and fills_its_box(a):
        a = round_off(a)
    a[..., 3] = (a[..., 3].astype(float) * LOGO_ALPHA).astype(np.uint8)
    lg = Image.fromarray(a, 'RGBA')
    target_h = int(H * 0.09)
    lg = lg.resize((max(1, int(lg.width * target_h / lg.height)), target_h), Image.LANCZOS)
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    x = int(W * SAFE * 0.6) if 'left' in corner else W - lg.width - int(W * SAFE * 0.6)
    y = int(H * SAFE * 0.8) if 'top' in corner else H - lg.height - int(H * SAFE * 0.8)
    img.alpha_composite(lg, (x, y))
    img.save(path)
    return x, y, lg.width, lg.height


# ---------------------------------------------------------------- sound effects

def sfx_gain(item, mood):
    """The gain (dB) that puts a sound at its mood's loudness under the voice, its peak never above SFX_PEAK_MAX_DB."""
    if item.get('max_m') is None:                        # (not measurable: the old peak-based level)
        return round(GAIN.get(mood, -14) + item['norm_db'], 2)
    gain = VOICE_LUFS + SFX_REL.get(mood, SFX_REL_DEFAULT) - item['max_m']
    return round(min(gain, item['norm_db'] + SFX_PEAK_MAX_DB), 2)


def place_sfx(cues, catalog, quiet_parts=(), salt='', onset='moment', vary=False):
    """cues: [(t, mood, why, id[, file[, align[, whole]]])] -> [{t, start, mood, path, offset, length, gain_db, id,
    why}]. Where a sound goes (t is its word's start): a mood sound starts at most SFX_ONSET_LEAD before t (1.3.0,
    ClipKaro's timing; a sound that hits at once lands on the word, a slow one no longer starts seconds early); a
    whoosh, align 'peak' or onset 'peak' (the old timing) puts its loudest point SFX_LEAD before t, never inside the
    word; align 'start': it starts at t. At most SFX_MAX_S (whole: the whole sound, at most SFX_WHOLE_MAX); never two
    within SFX_MIN_GAP; the same file never twice in a row.
    vary (2.0.0, settings "vary_repeats"): a file's second, third ... use plays slightly faster or slower (higher or
    lower) and a little quieter ({'vary': {'rate', 'db'}}; 'length' is then the played length, 'src_length' the
    stretch of the file), so a sound heard again never sounds copied. A song played whole stays as it is."""
    out, last_file, used = [], None, {}
    for cue in sorted(cues, key=lambda c: c[0]):
        t, mood, why, cid = cue[:4]
        want = cue[4] if len(cue) > 4 else None         # a file you chose in the review studio
        align = cue[5] if len(cue) > 5 else None
        from_start = align == 'start'                    # 1.1.3: starts with an effect, not peaking on a word
        by_peak = align == 'peak' or mood == 'whoosh' or onset == 'peak'
        whole = len(cue) > 6 and bool(cue[6])            # 1.1.4: the whole sound (a song at the end)
        if any(a <= t <= b for a, b in quiet_parts):
            continue
        if out and t - out[-1]['t'] < SFX_MIN_GAP:
            continue
        pool = [it for it in catalog if it['mood'] == mood and (not want or Path(it['path']).name == want)]
        if not pool:
            continue
        pool.sort(key=lambda it: (used.get(it['path'], 0), it['path'] == last_file,
                                  hashlib.md5((salt + it['path'] + str(len(out))).encode()).hexdigest()))
        it = pool[0]
        used[it['path']] = used.get(it['path'], 0) + 1
        last_file = it['path']
        n_use = used[it['path']]
        var = ({'rate': VARY_RATE[(n_use - 2) % len(VARY_RATE)], 'db': VARY_DB[(n_use - 2) % len(VARY_DB)]}
               if vary and n_use >= 2 and not whole else None)
        r = var['rate'] if var else 1.0                  # played r times faster: its loudest point comes peak / r in
        offset = 0.0
        peak = it['peak'] / r
        start = t if from_start else t - SFX_LEAD - peak if by_peak else t - min(peak, SFX_ONSET_LEAD)
        if start < 0:                                    # the very start of the video: skip the sound's lead-in
            offset, start = -start * r, 0.0
        length = min(SFX_WHOLE_MAX if whole else SFX_MAX_S, (it['length'] - offset) / r)
        if length <= 0.05:
            continue
        gain = song_gain(it['path'], offset, length) if whole else None
        gain = sfx_gain(it, mood) if gain is None else gain
        out.append({'t': round(t, 3), 'start': round(start, 3), 'mood': mood, 'path': it['path'], 'offset': round(offset, 3),
                    'length': round(length, 3), 'gain_db': round(gain + (var['db'] if var else 0.0), 2), 'id': cid,
                    'why': why, **({'whole': True} if whole else {}),
                    **({'vary': var, 'src_length': round(length * r, 3)} if var else {})})
    return out


def hit_groups(cues, kinds):
    """2.0.0: the sounds as the ear counts them: [{key, t, ids, kind, whooshes}] in time order. A graphic's sounds are
    one (a button's two clicks are one moment); a song played whole is not a hit and is left out. kinds: {cue id:
    'broll' (a routine whoosh on a B-roll entry) | 'graphic' | 'asked' (the owner asked for it) | 'own' (Claude's)}."""
    groups = {}
    for c in cues:
        if len(c) > 6 and c[6]:
            continue
        kind = kinds.get(c[3], 'own')
        key = c[3].rsplit('-s', 1)[0] if kind == 'graphic' else c[3]
        g = groups.setdefault(key, {'key': key, 't': c[0], 'ids': [], 'kind': kind, 'whooshes': True})
        g['t'] = min(g['t'], c[0])
        g['ids'].append(c[3])
        g['whooshes'] = g['whooshes'] and c[1] == 'whoosh'
    return sorted(groups.values(), key=lambda g: g['t'])


def busiest(times, window=SOUND_WINDOW_S):
    """(how many, from, to): the minute with the most of these moments in it."""
    times = sorted(times)
    best = (0, 0.0, window)
    j = 0
    for i, a in enumerate(times):
        while times[j] < a - window + 1e-9:
            j += 1
        if i - j + 1 > best[0]:
            best = (i - j + 1, max(0.0, times[i] - window), times[i])
    return best


def thin_sounds(cues, kinds, total, per_min=SOUNDS_PER_MIN, busy=SOUNDS_BUSY):
    """2.0.0: the cap on sounds a minute. While the video has more than per_min a minute on average, or a minute
    holds more than `busy`, the routine sounds go first: a whoosh on a B-roll entry, then a graphic's entry whoosh
    (each from the most crowded spot). A sound Claude chose, one the owner asked for and a button's click are never
    left out here (polish --check speaks about those). -> (cues kept, ids left out)."""
    if not per_min or per_min <= 0 or not total:
        return list(cues), []
    groups = hit_groups(cues, kinds)
    allowed = max(2, int(round(per_min * total / 60.0)))
    order = {'broll': 0, 'graphic': 1}
    out = set()

    def droppable(g):
        return g['kind'] == 'broll' or (g['kind'] == 'graphic' and g['whooshes'])
    while True:
        live = [g for g in groups if g['key'] not in out]
        n_busy, a, b = busiest([g['t'] for g in live])
        if len(live) <= allowed and n_busy <= busy:
            break
        pool = [g for g in live if droppable(g) and (len(live) > allowed or a - 1e-9 <= g['t'] <= b + 1e-9)]
        if not pool:
            break
        times = sorted(g['t'] for g in live)

        def crowd(g):
            k = times.index(g['t'])
            near = [abs(g['t'] - times[x]) for x in (k - 1, k + 1) if 0 <= x < len(times)]
            return min(near) if near else 1e9
        out.add(min(pool, key=lambda g: (order[g['kind']], crowd(g), g['t']))['key'])
    gone = {i for g in groups if g['key'] in out for i in g['ids']}
    return [c for c in cues if c[3] not in gone], sorted(gone)


def over_sounds(placed, kinds):
    """2.1.0: the routine whooshes (a B-roll entry's, a graphic's) that would start while another sound still plays:
    left out (the sound track holds one sound at a time; in Resolve the whoosh would cut the other one short)."""
    out = []
    for q in sorted(placed, key=lambda x: x['start']):
        if kinds.get(q['id']) in ('broll', 'graphic') and q['mood'] == 'whoosh' and any(
                p is not q and p not in out and p['start'] <= q['start'] < p['start'] + p['length'] - 1e-3
                for p in placed):
            out.append(q)
    return out


def drop_windows(placed):
    """2.0.0, "drop then hit": [(from, to, id)]: the music stops from `drop` seconds before each such sound starts."""
    out = []
    for c in placed:
        d = c.get('drop')
        if d:
            out.append((max(0.0, c['start'] - d), c['start'], c['id']))
    return out


def apply_drops(bed_wav, windows):
    """The music bed silent in each window (a 40 ms fade out, back with the hit in 10 ms), written into bed.wav so
    Resolve gets it too. -> {id: True when music was playing there, False when there was none to stop}."""
    import soundfile as sf
    x, sr = sf.read(str(bed_wav), always_2d=True, dtype='float32')
    had = {}
    nf, nb = max(1, int(DROP_FADE_S * sr)), max(1, int(DROP_BACK_S * sr))
    for a, b, cid in windows:
        i0, i1 = int(a * sr), min(int(b * sr), len(x))
        if i1 <= i0:
            had[cid] = False
            continue
        before = x[max(0, i0 - int(0.5 * sr)):i1]
        had[cid] = float(np.sqrt(np.mean(before ** 2))) > 10 ** (-60 / 20)
        k = np.arange(i1 - i0)                           # only the window and the music's way back are touched
        x[i0:i1] *= np.cos(np.clip(k / nf, 0, 1) * np.pi / 2).astype(np.float32)[:, None]
        e = min(len(x), i1 + nb)
        x[i1:e] *= (np.arange(e - i1, dtype=np.float32) / nb)[:, None]
    sf.write(str(bed_wav), x, sr, subtype='PCM_16')
    return had


def integrated(path, offset=0.0, length=None):
    """A sound's integrated loudness (EBU R128) in LUFS, over offset..offset+length; None when it can't be measured."""
    import re
    cmd = ['ffmpeg', '-hide_banner', '-nostats', '-ss', f'{offset:.3f}'] + (['-t', f'{length:.3f}'] if length else []) + \
          ['-i', str(path), '-af', 'aresample=48000,ebur128=framelog=quiet', '-f', 'null', '-']
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    got = re.findall(r'I:\s+(-?\d+(?:\.\d+)?) LUFS', r.stderr)
    return float(got[-1]) if got and float(got[-1]) > -70 else None


def song_gain(path, offset=0.0, length=None):
    """1.1.5: the gain (dB) of a song played whole ("whole": true, a meme ending): its loudness SONG_REL under the
    voice, as a song is heard on its own (the owner, seventh look: at an effect's level it was "not audible"); its
    peaks are held by a limiter in write_sfx. None when it can't be measured (then it gets an effect's level)."""
    lufs = integrated(path, offset, length)
    return None if lufs is None else round(VOICE_LUFS + SONG_REL - lufs, 2)


def write_sfx(cue, out_wav, speech=()):
    """One sound, trimmed, at its level, faded out, and SFX_DUCK_DB lower wherever it overlaps a word (speech: clean
    seconds of [(a, b)] words): the file A3 points at, so the level and the ducking travel to Resolve."""
    import soundfile as sf
    # a song played whole: its level and a limiter in ffmpeg (a louder song would clip at a plain gain; 1.1.5)
    song = ['-af', f"volume={cue['gain_db']:.2f}dB,alimiter=limit={10 ** (SONG_PEAK_DB / 20):.4f}:attack=5:release=60:"
            "level=disabled"] if cue.get('whole') else []
    # 2.0.0: a sound used again, played a little faster or slower (its pitch with it), so it never sounds copied
    speed = (cue.get('vary') or {}).get('rate')
    varied = ['-af', f'aresample={SR},asetrate={int(round(SR * speed))},aresample={SR}'] if speed and not song else []
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f"{cue['offset']:.3f}", '-t',
                        f"{cue.get('src_length', cue['length']):.3f}", '-i', cue['path'], *song, *varied, '-ac', '2',
                        '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.float32)
    x = x[:len(x) // 2 * 2].reshape(-1, 2)
    if not song:
        x = (x * (10 ** (cue['gain_db'] / 20))).astype(np.float32)
    n = len(x)
    if varied:
        cue['length'] = round(n / SR, 3)                 # the file as played: what the timeline points at
    env = np.ones(n, np.float32)
    ramp = int(0.03 * SR)
    low = 10 ** (-SFX_DUCK_MOOD.get(cue.get('mood'), SFX_DUCK_DB) / 20)
    for a, b in speech:                                  # duck under the words it overlaps, with 30 ms ramps
        i0, i1 = int((a - cue['start']) * SR), int((b - cue['start']) * SR)
        if i1 <= 0 or i0 >= n:
            continue
        lo, hi = max(0, i0 - ramp), min(n, i1 + ramp)
        seg = np.full(hi - lo, low, np.float32)
        k = np.arange(hi - lo) + lo
        seg = np.where(k < i0, 1 - (1 - low) * (k - (i0 - ramp)) / ramp, seg)
        seg = np.where(k > i1, low + (1 - low) * (k - i1) / ramp, seg)
        env[lo:hi] = np.minimum(env[lo:hi], np.clip(seg, low, 1))
    fade = int(min(0.25, cue['length'] / 3) * SR)
    if fade > 1:
        env[-fade:] *= np.cos(np.linspace(0, np.pi / 2, fade, dtype=np.float32))
    sf.write(str(out_wav), x * env[:, None], SR, subtype='PCM_16')
    return out_wav


# ---------------------------------------------------------------- music

def music_spans(sections, rows_by_line, total):
    """sections -> [(t0, t1, mood)] in clean seconds (mood None = no music)."""
    out = []
    for s in sections:
        a, b = rows_by_line.get(s.get('from')), rows_by_line.get(s.get('to'))
        if a is None or b is None:
            continue
        out.append([a[0], b[1], s.get('music')])
    out.sort()
    for k in range(len(out) - 1):                        # sections meet: the music runs to the next one's start
        out[k][1] = out[k + 1][0]
    if out:
        out[-1][1] = min(max(out[-1][1], total), total)
    return [tuple(x) for x in out if x[1] > x[0]]


def bed_lufs(c):
    below = _t(c, 'music', 'below_voice_db')
    if below is None:
        return BED_LUFS_DEFAULT
    return float(min(-18.0, max(-30.0, -14.0 + float(below) + 6.0)))   # ducking takes about 6 dB more under speech


def build_bed(spans, voice_wav, out_wav, total, lufs, salt=''):
    """The music bed for the whole video: tracks of each section's mood (never one twice), crossfaded between
    sections, at `lufs`, ducked under the voice (sidechain), faded in and out. None when there's no music."""
    tracks = music_tracks()
    used, pieces = set(), []
    for t0, t1, mood in spans:
        if not mood or mood not in tracks:
            continue
        pool = sorted(tracks[mood], key=lambda p: (str(p) in used, hashlib.md5((salt + str(p)).encode()).hexdigest()))
        need, at = t1 - t0, t0
        for p in pool:
            if need <= 0.5:
                break
            dur = float(probe(str(p)).get('duration') or 0)
            if dur < 5:
                continue
            take = min(dur, need + (MUSIC_XFADE if at + need < total - 0.1 else 0))
            pieces.append((at, str(p), take))
            used.add(str(p))
            at += take - MUSIC_XFADE
            need = t1 - at
    if not pieces:
        return None
    inputs, chains, labels = ['-i', str(voice_wav)], [], []
    for k, (at, p, take) in enumerate(pieces, 1):
        inputs += ['-i', p]
        d = int(round(at * 1000))
        chains.append(f'[{k}:a]atrim=0:{take:.3f},asetpts=PTS-STARTPTS,aresample={SR},aformat=channel_layouts=stereo,'
                      f'loudnorm=I={lufs}:TP=-6:LRA=11,aresample={SR},afade=t=in:d={MUSIC_XFADE if at > 0 else 0.8},'
                      f'afade=t=out:st={max(0.0, take - MUSIC_XFADE):.3f}:d={MUSIC_XFADE},adelay={d}|{d},'
                      # 2.0.0: the times counted from the samples: without it the silence adelay puts first was lost
                      # on the way to the file, so music that starts later (a second section, the outro) played from
                      # 0:00 and the bed came out shorter than the video
                      f'asetpts=N/SR/TB[m{k}]')
        labels.append(f'[m{k}]')
    chains.append(''.join(labels) + f'amix=inputs={len(labels)}:normalize=0:duration=longest,'
                  f'apad=whole_dur={total:.3f},atrim=0:{total:.3f}[mus]')
    chains.append(f'[0:a]aresample={SR},aformat=channel_layouts=stereo,apad=whole_dur={total:.3f},atrim=0:{total:.3f}[key]')
    chains.append(f'[mus]asplit[m1][dry];[m1][key]sidechaincompress={DUCK}[duck];'
                  f'[duck]afade=t=out:st={max(0.0, total - 1.2):.3f}:d=1.2[out]')
    dry_wav = Path(out_wav).with_name('dry.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(chains),
                    '-map', '[out]', '-c:a', 'pcm_s16le', '-ar', str(SR), str(out_wav),
                    # (stereo like the bed: asplit gives both copies one format, so a mono copy made the bed mono)
                    '-map', '[dry]', '-c:a', 'pcm_s16le', '-ar', str(SR), str(dry_wav)], capture_output=True, check=True)
    duck = ducking_db(out_wav, dry_wav, voice_wav)
    dry_wav.unlink(missing_ok=True)
    return out_wav, pieces, duck


def ducking_db(wet_wav, dry_wav, voice_wav, hop_s=0.05):
    """How much quieter the music is under the voice than it would be without ducking (dB), where the voice is loud
    and music plays. None when they never meet."""
    import soundfile as sf
    wet, sr = sf.read(str(wet_wav), always_2d=True)
    dry, _ = sf.read(str(dry_wav), always_2d=True)
    voice, _ = sf.read(str(voice_wav), always_2d=True)
    hop = int(sr * hop_s)
    n = min(len(wet), len(dry), len(voice)) // hop
    if n < 2:
        return None
    db = lambda a: 10 * np.log10(np.mean(a[:n * hop].mean(axis=1).reshape(n, hop) ** 2, axis=1) + 1e-12)
    v, w, d = db(voice), db(wet), db(dry)
    talk = (v >= np.percentile(v, 95) - 15) & (d > -60)
    if talk.sum() < 4:
        return None
    lin = lambda x: 10 * np.log10(np.mean(10 ** (x / 10)))
    return round(float(lin(d[talk]) - lin(w[talk])), 1)


# ---------------------------------------------------------------- still-picture motion (Ken Burns)

def kenburns(src, out, W, H, dur, fps, zoom_in=True, focus=(0.5, 0.45), per_s=KB_ZOOM_PER_S, codec_args=None):
    """A still picture as a short clip with a slow zoom towards `focus` (enlarged first, so it doesn't shake),
    over a blurred copy of itself when its shape isn't the frame's."""
    n = max(1, int(round(dur * float(fps))))
    z1 = 1.0 + per_s * dur
    za, zb = (1.0, z1) if zoom_in else (z1, 1.0)
    fx, fy = focus
    big_w, big_h = W * 3, H * 3
    zexpr = f'{za}+({zb}-{za})*on/{max(1, n - 1)}'
    vf = (f"split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=20:2[bg];"
          f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,"
          f"scale={big_w}:{big_h},zoompan=z='{zexpr}':x='(iw-iw/zoom)*{fx}':y='(ih-ih/zoom)*{fy}':d={n}:"
          f"s={W}x{H}:fps={fps.numerator}/{fps.denominator},format=yuv422p")
    args = codec_args or ['-c:v', 'dnxhd', '-profile:v', 'dnxhr_sq', '-pix_fmt', 'yuv422p']
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', str(src), '-vf', vf, '-frames:v', str(n),
                    *args, str(out)], capture_output=True, check=True)
    return out


def speech_spans(words, timeline, join=0.15):
    """When words are being said in the clean video: [(a, b)], gaps under `join` seconds closed."""
    out = []
    for w in words:
        a, b = word_span(timeline, w)
        if a is None:
            continue
        if out and a - out[-1][1] < join:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [tuple(x) for x in out]


# ---------------------------------------------------------------- the build

def _title_parts(s):
    """'Ramayan (1987) · Adipurush (2023)' -> [('ramayan', 1987), ('adipurush', 2023)]: each title's words, its year."""
    out = []
    for part in re.split(r'\s*[·|/]\s*|\s+-\s+', str(s or '')):
        m = re.search(r'\((\d{4})', part)
        year = int(m.group(1)) if m else None
        words = re.sub(r'\(.*?\)', ' ', part).lower()
        words = ' '.join(re.sub(r'[^0-9a-z]+', ' ', words).split())
        if words:
            out.append((words, year))
    return out


def _same_title(a, b):
    """One title's words inside the other's ('the conclusion' in 'baahubali 2 the
    conclusion'); when both have a year, the same year (Baahubali (2015) is not Baahubali 2 (2017))."""
    (wa, ya), (wb, yb) = a, b
    if ya and yb and ya != yb:
        return False
    return f' {wa} ' in f' {wb} ' or f' {wb} ' in f' {wa} '


def title_footage(text, t0, v2, items, fps, total):
    """1.1.0 (the owner's review): where a film or show title belongs: (start, end) of the B-roll showing that film
    near the title's words (clips of it back to back count as one), or None when none is on screen there (then the
    title would sit over his face: it is left out). v2: the V2 items; items: the plan's items by id."""
    want = _title_parts(text)
    if not want:
        return None
    runs = []
    for it in sorted(v2, key=lambda x: x['rec_f']):
        p = items.get(it.get('plan')) or {}
        names = _title_parts(p.get('show')) + _title_parts((p.get('subject') or {}).get('title'))
        if (p.get('subject') or {}).get('year'):
            names = [(w, y or p['subject']['year']) for w, y in names]
        a = float(Fraction(it['rec_f']) / fps)
        b = float(Fraction(it['rec_f'] + it['len_f']) / fps)
        if not any(_same_title(w, n) for w in want for n in names):
            continue
        if runs and a - runs[-1][1] <= 0.25:
            runs[-1][1] = b
        else:
            runs.append([a, b])
    near = [r for r in runs if r[1] > t0 - TITLE_LOOK_BEFORE and r[0] < t0 + TITLE_LOOK_AFTER]
    if not near:
        return None
    a, b = min(near, key=lambda r: abs(r[0] - t0))
    return (max(0.0, a), min(b, total))


def opening_label(pdir, timeline):
    """The opening's label ("COMING UP": teaser.py) drawn with the logo laid on V4 and the video's colours."""
    from .teaser import lay_label
    logo = next((timeline['media'][x['media']]['path'] for x in timeline['tracks'].get('V4') or []
                 if x.get('kind') == 'logo'), None)
    return lay_label(pdir, timeline, logo, _COLOURS)


def build(pdir, quiet=False):
    from .export import CODECS
    from .render import write_voice
    plan, problems, notes = check(pdir, quiet=True)
    if problems:
        die('polish.json has problems:\n' + '\n'.join('   ' + p for p in problems) +
            f'\n(fix them, then python run.py polish {pdir.name} --check)')
    cfg = settings()
    timeline = load_json(pdir / 'timeline.json')
    c, niche = card(pdir)
    fps = rate(timeline['fps'])
    W, H = timeline['width'], timeline['height']
    total = float(Fraction(timeline['frames']) / fps)
    pol = pdir / 'polish'
    for sub in ('sfx', 'music', 'motion'):
        shutil.rmtree(pol / sub, ignore_errors=True)
        (pol / sub).mkdir(parents=True)
    (pol / 'overlays').mkdir(parents=True, exist_ok=True)  # EK-020: kept: a text's name says what it shows, and an
                                                            # older timeline in Resolve still plays the one it had
    (pol / 'effects').mkdir(parents=True, exist_ok=True)   # 2.1.0 (vision 009): kept, each effect drawn again only
                                                            # when it changed; one no longer in the plan removed (3b)
    # start from Phase 3's timeline: take out what an earlier build added
    from . import gameviews
    gameviews.clear(timeline)
    for tr in ('V3', 'V4', 'V5', 'V6', 'A2', 'A3'):
        timeline['tracks'][tr] = []
    timeline.pop('voice_levels', None)
    timeline['media'] = {k: m for k, m in timeline['media'].items() if not m.get('polish')}
    timeline['markers'] = [m for m in timeline['markers'] if m.get('by') != 'polish']
    was_side = {it.get('plan') for it in timeline['tracks'].get('V2') or [] if it.get('side_by') == 'polish'}
    for it in timeline['tracks'].get('V2') or []:
        if it.get('still_media'):
            it['media'] = it.pop('still_media')
        if it.get('layout') not in ('corner', 'ring'):  # (a corner or ring picture's box comes from the B-roll plan)
            it.pop('box', None)
        if it.get('layout') == 'side' and it.get('side_by') == 'polish':
            it['layout'], it['side_by'] = 'full', None
    timeline.pop('outro', None)
    timeline.pop('hold', None)
    timeline.pop('stops', None)
    timeline.pop('transitions', None)
    report = []
    # 1.0.0: the video's brand (one of ClipKaro's brand folders, or the one brand in the folder): logo, outro, fonts
    from .brand import choose
    from .colours import palette
    global _FONT_DIRS, _COLOURS
    bk, brand_note = choose(pdir)
    _FONT_DIRS = list(bk['fonts']) if bk else []
    if brand_note:
        report.append(brand_note)
    _COLOURS = palette(pdir, bk)                          # 2.0.0: the brand's colours (or the video's, or EditKaro's)
    mine = sorted({w for w in _COLOURS['from'].values() if w != 'EditKaro'})
    if mine:
        report.append(f"colours: {', '.join(mine)} (python run.py colours {pdir.name})")
    report.extend(f'! colours: {w}' for w in _COLOURS['warnings'])
    words, rows = _lines(pdir, timeline)
    rows_by_line = {f"L{ln['n']}": (a, b) for ln, ws, a, b in rows}

    def frame(t):
        return int(round(Fraction(t).limit_denominator(100000) * fps))

    def add_media(mid, path, kind, **more):
        timeline['media'][mid] = {'path': str(path), 'kind': kind, 'polish': True, 'edit_copy': None, **more}

    gaming = gameviews.on(timeline)
    from . import voiceonly                             # EK-032: only his voice: the pictures are the video
    voice_only = voiceonly.on(timeline)
    from . import twoviews                              # EK-029: the views once more, with the reader's marks
    twoviews.again(pdir, timeline)
    centres = gameviews.centres(timeline) if gaming else {} if voice_only else face_centres(pdir, timeline)
    v2s = sorted(timeline['tracks'].get('V2') or [], key=lambda x: x['rec_f'])
    # 0. side pictures (a box beside your face): first, so a punch-in beside one is not taken for hidden
    for p in plan.get('pip') or []:
        it = next((x for x in v2s if x.get('plan') == p.get('plan')), None)
        if not it or not small_by_polish(p, was_side):  # EK-019: full screen, unless he asked for a box
            continue
        piece = next((q for q in timeline['tracks']['V1'] if q['rec_f'] <= it['rec_f'] < q['rec_f'] + q['len_f']), None)
        face = centres.get(timeline['tracks']['V1'].index(piece)) if piece else None
        right = not face or face[0] < 0.5
        it['layout'], it['side_by'] = 'side', 'polish'
        it['box'] = {'scale': PIP_SCALE, 'cx': round(1 - SAFE - PIP_SCALE / 2 if right else SAFE + PIP_SCALE / 2, 4),
                     'cy': round(0.5 - 0.05, 4)}
    # 0b. a vertical video: a landscape B-roll clip as a full-width band in the half away from your face (your face
    # stays on screen; settings "vertical_broll": "full" keeps the whole frame, blurred around the clip)
    if H > W and cfg.get('vertical_broll', 'band') == 'band' and not voice_only:
        n_band = 0
        for it in v2s:
            if it.get('layout', 'full') != 'full':
                continue
            m = timeline['media'][it['media']]
            mw, mh = m.get('width'), m.get('height')
            if not (mw and mh) and m.get('kind') == 'still':
                try:
                    from PIL import Image
                    mw, mh = Image.open(m['path']).size
                except OSError:
                    mw = mh = None
            if not (mw and mh) or mw <= mh:
                continue
            piece = next((q for q in timeline['tracks']['V1'] if q['rec_f'] <= it['rec_f'] < q['rec_f'] + q['len_f']), None)
            face = centres.get(timeline['tracks']['V1'].index(piece)) if piece else None
            bh = W * mh / mw / H                         # the band's height, as a share of the frame's
            top = V_SAFE_Y[1] - bh if (face is None or face[1] < 0.5) else V_SAFE_Y[0]
            it['layout'], it['side_by'] = 'side', 'polish'
            it['box'] = {'scale': 1.0, 'cx': 0.5, 'cy': round(top + bh / 2, 4), 'band': True, 'h': round(bh, 4)}
            n_band += 1
        if n_band:
            report.append(f'vertical video: {n_band} landscape B-roll clip(s) as a band away from your face')
    # 1. zooms
    beats = [(z['at']['t'], z['at']['t_end'], z.get('why', ''), k) for k, z in enumerate(plan.get('zooms') or []) if z.get('at')]
    middle, looks = {}, {}
    if cfg.get('center_face', True) and not gaming and not voice_only:      # 2.1.2: your face in the middle
        looks = face_samples(pdir)
        middle = center_plan(timeline, centres, looks)
    timeline['zooms'] = [] if gaming or voice_only else plan_zooms(timeline, beats, centres, c, covered_fn(timeline), centred=middle)
    if middle:
        center_tails(timeline, looks)
        moved = [s for parts in middle.values() for _, _, s, _ in parts if s > 1.0]
        report.append(f"your face in the middle: {len(moved)} stretch(es) moved, by a zoom of {max(moved):.0%} at most "
                      '(settings "center_face": false leaves the picture as recorded)' if moved else
                      'your face is in the middle already: nothing moved')
    if gaming:
        gameviews.lay(pdir, plan, timeline, add_media, report)
    elif voice_only:
        report.append('only a voice: no zooms, nothing about your face' + (f" ({len(beats)} zoom(s) in polish.json left out)" if beats else ''))
    else:
        report.append(f"zooms: {sum(1 for b in beats)} punch-in(s) asked, at {max((z['scale'] for z in timeline['zooms'] if z['kind'] == 'punch'), default=0):.0%} "
                      f"at most (limit {max_zoom(timeline):.0%} for this footage); jump cuts {'zoomed' if cfg.get('jump_zoom', True) else 'plain'}")
    # 2. text pop-ups on V3
    text_len = float(_t(c, 'text_popups', 'length_s', default=TEXT_LEN_DEFAULT))
    follow = cfg.get('titles_follow_footage', True)
    plan_items = {i['id']: i for i in (load_json(pdir / 'plan.json', {}) or {}).get('items', [])}
    spans = []
    for it in (x for x in plan.get('text') or [] if x.get('at')):
        t0 = it['at']['t']
        if follow and it.get('kind') == 'film_title':     # 1.1.0: with its footage only, never over your face
            got = title_footage(it['text'], t0, v2s, plan_items, fps, total)
            if not got:
                report.append(f"text {it.get('id')} \"{it['text']}\": none of its footage is on screen there: left out")
                continue
            if got[1] - got[0] < TITLE_MIN_S:
                report.append(f"text {it.get('id')} \"{it['text']}\": its footage is a {got[1] - got[0]:.1f} s flash, too "
                              'quick to read: left out')
                continue
            spans.append((got[0], got[1], it, True))
        else:
            spans.append((t0, t0 + max(TEXT_MIN_S, min(6.0, text_len)), it, False))
    spans.sort(key=lambda s: s[0])
    texts = []
    for k, (t0, t1, it, fixed) in enumerate(spans):
        nxt = spans[k + 1][0] if k + 1 < len(spans) else total
        t1 = min(t1, nxt - 0.1, total)
        if t1 - t0 < (TITLE_MIN_S if fixed else TEXT_QUICK_S):   # films named in a row may swap titles each second
            report.append(f"text {it.get('id')}: no room before the next one: skipped")
            continue
        texts.append((t0, t1, it))
    for k, (t0, t1, it) in enumerate(texts):
        piece = next((p for p in timeline['tracks']['V1'] if p['rec_f'] <= frame(t0) < p['rec_f'] + p['len_f']), None)
        face = centres.get(timeline['tracks']['V1'].index(piece)) if piece else None
        side = 'right' if face and face[0] < 0.42 and face[1] > 0.55 else 'left'
        side = twoviews.side_of_text(timeline, frame(t0), side)
        png = pol / 'overlays' / f"{it.get('id') or f'T{k + 1:02d}'}.png"
        text_png(png, it['text'].strip(), W, H, side, it.get('kind', 'other'))
        mid = f"txt-{png.stem}"
        add_media(mid, name_by_content(png), 'still')   # EK-020: T01-1a2b3c4d.png: other words, another file
        timeline['tracks']['V3'].append({'media': mid, 'src_in': 0.0, 'src_out': round(t1 - t0, 3), 'rec_f': frame(t0),
                                         'len_f': frame(t1) - frame(t0), 'kind': 'text', 'id': it.get('id'),
                                         'text': it['text'], 'label': f"{it.get('id')} {it['text']}"[:60],
                                         'font': Path(getattr(font_for(it['text'].strip(), 40), 'path', '') or 'default').name})
    # 3. the logo on V4
    brand = plan.get('brand') or {}
    logo_src = bk['logo'] if bk else None
    if bk and not logo_src and brand.get('logo', True) and cfg.get('logo', True):
        report.append(f"! the brand \"{bk['name']}\" has no logo yet: put logo.png in {bk['folder']}")
    if brand.get('logo', True) and cfg.get('logo', True) and logo_src:
        png = pol / 'overlays' / 'logo.png'
        logo_png(logo_src, png, W, H, cfg.get('logo_corner', 'bottom-right'))
        add_media('logo', name_by_content(png), 'still')
        timeline['tracks']['V4'].append({'media': 'logo', 'src_in': 0.0, 'src_out': round(total, 3), 'rec_f': 0,
                                         'len_f': timeline['frames'], 'kind': 'logo', 'label': 'logo'})
        report.append(f"logo: {logo_src} (brand {bk['name']})")
    if opening_label(pdir, timeline):                   # the teaser's label again, now with the logo and your colours
        report.append(f"the opening: \"{timeline['cold_open']['look']['label']}\" at the top left until the TV break")
    from .hearagain import lines as heard_twice
    from .teaser import lay_words, words_lines          # EK-052: his words over a stream's opening, where a viewer would not catch them
    report += words_lines(lay_words(pdir, timeline)) + heard_twice(pdir, timeline)
    # 3b. 1.1.3: effects on V5 (an animation over the picture, where your hands are), your voice turned down
    from . import effects as fx
    from .export import v1_pieces
    starts = {}
    pieces = v1_pieces(timeline)
    for it in (x for x in plan.get('effects') or [] if x.get('at')):
        t0 = it['at']['t']
        dur = float(it.get('dur') or fx.DUR_DEFAULT)
        f0 = frame(t0)
        piece = next((q for q in pieces if q['rec_f'] <= f0 < q['rec_f'] + q['len_f']), None)
        if t0 + dur > total:
            dur = total - t0
        if dur < fx.DUR_RANGE[0]:
            report.append(f"effect {it.get('id')}: too close to the end: left out")
            continue
        at = fx.on_screen(it['where'], (piece or {}).get('zoom'))
        size = float((piece or {}).get('zoom', {}).get('scale', 1.0)) if (piece or {}).get('zoom') else 1.0
        eid = str(it.get('id') or f"E{len(timeline['tracks']['V5']) + 1:02d}")
        got = fx.render(it['kind'], pol / 'effects' / eid, W, H, fps, at, dur, size)
        mid = f'fx-{eid}'
        add_media(mid, got['mov'], 'video', fps=f'{fps.numerator}/{fps.denominator}', duration=round(dur, 3), width=W,
                  height=H, frames_pattern=got['pattern'], frames_first=got['first'], frames_last=got['last'])
        timeline['tracks']['V5'].append({'media': mid, 'src_in': 0.0, 'src_out': round(got['frames'] / float(fps), 6),
                                         'rec_f': f0, 'len_f': got['frames'], 'kind': 'effect', 'id': eid,
                                         'label': f"{eid} {it['kind']}"})
        starts[eid] = t0
        report.append(f"effect {eid}: {it['kind']} at {fmt_ts(t0)}, {dur:.1f} s, from {at[0]:.2f}, {at[1]:.2f} of the screen"
                      + (' (kept from the last build)' if got.get('cached') else ''))
    for old in (pol / 'effects').iterdir():             # 2.1.0: an effect taken out of the plan: its pictures go
        if (old.name if old.is_dir() else old.stem) not in starts:
            shutil.rmtree(old, ignore_errors=True) if old.is_dir() else old.unlink(missing_ok=True)
    # 3c. 2.0.0: moving graphics on V6 (a subscribe button, a title card, a name tag ...), their sounds for step 4
    from .graphics import lay
    graphic_cues = lay(pdir, plan, timeline, centres, _COLOURS, bk, add_media, frame, total, report, quiet)
    from . import fun                                   # EK-040: memes, stickers, jokes, stops: V6, timeline['stops'], A3
    by_line = {f"L{ln['n']}": ln for ln in load_json(pdir / 'transcript' / 'sentences.json') or []}
    fun_sounds = fun.lay(pdir, plan, timeline, lambda a: _anchor(a, words, by_line, timeline), add_media, frame, report, words)
    from . import lookfirst                             # EK-041: what he should look at before he uploads (never left out)
    if told := lookfirst.of_plan(plan.get('look_first'), lambda a: _anchor(a, words, by_line, timeline))[0]:
        timeline['look_first'] = (timeline.get('look_first') or []) + told
    levels = []
    for it in (x for x in plan.get('voice') or [] if x.get('at')):
        t0, t1 = it['at']['t'], min(total, float(it.get('until_t') or total))
        if t1 - t0 > 0.1:
            levels.append({'f0': frame(t0), 'f1': frame(t1), 'db': float(it['db']), 'id': it.get('id')})
            report.append(f"voice {it.get('id') or ''}: {float(it['db']):+.0f} dB from {fmt_ts(t0)} to {fmt_ts(t1)}")
    if levels:
        timeline['voice_levels'] = levels
    # 4. sound effects on A3
    catalog = sound_catalog()
    cues = [(starts[it['start']], it.get('mood'), it.get('why', ''), it.get('id') or f'S{k + 1:02d}', it.get('file'), 'start',
             it.get('whole'))
            if it.get('start') in starts else
            (it['at']['t'], it.get('mood'), it.get('why', ''), it.get('id') or f'S{k + 1:02d}', it.get('file'),
             it.get('align') if it.get('align') in ('start', 'peak') else None, it.get('whole'))
            for k, it in enumerate(plan.get('sfx') or []) if it.get('at') and (not it.get('start') or it['start'] in starts)]
    kinds = {(it.get('id') or f'S{k + 1:02d}'): ('asked' if it.get('asked') else 'own')
             for k, it in enumerate(plan.get('sfx') or [])}
    kinds.update({cue[3]: 'graphic' for cue in graphic_cues})
    cues += graphic_cues
    share = float(_t(c, 'sfx', 'on_broll_entry', default=0) or 0)
    if share > 0 and any(it['mood'] == 'whoosh' for it in catalog):
        step = 1.0 / share
        for k, it in enumerate(v2s):
            if (int(k / step) != int((k + 1) / step) or share >= 1) and f"W{k + 1:02d}" not in (plan.get('skip') or []):
                cues.append((float(Fraction(it['rec_f']) / fps), 'whoosh', 'B-roll entry', f"W{k + 1:02d}"))
                kinds[f"W{k + 1:02d}"] = 'broll'
    # 2.0.0: the cap on sounds a minute (routine whooshes go first), before placing: a whoosh left out can't push a
    # sound Claude chose away (two sounds never come within 0.5 s)
    n_cues = len(cues)
    have = {it['mood'] for it in catalog}
    cues, thinned = thin_sounds([q for q in cues if q[1] in have], kinds, total,
                                gameviews.sounds_per_min(timeline, cfg, SOUNDS_PER_MIN))
    placed = place_sfx(cues, catalog, salt=pdir.name, onset=cfg.get('sound_onset', 'moment'),
                       vary=bool(cfg.get('vary_repeats', True)))
    # 2.0.0, "drop then hit": the music stops just before the hit; a routine sound in that gap goes
    drop_of = {(it.get('id') or f'S{k + 1:02d}'): (DROP_S if it['drop'] is True else float(it['drop']))
               for k, it in enumerate(plan.get('sfx') or []) if it.get('drop') and it.get('at')}
    for cue in placed:
        if cue['id'] in drop_of:
            cue['drop'] = drop_of[cue['id']]
        if gaming:
            cue['gain_db'] = round(cue['gain_db'] - gameviews.SOUND_LOWER_DB, 2)      # (the game has its own sound)
    windows = drop_windows(placed)
    in_gap = [q for q in placed if kinds.get(q['id']) in ('broll', 'graphic') and q['mood'] == 'whoosh' and
              any(q['start'] < b and q['start'] + q['length'] > a and q['id'] != cid for a, b, cid in windows)]
    placed = [q for q in placed if q not in in_gap]
    over = over_sounds(placed, kinds)                   # 2.1.0: never a whoosh over another sound
    placed = [q for q in placed if q not in over]
    for a, b, cid in windows:
        hit = [q['id'] for q in placed if q['id'] != cid and q['start'] < b and q['start'] + q['length'] > a]
        if hit:
            report.append(f"! drop then hit {cid}: {', '.join(hit)} play(s) in the gap before it (the gap should be quiet)")
    placed = sorted(placed + fun_sounds, key=lambda q: q['start'])      # (chosen one by one: no cap thins them)
    speech = speech_spans(words, timeline)
    low = [(Fraction(v['f0']) / fps, Fraction(v['f1']) / fps) for v in levels if v['db'] <= VOICE_DUCK_FREE]
    speech = [(a, b) for a, b in speech if not any(x <= (a + b) / 2 <= y for x, y in low)]   # 1.1.3: voice turned down
    from .graphics import in_hook
    no_hook = {str(g.get('id')) for g in plan.get('graphics') or [] if not in_hook(g)}  # 2.1.0: its sounds too
    no_hook |= {q['id'] for q in fun_sounds}
    for k, cue in enumerate(placed, 1):
        wav = write_sfx(cue, pol / 'sfx' / f"{cue['id']}.wav", speech)
        mid = f"sfx-{cue['id']}"
        add_media(mid, wav, 'audio', duration=cue['length'])
        timeline['tracks']['A3'].append({'media': mid, 'src_in': 0.0, 'src_out': cue['length'], 'rec_f': frame(cue['start']),
                                         'len_f': max(1, frame(cue['start'] + cue['length']) - frame(cue['start'])),
                                         'id': cue['id'], 'mood': cue['mood'],
                                         'label': f"{cue['id']} {cue['mood']}" + (', drop' if cue.get('drop') else ''),
                                         'source': Path(cue['path']).name,
                                         **({'drop': cue['drop']} if cue.get('drop') else {}),
                                         **({'vary': cue['vary']} if cue.get('vary') else {}),
                                         **({'hook': False} if str(cue['id']).rsplit('-s', 1)[0] in no_hook else {})})
    skipped = n_cues + len(fun_sounds) - len(placed) - len(thinned) - len(in_gap) - len(over)
    varied = sum(1 for q in placed if q.get('vary'))
    report.append(f"sound effects: {len(placed)} on A3" + (f' ({skipped} skipped: no sound of that mood, or too close)' if skipped else '')
                  + f" (sounds from {folder('sounds')})")
    if thinned or in_gap or over:
        why = ([f"to keep about {float(cfg.get('sounds_per_min', SOUNDS_PER_MIN)):g} a minute"] if thinned else []) + \
              (['to keep the gap before a drop quiet'] if in_gap else []) + \
              (['so none starts over another sound'] if over else [])
        report.append(f"sounds a minute: {len(thinned) + len(in_gap) + len(over)} routine whoosh(es) left out "
                      + ' and '.join(why) + f" ({', '.join(thinned + [q['id'] for q in in_gap + over])})")
    if varied:
        report.append(f'sounds heard again: {varied} played a little higher or lower and quieter, so none sounds copied')
    # 5. the music bed on A2
    spans = music_spans(plan.get('sections') or [], rows_by_line, total)
    if any(m for _, _, m in spans):
        voice = write_voice(timeline, pol / 'music' / 'voice.wav')
        got = build_bed(spans, voice, pol / 'music' / 'bed.wav', total, bed_lufs(c), salt=pdir.name)
        voice.unlink(missing_ok=True)
        if got:
            bed, pieces, duck = got
            had = apply_drops(bed, windows) if windows else {}   # 2.0.0: the music stops before a drop's hit
            for a, b, cid in windows:
                report.append(f"drop then hit {cid}: the music stops {b - a:.2f} s before it, at {fmt_ts(a)}" if had.get(cid)
                              else f"drop then hit {cid}: no music plays there, so only the hit (and your own pause)")
            add_media('bed', bed, 'audio', duration=total)
            whole = {'media': 'bed', 'src_in': 0.0, 'src_out': round(total, 3), 'rec_f': 0,
                     'len_f': timeline['frames'], 'kind': 'music_bed', 'label': 'music (ducked)',
                     'tracks': [Path(p).name for _, p, _ in pieces], 'duck_db': duck}
            timeline['tracks']['A2'] = sorted(timeline['tracks']['A2'] + fun.around(whole, timeline), key=lambda x: x['rec_f'])      # (EK-041: a moment's music in its place)
            report.append(f"music: {len(pieces)} track(s) at {bed_lufs(c):.0f} LUFS, "
                          + (f'{duck:.0f} dB lower under your voice' if duck is not None else 'ducked under your voice')
                          + ': ' + ', '.join(Path(p).name for _, p, _ in pieces))
        else:
            report.append('music: the sections ask for music, but the music folder has none of those moods')
    else:
        report.append('music: none (no section asks for it)')
    if windows and not timeline['tracks']['A2']:
        report += [f'drop then hit {cid}: no music in this video, so only the hit (and your own pause)'
                   for _, _, cid in windows]
    # 6. still pictures moving (only when the card's channels do it, or settings say so)
    want_kb = cfg.get('still_motion', 'auto')
    kb_on = (float(_t(c, 'still_motion', 'moving_share', default=0) or 0) >= 0.3) if want_kb == 'auto' else bool(want_kb)
    if voice_only:                                      # EK-032: nearly the whole video: always moving, its own way
        voiceonly.motion(pdir, timeline, v2s, add_media, fps, report)
    elif kb_on:
        per_s = float(_t(c, 'still_motion', 'zoom_per_s', default=KB_ZOOM_PER_S) or KB_ZOOM_PER_S)
        codec = CODECS.get(cfg.get('edit_copy_codec', 'dnxhr_sq'), CODECS['dnxhr_sq'])[0]
        n_kb = 0
        for k, it in enumerate(v2s):
            m = timeline['media'].get(it['media']) or {}
            if m.get('kind') != 'still' or it.get('layout') == 'ring':     # (1.1.1: a ring's photos stay still)
                continue
            dur = float(Fraction(it['len_f']) / fps)
            out = pol / 'motion' / f"{it.get('plan') or k}-kb.mov"
            kenburns(m['path'], out, W, H, dur + 0.5, fps, zoom_in=(n_kb % 2 == 0), per_s=per_s, codec_args=codec)
            mid = f"kb-{it.get('plan') or k}"
            add_media(mid, out, 'asset', fps=f'{fps.numerator}/{fps.denominator}', duration=round(dur + 0.5, 3), width=W, height=H)
            it['still_media'], it['media'] = it['media'], mid
            it['src_in'], it['src_out'] = 0.0, round(dur, 3)
            n_kb += 1
        report.append(f'still pictures: {n_kb} moving slowly ({per_s:.0%} a second)')
    # 8. transitions (a dip to black between big sections): in the preview; a green marker for Resolve
    timeline['transitions'] = []
    for tr in plan.get('transitions') or []:
        at = rows_by_line.get((tr.get('at') or {}).get('line'))
        if not at or tr.get('kind') != 'dip_to_black':
            continue
        t = at[0] if (tr.get('at') or {}).get('edge', 'start') == 'start' else at[1]
        timeline['transitions'].append({'t': round(t, 3), 'kind': 'dip_to_black', 'dur': DIP_S})
        timeline['markers'].append({'at': round(t, 3), 'frame': frame(t), 'color': 'green', 'name': 'dip to black',
                                    'note': f'Do this by hand: a Dip to Color (black) transition, {DIP_S:.1f} s, at this cut '
                                            '(the preview has it; a transition does not travel in the timeline file)',
                                    'by': 'polish', 'kind': 'transition', 'dur': DIP_S})
    # 8b. 1.1.4: the last frame held (a freeze) until a sound at the end has played
    hold = plan.get('hold_end') or {}
    if hold:
        end_f = timeline['frames']
        want = 0
        if hold.get('until'):
            a3 = next((x for x in timeline['tracks']['A3'] if x.get('id') == hold['until']), None)
            want = a3['rec_f'] + a3['len_f'] - end_f if a3 else 0
            if not a3:
                report.append(f"hold_end: the sound {hold['until']} isn't in the edit: nothing held")
        elif hold.get('s'):
            want = frame(float(hold['s']))
        want = min(want, frame(HOLD_MAX_S))
        if want >= frame(0.2):
            from .bgblur import attach                  # 1.1.5: held from the blurred copy when the blur is on
            attach(pdir, timeline)
            mp4 = hold_clip(timeline, pol / 'hold', want)   # 2.1.0: its own folder, kept while unchanged
            add_media('hold', mp4, 'hold', fps=f'{fps.numerator}/{fps.denominator}', duration=round(want / float(fps), 6),
                      width=W, height=H)
            timeline['hold'] = {'media': 'hold', 'src_in': 0.0, 'src_out': round(want / float(fps), 6), 'len_f': want}
            report.append(f"the last frame held {want / float(fps):.1f} s"
                          + (f" (until {hold['until']} has played)" if hold.get('until') else ''))
    if not timeline.get('hold'):
        shutil.rmtree(pol / 'hold', ignore_errors=True)
    # 9. the outro
    outro = bk['outro'] if bk else None
    if brand.get('outro', True) and cfg.get('outro', True) and outro:
        info = probe(str(outro))
        dur = float(info.get('duration') or 0)
        add_media('outro', outro, 'outro', fps=info.get('avg_frame_rate'), duration=dur, width=info.get('width'),
                  height=info.get('height'))
        timeline['outro'] = {'media': 'outro', 'src_in': 0.0, 'src_out': round(dur, 3), 'len_f': frame(dur)}
        report.append(f'outro: {outro.name}, {dur:.1f} s' + (f' (longer than {OUTRO_MAX_S:.0f} s: end screens need 5-20 s)'
                                                            if dur > OUTRO_MAX_S else ''))
    by_frame = {}
    for m in sorted(timeline['markers'], key=lambda m: (m['frame'], m.get('by') == 'polish')):
        f = m['frame']
        while f in by_frame:
            f += 1
        m['frame'] = f
        by_frame[f] = m
    timeline['markers'] = sorted(by_frame.values(), key=lambda m: m['frame'])
    # 2.0.0: the pace, measured again on what was laid (a punch-in under a clip is left out, a title follows its clip)
    notes = [n for n in notes if 'with nothing new on screen' not in n] + \
        ([] if gaming else still_notes(change_times(timeline), total, float(cfg.get('still_note_s', STILL_NOTE_S) or 0)))
    timeline['polish'] = {'built': datetime.datetime.now().isoformat(timespec='seconds'), 'report': report + notes,
                          'sig': polish_sig(timeline)}
    save_json(pdir / 'timeline.json', timeline)
    style_check(pdir, timeline, quiet=True)
    if not quiet:
        print('-> polish built:')
        for ln in report + notes:
            print('   ' + ln)
        print(f"   {len(timeline['tracks']['V3'])} text pop-up(s) on V3, {len(timeline['tracks']['V5'])} {'picture(s) of you' if gaming else 'effect(s)'} on V5, "
              f"{len({x['id'] for x in timeline['tracks']['V6']})} graphic(s) on V6, "
              f"{len(timeline['tracks']['A3'])} sound(s) on A3, "
              f"{'music on A2' if timeline['tracks']['A2'] else 'no music'}; style-check.txt written")
        from .firstboard import has_sketch
        print(f'next: python run.py storyboard {pdir.name} --first  (the storyboard before B-roll: his yes before any '
              'search)' if has_sketch(timeline) else
              f'next: python run.py storyboard {pdir.name}  (the stills, before Resolve), then export and resolve'
              if settings().get('storyboard', True) else
              f'next: python run.py export {pdir.name}  and  python run.py resolve {pdir.name}  (render: only when the '
              'owner asks to save the video)')
    return timeline


def hold_clip(timeline, folder, n_frames):
    """1.1.4: the video's last frame as it shows on screen (its piece's zoom), held n_frames: a short silent clip
    (folder/hold.mp4) that goes after the last frame like the outro. -> its path. 2.1.0 (vision 009): kept from the
    last build when the same frame is held as long (folder/hold.json), unless settings "rebuild_all" is true."""
    import json
    from PIL import Image
    from .common import rebuild_all
    from .export import v1_pieces
    fps = rate(timeline['fps'])
    W, H = int(timeline['width']), int(timeline['height'])
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    from .voiceonly import last_picture                 # (EK-032: only a voice: the last picture, not the dark recording)
    last = last_picture(timeline) or [p for p in v1_pieces(timeline) if not p.get('outro') and not p.get('hold')][-1]
    m = timeline['media'][last['media']]
    t = max(float(last['src_in']), float(last['src_out']) - 1.5 / float(fps))
    png = folder / 'hold.png'
    out = folder / 'hold.mp4'
    src = m['path']
    if m.get('blur_copy'):                              # 1.1.5: the background blurred (`blur`): the held frame too
        from .bgblur import blur_time
        got = blur_time(m, t, t)
        if got:
            src, t = m['blur_copy'], got[0]
    st = Path(src).stat() if Path(src).is_file() else None
    z = last.get('zoom')
    sig = hashlib.md5(json.dumps([str(src), st.st_size if st else 0, int(st.st_mtime) if st else 0, round(t, 4),
                                  z, W, H, str(timeline['fps']), int(n_frames)], sort_keys=True, default=str)
                      .encode()).hexdigest()[:16]
    old = load_json(folder / 'hold.json', {}) or {}
    if not rebuild_all() and old.get('sig') == sig and out.is_file():
        return out
    if m.get('kind') in ('still', 'asset'):             # (EK-032: a picture or a clip of another shape: as it shows)
        from .storyboard import _fit, _grab
        img = Image.open(src).convert('RGB') if m['kind'] == 'still' else _grab(src, t, W)
        _fit(img or Image.new('RGB', (W, H)), W, H).save(png)
    else:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', src, '-frames:v', '1',
                        '-vf', f'scale={W}:{H}', str(png)], check=True)
    if z and float(z['scale']) > 1.0:                  # as Resolve shows it: (cx, cy) in the middle, s times bigger
        img = Image.open(png).convert('RGB')
        cw, ch = W / float(z['scale']), H / float(z['scale'])
        x0 = min(max(0.0, float(z['cx']) * W - cw / 2), W - cw)
        y0 = min(max(0.0, float(z['cy']) * H - ch / 2), H - ch)
        img.crop((int(round(x0)), int(round(y0)), int(round(x0 + cw)), int(round(y0 + ch)))).resize((W, H), Image.LANCZOS).save(png)
    from . import card                                  # EK-016: the picture opened once, not for every frame (the same
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', f'{fps.numerator}/{fps.denominator}', '-i', str(png),
                    '-vf', 'format=yuv420p,loop=loop=-1:size=1', '-frames:v', str(int(n_frames)),      # frames, bit for bit)
                    *card.x264_or_card('polish-video', H, 16, ('-tune', 'stillimage', '-pix_fmt', 'yuv420p')),
                    '-r', f'{fps.numerator}/{fps.denominator}', str(out)], check=True)
    save_json(folder / 'hold.json', {'sig': sig})
    return out


def polish_sig(timeline):
    """A fingerprint of everything the polish laid (and the B-roll it sits on): the preview is up to date when it was
    made from the same one."""
    import json
    keep = {'zooms': timeline.get('zooms'), 'outro': timeline.get('outro'), 'transitions': timeline.get('transitions'),
            'tracks': {k: timeline['tracks'].get(k) for k in ('V1', 'V2', 'V3', 'V4', 'A2', 'A3')}}   # (V5, V6 below)
    if timeline.get('hold'):                            # 1.1.4 (only when used: old sigs stay)
        keep['hold'] = timeline['hold']
    if timeline.get('stops'):                           # EK-040
        keep['stops'] = timeline['stops']
    for k in ('V5', 'V6', 'voice_levels'):              # 1.1.3, 2.0.0 (only when used: old sigs stay)
        if timeline['tracks'].get(k) if k[0] == 'V' else timeline.get(k):
            keep[k] = timeline['tracks'][k] if k[0] == 'V' else timeline[k]
    if timeline.get('cold_open'):                       # the preview shows it too (only when chosen: old sigs stay)
        keep['cold_open'] = timeline['cold_open']
    named = [Path(p).name for k in ('V3', 'V4', 'V5', 'V6') for it in timeline['tracks'].get(k) or []   # EK-020: a
             for p in [(timeline['media'].get(it.get('media')) or {}).get('path')] if named_by_content(p)]   # graphic
    if named:                                           # with other words, at the same time under the same id
        keep['files'] = named
    return hashlib.md5(json.dumps(keep, sort_keys=True, default=str).encode()).hexdigest()[:16]


# ---------------------------------------------------------------- the style check

def measure(timeline, plan_items=None):
    """The edit's numbers, measured the way Phase 2 measured the channels."""
    fps = rate(timeline['fps'])
    total = float(Fraction(timeline['frames']) / fps) or 1.0
    mins = total / 60
    full = sorted((float(Fraction(it['rec_f']) / fps), float(Fraction(it['rec_f'] + it['len_f']) / fps))
                  for it in timeline['tracks'].get('V2') or [] if it.get('layout', 'full') == 'full')
    covered, last = 0.0, 0.0
    face_runs, run_start = [], 0.0
    for a, b in full:
        a = max(a, last)
        if b > a:
            covered += b - a
            face_runs.append((run_start, a))
            run_start, last = b, b
    face_runs.append((run_start, total))
    keep = [(it['at'], it['at'] + float(it.get('dur') or 0)) for it in (plan_items or [])
            if it.get('type') == 'keep_face' and 'at' in it and not it.get('dropped')]
    cuts = {it['rec_f'] for it in timeline['tracks']['V1'][1:]}
    for it in timeline['tracks'].get('V2') or []:
        cuts |= {it['rec_f'], it['rec_f'] + it['len_f']}
    punches = [z for z in timeline.get('zooms') or [] if z['kind'] == 'punch']
    punch_starts = sorted({z['f0'] for z in punches if not any(p['f1'] == z['f0'] and p['kind'] == 'punch' for p in punches)})
    cuts |= set(punch_starts)
    longest = max(face_runs, key=lambda r: r[1] - r[0]) if face_runs else (0, 0)
    gifs = sum(1 for m in timeline['markers'] if m.get('by') == 'broll' and m['color'] == 'blue')
    named = [it for it in (plan_items or []) if it.get('priority') == 1 and it.get('type') == 'broll' and not it.get('dropped')]
    shown = {it.get('plan') for it in timeline['tracks'].get('V2') or []}
    return {'face_share': (total - covered) / total, 'shot_length_s': total / max(1, len(cuts) + 1),
            'longest_face': longest, 'punch_ins_per_min': len(punch_starts) / mins,
            'sfx_per_min': len(timeline['tracks'].get('A3') or []) / mins,
            'text_per_min': len(timeline['tracks'].get('V3') or []) / mins, 'gifs_per_min': gifs / mins,
            'named_shown': (sum(1 for it in named if it['id'] in shown), len(named)), 'music': bool(timeline['tracks'].get('A2')),
            'keep_face_s': sum(b - a for a, b in keep), 'minutes': mins}


def _targets(c):
    """Every {target, range, videos} on the card."""
    out = []
    for v in (c or {}).values():
        if isinstance(v, dict) and 'target' in v:
            out.append(v)
        elif isinstance(v, dict):
            out += _targets(v)
    return out


def style_check(pdir, timeline=None, quiet=False):
    timeline = timeline or load_json(pdir / 'timeline.json')
    plan = load_json(pdir / 'plan.json', {}) or {}
    c, niche = card(pdir)
    m = measure(timeline, plan.get('items'))
    rows = []

    most = max([x.get('videos') or 0 for x in _targets(c)] or [0])

    def row(name, value, shown, key, fmt, advice):
        t = _t(c, *key)
        rng = None
        v = c
        for k in key:
            v = (v or {}).get(k) if isinstance(v, dict) else None
        if isinstance(v, dict):
            rng = v.get('range')
        if t is None:
            rows.append(f'  -      {name:<20} {shown:<14} (not on the card)')
            return
        n = v.get('videos') if isinstance(v, dict) else None
        if n and most and n < most / 2:                 # as the card itself: too few videos to go by
            rows.append(f'  -      {name:<20} {shown:<14} (measured on {n} of {most} videos only: not checked)')
            return
        ok = rng is None or rng[0] - 1e-9 <= value <= rng[1] + 1e-9
        tgt = fmt(t) + (f' ({fmt(rng[0])}-{fmt(rng[1])})' if rng else '')
        rows.append(f"  {'ok' if ok else 'check':<6} {name:<20} {shown:<14} target {tgt}" + ('' if ok else f'  -> {advice}'))

    lf = m['longest_face']
    row('face on screen', m['face_share'], f"{m['face_share']:.0%}", ('face_share',), lambda x: f'{x:.0%}',
        f"{'more B-roll' if m['face_share'] > 0.5 else 'more of your face'}; longest face stretch "
        f"{fmt_ts(lf[0])}-{fmt_ts(lf[1])} ({lf[1] - lf[0]:.0f} s)")
    row('picture changes', m['shot_length_s'], f"every {m['shot_length_s']:.1f} s", ('shot_length_s',), lambda x: f'{x:.1f} s',
        'more cuts, B-roll or punch-ins' if m['shot_length_s'] > 2.5 else 'fewer changes')
    row('punch-ins', m['punch_ins_per_min'], f"{m['punch_ins_per_min']:.1f} a minute", ('zoom', 'punch_ins_per_min'),
        lambda x: f'{x:.1f}', 'more or fewer beats in polish.json')
    row('text pop-ups', m['text_per_min'], f"{m['text_per_min']:.1f} a minute", ('text_popups', 'per_min'), lambda x: f'{x:.1f}',
        'a pop-up for each film or name said')
    row('sound effects', m['sfx_per_min'], f"{m['sfx_per_min']:.1f} a minute", ('sfx', 'per_min'), lambda x: f'{x:.1f}',
        'fewer sounds' if m['sfx_per_min'] > 1 else 'more sounds on jokes and reveals')
    row('memes and GIF slots', m['gifs_per_min'], f"{m['gifs_per_min']:.1f} a minute", ('memes', 'per_min'), lambda x: f'{x:.1f}',
        'fewer GIF slots' if m['gifs_per_min'] > 0 else 'GIF slots on jokes')
    a, b = m['named_shown']
    if b:
        row('named things shown', a / b, f'{a} of {b}', ('named_thing', 'shown_share'), lambda x: f'{x:.0%}',
            'the rest are purple markers (todo.md)')
    if m['keep_face_s']:
        rows.append(f"  note   keep-face stretches  {m['keep_face_s']:.0f} s you chose (not counted against the face target)")
    rows.append(f"  info   music                {'on A2 (ducked)' if m['music'] else 'none'}   (the card: under "
                f"{_t(c, 'music', 'under_speech', default=0):.0%} of the speech)")
    head = f"STYLE CHECK  {pdir.name}  against the {niche} card" + (' (confirmed)' if (load_json(ROOT / 'styles' / niche / 'style.json') or {}).get('confirmed') else '')
    text = '\n'.join([head] + rows + ['', 'Suggestions only: the edit is never changed by this check.']) + '\n'
    (pdir / 'style-check.txt').write_text(text, encoding='utf-8')
    if not quiet:
        print(text, end='')
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--check', action='store_true', help='check polish.json')
    ap.add_argument('--build', action='store_true', help='lay the polish on the timeline')
    ap.add_argument('--style', action='store_true', help='the style check only')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.check:
        check(pdir)
    elif a.build:
        build(pdir)
    elif a.style:
        style_check(pdir)
    else:
        make_input(pdir)


if __name__ == '__main__':
    main()
