"""1.5.0: Gemini watches B-roll taken from the internet and writes its map (the owner's decision, 13 December 2026:
docs/plans/editor-that-understands.md, deliverable 3). A YouTube video goes by its link (public videos only; in
preview and free of charge, at most 8 hours a day on the free tier); another internet clip (a post on X, a page's
video) is sent as a file and deleted from Google's side right after. The answer is a map of the video: each stretch
with its seconds, who is in it, what happens, the mood, close or wide (research.py keeps it in the asset library,
for every later video).

**Never the owner's own recordings:** only assets of the B-roll library that came from the internet (YouTube, X,
a web link) are ever sent; anything else is refused here, whatever asks for it.

Plain web calls (no package to install). The key: keys.json "gemini" (aistudio.google.com -> Get API key; the owner
pastes it in himself, never into the chat), or several keys, a list in the order of use: a key whose free limit is
used up rests (until Google's new free day for a daily limit, a minute for a per-minute one) and the next one goes on;
each key has its own free YouTube hours. Off: settings.json or project.json "gemini": false ("no Gemini").
The model: settings "gemini_model". Docs read 13 December 2026: the Interactions API (POST v1beta/interactions,
"input" with a {"type": "video", "uri": ...} part, "response_format" with a JSON schema, "store": false); the older
generateContent call is the fallback ("legacy, fully supported").
"""
import datetime
import json
import mimetypes
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from .common import CACHE, load_json, save_json, settings

API = 'https://generativelanguage.googleapis.com'
MODEL = 'gemini-4-hydrogen'      # the docs' video example; free on the free tier (settings "gemini_model" changes it)
BUSY_MODEL = 'gemini-3.8-flash'  # asked when the main model stays busy (settings "gemini_model_busy"; "" = none):
                                 # free on the owner's keys, half the price paid, answered in 18 s (13 Dec 2026)
INTERNET = ('youtube', 'x', 'web')   # where an asset must come from to be sent (never the owner's recordings)
YT_DAILY_S = 7.5 * 3600          # the free tier takes at most 8 hours of YouTube a day: stop a little before
UPLOAD_MAX_MB = 300              # a clip bigger than this is not sent (Claude's sheets map it instead)
TIMEOUT = 600                    # a map of a few minutes of video can take Google several minutes to write
MAP_WAIT = 300                   # 2.1.0 (the owner): the longest one map may take, every try included; Google sometimes
                                 # never answers (4 of 25 maps in one search) and the search waited 10 minutes each time.
                                 # Most maps come in 1-4 minutes; after this the judges map it from their sheets
_LIMIT = threading.local()       # this thread's deadline for the map it is asking for (map_source), or none
USAGE = 'gemini-usage.json'      # seconds of YouTube sent today, per key (by its fingerprint; CACHE)
PACIFIC = datetime.timezone(datetime.timedelta(hours=-8))   # Google's free day starts at midnight in California
MINUTE_REST_S = 65               # a key over its per-minute limit rests this long
KEY_REST_S = 24 * 3600           # a key Google refuses (not valid, its API switched off) rests a day
LOCK = threading.Lock()          # several maps at once (research.GEMINI_AT_ONCE): one writes the notes at a time
BUSY_WAITS = (20, 60, 120)       # Google busy ("high demand", 503): wait this long and ask again (the focused test,
                                 # 13 Dec 2026: 12 of 31 maps refused in one spike); then the judges map it
REST_KINDS = ('day', 'minute', 'key')   # refusals that are about the key: it rests and the next key is tried


class GeminiError(Exception):
    def __init__(self, msg='', kind=None):
        super().__init__(msg)
        self.kind = kind          # 'day' / 'minute' (a free limit used up), 'key' (the key refused), 'busy' (Google
                                  # overloaded: wait and ask again), or None


def key():
    """The key to use now (the first not resting), or None."""
    from .assets import key_of
    return key_of('gemini')


def on(pdir=None):
    """Gemini is used: a key is set and neither settings nor the project says "gemini": false."""
    from .assets import key_list
    if not key_list('gemini') or settings().get('gemini', True) is False:
        return False
    if pdir is not None:
        pj = load_json(Path(pdir) / 'project.json', {}) or {}
        if pj.get('gemini') is False:
            return False
    return True


def model():
    return str(settings().get('gemini_model') or MODEL)


def busy_model():
    """The model asked when the main one stays busy, or None."""
    m = settings().get('gemini_model_busy', BUSY_MODEL)
    return str(m) if m and str(m) != model() else None


def allowed(aid):
    """(True, '') when this asset may be sent: it came from the internet (YouTube, X, a web link) and its file sits in
    the asset library; else (False, why)."""
    from . import assets
    a = assets.index()['assets'].get(aid) or {}
    if a.get('source') not in INTERNET:
        return False, 'not an internet source (only B-roll from YouTube, X or a web link is ever sent)'
    if a.get('own'):
        return False, "the owner's own video"
    if a.get('source') == 'youtube':
        return True, ''
    f = video_file(aid)
    if not f:
        return False, 'no file'
    try:
        f.resolve().relative_to(assets.library().resolve())
    except ValueError:
        return False, 'the file is not in the asset library'
    return True, ''


def video_file(aid):
    """The library copy of an internet clip (x/web: video.mp4; YouTube: the 360p search copy), or None."""
    from . import assets
    a = assets.index()['assets'].get(aid) or {}
    if not a.get('folder'):
        return None
    folder = assets.library() / a['folder']
    for name in ('video.mp4', 'search.mp4'):
        if (folder / name).exists():
            return folder / name
    return None


# ---------------------------------------------------------------- web calls

def _kind(code, err):
    """What a refusal means for the key: 'day' or 'minute' (its free limit), 'key' (refused), else None."""
    text = json.dumps(err) if err else ''
    if code == 429 or (isinstance(err, dict) and err.get('status') == 'RESOURCE_EXHAUSTED'):
        return 'day' if re.search(r'PerDay|per day|daily', text, re.I) else 'minute'
    if re.search(r'API_KEY_INVALID|API key not valid|API key expired|SERVICE_DISABLED|API has not been used', text):
        return 'key'
    status = err.get('status') if isinstance(err, dict) else None
    if code in (500, 503, 504) or status in ('UNAVAILABLE', 'INTERNAL', 'DEADLINE_EXCEEDED') or \
            re.search(r'high demand|overloaded|try again later', text, re.I):
        return 'busy'
    return None


def _call(method, url, body=None, headers=None, timeout=None, raw=False, k=None):
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode('utf-8'))
    h = {'x-goog-api-key': k or key() or '',
         **({'Content-Type': 'application/json'} if body is not None and not isinstance(body, bytes) else {}),
         **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    timeout = timeout or TIMEOUT
    end = getattr(_LIMIT, 'end', None)
    if end is not None and method != 'DELETE':  # a map's own deadline (taking its clip back off Google is never cut)
        left = end - time.monotonic()
        if left < 1:
            raise GeminiError(f'no answer in {MAP_WAIT // 60} minutes')
        timeout = min(timeout, left)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            got = r.read()
            return (got, dict(r.headers)) if raw else (json.loads(got.decode('utf-8')) if got else {})
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode('utf-8')).get('error', {})
        except Exception:
            err = {}
        msg = err.get('message', '') if isinstance(err, dict) else ''
        raise GeminiError(f'{e.code} {msg[:300]}'.strip(), kind=_kind(e.code, err)) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        if end is not None and method != 'DELETE' and time.monotonic() >= end - 1:
            raise GeminiError(f'no answer in {MAP_WAIT // 60} minutes') from None
        raise GeminiError(f'no answer ({e})') from None


def text_of(resp):
    """The model's text from an answer: the Interactions API's steps (the last text), or generateContent's parts."""
    texts = []
    for step in resp.get('steps') or []:
        content = step.get('content')
        for c in (content if isinstance(content, list) else [content] if isinstance(content, dict) else []):
            if isinstance(c, dict) and c.get('text'):
                texts.append(c['text'])
        if step.get('text'):
            texts.append(step['text'])
    if resp.get('output_text'):
        texts.append(resp['output_text'])
    for cand in resp.get('candidates') or []:
        for p in (cand.get('content') or {}).get('parts') or []:
            if p.get('text'):
                texts.append(p['text'])
    return texts[-1] if texts else ''


def parse_json(text):
    """The JSON in an answer (a fenced block or text around it is tolerated)."""
    t = (text or '').strip()
    if t.startswith('```'):
        t = t.split('\n', 1)[-1].rsplit('```', 1)[0]
    a, b = t.find('{'), t.rfind('}')
    if a < 0 or b < a:
        raise GeminiError('the answer has no JSON')
    try:
        return json.loads(t[a:b + 1])
    except ValueError as e:
        raise GeminiError(f'the answer is not valid JSON ({e})') from None


def video_part(video, fps=None):
    """The Interactions API's video part; fps (2.0.0): pictures a second Google looks at (its default is 1; up to 24),
    the docs' "processing": {"type": "static", "fps": ...} (read 14 December 2026)."""
    part = {'type': 'video', **video}
    if fps:
        part['processing'] = {'type': 'static', 'fps': round(min(24.0, max(0.1, float(fps))), 2)}
    return part


def ask(video, prompt, schema, k=None, m=None, fps=None):
    """One question about one video -> its JSON answer. video: {'uri': ..., 'mime_type': ...}. The Interactions API
    first; generateContent if that call shape is refused (not when the key is, or Google is busy: the caller decides).
    fps: pictures a second (video_part)."""
    m = m or model()
    body = {'model': m, 'store': False,
            'input': [{'type': 'text', 'text': prompt}, video_part(video, fps)],
            'response_format': {'type': 'text', 'mime_type': 'application/json', 'schema': schema}}
    try:
        return parse_json(text_of(_call('POST', f'{API}/v1beta/interactions', body, k=k)))
    except GeminiError as e:
        if e.kind or not str(e).startswith(('400', '404')):
            raise
        first = e
    part = {'file_data': {'file_uri': video['uri'], **({'mime_type': video['mime_type']} if video.get('mime_type') else {})}}
    if fps:
        part['videoMetadata'] = {'fps': video_part(video, fps)['processing']['fps']}
    body = {'contents': [{'parts': [part, {'text': prompt + '\n\nAnswer with JSON only, in this shape: '
                                            + json.dumps(schema)}]}],
            'generationConfig': {'responseMimeType': 'application/json'}}
    try:
        return parse_json(text_of(_call('POST', f'{API}/v1beta/models/{m}:generateContent', body, k=k)))
    except GeminiError as e:
        raise GeminiError(f'{first}; and the older call: {e}', kind=e.kind) from None


def upload(path, k=None):
    """An internet clip sent as a file (the Files API, resumable) -> {'name', 'uri', 'mime_type'} once Google can read it."""
    path = Path(path)
    size = path.stat().st_size
    if size > UPLOAD_MAX_MB * 1024 * 1024:
        raise GeminiError(f'the clip is {size / 1e6:.0f} MB, more than {UPLOAD_MAX_MB} MB')
    mime = mimetypes.guess_type(path.name)[0] or 'video/mp4'
    _, head = _call('POST', f'{API}/upload/v1beta/files', {'file': {'display_name': path.name}},
                    headers={'X-Goog-Upload-Protocol': 'resumable', 'X-Goog-Upload-Command': 'start',
                             'X-Goog-Upload-Header-Content-Length': str(size),
                             'X-Goog-Upload-Header-Content-Type': mime}, raw=True, k=k)
    url = next((v for k, v in head.items() if k.lower() == 'x-goog-upload-url'), None)
    if not url:
        raise GeminiError('no upload address')
    got, _ = _call('POST', url, path.read_bytes(), headers={'X-Goog-Upload-Offset': '0',
                                                             'X-Goog-Upload-Command': 'upload, finalize'}, raw=True, k=k)
    f = (json.loads(got.decode('utf-8')) if got else {}).get('file') or {}
    if not f.get('name'):
        raise GeminiError('the upload gave no file')
    for _ in range(60):
        if f.get('state') in (None, 'ACTIVE'):
            break
        if f.get('state') == 'FAILED':
            raise GeminiError('Google could not read the clip')
        time.sleep(2)
        f = _call('GET', f"{API}/v1beta/{f['name']}", k=k)
    return {'name': f['name'], 'uri': f.get('uri'), 'mime_type': f.get('mimeType') or mime}


def forget(name, k=None):
    try:
        _call('DELETE', f'{API}/v1beta/{name}', k=k)
    except GeminiError:
        pass


# ---------------------------------------------------------------- the free tier's 8 hours of YouTube a day, per key

def _day():
    return datetime.datetime.now(PACIFIC).date().isoformat()


def _till_new_day():
    now = datetime.datetime.now(PACIFIC)
    return ((now + datetime.timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0) - now).total_seconds()


def _used_today():
    u = (load_json(CACHE / USAGE, {}) or {}).get(_day())
    return u if isinstance(u, dict) else {}


def youtube_left(k=None):
    from .assets import key_fp
    k = k or key()
    if not k:
        return 0.0
    return max(0.0, YT_DAILY_S - float(_used_today().get(key_fp(k), 0.0)))


def _count_youtube(seconds, k=None):
    from .assets import key_fp
    k = k or key()
    with LOCK:
        used = _used_today()
        used[key_fp(k)] = round(float(used.get(key_fp(k), 0.0)) + float(seconds), 1)
        save_json(CACHE / USAGE, {_day(): used})


def rest_for(kind):
    return {'day': _till_new_day(), 'minute': MINUTE_REST_S, 'key': KEY_REST_S}.get(kind, 0)


# ---------------------------------------------------------------- the map of one video

def map_prompt(title, names, moods, shots):
    who = ', '.join(names) if names else 'the people in it'
    return (f'This is a video from the internet ("{title}"). An editor will use short pieces of it as B-roll about: '
            f'{who}. List every stretch of the video in order, a new stretch at every cut or change of what is shown '
            '(stretches of 1-8 seconds; a long calm shot may be one stretch), with:\n'
            '- start, end: seconds from the start of the video (numbers, e.g. 83.5);\n'
            '- who: who is on screen, named only from what the video itself shows or says (the title, a caption, a '
            'costume, the setting, a name said); never from a face alone. Unsure: describe them ("a woman in a red '
            'cape");\n'
            '- what: what happens, in under 15 words;\n'
            f'- mood: one of {", ".join(moods)};\n'
            f'- shot: one of {", ".join(shots)};\n'
            '- bad: "" or what makes the stretch unusable: a studio logo or title card, text over the picture, a '
            'black frame, another creator\'s face or commentary, a watermark across the picture.')


def map_schema(moods, shots):
    stretch = {'type': 'object',
               'properties': {'start': {'type': 'number'}, 'end': {'type': 'number'}, 'who': {'type': 'string'},
                              'what': {'type': 'string'}, 'mood': {'type': 'string', 'enum': list(moods)},
                              'shot': {'type': 'string', 'enum': list(shots)}, 'bad': {'type': 'string'}},
               'required': ['start', 'end', 'who', 'what', 'mood', 'shot']}
    return {'type': 'object', 'properties': {'stretches': {'type': 'array', 'items': stretch}},
            'required': ['stretches']}


def with_keys(once, youtube_s=0, info=None):
    """once(key, model) -> its answer, asked patiently: Google busy, the same key waits and asks again (BUSY_WAITS),
    then the second model; a key whose free limit is used up (or that Google refuses) rests and the next key goes on.
    youtube_s: seconds of YouTube by link this question costs (a key without that much left today is skipped).
    info (a dict): gets 'model', the model that answered. Raises GeminiError."""
    from . import assets

    def patient(k):
        busy = None
        for m in [x for x in (model(), busy_model()) if x]:
            for wait in BUSY_WAITS + (None,):
                try:
                    ans = once(k, m)
                    if info is not None:
                        info['model'] = m
                    return ans
                except GeminiError as e:
                    if e.kind != 'busy':
                        raise
                    busy = e
                    if wait is None:
                        break
                    end = getattr(_LIMIT, 'end', None)
                    if end is not None and time.monotonic() + wait >= end:
                        raise                       # waiting again would pass the map's deadline: the judges map it
                    time.sleep(wait)
        raise busy

    last = None
    for k in assets.keys_now('gemini'):           # the keys in their order; one whose free limit is used up rests
        if youtube_s and youtube_s > youtube_left(k):
            last = GeminiError("today's free YouTube hours are used up")
            continue
        try:
            return patient(k)
        except GeminiError as e:
            if e.kind not in REST_KINDS:
                raise
            with LOCK:
                assets.rest_key('gemini', k, rest_for(e.kind))
            last = e
    raise last or GeminiError("every Gemini key's free limit is used up for now")


def map_source(aid, names=(), moods=(), shots=(), dur=None, info=None):
    """Gemini's map of one internet video -> [{'start', 'end', 'who', 'what', 'mood', 'shot', 'bad'}]. Raises
    GeminiError (the caller falls back to Claude's sheets). dur: the video's length, when the index lacks it. info
    (a dict): gets 'model', the model that made the map."""
    from . import assets
    ok, why = allowed(aid)
    if not ok:
        raise GeminiError(f'not sent: {why}')
    a = assets.index()['assets'].get(aid) or {}
    prompt, schema = map_prompt(a.get('title') or aid, names, moods, shots), map_schema(moods, shots)
    yt = a.get('source') == 'youtube'
    if yt:
        dur = float(a.get('duration') or dur or 0)
    def once(k, m):
        if yt:
            ans = ask({'uri': f"https://www.youtube.com/watch?v={aid.split(':', 1)[1]}"}, prompt, schema, k=k, m=m)
            _count_youtube(dur, k)
            return ans
        f = upload(video_file(aid), k=k)
        try:
            return ask({'uri': f['uri'], 'mime_type': f['mime_type']}, prompt, schema, k=k, m=m)
        finally:
            forget(f['name'], k=k)

    _LIMIT.end = time.monotonic() + MAP_WAIT        # every try of this map together, at most MAP_WAIT seconds
    try:
        got = with_keys(once, youtube_s=dur if yt else 0, info=info)
    finally:
        _LIMIT.end = None
    st = got.get('stretches') if isinstance(got, dict) else None
    if not isinstance(st, list) or not st:
        raise GeminiError('the map is empty')
    return st
