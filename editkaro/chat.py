"""EK-041 The chat of a stream, as the site saved it: what viewers wrote and when, never who.

    python run.py stream <stream> --chat       fetch it now (`stream` does it by itself, once, for a video of a site that keeps the chat)

Kept in output/<stream>/stream/chat.json: {"link", "got", "messages": [{"t": seconds of the stream, "text": "...", "paid": "₹40"}]}. The names are
left out before anything is written down, so no later step can show one. Many streams have no saved chat, or an empty one (the owner switched
the replay off, or nobody wrote): then a comment in a video can only be one he read out himself (funscene.real_comment).

What uses it: the stream's helpers read the messages he answers, next to his lines (`marks`); a comment on the picture must be one of these, or
what he read out (fun.py, `texts`).
"""
import datetime
import json
import re
import tempfile
from pathlib import Path

from .common import OUTPUT, load_json, save_json

ANSWER_S = 60.0                # he answers a message within this long
FEW_PER_MIN = 4.0              # a chat this slow is shown to the helpers whole
LONG = 160


def file_of(pdir):
    return Path(pdir) / 'stream' / 'chat.json'


def link_of(project):
    """The page of the stream: the link it was fetched from, else the id its file is named after. None for a recording of his own."""
    link = (project.get('stream_whole') or {}).get('link')
    if link:
        return link
    src = (project.get('sources') or [{}])[0]
    stem = Path(str(src.get('path') or src.get('file') or project.get('title') or '')).stem
    return f'https://www.youtube.com/watch?v={stem}' if len(project.get('sources') or []) == 1 and re.fullmatch(r'(?=.*[A-Z\d_-])[\w-]{11}', stem) else None


def _runs(message):
    """The words of a message; an emoji by its own sign, a channel's own picture emoji left out."""
    out = ''
    for r in (message or {}).get('runs') or []:
        e = r.get('emoji')
        out += r.get('text') or ('' if not e or e.get('isCustomEmoji') else e.get('emojiId', ''))
    return ' '.join(out.split())


def read_live_chat(lines):
    """YouTube's file, one JSON a line -> [{"t", "text", "paid"?}]. No name is taken over."""
    out = []
    for line in lines:
        try:
            x = json.loads(line).get('replayChatItemAction') or {}
        except (ValueError, AttributeError):
            continue
        for a in x.get('actions') or []:
            item = ((a.get('addChatItemAction') or {}).get('item')) or {}
            r = item.get('liveChatTextMessageRenderer') or item.get('liveChatPaidMessageRenderer')
            text = _runs((r or {}).get('message'))
            if text:
                paid = (r.get('purchaseAmountText') or {}).get('simpleText')
                out.append({'t': round(float(x.get('videoOffsetTimeMsec') or 0) / 1000, 1), 'text': text, **({'paid': paid} if paid else {})})
    return out


def read_rechat(doc):
    """The other shape: one JSON list, each with "content_offset_seconds" and "message"."""
    out = []
    for x in doc if isinstance(doc, list) else doc.get('comments') or []:
        m = x.get('message') or {}
        text = ' '.join((m.get('body') or ''.join(f.get('text') or '' for f in m.get('fragments') or [])).split())
        if text:
            out.append({'t': round(float(x.get('content_offset_seconds') or x.get('contentOffsetSeconds') or 0), 1), 'text': text})
    return out


def without_names(messages):
    """"@somebody" in a message goes too: a message can name another viewer."""
    out = []
    for m in messages:
        text = ' '.join(re.sub(r'(?<!\w)@[\w.\-]+', '', m['text']).split())
        if text:
            out.append({**m, 'text': text})
    return sorted(out, key=lambda m: m['t'])


def fetch(link):
    """The saved chat behind a link: [messages], [] when there is none. Raises when the site can't be asked now."""
    from . import youtube
    with tempfile.TemporaryDirectory(prefix='ek-chat-') as tmp:
        r = youtube.run('--skip-download', '--write-subs', '--sub-langs', 'live_chat,rechat', '--no-playlist', '-o', str(Path(tmp) / 'chat.%(ext)s'), link, timeout=600, tell=False)
        got = [p for p in Path(tmp).iterdir() if p.suffix == '.json']
        if not got:
            if r.returncode and 'no subtitles' not in (r.stderr or '').lower():
                raise RuntimeError(((r.stderr or '').strip().splitlines() or ['no answer'])[-1][:200])
            return []
        text = got[0].read_text(encoding='utf-8', errors='replace')
    if 'live_chat' in got[0].name:
        return without_names(read_live_chat(text.splitlines()))
    return without_names(read_rechat(json.loads(text)))


def ensure(pdir, again=False):
    """The chat of this stream, fetched once. -> [messages]. A site that doesn't answer is asked again next time; no chat is remembered."""
    f, project = file_of(pdir), load_json(Path(pdir) / 'project.json', {}) or {}
    if f.exists() and not again:
        return (load_json(f, {}) or {}).get('messages') or []
    link = link_of(project)
    if not link:
        return []
    try:
        got = fetch(link)
    except Exception as e:                                   # (the edit never waits for a chat)
        print(f'   the chat of the stream could not be fetched now ({str(e)[:120]}): the edit goes on without it')
        return []
    f.parent.mkdir(parents=True, exist_ok=True)
    save_json(f, {'link': link, 'got': datetime.date.today().isoformat(), 'messages': got})
    print(f"   the stream's chat: {len(got)} message(s) saved, without names" if got else "   the stream's chat: the site has none saved")
    return got


def stream_of(pdir):
    """The folder of the stream this video was made from (or the stream itself)."""
    p = load_json(Path(pdir) / 'project.json', {}) or {}
    name = (p.get('stream') or {}).get('from')
    return (Path(pdir).parent if (Path(pdir).parent / str(name)).is_dir() else OUTPUT) / name if name else Path(pdir)


def texts(pdir):
    """What viewers wrote in the stream behind this video. Never fetches."""
    return [m['text'] for m in (load_json(file_of(stream_of(pdir)), {}) or {}).get('messages') or []]


def answered(messages, words):
    """[(message, the second he says it)] for the messages he reads out or answers with their own words within a minute. words: [{"w", "s"}]"""
    from .funscene import nearly
    out, k = [], 0
    for m in messages:
        while k < len(words) and words[k]['s'] < m['t'] - 1:
            k += 1
        said = []
        for x in words[k:]:
            if x['s'] > m['t'] + ANSWER_S:
                break
            said.append(x)
        if len(m['text'].split()) >= 2 and nearly(m['text'], ' '.join(x['w'] for x in said)) >= 0.7:
            first = next((x['s'] for x in said if nearly(x['w'], m['text']) == 1), m['t'])
            out.append((m, first))
    return out


def marks(messages, words, a, b):
    """[(second, text)] for the helpers' packet of a..b: the ones he answers and the paid ones; a slow chat whole."""
    here = [m for m in messages if a <= m['t'] < b]
    if not here:
        return []
    he = {id(m): t for m, t in answered(here, words)}
    slow = len(here) <= FEW_PER_MIN * (b - a) / 60
    out = []
    for m in here:
        if slow or id(m) in he or m.get('paid'):
            out.append((m['t'], f"a viewer writes{' (' + m['paid'] + ')' if m.get('paid') else ''}: \"{m['text'][:LONG]}\"" + (', he answers' if id(m) in he else '')))
    return out
