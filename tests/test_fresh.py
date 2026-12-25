"""EK-024: newer and clearer official footage (editkaro/fresh.py, sameshot.py, linknames.py). All made up: Ramayan titles, a
studio's channel, stand-ins for TMDB, YouTube's feed and its preview answers; no internet, your own library is never opened."""
import datetime
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import assets, broll, fresh, library, libraryfirst as lfirst, linknames, lowquality, research, sameshot, youtube  # noqa: E402
from tests import test_library as tl, test_librarytree as tt  # noqa: E402

STUDIO = 'UC' + 'r' * 22
CHANNELS = [('Ramayan Studio', False, STUDIO), ('Vanar Films', False, None), ('Sagar', True, None)]
TODAY = datetime.date(2030, 6, 15)


def video(vid, title, date='2030-06-10', kind='Clip', official=True, **kw):
    """One of TMDB's videos."""
    return {'site': 'YouTube', 'key': vid.ljust(11, '0'), 'name': title, 'type': kind, 'official': official,
            'published_at': f'{date}T10:00:00.000Z', 'size': 1080, **kw}


def entry(vid, title, date='2030-06-12', short=False):
    vid = vid.ljust(11, '0')
    return (f'<entry><yt:videoId>{vid}</yt:videoId><title>{title}</title>'
            f'<link rel="alternate" href="https://www.youtube.com/{"shorts/" if short else "watch?v="}{vid}"/>'
            f'<author><name>Ramayan Studio</name></author><published>{date}T10:00:00+00:00</published></entry>')


class Web(tt.Services):
    """TMDB with videos, the studio's feed, and who posted a video."""

    def __init__(self):
        super().__init__()
        self.videos, self.released, self.entries, self.by = {}, {}, [], {}

    def tmdb(self, url, p):
        d = super().tmdb(url, p)
        if 'videos' in str(p.get('append_to_response')):
            key = '/'.join(url.rsplit('/', 2)[1:])
            d['videos'] = {'results': self.videos.get(key, [])}
            d['release_date' if key.startswith('movie') else 'last_air_date'] = self.released.get(key, '1988-01-01')
        return d

    def get(self, url, params=None):
        name = 'feed' if url == fresh.FEED else 'who posted'
        self.asked.append((name, str(params)))
        if name in self.down:
            raise urllib.error.HTTPError(url, 404 if name == 'feed' else 503, 'no answer', {}, None)
        if name == 'feed':
            return f"<feed><title>x</title>{''.join(self.entries)}</feed>".encode()
        vid = params['url'].rsplit('=', 1)[1]
        got = next((v['name'] for vs in self.videos.values() for v in vs if v['key'] == vid), 'x')
        return json.dumps({'title': got, 'author_name': self.by.get(vid[:4].rstrip('0'), 'Ramayan Studio')}).encode()

    def count(self, who):
        return sum(1 for w, _ in self.asked if w == who)


class FreshBase(tt.TreeBase):
    def setUp(self):
        super().setUp()
        self.web = Web()
        listed = mock.MagicMock(side_effect=lambda q, **k: [dict(h) for h in self.hits])
        self.hits, self.searches = [], listed
        for p in (mock.patch.dict('os.environ', {'EDITKARO_FRESH': ''}), mock.patch.object(tt.lt, '_ask', self.web),
                  mock.patch.object(fresh, '_get', self.web.get),
                  mock.patch.object(fresh, 'settings', lambda: self.cfg), mock.patch.object(lowquality, 'settings', lambda: self.cfg),
                  mock.patch.object(fresh, '_today', lambda: TODAY), mock.patch.object(assets, 'official_list', lambda: CHANNELS),
                  mock.patch.object(assets, 'youtube_search', listed), mock.patch.object(youtube, 'resting', lambda: False)):
            p.start()
            self.addCleanup(p.stop)
        self.source('yt:clip87', 'Ramayan (1987): Hanuman carries the mountain', [
            (0.0, 6.0, 'Hanuman', 'Hanuman carries the mountain', 'action', 'wide')], official=True)
        library.remember('yt:clip87', {'channel': 'Ramayan Studio', 'fetched': '2030-05-01'})
        self.sorted_()
        with library.connect(write=True) as con:
            con.execute("UPDATE sources SET discovered = '2030-05-01'")
        self.items = [tl._item('P1', 1, 'scene', what='Hanuman leaps over the ocean'),
                      tl._item('P2', 2, 'vibe', who='Ravan (Arvind Trivedi)', what='Ravan laughing on his throne')]
        self.plan(*self.items)

    def run_(self, everything=False, dry=False, covered=('P1', 'P2')):
        return self.say(fresh.run, self.pdir, self.items, self.snap('proj'), set(covered), everything, dry)

    def new87(self, *vs):
        self.web.videos['tv/1'] = list(vs)

    def row(self, tid='film:ramayan-1987'):
        with library.connect() as con:
            return fresh.checks(con).get(tid)


class WhenATitleIsDue(FreshBase):
    def test_a_new_title_after_7_days_an_old_one_after_30(self):
        def days(released, year=None):
            return (fresh.next_day(released, year, TODAY) - TODAY).days
        self.assertEqual(days('1987-01-25'), 30)
        self.assertEqual(days('2029-06-15'), 7)                                          # out a year ago
        self.assertEqual(days('2028-11-01'), 30)                                         # more than 18 months ago
        self.assertEqual(days('2031-01-01'), 7)                                          # not out yet
        self.assertEqual((days(None, 2030), days(None, 1987), days(None)), (7, 30, 30))
        self.cfg.update(fresh_days_new=2, fresh_days_old=90)
        self.assertEqual((days('2030-06-01'), days('1987-01-25')), (2, 90))

    def test_a_title_checked_a_moment_ago_is_not_asked_and_still_offers_what_was_found(self):
        self.new87(video('new1', 'Hanuman leaps over the ocean | Official Clip'))
        doc, _ = self.run_()
        self.assertEqual([v['id'] for v in doc['videos']], ['new10000000'])
        self.assertEqual((self.row()['last'], self.row()['next']), ('2030-06-15', '2030-07-15'))     # an old title: 30 days
        n = len(self.web.asked)
        fresh.path_of(self.pdir).unlink()                                                # the next video of his, the same day
        doc, text = self.run_()
        self.assertEqual(len(self.web.asked), n)
        self.assertEqual([v['id'] for v in doc['videos']], ['new10000000'])
        self.assertIn('0 checked now, 1 not due yet', text)

    def test_fresh_footage_asks_whatever_the_date(self):
        self.run_()
        n = self.web.count('tmdb')
        self.new87(video('new2', 'Hanuman leaps | Official Clip', '2030-06-14'))
        _, text = self.run_()
        self.assertEqual(self.web.count('tmdb'), n)
        doc, text = self.run_(everything=True)
        self.assertGreater(self.web.count('tmdb'), n)
        self.assertEqual([v['id'] for v in doc['videos']], ['new20000000'])

    def test_he_said_fresh_footage_for_this_video(self):
        self.assertFalse(fresh.asked_for(self.pdir))
        (self.pdir / 'project.json').write_text(json.dumps({'fresh': True}), encoding='utf-8')
        self.assertTrue(fresh.asked_for(self.pdir))


class TheCheck(FreshBase):
    def test_a_new_official_video_is_offered_for_the_place_it_shows_and_the_rest_is_one_line(self):
        self.new87(video('new1', 'Hanuman leaps over the ocean | Official Clip'), video('new2', 'Sita in the garden | Official Clip'),
                   video('new3', 'The bridge | Official Clip'))
        doc, text = self.run_()
        self.assertEqual([(v['id'], v['for'], v['why']) for v in doc['videos']], [('new10000000', ['P1'], 'new')])
        self.assertIn('Ramayan (1987): "Hanuman leaps over the ocean | Official Clip" (10 Jun 2030, Ramayan Studio): to the judge, '
                      "beside your library's clips, at P1", text)
        self.assertIn('Ramayan (1987): 2 newer official videos, not needed here', text)

    def test_official_is_our_own_list_never_a_word(self):
        self.new87(video('fan1', 'Hanuman leaps | Official Clip'), video('new1', 'Hanuman smiling | Clip'))
        self.web.by['fan1'] = 'Hanuman Official Fans'
        doc, _ = self.run_()
        self.assertEqual([v['id'] for v in doc['videos']], ['new10000000'])
        self.assertEqual([v['id'] for v in self.row()['found']], ['new10000000'])
        self.assertTrue(assets.is_official('Sagar', None))                                # a name in quotes: exactly that
        self.assertFalse(assets.is_official('Sagar fan edits', None))
        self.assertTrue(assets.is_official('renamed', None, channel_id=STUDIO))

    def test_the_feed_of_the_studio_gives_what_tmdb_does_not_have(self):
        self.web.entries = [entry('fee1', 'Ramayan (1987) | Hanuman burns Lanka &amp; laughs'), entry('fee2', 'Ramayan (1987) Hanuman', short=True),
                            entry('fee3', 'Krishna Leela | Hanuman comes'), entry('fee4', 'Ramayan (2026) | Hanuman | Clip')]
        doc, _ = self.run_()
        self.assertEqual([(v['id'], v['title']) for v in doc['videos']], [('fee10000000', 'Ramayan (1987) | Hanuman burns Lanka & laughs')])

    def test_a_feed_that_fails_never_stops_it_and_yt_dlp_is_the_second_way(self):
        self.web.down = {'feed'}
        self.new87(video('new1', 'Hanuman leaps | Official Clip'))
        with mock.patch.object(assets, 'ytdlp', lambda *a, **k: mock.Mock(stdout='', returncode=1)):
            doc, _ = self.run_()
        self.assertEqual([v['id'] for v in doc['videos']], ['new10000000'])
        self.assertEqual(self.web.count('feed'), 2)                                      # one more try, then on
        lines = 'lst10000000\tRamayan (1987) | Hanuman in the garden\t20300611\tRamayan Studio\n'
        with mock.patch.object(assets, 'ytdlp', lambda *a, **k: mock.Mock(stdout=lines, returncode=0)):
            doc, _ = self.run_(everything=True)
        self.assertIn('lst10000000', [v['id'] for v in doc['videos']])

    def test_when_nobody_answers_it_is_asked_again_next_time(self):
        self.web.down = {'feed', 'tmdb', 'wikidata'}
        with mock.patch.object(assets, 'ytdlp', lambda *a, **k: mock.Mock(stdout='', returncode=1)):
            doc, text = self.run_()
        self.assertIsNone(self.row())
        self.assertIn('no answer about Ramayan (1987): asked again next time', text)

    def test_at_most_2_for_a_title(self):
        self.new87(*[video(f'n{k}', f'Hanuman leaps, part of day {k} | Official Clip', f'2030-06-0{k}') for k in range(1, 6)])
        doc, text = self.run_()
        self.assertEqual([v['id'][:2] for v in doc['videos']], ['n5', 'n4'])
        self.assertIn('3 newer official videos, not needed here', text)

    def test_no_interviews_no_old_ones_and_none_the_library_has(self):
        self.new87(video('int1', 'Hanuman interview | Official Clip'), video('old1', 'Hanuman leaps | Official Clip', '2030-01-02'),
                   video('clip87', 'Hanuman leaps | Official Clip'), video('nof1', 'Hanuman leaps', official=False))
        library.remember('yt:clip8700000', {'title': 'Hanuman leaps'})
        doc, _ = self.run_()
        self.assertEqual(doc['videos'], [])

    def test_an_advert_that_is_only_a_slogan_is_left_out(self):
        for name, want in (('Leaps of joy.', 0), ('The Rise of Arjun', 0), ('Leaps of joy | Official Clip', 1), ('Over the ocean he leaps', 2), ('Hanuman.', 3)):
            v = {'title': name, 'kind': 'clip'}
            self.assertEqual(fresh.fits(self.items[0], v, 'Ramayan') if name != 'Hanuman.' else
                             fresh.fits(tl._item('P3', 3, 'vibe', who='Hanuman (Dara Singh)', what='Hanuman'), v, 'Ramayan'), want, name)
        ravan = tl._item('P4', 4, 'vibe', who='King Ravan (Arvind Trivedi)', what='his throne')          # one telling word of a name
        self.assertEqual([fresh.fits(ravan, {'title': t, 'kind': 'teaser'}, 'Ramayan') for t in ('The Rage of Ravan', 'A King is Born')], [2, 0])
        for name in ('The #1 movie in India', 'Get your tickets now', 'A Conversation with Dara Singh', 'Dara Singh on playing Hanuman'):
            self.assertFalse(fresh.usable({'title': name, 'kind': 'trailer'}), name)

    def test_a_game_is_asked_of_its_studio_alone_and_a_title_with_nobody_to_ask_says_so(self):
        self.items[:] = [{**tl._item('P6', 6, 'vibe', who='Hanuman', what='Hanuman leaps', film=('Lanka Fighters', 2023)),
                          'subject': {'type': 'referenced_film', 'title': 'Lanka Fighters', 'year': 2023, 'who': 'Hanuman', 'medium': 'game'}}]
        self.plan(*self.items)
        library.remember('yt:clip87', {'channel': 'Some uploader'})                       # (its franchise's channel counts too)
        _, text = self.run_(covered=())
        self.assertIn('1 without an official channel to ask', text)
        library.remember('yt:game', {'channel': 'Ramayan Studio', 'official': True})
        self.web.entries = [entry('gam1', 'Lanka Fighters gameplay trailer: Hanuman')]
        before = self.web.count('tmdb')
        doc, _ = self.run_(covered=())
        self.assertEqual([v['id'] for v in doc['videos']], ['gam10000000'])
        self.assertEqual(self.web.count('tmdb'), before)

    def test_what_tmdb_said_is_forgotten_after_6_months(self):
        with library.connect(write=True) as con:
            con.execute("INSERT INTO checks (title, name, last, next, found) VALUES ('film:old', 'Old', '2029-11-01', '2029-12-01', '[]')")
            con.execute("INSERT INTO checks (title, name, last, next, found) VALUES ('film:lately', 'Lately', '2030-05-01', '2030-06-01', '[]')")
        self.run_()
        self.assertIsNone(self.row('film:old'))
        self.assertIsNotNone(self.row('film:lately'))

    def test_a_dry_run_writes_nothing(self):
        self.new87(video('new1', 'Hanuman leaps | Official Clip'))
        doc, _ = self.run_(dry=True)
        self.assertEqual(len(doc['videos']), 1)
        self.assertIsNone(self.row())
        self.assertFalse(fresh.path_of(self.pdir).exists())
        self.assertEqual(self.searches.call_count, 0)

    def test_the_command_says_when_a_title_was_checked_and_what_is_new(self):
        self.new87(video('new1', 'Hanuman leaps | Official Clip'))
        with mock.patch.object(sys, 'argv', ['library', '--fresh', 'Ramayan (1987)']):
            _, text = self.say(library.main)
        self.assertIn('Ramayan (1987): never checked before', text)
        self.assertIn('* 10 Jun 2030  Hanuman leaps | Official Clip (Ramayan Studio)', text)
        _, text = self.say(fresh.report, 'Ramayan (1987)')
        self.assertIn('last checked 15 Jun 2030 (today), due again 15 Jul 2030', text)
        self.assertNotIn('* 10 Jun', text)                                                # known by now
        _, text = self.say(fresh.report)
        self.assertIn('Ramayan (1987): last checked 15 Jun 2030, next 15 Jul 2030, 1 official video(s) your library does not have', text)
        self.assertIn('your library has no title "Sholay"', self.say(fresh.report, 'Sholay')[1])


class TheSearch(FreshBase):
    """A whole search of a video whose places the library covers."""

    def setUp(self):
        super().setUp()
        self.cfg['library_climb'] = False
        research.write_inputs(self.pdir)
        self.new87(video('new1', 'Hanuman leaps over the ocean | Official Clip'))
        self.fetched, self.looked = [], {'title': 'x', 'channel': 'Ramayan Studio', 'height': 1080, 'width': 1920, 'duration': 90.0}

        def fetch(h, film, seen):
            self.fetched.append(h['id'])
            self.source(f"yt:{h['id']}", h['title'], [], official=True)
            return self.src(f"yt:{h['id']}", official=True)

        def match(sources, texts, dur, want_text=False, n=6):
            return [{'asset': s['asset'], 'title': s['title'], 'official': s['official'], 'in': 1.0, 'out': 4.0, 'shot': [0.0, 5.0],
                     'at': 2.0, 'score': 0.3, 'z': 1.0} for s in sources][:n], 'weak' if sources else 'none'
        for p in (mock.patch.object(broll, 'check_plan', lambda pdir, quiet=True: ({'items': self.items}, [])),
                  mock.patch.object(broll, 'sheets', lambda *a, **k: 0), mock.patch.object(research, 'map_pool', lambda *a, **k: {}),
                  mock.patch.object(research, 'library_source', lambda aid: self.src(aid, library=True)),
                  mock.patch('editkaro.moments.candidates', match), mock.patch.object(broll, '_fetch_source', fetch),
                  mock.patch.object(assets, 'video_info', lambda site, key: dict(self.looked)),
                  mock.patch.object(broll, '_prefetch_copies', lambda hits, seen: None)):
            p.start()
            self.addCleanup(p.stop)

    def src(self, aid, official=False, **kw):
        return {'asset': aid, 'title': assets.asset(aid)['title'], 'official': official or bool(assets.asset(aid).get('official')),
                'fp': {'shots': [[0.0, 9.0]]}, 'video': 'v.mp4', 'found': True, **kw}

    def search(self):
        return self.say(broll.search_all, self.pdir)

    def test_the_new_video_goes_to_the_judge_beside_the_librarys_clip_and_the_place_stays_covered(self):
        finds, _ = self.search()
        f = finds['P1']
        self.assertTrue(f['library_only'])
        shown = [c for c in f['candidates'] if not c.get('whole')][:broll.SHEET_SHOWN]
        self.assertEqual((shown[0]['asset'], shown[0]['library']), ('yt:leap', True))
        new = next(c for c in shown if c['asset'] == 'yt:new10000000')
        self.assertEqual(broll._source_kind(new), 'NEW, out 10 Jun 2030 (official)')
        self.assertIn('yt:new10000000', [c['asset'] for c in f['candidates'] if c.get('whole')])       # ... and shown whole
        self.assertNotIn('yt:new10000000', [c['asset'] for c in finds['P2']['candidates']])           # Ravan's place: not his
        self.assertEqual(self.fetched, ['new10000000'])
        self.assertEqual(self.searches.call_count, 0)                                                   # no YouTube search

    def test_nothing_is_searched_twice_and_fresh_footage_opens_only_the_places_with_something_new(self):
        self.search()
        self.assertIn('nothing new to search', self.say(lambda: ((self.pdir / 'broll' / 'judge-01.txt').write_text('x'), broll.search_all(self.pdir)))[1])
        self.new87(video('new1', 'x'), video('new2', 'Ravan laughing in his court | Official Clip', '2030-06-14'))
        go, text = self.say(fresh.now, self.pdir)
        self.assertTrue(go)
        seen, real = [], broll.search_item
        with mock.patch.object(broll, 'search_item', lambda it, *a, **k: (seen.append(it['id']), real(it, *a, **k))[1]):
            finds, _ = self.search()
        self.assertEqual(seen, ['P2'])
        self.assertIn('yt:new20000000', [c['asset'] for c in finds['P2']['candidates']])

    def test_an_edit_searched_before_is_left_as_it_is(self):
        (self.pdir / 'broll').mkdir(exist_ok=True)
        (self.pdir / 'broll' / 'finds.json').write_text(json.dumps({'P1': {'what': 'x', 'candidates': []}}), encoding='utf-8')
        self.web.asked.clear()
        self.search()
        self.assertEqual((self.web.asked, self.fetched), ([], []))

    def test_off_or_in_a_hurry_nothing_is_asked(self):
        for cfg, project in (({'library_fresh': False}, {}), ({}, {'library_fresh': False}), ({}, {'research': 'quick'})):
            self.cfg.pop('library_fresh', None)
            self.cfg.update(cfg)
            (self.pdir / 'project.json').write_text(json.dumps(project), encoding='utf-8')
            self.web.asked.clear()
            self.assertFalse(fresh.on(self.pdir))
            self.say(fresh.at_search, self.pdir, self.items, {}, self.snap('proj'), {'P1'})
            self.assertEqual(self.web.asked, [])
            self.assertNotIn('fresh', self.items[0])

    def test_a_short_or_a_whole_programme_is_left_out_for_good(self):
        self.looked.update(height=1920, width=1080)
        self.search()
        self.assertEqual((self.fetched, fresh.marks(self.pdir)), ([], {}))

    def test_a_video_not_shown_in_his_country_is_said_and_never_offered_again(self):
        self.looked = {'error': 'ERROR: [youtube] new1: The uploader has not made this video available in your country'}
        _, text = self.search()
        self.assertIn('left out, not shown in your country', text)
        self.assertEqual((self.fetched, fresh.marks(self.pdir)), ([], {}))
        self.run_(everything=True)                                                         # asked again, and still known
        self.assertEqual(fresh.marks(self.pdir), {})
        self.assertEqual(self.row()['found'][0]['out'], 'not shown in your country, or taken down')

    def test_a_refused_video_leaves_the_librarys_clips(self):
        self.looked = {'error': "Sign in to confirm you're not a bot"}
        finds, text = self.search()
        self.assertIn('could not be read now', text)
        self.assertEqual(self.run_(everything=True)[0]['videos'][0]['id'], 'new10000000')  # the next time it is there again
        self.assertEqual(self.fetched, [])
        self.assertTrue(finds['P1']['library_only'])
        self.assertEqual(finds['P1']['candidates'][0]['asset'], 'yt:leap')


class AnOfficialClip(FreshBase):
    """The climb: what is taken for a character without an official clip."""

    def climb(self, *listed):
        self.source('yt:fan', 'Ramayan (1987) Jatayu fan pack', [(0.0, 6.0, 'Jatayu', 'Jatayu flies over the forest', 'action', 'wide')])
        item = tl._item('P7', 7, 'vibe', who='Jatayu (Bhushan Lakhandri)', what='Jatayu flying')
        self.plan(item)
        rows = [{'id': i, 'title': t, 'date': '2029-01-01', 'kind': k, 'height': 1080} for i, t, k in listed]
        with library.connect(write=True) as con:
            con.execute('DELETE FROM climbs')
        got = fresh.climb(self.pdir, [item], self.snap('proj'), {'P7'}, {'film:ramayan-1987': rows})
        return got[0]['found'], self.searches.call_count

    def test_a_clip_that_names_him_first_then_a_search_then_a_featurette_never_the_actor(self):
        talk = ('t', 'Bhushan Lakhandri on the wings', 'featurette')
        making = ('m', 'Introducing Jatayu Featurette', 'featurette')
        self.assertEqual(self.climb(talk, making, ('c', 'Jatayu fights Ravan', 'clip')), (['c'], 0))     # no search needed
        self.hits = [{'id': 'h1', 'title': 'Jatayu | Ramayan (1987)', 'channel': 'Ticked Trailers', 'official': True, 'duration': 60.0},
                     {'id': 'h2', 'title': 'Unleashing the Jatayu | Ramayan (1987)', 'channel': 'Ramayan Studio', 'official': True, 'duration': 60.0}]
        self.assertEqual(self.climb(talk, making), (['h2'], 1))                                          # our own list, not the tick
        self.hits = []
        self.assertEqual(self.climb(talk, making), (['m'], 2))
        self.assertEqual(self.climb(talk), ([], 3))


class TheSameShot(FreshBase):
    """Fingerprints made up: a shot is a row of pictures; the official one shows it 20 seconds later."""

    def prints(self, aid, times, vecs, model='m'):
        d = self.lib / aid.replace(':', '/')
        d.mkdir(parents=True, exist_ok=True)
        (d / 'frames.json').write_text(json.dumps({'model': model, 'fps': 25, 'shots': [[0, 99]], 'frames': [
            {'t': t, 'shot': 0, 'dark': False, 'text': 0.0} for t in times]}), encoding='utf-8')
        np.save(d / 'frames.npy', np.array(vecs, np.float16))

    def setUp(self):
        super().setUp()
        rng = np.random.default_rng(3)
        self.shot = rng.normal(size=(5, 64))
        self.other = rng.normal(size=(30, 64))
        self.source('yt:pack', 'Hanuman fan pack', [(0.0, 4.2, 'Hanuman', 'Hanuman bows to Ram', 'charming', 'close')])
        self.prints('yt:pack', [0, 1, 2, 3, 4], self.shot)
        self.source('yt:off', 'Ramayan (1987) | Ram and Hanuman | Clip', [], official=True)

    def official(self, like=0.02, model='m'):
        vecs = self.other.copy()
        vecs[20:25] = self.shot + np.random.default_rng(4).normal(size=(5, 64)) * like
        self.prints('yt:off', list(range(30)), vecs, model)

    def test_the_same_pictures_are_found_with_their_seconds_and_lend_their_words(self):
        self.official()
        got = sameshot.look(['yt:off'])
        self.assertEqual([(p['low'], p['better'], p['at'], p['step']) for p in got], [('yt:pack', 'yt:off', 20.0, 2)])
        self.assertEqual(sameshot.link(got, 'proj'), 1)
        self.assertEqual(sameshot.link(got, 'proj'), 0)                                   # again: nothing twice
        m = library.load_map('yt:off')
        self.assertEqual((m['by'], m['stretches'][0]['a'], m['stretches'][0]['what']), ('same pictures as yt:pack', 20.0, 'Hanuman bows to Ram'))
        self.assertFalse(research.mapped_whole('yt:off'))                                  # it still waits for its own map
        item = tl._item('P1', 1, 'vibe', what='Hanuman bows to Ram')
        snap = self.snap()
        top = [c['asset'] for c in snap.rank(item, ['Hanuman', 'Dara Singh'], ['Ramayan'], True, n=9)[0]]
        self.assertIn('yt:off', top)
        self.assertNotIn('yt:pack', top)                                                   # the clearer one instead
        with library.connect() as con:                                                     # ... the old one stays
            self.assertEqual(con.execute("SELECT status FROM sources WHERE id = 'yt:pack'").fetchone()[0], 'ok')

    def test_the_old_one_comes_back_when_he_says_so_or_the_setting_is_off_or_all_is_undone(self):
        self.official()
        sameshot.link(sameshot.look(['yt:off']))
        item = tl._item('P1', 1, 'vibe', what='Hanuman bows to Ram')
        self.assertEqual(self.snap().better_copy('yt:pack', 0.0, item), 'yt:off')
        self.cfg['library_climb'] = False
        self.assertIsNone(self.snap().better_copy('yt:pack', 0.0, item))
        self.cfg.pop('library_climb')
        self.assertEqual(sameshot.undo('yt:pack'), 1)
        self.assertIsNone(self.snap().better_copy('yt:pack', 0.0, item))
        self.assertIsNone(library.load_map('yt:off'))
        self.assertEqual(sameshot.look(['yt:off']), [])                                    # never offered as the same again
        with library.connect(write=True) as con:
            con.execute('DELETE FROM better_copies')
        with mock.patch.object(sys, 'argv', ['library', '--clearer']):
            self.assertIn('1 moment(s) of unofficial', self.say(library.main)[1])
        with mock.patch.object(sys, 'argv', ['library', '--clearer', '--undo']):
            self.assertIn('1 link(s) by pictures forgotten', self.say(library.main)[1])
        self.assertIsNone(library.load_map('yt:off'))

    def test_when_unsure_it_is_not_the_same(self):
        self.official(like=0.35)                                                           # alike, not the same
        self.assertEqual(sameshot.look(['yt:off']), [])
        self.official(model='another')                                                     # another model's numbers
        self.assertEqual(sameshot.look(['yt:off']), [])
        self.official()
        self.assertIsNone(sameshot.compare(sameshot._load('yt:pack', assets.asset('yt:pack')),
                                           sameshot._load('yt:off', assets.asset('yt:off')), 0.0, 1.2))      # two frames

    def test_official_is_a_channel_of_our_list_not_a_tick(self):
        self.official()
        library.remember('yt:off', {'channel': 'Funny Trailers', 'title': 'Ramayan (1987) | Official Clip'})     # ticked, but no studio
        self.assertEqual(sameshot.look(['yt:off']), [])
        library.remember('yt:off', {'channel': 'Ramayan Studio'})
        self.assertEqual(len(sameshot.look(['yt:off'])), 1)

    def test_a_small_official_copy_is_not_clearer(self):
        self.official()
        library.remember('yt:pack', {'height': 1080})
        got = sameshot.look(['yt:off'])                                                     # (its size is not known yet)
        sameshot.link(got)
        item = tl._item('P1', 1, 'vibe', what='Hanuman bows to Ram')
        self.assertEqual(self.snap().better_copy('yt:pack', 0.0, item), 'yt:off')
        library.remember('yt:off', {'height': 480})                                        # measured since
        self.assertIsNone(self.snap().better_copy('yt:pack', 0.0, item))
        self.assertEqual(sameshot.look(['yt:off']), [])
        library.remember('yt:off', {'height': 798})                                        # a wide picture: 1920 x 798
        self.assertEqual(self.snap().better_copy('yt:pack', 0.0, item), 'yt:off')

    def test_a_title_card_cut_in_between_is_not_the_same_stretch(self):
        self.official()
        off = self.lib / 'yt' / 'off'
        meta = json.loads((off / 'frames.json').read_text(encoding='utf-8'))
        meta['frames'][20]['text'] = 0.9                                                   # its first picture is a title card
        (off / 'frames.json').write_text(json.dumps(meta), encoding='utf-8')
        self.assertEqual(sameshot.look(['yt:off']), [])

    def test_a_shot_of_another_film_is_never_compared(self):
        self.official()
        with library.connect(write=True) as con:
            con.execute("INSERT INTO source_subjects (source, subject, by) VALUES ('yt:pack', 'film:mahabharat-2013', 'you')")
            con.execute("INSERT OR IGNORE INTO source_subjects (source, subject, by) VALUES ('yt:off', 'film:ramayan-1987', 'you')")
        self.assertEqual(sameshot.look(['yt:off']), [])


class HisLinks(FreshBase):
    LINK = 'https://x.com/someone/status/1234567890'

    def test_a_link_keeps_the_name_of_its_place_and_is_found_by_it(self):
        library.remember('x:1234567890', {'source': 'x', 'url': self.LINK, 'title': 'post on X: wow', 'folder': 'x/1234567890'})
        self.items[0]['sources'] = [self.LINK]
        self.assertEqual(linknames.keep_all(self.pdir, self.items, {}), 1)
        self.assertEqual(linknames.keep_all(self.pdir, self.items, {}), 0)
        rec = assets.asset('x:1234567890')
        self.assertEqual(linknames.said(rec), 'Hanuman (Dara Singh) in Ramayan (1987)')
        with library.connect() as con:
            self.assertEqual({r[0] for r in con.execute("SELECT subject FROM source_subjects WHERE source = 'x:1234567890'")},
                             {'character:hanuman', 'person:dara-singh', 'film:ramayan-1987'})
        self.assertIn('Hanuman', next(v['title'] for v in self.snap().videos if v['id'] == 'x:1234567890'))

    def test_a_reference_no_place_took_keeps_its_own_words(self):
        library.remember('x:1234567890', {'source': 'x', 'url': self.LINK})
        n = linknames.keep_all(self.pdir, [], {'references': [{'url': self.LINK, 'for': 'Jatayu'}, {'url': self.LINK + '1', 'for': 'general'}]})
        self.assertEqual((n, linknames.said(assets.asset('x:1234567890'))), (1, 'Jatayu'))

    def test_by_hand_with_its_video_and_off_again(self):
        library.remember('x:1234567890', {'source': 'x', 'url': self.LINK})
        clip = self.root / 'clip.mp4'
        clip.write_bytes(b'v')
        with mock.patch('editkaro.moments.fingerprint', lambda v, d: {'shots': [[0, 9]]}), mock.patch.object(assets, 'height_of', lambda p: 540), \
                mock.patch.object(sys, 'argv', ['library', '--who', self.LINK, 'Hanuman (Dara Singh) in Ramayan (1987)', '--file', str(clip)]):
            _, text = self.say(library.main)
        self.assertIn('x:1234567890: Hanuman (Dara Singh) in Ramayan (1987); its video is in the library now', text)
        self.assertTrue((self.lib / 'x/1234567890/video.mp4').exists())
        self.say(linknames.by_hand, 'x:1234567890', 'none')
        self.assertEqual(linknames.said(assets.asset('x:1234567890')), '')
        self.assertIsNone(self.say(linknames.by_hand, 'x:77', 'Ram')[0])

    def test_the_words_of_a_name(self):
        self.assertEqual(linknames.parse('Hanuman (Dara Singh) in Ramayan (1987)'), ('Hanuman (Dara Singh)', 'Ramayan (1987)'))
        self.assertEqual(linknames.parse('Hanuman'), ('Hanuman', None))
        self.assertEqual(linknames.parse('in Ramayan (1987)'), (None, 'Ramayan (1987)'))


if __name__ == '__main__':
    unittest.main()
