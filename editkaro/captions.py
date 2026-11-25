"""Captions (0.8.0): the words of the edit as subtitles, always as .srt, and burned into the picture when asked.

    clean.srt                 next to clean.mp4 (the plain cut's times)
    preview.srt               next to preview.mp4 (with the cold open first, when there is one)
    resolve/captions.srt      for DaVinci Resolve (File > Import > Subtitle), the Resolve timeline's times

Upload the .srt with the video on YouTube (Subtitles > Upload file): viewers can switch it on or off, and YouTube
reads it for search. Burned-in captions (`render --captions`, or settings "burn_captions") are part of the picture:
for vertical videos (they play muted), not usually for long landscape videos.

The words are written as they were heard (Hinglish in Roman letters by the Hinglish speech model; Devanagari stays
Devanagari) unless settings "captions_script" is "roman" (Devanagari words written in Roman letters, roughly).
"""
from pathlib import Path

from .common import fmt_ts, has_devanagari, load_json, roman, settings

MAX_LINE = 42             # characters a line (the common subtitle limit)
MAX_LINES = 2
MAX_S = 6.0               # a cue is at most 6 s on screen ...
MIN_S = 1.0               # ... and at least 1 s (it stays longer, up to the next one)
GAP_S = 0.6               # a pause this long starts a new cue
END_PUNCT = '.?!।'
COMMA_SHARE = 0.45        # a cue this full may end at a comma (a natural place to break)


def _text(w, script):
    t = str(w['w']).strip()
    return roman(t) if script == 'roman' and has_devanagari(t) else t


def kept_words(timeline, words):
    """[(clean start, clean end, word dict)] of every word the cut keeps, in order."""
    from .broll import clean_at, word_kept
    out = []
    for w in words:
        if word_kept(timeline, w):
            a, b = clean_at(timeline, w['s']), clean_at(timeline, w['e'])
            if a is not None and b is not None and b > a:
                out.append((a, b, w))
    return out


def cues(timeline, words, max_chars=MAX_LINE * MAX_LINES, script=None):
    """[(start, end, text)] in clean seconds: words grouped by pauses, sentence ends, length and time."""
    script = script if script is not None else settings().get('captions_script', 'as_heard')
    out, cur = [], []

    def flush():
        if cur:
            out.append([cur[0][0], cur[-1][1], ' '.join(_text(w, script) for _, _, w in cur)])
    for a, b, w in kept_words(timeline, words):
        if cur:
            text = ' '.join(_text(x, script) for _, _, x in cur) + ' ' + _text(w, script)
            last = str(cur[-1][2]['w']).rstrip('"\'”’)')
            ended = last.endswith(tuple(END_PUNCT))
            comma = last.endswith((',', ';', ':')) and len(text) - len(_text(w, script)) >= COMMA_SHARE * max_chars
            if (a - cur[-1][1] > GAP_S or len(text) > max_chars or b - cur[0][0] > MAX_S
                    or (ended and cur[-1][1] - cur[0][0] >= MIN_S) or comma):
                flush()
                cur = []
        cur.append((a, b, w))
    flush()
    for k, c in enumerate(out):                         # short cues stay up a little longer
        nxt = out[k + 1][0] if k + 1 < len(out) else c[1] + MIN_S
        if c[1] - c[0] < MIN_S:
            c[1] = min(c[0] + MIN_S, nxt - 0.04)
    return [(round(a, 3), round(b, 3), t) for a, b, t in out]


def two_lines(text, width=MAX_LINE):
    """Split a cue into two balanced lines when it is longer than one."""
    if len(text) <= width:
        return text
    words = text.split()
    best, best_d = text, None
    for k in range(1, len(words)):
        a, b = ' '.join(words[:k]), ' '.join(words[k:])
        d = max(len(a), len(b))
        if best_d is None or d < best_d:
            best, best_d = a + '\n' + b, d
    return best


def with_cold_open(cs, timeline):
    """The cues as the preview and the Resolve timeline play them: the cold open's cues first, then all of them later
    by its length."""
    co = timeline.get('cold_open')
    if not co:
        return cs
    t0, t1 = float(co['t0']), float(co['t1'])
    n = t1 - t0
    front = [(max(a, t0) - t0, min(b, t1) - t0, t) for a, b, t in cs if b > t0 and a < t1]
    return [(round(a, 3), round(b, 3), t) for a, b, t in front] + [(round(a + n, 3), round(b + n, 3), t) for a, b, t in cs]


def _ts(t):
    ms = int(round(max(0.0, t) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def srt(cs):
    return '\n'.join(f'{k}\n{_ts(a)} --> {_ts(b)}\n{two_lines(t)}\n' for k, (a, b, t) in enumerate(cs, 1))


def write_all(pdir, timeline, quiet=True):
    """clean.srt, preview.srt (when there is a preview) and resolve/captions.srt. -> the number of cues."""
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    cs = cues(timeline, words)
    (Path(pdir) / 'clean.srt').write_text(srt(cs), encoding='utf-8')
    shown = with_cold_open(cs, timeline)
    if (Path(pdir) / 'preview.mp4').exists():
        (Path(pdir) / 'preview.srt').write_text(srt(shown), encoding='utf-8')
    rdir = Path(pdir) / 'resolve'
    if rdir.exists():
        (rdir / 'captions.srt').write_text(srt(shown), encoding='utf-8')
    if not quiet:
        print(f'   captions: {len(cs)} cues (clean.srt' + (', preview.srt' if (Path(pdir) / 'preview.mp4').exists() else '')
              + (', resolve/captions.srt' if rdir.exists() else '') + ')')
    return len(cs)


# ---------------------------------------------------------------- burned in (ASS, drawn by ffmpeg's libass)

def burn_wanted(timeline, asked=None):
    """render --captions / --no-captions, else settings "burn_captions": true | false | "vertical" (the default:
    only for vertical videos, which play muted in feeds)."""
    if asked is not None:
        return asked
    v = settings().get('burn_captions', 'vertical')
    if v == 'vertical':
        return int(timeline['height']) > int(timeline['width'])
    return bool(v)


def ass(cs, W, H, vertical=False):
    """An ASS subtitle file: bold white letters with a black outline, low in the frame (higher on vertical videos,
    above the apps' buttons). Fonts: EditKaro's Montserrat (Poppins for Hindi letters)."""
    size = int(H * (0.045 if not vertical else 0.034))
    margin = int(H * (0.08 if not vertical else 0.30))
    devanagari = any(has_devanagari(t) for _, _, t in cs)
    font = 'Poppins ExtraBold' if devanagari else 'Montserrat ExtraBold'
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,{max(2, size // 14)},0,2,{int(W * 0.08)},{int(W * 0.08)},{margin},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def t(x):
        cs_ = int(round(max(0.0, x) * 100))
        h, cs_ = divmod(cs_, 360000)
        m, cs_ = divmod(cs_, 6000)
        s, cs_ = divmod(cs_, 100)
        return f'{h}:{m:02d}:{s:02d}.{cs_:02d}'
    rows = [f"Dialogue: 0,{t(a)},{t(b)},Default,,0,0,0,,{two_lines(x).replace(chr(10), chr(92) + 'N')}" for a, b, x in cs]
    return head + '\n'.join(rows) + '\n'


def describe(cs):
    if not cs:
        return 'no words'
    return f'{len(cs)} cues, {fmt_ts(cs[0][0])}-{fmt_ts(cs[-1][1])}'
