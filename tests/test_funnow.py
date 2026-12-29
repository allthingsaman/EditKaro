"""EK-045 phase 1: what people laugh about now: what several viewers write (never who), two places that have nothing to do with each other, the pages' own dates,
what is old by itself, one helper for the list and for the library, and the editor's input as it was when it is switched off. Made-up viewers, pages and
lists; no internet, no model, never his own library.

    python run.py test
"""
import argparse
import contextlib
import datetime
import io
import json
import re
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun, funfetch, funfill, funfresh, funlook, funnow, funreplay, stream  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_fun import TheRules, Work  # noqa: E402


def day(n):
    return (datetime.date.today() - datetime.timedelta(days=n)).isoformat()


def said(by, text, likes=0, ago=1, name=None):
    return {'by': by, 'text': text, 'likes': likes, 'day': day(ago), 'name': name or f'@{by}'}


def video(vid='setu0000001', channel='Nal Neel Gaming', comments=(), title='Setu banate hain', ago=2):
    return {'id': vid, 'title': title, 'channel': channel, 'day': day(ago), 'seconds': 600.0, 'views': 10, 'comments': list(comments)}


def thing(k=1, name='Lanka lag gayi', seen=((3, 'news.example'), (5, 'memes.example')), **more):
    return {'id': f'N{k}', 'name': name, 'kind': 'phrase', 'words': name.lower(), 'how': 'A small mishap, and he says it calmly, as if the whole house burned.', 'state': 'rising', 'since': day(max(d for d, _ in seen)),
            'moments': ['fail'], 'games': [], 'seen': sorted(({'where': w, 'url': f'https://{w}/x', 'day': day(d), 'of': w} for d, w in seen), key=lambda p: p['day']), **more}


class Now(Work):
    def setUp(self):
        super().setUp()
        self.cfg, self.pages, self.out = {}, {}, io.StringIO()
        (self.dir / 'fun').mkdir(exist_ok=True)
        (self.dir / 'output').mkdir()
        for p in (mock.patch.object(funnow, 'settings', lambda: self.cfg), mock.patch.object(funlook, 'settings', lambda: self.cfg), mock.patch.object(funfill, 'settings', lambda: self.cfg),
                  mock.patch.object(funfresh, 'settings', lambda: self.cfg), mock.patch.object(funreplay, 'settings', lambda: {'fun_replays': False}), mock.patch.object(funnow, 'OUTPUT', self.dir / 'output'), mock.patch.object(funfill, 'start_process', lambda *a: self.started.append(a)),
                  mock.patch('editkaro.heardnames.rows', lambda about=None: []), mock.patch('sys.stdout', self.out)):
            p.start()
            self.addCleanup(p.stop)
        self.started = []

    def list_(self, *things, ago=0, **more):
        save_json(funnow.file_(), {'day': day(ago), 'games': {}, 'items': list(things), **more})

    def read(self, url, **_):
        page = self.pages.get(url)
        if isinstance(page, int):
            raise urllib.error.HTTPError(url, page, 'no', None, None)
        if page is None:
            raise OSError('no internet')
        return page.encode()

    def page(self, url, text, published=None, changed=None):
        self.pages[url] = ''.join(f'<meta property="article:{k}_time" content="{d}T10:00:00+05:30">' for k, d in (('published', published), ('modified', changed)) if d) + f'<p>{text}</p>' + '<p>' + 'kapi aur setu ' * 200 + '</p>'

    def video_(self, name='stream-lanka6-10min', **more):
        d = self.dir / 'output' / name
        d.mkdir(exist_ok=True)
        save_json(d / 'project.json', {'name': name, 'stream': {'from': 'stream-lanka6', 'title': 'Pushpak chori'}, **more})
        return d


class WhatViewersWrite(unittest.TestCase):
    def test_several_people_not_one_loud_one(self):
        one = [said('a', 'Lanka lag gayi bhai 😂'), said('b', 'arre lanka lag gayi'), said('d', 'setu toot gaya re'), said('d', 'setu toot gaya re'), said('d', 'setu toot gaya re')]
        got = funlook.phrases([video(comments=one), video('vali0000001', 'Kishkindha Live', [said('c', 'लंका लग गई')])])
        self.assertEqual([(p['people'], p['channels']) for p in got], [(3, 2)])
        self.assertIn('lanka lag', got[0]['text'])
        self.assertEqual(funlook.phrases([video(comments=[*one, said('c', 'lanka lag gayi')])]), [])      # (three people under one channel: his own running joke, perhaps)

    def test_what_is_always_written_is_no_news(self):
        cs = [said(x, 'love you bhai best video') for x in 'abcdi'] + [said(x, 'vanar sena zindabad') for x in 'efghj']
        self.assertEqual([p['text'] for p in funlook.phrases([video(comments=cs)])], ['vanar sena zindabad'])
        usual = {k for k, g in funlook.counted([video(comments=cs)]).items() if len(g['who']) >= 2}
        self.assertEqual(funlook.phrases([video(comments=cs)], usual), [])

    def test_no_viewer_is_ever_named(self):
        cs = [said(x, f'@Shurpanakha99 naak kat gayi meri 3:41 https://x.example/{x}', likes=90, name=n) for x, n in zip('abcgh', ('@jambavan.reech', '@sugreev_k', '@angadji', '@nal', '@neel'))] + [
            said(x, 'jambavan bhai mast bole') for x in 'defij']
        v = [video(comments=cs)]
        text = json.dumps([funlook.phrases(v), funlook.liked(v)], ensure_ascii=False)
        self.assertIn('naak kat gayi', text)
        for x in ('shurpanakha', 'jambavan', 'sugreev', 'angad', '3:41', 'http'):
            self.assertNotIn(x, text.lower())

    def test_what_climbed(self):
        rows = [{'url': f'u{k}', 'title': f'Dhol {k}', 'rank': k, 'page': 'https://sounds.example'} for k in range(1, 31)]
        first = funlook.climbers(rows, {})
        self.assertFalse(any(x['new'] for x in first))         # (nothing to compare with: nothing is called new)
        got = funlook.climbers(rows, {f'u{k}': k + (10 if k == 20 else 0) for k in range(1, 31) if k != 25})
        self.assertEqual([(x['rank'], x['new']) for x in got if x['rank'] > 5], [(20, False), (25, True)])

    def test_searches_that_name_a_game(self):
        feed = ''.join(f'<item><title>{t}</title><pubDate>Tue, 15 Dec 2026 06:30:00 -0800</pubDate><ht:news_item><ht:news_item_title>{n}</ht:news_item_title><ht:news_item_url>https://news.example/{k}</ht:news_item_url></ht:news_item></item>'
                       for k, (t, n) in enumerate((('barish', 'Ayodhya mein barish'), ('lanka six', 'Lanka 6 ka naya hissa'), ('xbox', 'New console'))))
        got = funlook.searched('https://feed.example', ['Lanka 6'], lambda url: feed.encode())
        self.assertEqual([(x['text'], x['day']) for x in got], [('lanka six', '2026-12-15'), ('xbox', '2026-12-15')])


class WhatIsOld(Now):
    def test_time_only_makes_it_older(self):
        for x, state in ((thing(), 'rising'), (thing(seen=((3, 'a.example'), (70, 'b.example'))), 'everywhere'), (thing(seen=((31, 'a.example'), (40, 'b.example'))), 'old'), (thing(state='old'), 'old'), (thing(state='everywhere'), 'everywhere')):
            self.assertEqual(funnow.state_of(x), state)

    def test_the_weekly_look_sees_one_again(self):
        self.list_(thing(1, seen=((35, 'a.example'), (40, 'b.example'))), thing(2, 'Setu toot gaya', seen=((35, 'a.example'), (40, 'b.example'))))
        look = {'day': day(0), 'phrases': [{'text': 'lanka lag gayi', 'key': 'x', 'people': 4, 'channels': 2, 'channel': 'Nal', 'video': 'setu0000001', 'day': day(1), 'like': '', 'first': day(0)}]}
        self.assertEqual(funnow.seen_again(look), 1)
        self.assertEqual([x['state'] for x in funnow.items()], ['rising', 'old'])


class TheCheck(Now):
    def item(self, name='Lanka lag gayi', seen=None, **more):
        x = {'name': name, 'kind': 'phrase', 'words': name.lower(), 'how': 'A small mishap, then the line, said flat and calm.', 'state': 'rising', 'since': day(9), 'moments': ['fail', 'nonsense'], 'seen': seen}
        return {**x, **more}

    def web(self, url='https://news.example/a', ago=4, text='arre Lanka lag gayi', published=None, changed=None):
        self.page(url, text, day(published if published is not None else ago), changed is not None and day(changed) or None)
        return {'where': url.split('/')[2], 'url': url, 'day': day(ago)}

    SAW = {'C1': {'places': [{'where': 'comments under a video of Nal', 'url': 'https://v.example/1', 'day': day(1), 'of': 'channel Nal'}]}, 'V1': {'places': [{'where': 'a new video of Nal', 'url': 'https://v.example/1', 'day': day(2), 'of': 'channel Nal'}]},
           'S1': {'places': [{'where': 'the list of sounds', 'url': 'https://sounds.example', 'day': day(0), 'of': 'sounds'}]}}

    def one(self, x):
        good, _, bad = funnow.checked({'items': [x]}, self.SAW, read=self.read)
        return good[0] if good else bad[0][1]

    def test_two_places_that_have_nothing_to_do_with_each_other(self):
        self.assertEqual(self.one(self.item(seen=[{'from': 'C1'}, self.web()]))['moments'], ['fail'])
        self.assertEqual(len(self.one(self.item(seen=[{'from': 'C1'}, {'from': 'S1'}]))['seen']), 2)
        self.assertIn('1 place', self.one(self.item(seen=[{'from': 'C1'}, {'from': 'V1'}])))      # (his video and what is written under it)
        self.assertIn('1 place', self.one(self.item(seen=[self.web(), self.web('https://www.news.example/b')])))
        self.assertIn('no C9', self.one(self.item(seen=[{'from': 'C9'}, self.web()])))

    def test_a_page_that_is_not_there(self):
        self.pages['https://gone.example/x'] = 404
        self.pages['https://shut.example/x'] = 403
        self.assertIn('no such page', self.one(self.item(seen=[self.web(), {'where': 'x', 'url': 'https://gone.example/x', 'day': day(3)}])))
        got = self.one(self.item(seen=[self.web(), {'where': 'x', 'url': 'https://shut.example/x', 'day': day(3)}]))      # (a site that lets no program in: nothing is known against it)
        self.assertEqual([p.get('shut') for p in got['seen']], [None, True])

    def test_the_pages_own_date_counts(self):
        got = self.one(self.item(since=day(4), seen=[self.web(ago=4, published=200), self.web('https://memes.example/b', ago=5)]))
        self.assertEqual((got['since'], got['state'], [p['day'] for p in got['seen']]), (day(200), 'everywhere', [day(200), day(5)]))
        got = self.one(self.item(seen=[self.web(ago=4, published=200, changed=3), self.web('https://memes.example/b', ago=5)]))      # (a list that is kept up to date)
        self.assertEqual([p['day'] for p in got['seen']], [day(5), day(4)])
        self.assertIn('1 place', self.one(self.item(seen=[self.web(), {'where': 'x', 'url': 'https://b.example/x', 'day': 'last week'}])))

    def test_one_page_has_to_speak_of_it(self):
        self.assertIn('names it', self.one(self.item(seen=[self.web(text='mausam ka haal'), self.web('https://memes.example/b', text='cricket')])))
        self.assertIsInstance(self.one(self.item(seen=[self.web(text='mausam ka haal'), self.web('https://memes.example/b')])), dict)

    def test_what_is_left_out(self):
        two = [self.web(), self.web('https://memes.example/b')]
        self.assertIn('how it is used', self.one(self.item(seen=two, how='funny')))
        self.assertIn('kind', self.one(self.item(seen=two, kind='dance')))
        self.assertIn('adds nothing like that', self.one(self.item(seen=two, tags=['child'])))

    def test_the_answer_goes_two_ways(self):
        """One helper: the list for the editor, and the clip among it for the library; also for somebody without a list of places."""
        self.row('dhol', words='dhol baja do', kind='sound')
        d = self.dir / 'output' / 'trend-scout'
        d.mkdir()
        funnow.packet()
        clip = {'kind': 'meme', 'what': 'a man and his kitchen', 'feeling': 'fail', 's': 3, 'search': ['lanka lag gayi meme template']}
        save_json(d / 'found.json', {'game': 'Lanka 6', 'items': [self.item(seen=[self.web(), self.web('https://memes.example/b')], clip=clip),
                                                                  self.item('Dhol baja do', seen=[self.web('https://c.example/1', text='dhol baja do'), self.web('https://d.example/1')], clip=clip),
                                                                  self.item('Ek hi jagah', seen=[self.web()])]})
        self.assertEqual(funnow.take(lambda s: None, self.read), (2, 1))
        got = load_json(funnow.file_())
        self.assertEqual([(x['id'], x['name'], x.get('item')) for x in got['items']], [('N1', 'Lanka lag gayi', None), ('N2', 'Dhol baja do', 'dhol')])
        self.assertEqual((got['games'], got['left'][0][0]), ({'Lanka 6': day(0)}, 'Ek hi jagah'))
        self.assertEqual([(t['name'], t['kind'], t['now']) for t in load_json(fun.home() / 'popular.json')['things']], [('Lanka lag gayi', 'meme', True)])
        self.assertFalse((d / 'found.json').exists())
        self.assertFalse(funnow.waiting())

    def test_a_library_he_filled_himself_gets_only_the_clips_of_now(self):
        self.row('dhol')
        d = self.dir / 'output' / 'trend-scout'
        d.mkdir()
        funnow.packet()
        clip = {'kind': 'meme', 'feeling': 'fail', 's': 3, 'search': ['lanka lag gayi meme template']}
        save_json(d / 'found.json', {'items': [self.item(seen=[{'from': 'S1'}, self.web()], clip=clip)]})
        save_json(d / 'evidence.json', {**load_json(d / 'evidence.json'), 'saw': self.SAW})
        a = argparse.Namespace(popular=True, fill=False, right=None, wrong=None, status=False, again=False)
        with mock.patch.object(funnow, 'open_page', lambda url, read=None: ('ok', self.pages[url])), mock.patch.object(funfill, 'allowed', lambda: True):
            funfill.command(a)
            self.assertEqual(self.started, [('--popular',)])
            asked = []
            with mock.patch.object(funfill.fs, 'run', lambda every, doc, tools, stop: asked.extend(t['name'] for t in every)), mock.patch.object(funfill, 'look', lambda *x: 0):
                funfill.command(argparse.Namespace(**{**vars(a), 'fill': True}))
            self.assertEqual(asked, ['Lanka lag gayi'])        # (none of the first set's 150)
            self.out.truncate(0)
            funfill.command(argparse.Namespace(**{**vars(a), 'popular': False}))
        self.assertIn('stays as it is', self.out.getvalue())
        self.assertFalse(funfill.mine() or funfill.due())

    def test_a_broken_answer_is_said_and_kept(self):
        funnow.packet()
        f = self.dir / 'output' / 'trend-scout' / 'found.json'
        f.write_text('{"items": [,]}', encoding='utf-8')
        told = []
        self.assertEqual(funnow.take(told.append, self.read), (0, 0))
        self.assertIn('no good JSON', told[0])
        self.assertTrue(f.exists())

    def test_a_guess_waits_until_a_page_was_read(self):
        two = [self.web(), self.web('https://memes.example/b', ago=5)]
        guess = {**self.item(seen=two), 'guessed': True}
        self.assertEqual(self.one(guess)['waits'], funnow.GUESSED)
        self.assertEqual(self.one({**self.item(seen=two), 'waits': 'it was said about a real attack'})['waits'], 'it was said about a real attack')
        self.assertNotIn('waits', self.one(self.item(seen=two)))
        self.list_(thing(1, waits=funnow.GUESSED))
        funnow.packet()
        self.assertIn('ONLY GUESSED, so nobody may use them yet', (self.dir / 'output' / 'trend-scout' / 'input.txt').read_text(encoding='utf-8'))
        old = load_json(funnow.file_())['items']
        how = 'The fire is small, the voice is flat: that is the joke.'

        def after(x):
            good, again, _ = funnow.checked({'items': [x]}, self.SAW, read=self.read)
            return funnow.merged(old, good, again, day(0))[0]
        got = after({'again': 'N1', 'how': how, 'seen': [self.web()]})
        self.assertEqual((got['how'], got.get('waits')), (how, None))
        self.assertEqual(after({'again': 'N1', 'how': how, 'seen': [self.web(text='another page')]}).get('waits'), funnow.GUESSED)       # (the page doesn't name it)
        self.assertEqual(after({'again': 'N1', 'how': how, 'guessed': True, 'seen': [self.web()]}).get('waits'), funnow.GUESSED)
        self.assertIsNone(after(self.item(seen=two)).get('waits'))
        old = [thing(1)]
        got = after(guess)                                     # (what was read before stays over a guess)
        self.assertEqual((got['how'], got.get('waits')), (thing(1)['how'], None))
        old = [thing(1, waits='it was said about a real attack')]
        self.assertEqual(after(self.item(seen=two))['waits'], 'it was said about a real attack')

    def test_a_first_day_nobody_read_is_about(self):
        two = [self.web(), self.web('https://memes.example/b', ago=5)]
        got = self.one(self.item(since=day(90), seen=two))
        self.assertEqual((got['about'], got['state'], funnow.since_of(got)), (True, 'everywhere', f'about {funnow.day_of(day(90))}'))
        self.assertNotIn('about', self.one(self.item(since=min(p['day'] for p in two), seen=two)))

    def test_found_again_it_keeps_its_number(self):
        self.list_(thing(7, seen=((50, 'a.example'), (55, 'b.example'))), thing(8, 'Setu toot gaya', seen=((20, 'a.example'), (25, 'b.example'))))
        good, again, _ = funnow.checked({'items': [self.item('Lanka lag gayi', seen=[self.web(), {'from': 'S1'}]), self.item('Naya mazaak', seen=[self.web(text='naya mazaak'), {'from': 'S1'}]),
                                                   {'again': 'N8', 'seen': [{'from': 'S1'}], 'state': 'everywhere'}]}, self.SAW, read=self.read)
        got = funnow.merged(load_json(funnow.file_())['items'], good, again, day(0))
        self.assertEqual([(x['id'], x['since'], funnow.state_of(x)) for x in got], [('N7', day(55), 'rising'), ('N8', day(25), 'everywhere'), ('N9', min(day(4), day(9)), 'rising')])
        self.assertEqual(len(got[0]['seen']), 4)               # (nothing it was seen in is lost)


class TheHelperIsAsked(Now):
    def ask(self, *a, **k):
        return ' '.join(funnow.ask(*a, **k))

    def test_once_and_only_when_the_list_is_old(self):
        d = self.video_()
        self.assertIn('start one editkaro-trend-scout', self.ask(d))
        self.assertIn('asked already', self.ask(d))
        text = (self.dir / 'output' / 'trend-scout' / 'input.txt').read_text(encoding='utf-8')
        self.assertIn(f'at most {funnow.PAGES} searches', text)
        self.assertIn('Pushpak chori', text)
        self.list_(thing(), games={'Lanka 6': day(2)}, ago=2)
        (self.dir / 'output' / 'trend-scout' / 'evidence.json').unlink()
        self.assertEqual(self.ask(d), '')                      # (fresh, and this game's news are in it)

    def test_another_game_in_the_same_week_costs_four_pages(self):
        self.list_(thing(), games={'Lanka 6': day(2)}, ago=2)
        self.assertIn('start one', self.ask(self.video_('stream-kishkindha-10min')))
        text = (self.dir / 'output' / 'trend-scout' / 'input.txt').read_text(encoding='utf-8')
        self.assertIn(f'at most {funnow.GAME_PAGES} searches', text)

    def test_switched_off(self):
        self.cfg = {'fun_now': False}
        self.assertEqual(self.ask(self.video_()), '')
        self.assertFalse(funlook.due())
        self.assertIn('start one editkaro-trend-scout', self.ask(shelf_only=True))      # (EK-049: the first set of a new library is another switch)

    def test_the_packet_has_no_name_of_a_viewer_and_no_shelf(self):
        self.row('gada', words='gada ghuma do')
        v = [video(comments=[said(x, 'lanka lag gayi', name=f'@{n}', likes=50) for x, n in zip('abcde', ('vibhishan', 'kumbh', 'meghnad', 'mandodari', 'maricha'))])]
        save_json(funlook.file_(), {'day': day(0), 'videos': [{k: v[0][k] for k in ('id', 'title', 'channel', 'day')}], 'phrases': [{**p, 'first': day(0)} for p in funlook.phrases(v)], 'liked': funlook.liked(v)})
        funnow.packet()
        d = self.dir / 'output' / 'trend-scout'
        text = (d / 'input.txt').read_text(encoding='utf-8') + (d / 'evidence.json').read_text(encoding='utf-8') + funlook.file_().read_text(encoding='utf-8')
        self.assertIn('5 people', text)
        for x in ('vibhishan', 'kumbh', 'meghnad', 'mandodari', 'gada'):
            self.assertNotIn(x, text)

    def test_the_weekly_look_is_started_once_a_day_and_never_by_a_test(self):
        save_json(self.dir / 'fun' / 'sources.json', {'watch': ['https://videos.example/nal']})
        started = []
        with mock.patch.object(funlook.subprocess, 'Popen', lambda *a, **k: started.append(a)):
            self.assertFalse(funlook.beside())                 # (EDITKARO_LIBRARY=off)
            with mock.patch.dict('os.environ', {'EDITKARO_LIBRARY': 'on'}):
                self.assertTrue(funlook.beside())
                self.assertFalse(funlook.beside())
                save_json(funlook.file_(), {'day': day(3), 'begun': day(3)})
                self.assertFalse(funlook.beside())
                save_json(funlook.file_(), {'day': day(8), 'begun': day(8)})
                self.assertTrue(funlook.beside())
        self.assertEqual(len(started), 2)

    def test_a_look_goes_on_without_what_is_shut(self):
        save_json(self.dir / 'fun' / 'sources.json', {'watch': ['https://videos.example/nal'], 'feed': 'https://feed.example', 'popular': [{'url': 'https://sounds.example', 'each': r'<b>(?P<name>.*?)</b><i>(?P<url>.*?)</i>'}]})
        self.pages = {'https://sounds.example': '<b>Dhol</b><i>/dhol.mp3</i>'}
        v = video(comments=[said(x, 'lanka lag gayi') for x in 'abcde'])

        def read(url, **_):
            return self.read(url)
        with mock.patch.object(funlook, 'newest', lambda link, old=False: ([{'id': v['id']}], None)), mock.patch.object(funlook, 'with_comments', lambda i: v), \
                mock.patch.object(funlook, 'used', lambda new, say, troubles: troubles.append('Gemini has no free questions left today') or []):
            line = funlook.look(say=lambda s: None, read=read)
        self.assertIn('Gemini has no free questions', line)
        got = funlook.doc()
        self.assertEqual((len(got['phrases']), len(got['sounds']), got['searched'], got['day'], got.get('pid')), (1, 1, [], day(0), None))
        self.assertNotIn('comments', json.dumps(got['phrases']))
        self.assertIn('today already', funlook.look(say=lambda s: None, read=read))

    def test_what_the_look_saw_is_not_watched_a_second_time(self):
        save_json(funlook.file_(), {'day': day(0), 'used': [{'words': 'lanka lag gayi', 'kind': 'meme_full'}, {'words': 'likha hua', 'kind': 'joke_text'}]})
        self.assertEqual(funfresh.wanted_now({'watch': ['x']}, None), ['lanka lag gayi'])


class TheEditorReads(Now):
    def setUp(self):
        super().setUp()
        self.d = self.video_()
        self.row(words='quack quack')

    def brief(self, d=None):
        with mock.patch.object(fun, 'on', lambda *a: True):
            return '\n'.join(fun.lines(d or self.d, {'duration': 600.0}))

    def test_off_or_empty_is_the_input_of_before_letter_by_letter(self):
        before = self.brief()
        self.assertNotIn('LAUGH ABOUT NOW', before)
        self.list_(thing())
        self.assertNotEqual(self.brief(), before)
        self.cfg = {'fun_now': False}
        self.assertEqual(self.brief(), before)

    def test_every_other_video_is_as_before(self):
        walk = self.video_('stream-walk', gaming_kind='walkthrough')
        before = self.brief(walk)
        review = fun.lines(self.d, {'duration': 600.0})        # (no game in the timeline: a film review)
        self.list_(thing())
        self.assertEqual(self.brief(walk), before)
        self.assertEqual(fun.lines(self.d, {'duration': 600.0}), review)
        self.assertEqual(len(review), 1)

    def test_the_block(self):
        self.list_(thing(1), thing(2, 'Setu toot gaya', games=['Lanka VI'], state='everywhere'), thing(3, 'Pushpak late hai', kind='news', games=['Kishkindha']), thing(4, 'Purana dhol', state='old'),
                   *(thing(10 + k, f'Mazaak {"abcdefghijklmnopqrstuvwxyz"[k]}{k}') for k in range(26)))
        text = self.brief()
        self.assertIn('Only where the moment fits; none is fine; an old one is never told as if it were new.', text)
        rows = re.findall(r'^  (N\d+) ', text, re.M)
        self.assertEqual((rows[0], len(rows)), ('N2', funnow.OFFER))       # (this game's first)
        self.assertNotIn('N3', rows)
        self.assertIn('OLD BY NOW (leave them, or use one knowingly as an old one): Purana dhol', text)
        self.assertLess(text.index('WHAT KIND OF MOMENT'), text.index('LAUGH ABOUT NOW'))

    def test_the_list_he_can_read(self):
        self.list_(thing(1), thing(2, 'Purana dhol', state='old'))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            funnow.command(argparse.Namespace(look=False, ask=False, project=None, again=False))
        text = out.getvalue()
        for x in ('1 rising', '1 old by now', 'N1 Lanka lag gayi', 'since', 'how: A small mishap', 'seen: memes.example', 'OLD BY NOW'):
            self.assertIn(x, text)

    def test_a_guessed_one_waits_and_the_editor_never_gets_it(self):
        self.list_(thing(1))
        before = self.brief()
        self.list_(thing(1), thing(2, 'Setu toot gaya', waits=funnow.GUESSED))
        self.assertEqual(self.brief(), before)
        self.assertIn('waits and may not be used yet', funnow.check([{'id': 'U1', 'now': 'N2', 'why': 'the bridge of the hideout falls'}])[0][0])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            funnow.show()
        self.assertIn('WAITING (the editor does not get these)\n  N2 Setu toot gaya', out.getvalue())
        self.assertIn(f'waits: {funnow.GUESSED}', out.getvalue())
        self.assertIn('1 rising, 0 everywhere, 0 old by now, 1 wait', out.getvalue())
        self.list_(thing(2, 'Setu toot gaya', waits=funnow.GUESSED))
        self.assertNotIn('LAUGH ABOUT NOW', self.brief())      # (nothing but waiting ones: no block)

    def test_the_storyboard_says_why_the_critic_does_not_see_it(self):
        self.list_(thing(1))
        tl = {'fps': '25/1', 'tracks': {'V6': [{'graphic': 'fun', 'id': 'U1', 'rec_f': 50, 'len_f': 50, 'label': 'U1 joke: Lanka lag gayi'}]}, 'stops': []}
        jobs = [{'id': 'U1', 't': 2.0, 'text': 'Lanka lag gayi', 'kind': 'joke', 'now': 'N1', 'why': 'the kitchen of the hideout burns'}, {'id': 'U2', 't': 9.0, 'kind': 'sound', 'item': 'dhol', 'now': 'N1', 'why': 'the second fire'}, {'id': 'U3', 't': 1.0, 'kind': 'joke'}]
        plain = fun.story_rows(tl)
        tl['fun_now'] = funnow.for_story(jobs)
        rows = [x[1] for x in fun.story_rows(tl)]
        self.assertIn('People laugh about this now: "Lanka lag gayi"', rows[0])
        self.assertIn('Why here: the kitchen of the hideout burns', rows[0])
        self.assertIn('The sound dhol', rows[1])
        self.assertEqual(fun.story_rows(tl, now=False), plain)
        self.assertNotIn('laugh about', ' '.join(fun.critic_lines(self.d, tl)))


class TheRuleOfNow(TheRules):
    """The rules of the fun layer hold as before; a trend needs its reason."""

    def setUp(self):
        super().setUp()
        (self.dir / 'fun').mkdir(exist_ok=True)
        save_json(funnow.file_(), {'day': day(0), 'items': [thing(1), thing(2, 'Purana dhol', state='old')]})
        p = mock.patch.object(funnow, 'settings', lambda: {})
        p.start()
        self.addCleanup(p.stop)

    def test_a_trend_needs_its_reason(self):
        x = {'id': 'U1', 'kind': 'joke', 'text': 'Lanka lag gayi', 'anchor': {'event': 'F01'}, 'now': 'N1'}
        self.assertIn('why does "Lanka lag gayi" fit', self.check(x)[1][0])
        self.assertEqual(self.check({**x, 'why': 'his hideout burns down'})[1], [])
        self.assertIn('not on the list', self.check({**x, 'now': 'N9', 'why': 'his hideout burns down'})[1][0])

    def test_an_old_one_is_named(self):
        x = {'id': 'U1', 'kind': 'joke', 'text': 'Purana dhol baja', 'anchor': {'event': 'F01'}}
        self.assertIn('is old by now', ' '.join(self.check(x)[2]))
        self.assertIn('as an old friend', ' '.join(self.check({**x, 'now': 'N2', 'why': 'his friend tells it every week'})[2]))


class OneHelper(unittest.TestCase):
    def test_the_one_before_is_gone(self):
        self.assertTrue((ROOT / '.claude' / 'agents' / 'editkaro-trend-scout.md').exists())
        self.assertFalse((ROOT / '.claude' / 'agents' / 'editkaro-meme-scout.md').exists())
        for f in [*(ROOT / 'editkaro').glob('*.py'), *(ROOT / '.claude').rglob('*.md'), ROOT / 'docs' / 'architecture.md', ROOT / 'CLAUDE.md']:
            self.assertNotIn('meme-scout', f.read_text(encoding='utf-8'), f.name)

    def test_no_place_is_named_in_the_code(self):
        for f in ('funnow.py', 'funlook.py'):
            text = (ROOT / 'editkaro' / f).read_text(encoding='utf-8')
            self.assertEqual(set(re.findall(r'https?://([\w.]+)', text)) - {'www.youtube.com'}, set())

    def test_a_streams_steps_ask_for_it(self):
        self.assertIn('funnow.ask(pdir)', (ROOT / 'editkaro' / 'stream.py').read_text(encoding='utf-8'))
        self.assertTrue(stream.entertains({}))
        self.assertTrue(funfetch.sources is not None)


if __name__ == '__main__':
    unittest.main()
