"""EK-045 The weekly look at what people laugh about now: code's part, before a helper reads one page of the web (funnow.py is the list itself).

    python run.py fun --now --look       the look now (by itself once a week, beside other work; --again: also when it was done today)

Four things, each with the day it was really seen on:
1. The newest videos of the gaming channels in fun/sources.json ("watch"), not older than 21 days: what SEVERAL viewers write under them. Only the
   words and how many people wrote them are kept, never who. What viewers always write ("love you bhai") is known from older videos and left out.
2. What the editors of those videos put in (Google's Gemini watches each by its link, once, ever: funlearn.py). Busy or used up: it goes on without.
3. The list of the sounds played most ("popular" in sources.json): what is new in it or climbed since the last look.
4. The day's most searched things in India that name a game ("feed" in sources.json).
Everything goes into fun/now-look.json on this computer. Without sources.json (a new user) there is nothing to look at: the helper searches the web alone.
"""
import collections
import datetime
import html
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from . import fun, funfetch
from . import funstart as fs
from .common import ROOT, load_json, save_json, settings

NEWEST, NOT_OLDER = 3, 21       # so many of a channel's newest videos, and how many days old they may be
COMMENTS = 150                  # the top comments of a video: 6 to 8 seconds
OLD_ONE = 40                    # the usual talk under a channel: read once under its 40th newest video
WATCH_MOST_S = 35 * 60          # Gemini watches no longer video than this (one of 39 minutes took 6 minutes and gave 17 things; its free day holds 7.5 hours a key)
WATCH_AT_ONCE = 2
WRITERS, UNDER_ONE = 3, 5       # a phrase counts when so many different people wrote it, under the videos of two channels, or of one
SINGLE = 5                     # single words among the phrases, at most (a word says little by itself)
LONG_COMMENT = 60               # words: a longer one is a letter, no joke
CLIMB = 8                       # places in the list of sounds
KEEP_DAYS = 120
# what people write under every video: never a joke by itself
PRAISE = ('love you bhai bro video videos vid best nice super supar op legend king god goat first comment comments like likes subscribe subscribed subscriber support supporting please pls plz reply heart '
          'pin pinned part next episode ep day days wait waiting full stream live gaming gamer game games gameplay play playing channel editing editor edit awesome amazing great good fan big sir bhaiya bhaiyya '
          'brother dada happy birthday new year merry christmas morning night bless lots from india indian content youtube youtuber views view watch watching watched time ago early notification squad hit '
          'respect keep going up it love loved lovely thanks thank you guys hindi upload uploaded uploading daily series story small creators creator thumbnail title intro minute minutes min mins hour hours seconds am im i my your '
          'episodes agla agle dalo daalo daloge karoge khelo react intezar excited fan fans bada bahut mast maza maja years year old childhood setup tour vote votes for so can cant under pakistan bangladesh nepal today back came ps5 pc').split()
GAMING = re.compile(r'\b(gta|gaming|gamer|video ?game|playstation|ps5|ps6|xbox|nintendo|steam deck|bgmi|pubg|free fire|minecraft|roblox|valorant|call of duty|warzone|fortnite|rockstar games|esports?)\b|गेमिंग|गेमर|जीटीए|पबजी|फ्री फायर', re.I)


def file_():
    return fun.home() / 'now-look.json'


def doc():
    return load_json(file_(), {}) or {}


def today():
    return datetime.date.today()


def days_since(day):
    try:
        return (today() - datetime.date.fromisoformat(str(day)[:10])).days
    except ValueError:
        return 10 ** 6


def has_places():
    src = funfetch.sources()
    return bool(src.get('watch') or src.get('popular') or src.get('feed'))


def running():
    from .funfill import alive
    d = doc()
    if time.time() - float(d.get('starting') or 0) < 60:
        return True
    return bool(d.get('pid')) and d['pid'] != os.getpid() and alive(d['pid']) and time.time() - float(d.get('beat') or 0) < 3600


def due():
    from .funnow import allowed
    return allowed() and has_places() and days_since(doc().get('day')) >= float(settings().get('fun_now_days', 7)) and not running()


def beside():
    """The look in a process of its own, behind everything else, when it is due. At most one try a day. -> started?
    What viewers of other videos watch again (funreplay.py) is fetched by the same process, after it; or alone, when only that is due."""
    from . import funreplay
    if os.environ.get('EDITKARO_LIBRARY') == 'off':
        return False
    what = '--now'
    if due() and doc().get('begun') != today().isoformat():
        save_json(file_(), {**doc(), 'begun': today().isoformat(), 'starting': time.time()})
    elif funreplay.due() and not running():
        funreplay.begin()
        what = '--replays'
    else:
        return False
    log = open(fun.home() / 'now-look.log', 'w', encoding='utf-8')
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS} if sys.platform == 'win32' else {'start_new_session': True}
    subprocess.Popen([sys.executable, '-X', 'utf8', '-m', 'editkaro.fun', what, '--look'], cwd=str(ROOT), stdout=log, stderr=log, stdin=subprocess.DEVNULL, **flags)
    return True


# ---------------------------------------------------------------- the words of viewers

def clean(text, most=160):
    """A comment without anybody's name, address or time in it, in one line."""
    t = re.sub(r'https?://\S+|@+[^\s@]+|\b\d{1,2}(?::\d\d){1,2}\b', ' ', html.unescape(str(text)))
    t = ' '.join(t.split())
    return t if len(t) <= most else t[:most].rsplit(' ', 1)[0] + ' ...'


def ear(word):
    """How a word sounds without its a's, so that "lag gayi" and "लग गई" are the same words."""
    k = fs.key(re.sub('[ंँ]', 'न', str(word)))
    return k[:1] + k[1:].replace('a', '') if len(k) > 1 else k


def spoken(text):
    """[[(how it sounds, as it was written)]]: a comment's words, one list a sentence (an emoji or a full stop ends one)."""
    out = [[]]
    for w in re.sub(r'([.!?,;:|()"“”…\n]+)', r' \1 ', str(text)).split():
        k = ear(w)
        if not k:
            out.append([])
        elif not out[-1] or out[-1][-1][0] != k:             # ("67 67 67" is one word)
            out[-1].append((k, w.strip('\'"*_~-').lower()))
    return [x for x in out if x]


def names_in(videos):
    """The words of the viewers' own names, to be taken out of what they write (never written down)."""
    plain = _plain()
    return {w.lower() for v in videos for c in v.get('comments') or [] for w in re.split(r'[^\w]+|_|\d+', str(c.get('name') or '')) if len(w) > 3 and ear(w) not in plain}


def nameless(text, hidden):
    return ' '.join('...' if any(p in hidden for p in re.split(r'[^\w]+|_|\d+', w.lower())) else w for w in str(text).split())


def _plain():
    """The words everybody uses, and those under every video, as they sound ("nhi", "nahi", "nahin")."""
    from .unclear import ordinary
    return {ear(w) for w in PRAISE} | {ear(w) for w in ordinary()['all'] | ordinary()['small']}


def counted(videos):
    """{the phrase as it sounds: {'who', 'videos', 'channels', 'raw', 'best'}} of 1 to 6 words. videos: [{'id', 'channel', 'comments': [{'text', 'by', 'likes', 'day'}]}]"""
    out = {}
    for v in videos:
        for c in v.get('comments') or []:
            text = clean(c['text'], 2000)
            if len(text.split()) > LONG_COMMENT:
                continue
            for part in spoken(text):
                for n in range(1, 7):
                    for i in range(len(part) - n + 1):
                        k = ' '.join(x for x, _ in part[i:i + n])
                        g = out.setdefault(k, {'n': n, 'who': set(), 'videos': set(), 'channels': set(), 'raw': collections.Counter(), 'best': None})
                        if c['by'] in g['who']:
                            continue
                        g['who'].add(c['by'])
                        g['videos'].add(v['id'])
                        g['channels'].add(v['channel'])
                        g['raw'][' '.join(w for _, w in part[i:i + n])] += 1
                        if g['best'] is None or (c.get('likes') or 0) > (g['best'].get('likes') or 0):
                            g['best'] = {**c, 'video': v['id']}
    return out


def phrases(videos, usual=(), most=20):
    """What several different viewers wrote, the widest spread first: [{'text', 'people', 'channels', 'video', 'day', 'like': one of the comments}].
    usual: phrases people write under older videos too."""
    plain, praise, usual = _plain(), {ear(w) for w in PRAISE}, set(usual)
    hidden = names_in(videos)
    titles = {ear(w) for v in videos for w in re.split(r'[\s\-_/|]+', f"{v.get('title') or ''} {v['channel']}")}
    got = []
    for k, g in counted(videos).items():
        ks, raw = k.split(), g['raw'].most_common(1)[0][0]
        if len(g['who']) < (WRITERS if len(g['channels']) > 1 else UNDER_ONE) or k in usual or nameless(raw, hidden) != raw:
            continue
        if all(x in titles or x in plain for x in ks) and (g['n'] < 4 or all(x in titles or x in praise for x in ks)):
            continue                                         # (four everyday words can be a famous line: "ye badi achi baat hai")
        if g['n'] == 1 and (len(g['who']) < WRITERS + 1 or len(g['videos']) < 2 or len(k) < (2 if k.isdigit() else 3) or k.isdigit() and not (31 < int(k) < 1000 and int(k) % 10)):       # ("67" may be a joke, "20" is a number)
            continue
        got.append((k, g, raw))
    got.sort(key=lambda x: (-len(x[1]['who']), -x[1]['n']))
    kept = [(k, g, raw) for k, g, raw in got if not any(len(o) > len(k) and f' {k} ' in f' {o} ' and len(h['who']) >= 0.6 * len(g['who']) for o, h, _ in got)]      # (a piece of a longer one)
    kept.sort(key=lambda x: (-len(x[1]['channels']), -len(x[1]['who']), -x[1]['n']))
    few = [x for x in kept if x[1]['n'] == 1][:SINGLE]
    kept = [x for x in kept if x[1]['n'] > 1 or x in few]
    return [{'text': raw, 'key': k, 'people': len(g['who']), 'channels': len(g['channels']), 'channel': sorted(g['channels'])[0], 'video': g['best']['video'], 'day': g['best'].get('day'),
             'like': nameless(clean(g['best']['text'], 110), hidden)} for k, g, raw in kept[:most]]


def liked(videos, most=14):
    """The short comments people liked most: how viewers joke now, two of a video at most. [{'text', 'likes', 'video'}]"""
    plain, rows, hidden = _plain(), [], names_in(videos)
    for v in videos:
        mine = [c for c in v.get('comments') or [] if (c.get('likes') or 0) >= 20 and 12 <= len(clean(c['text'], 999)) <= 110 and not c.get('owner')
                and any(k not in plain for part in spoken(clean(c['text'])) for k, _ in part)]
        rows += [{'text': nameless(clean(c['text'], 110), hidden), 'likes': c['likes'], 'video': v['id']} for c in sorted(mine, key=lambda c: -c['likes'])[:2]]
    return sorted(rows, key=lambda x: -x['likes'])[:most]


# ---------------------------------------------------------------- the videos

def _iso(d):
    s = str(d or '')
    return f'{s[:4]}-{s[4:6]}-{s[6:8]}' if re.fullmatch(r'\d{8}', s) else None


def newest(link, old=False):
    """(a channel's newest videos, one much older one or None): [{'id', 'title', 'seconds'}]; None when YouTube gave nothing."""
    from . import youtube
    r = youtube.run('--flat-playlist', '--playlist-items', f'1-{NEWEST}' + (f',{OLD_ONE}' if old else ''), '--extractor-args', 'youtubetab:approximate_date', '--print',
                    '%(.{id,title,duration,timestamp,playlist_index,live_status})j', link, timeout=90, tell=False)
    rows = [json.loads(x) for x in (r.stdout or '').splitlines() if x.startswith('{')]
    if not rows:
        return None
    rows = [{'id': x['id'], 'title': x.get('title') or '', 'seconds': float(x.get('duration') or 0), 'at': x.get('timestamp'), 'n': int(x.get('playlist_index') or 0)} for x in rows if re.fullmatch(r'[\w-]{11}', str(x.get('id')))
            and x.get('live_status') not in ('is_live', 'is_upcoming')]
    new = [x for x in rows if x['n'] <= NEWEST and (not x['at'] or time.time() - x['at'] < (NOT_OLDER + 10) * 86400)]      # (this day is only about right: the video's own page decides)
    return new, next((x for x in rows if x['n'] > NEWEST), None)


def with_comments(vid):
    """A video with its top comments, or None. Who wrote one is only a number in here, and it never leaves this function's caller."""
    from . import youtube
    r = youtube.run('--skip-download', '--write-comments', '--extractor-args', f'youtube:max_comments={COMMENTS},{COMMENTS},0,0;comment_sort=top', '--print',
                    '%(.{id,title,upload_date,duration,view_count,channel,comments})j', f'https://www.youtube.com/watch?v={vid}', timeout=90, tell=False)
    line = next((x for x in (r.stdout or '').splitlines() if x.startswith('{')), None)
    if not line:
        return None
    d = json.loads(line)

    def day(c):
        try:
            return min(today(), datetime.date.fromtimestamp(float(c['timestamp']))).isoformat()
        except (KeyError, TypeError, ValueError, OSError, OverflowError):
            return _iso(d.get('upload_date'))
    return {'id': vid, 'title': d.get('title') or '', 'channel': d.get('channel') or '', 'day': _iso(d.get('upload_date')), 'seconds': float(d.get('duration') or 0), 'views': d.get('view_count'),
            'comments': [{'text': c.get('text') or '', 'by': c.get('author_id') or c.get('author'), 'name': c.get('author') or '', 'likes': c.get('like_count') or 0, 'day': day(c), 'owner': c.get('author_is_uploader')}
                         for c in d.get('comments') or []]}


def videos(src, last, say, troubles):
    """(the new videos with their comments, what is always written there)"""
    from . import youtube
    out, usual, links = [], set(last.get('usual') or []), src.get('watch') or []
    old = []
    for link in links:
        got = newest(link, old=not usual)
        if got is None:
            troubles.append('a channel gave no list')
            if youtube.resting():
                break
            continue
        old += [got[1]] if got[1] else []
        for x in got[0]:
            v = with_comments(x['id'])
            if v and v['day'] and days_since(v['day']) <= NOT_OLDER:
                out.append(v)
        if youtube.resting():
            troubles.append('YouTube asked for a rest: the other channels next time')
            break
    say(f"{len(out)} new videos of {len({v['channel'] for v in out})} channels, {sum(len(v['comments']) for v in out)} comments read")
    if old and not youtube.resting():
        seen = [v for x in old if (v := with_comments(x['id']))]
        usual = {k for k, g in counted(seen).items() if len(g['who']) >= 2}
        say(f'{len(seen)} older videos: what people always write ({len(usual)} phrases, left out)')
    return out, usual


def used(new, say, troubles):
    """What the editors of these videos put in, each watched once, ever: [{'words', 'name', 'kind', 'moment', 'before', 'videos', 'channels', 'video', 'channel', 'day'}]"""
    from . import assets, funlearn
    todo = [v for v in new if 0 < v['seconds'] <= WATCH_MOST_S and not (funlearn.folder() / f"{v['id']}.json").exists()]
    keys = assets.keys_now('gemini')
    if todo and keys and funlearn.ways(keys, 1):
        with ThreadPoolExecutor(WATCH_AT_ONCE) as ex:
            got = list(ex.map(lambda v: funlearn.watch(v['id'], funlearn.folder(), turns=4, say=say) if funlearn.ways(keys, 1) else None, todo))
        if missing := sum(x is None for x in got):
            troubles.append(f'Gemini had no time for {missing} of {len(todo)} videos')
    elif todo:
        troubles.append('no Gemini key' if not assets.key_list('gemini') else 'Gemini has no free questions left today')
    out = {}
    for v in new:
        for i in (load_json(funlearn.folder() / f"{v['id']}.json", {}) or {}).get('items') or []:
            words = str(i.get('words') or (i.get('name') if i['kind'] != 'joke_text' else '') or '').strip()
            if i['kind'] not in ('meme_full', 'meme_over', 'meme_sound', 'sticker', 'joke_text') or len(''.join(fs.keys(words))) < 4:
                continue
            x = out.setdefault(' '.join(fs.keys(words)), {'words': clean(words, 80), 'name': clean(i.get('name') or '', 40), 'kind': i['kind'], 'moment': i['moment'], 'before': clean(i.get('before') or '', 90), 'videos': [], 'channels': [],
                                                         'video': v['id'], 'channel': v['channel'], 'day': v['day']})
            x['videos'] = sorted({*x['videos'], v['id']})
            x['channels'] = sorted({*x['channels'], v['channel']})
            x['day'] = max(x['day'], v['day'])
    clips = [x for x in out.values() if x['kind'] not in ('joke_text', 'sticker') or len(x['videos']) > 1]       # (a written joke or a sticker of one video is that video's own)
    return sorted(clips, key=lambda x: (-len(x['channels']), -len(x['videos']), x['moment'] == 'other', [-ord(c) for c in x['day']]))


# ---------------------------------------------------------------- the lists

def climbers(rows, ranks, most=22):
    """The sounds that are new in the list or climbed since the last look; with nothing to compare, the first ones as they are."""
    out = []
    for x in rows:
        was = ranks.get(x['url'])
        if ranks and not (was is None or was - x['rank'] >= CLIMB) and x['rank'] > 5:
            continue
        out.append({'text': x['title'], 'rank': x['rank'], 'was': was, 'new': bool(ranks) and was is None, 'page': x['page'], 'day': today().isoformat()})
    return out[:most]


def searched(url, names=(), read=None):
    """The lines of a daily list of searches that name a game: [{'text', 'news', 'url', 'day'}]"""
    from email.utils import parsedate_to_datetime
    text, out = (read or funfetch.read)(url).decode('utf-8', 'replace'), []
    keys = [k for n in names if len(k := ''.join(fs.keys(n))) > 3]
    for it in re.findall(r'<item>(.*?)</item>', text, re.S):
        def tags(t, tidy=lambda x: clean(re.sub(r'<!\[CDATA\[|\]\]>', '', x), 140)):
            return [tidy(x) for x in re.findall(rf'<{t}>(.*?)</{t}>', it, re.S)]
        title, news = (tags('title') or [''])[0], tags('ht:news_item_title')
        whole = ' '.join([title, *news])
        if not (GAMING.search(whole) or any(k in ''.join(fs.keys(whole)) for k in keys)):
            continue
        try:
            day = parsedate_to_datetime(tags('pubDate', str.strip)[0]).date().isoformat()
        except (IndexError, ValueError, TypeError):
            day = today().isoformat()
        out.append({'text': title, 'news': news[:2], 'url': (tags('ht:news_item_url') or [url])[0], 'day': day})
    return out[:8]


# ---------------------------------------------------------------- the look

def look(again=False, say=print, read=None):
    """The look. -> one line"""
    from . import funfresh, funnow
    last, src, day = doc(), funfetch.sources(), today().isoformat()
    if not has_places():
        return 'no list of channels here (fun/sources.json): the helper looks on the web alone'
    if last.get('day') == day and not again:
        return f"looked at today already: {last.get('line')}"
    if running() and last.get('pid'):
        return 'a look is going on right now'
    fun.home().mkdir(parents=True, exist_ok=True)
    save_json(file_(), {**last, 'pid': os.getpid(), 'beat': time.time(), 'starting': None})
    troubles, new, usual, clips, sounds, ranks, feed = [], [], set(last.get('usual') or []), [], [], last.get('ranks') or {}, []

    def tried(what, do):
        try:
            return do()
        except Exception as e:                               # (a site that is down never stops the rest)
            troubles.append(f'{what}: {type(e).__name__}: {str(e)[:80]}')
            return None
    if src.get('watch'):
        new, usual = tried('the channels', lambda: videos(src, last, say, troubles)) or (new, usual)
        clips = tried('Gemini', lambda: used(new, say, troubles)) or []
    if src.get('popular'):
        rows = tried('the sounds', lambda: funfresh.popular(src, read)) or []
        sounds = climbers(rows, ranks)
        ranks = {x['url']: x['rank'] for x in rows} or ranks
    if src.get('feed'):
        feed = tried('the searches', lambda: searched(src['feed'], funnow.games_known(), read)) or []
    said = phrases(new, usual)
    past = {k: v for k, v in (last.get('past') or {}).items() if days_since(v[1]) <= KEEP_DAYS}
    for p in said:
        p['first'] = past.get(p['key'], [day])[0]
        past[p['key']] = [p['first'], day]
    line = f"{len(new)} new gaming videos, {len(said)} phrases several viewers write, {len(clips)} clips and lines their editors used, {len(sounds)} sounds, {len(feed)} searches about games" + (
        f" (not everything: {'; '.join(dict.fromkeys(troubles))})" if troubles else '')
    kept = {'day': day if new or sounds or feed else last.get('day'), 'begun': day, 'line': line, 'videos': [{k: v[k] for k in ('id', 'title', 'channel', 'day', 'views', 'seconds')} | {'comments': len(v['comments'])} for v in new],
            'phrases': said, 'liked': liked(new), 'used': clips, 'sounds': sounds, 'searched': feed, 'ranks': ranks, 'usual': sorted(usual), 'past': past, 'troubles': troubles}
    save_json(file_(), kept)
    if n := funnow.seen_again(kept):
        line += f'; {n} of the list seen again'
    return line
