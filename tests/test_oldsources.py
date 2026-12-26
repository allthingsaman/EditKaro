"""EK-032 phase 2: a documentary looks for old pictures first, with their year and their credit. No internet: the museums' answers are
small made-up ones (Ramayan pictures)."""
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import assets, broll, library, moments, oldsources, post, questions, storyboard
from editkaro.common import imwrite, save_json

DOC = {'genre': 'documentary'}


def jpg(w=640, h=400):
    import cv2
    return cv2.imencode('.jpg', np.full((h, w, 3), 120, np.uint8))[1].tobytes() + b' ' * 6000


def page(n, title, date='', lic='CC BY-SA 4.0', w=4000, h=3000, text='', cats='', artist='<a href="x">Valmiki Singh</a>'):
    name = title.replace(' ', '_')
    return {'pageid': n, 'index': n, 'title': f'File:{title}', 'imageinfo': [{
        'mime': 'image/jpeg', 'width': w, 'height': h, 'descriptionurl': f'https://commons.example/{n}',
        'thumburl': f'https://thumb.example/a/ab/{name}/1280px-{name}?utm=1' if w > 1280 else f'https://up.example/{name}',
        'url': f'https://up.example/a/ab/{name}?utm=1',
        'extmetadata': {'DateTimeOriginal': {'value': date}, 'LicenseShortName': {'value': lic}, 'Artist': {'value': artist},
                        'ImageDescription': {'value': text}, 'Categories': {'value': cats},
                        **({'LicenseUrl': {'value': 'https://creativecommons.org/licenses/by-sa/4.0'}} if 'CC BY' in lic else {})}}]}


PAGES = [page(1, 'Hanuman in Lanka, Ramayana manuscript.jpg', '1649<br>date QS:P571,+1649-00-00T00:00:00Z/9', 'Public domain',
              text='Hanuman finds Sita in the garden of Lanka'),
         page(2, 'Hanuman painting, circa 1720.jpg', '2019-04-02 10:11:12'),
         page(3, 'Lanka painting by hand.jpg', '2021-01-01'),
         page(4, 'Dhanushkodi beach.jpg', '2018-05-04 09:00'),
         page(5, 'Hanuman small.jpg', '1890', w=974, h=1388),
         page(6, 'Hanuman robot.jpg', '2025', cats='AI-generated images of Hanuman'),
         page(7, 'Hanuman book scan.jpg', '1901', lic='GFDL 1.2')]
CLEVELAND = {'data': [{'id': 9, 'accession_number': '2003.134', 'title': 'Rama and Sita enthroned', 'creation_date': 'c. 1890',
                       'url': 'https://museum.example/2003.134', 'description': 'From an album', 'share_license_status': 'CC0',
                       'images': {'web': {'url': 'https://museum.example/web.jpg', 'width': '900', 'height': '700'},
                                  'print': {'url': 'https://museum.example/print.jpg', 'width': '3400', 'height': '2600'}}},
                      {'id': 10, 'accession_number': '1', 'title': 'Not free', 'share_license_status': 'Copyrighted',
                       'images': {'web': {'url': 'https://museum.example/no.jpg'}}}]}
MET = {77: {'isPublicDomain': True, 'primaryImage': 'https://met.example/big.jpg', 'primaryImageSmall': 'https://met.example/small.jpg',
            'title': 'Ravana', 'objectDate': 'ca. 100 BCE', 'objectBeginDate': -120, 'objectEndDate': -80, 'artistDisplayName': '',
            'objectURL': 'https://met.example/77', 'medium': 'Stone'},
       78: {'isPublicDomain': False, 'primaryImage': '', 'title': 'Closed'}}
RIJKS = {'aggregatedCHO': {'title': [{'@language': 'nl', '@value': 'Brug'}, {'@language': 'en', '@value': 'The bridge to Lanka'}],
                           'created': '1780'},
         'edmRights': 'http://creativecommons.org/publicdomain/mark/1.0/', 'isShownBy': {'id': 'https://iiif.example/x/full/max/0/default.jpg'},
         'isShownAt': {'id': 'https://rijks.example/5'}}


class Web:
    """Stands in for assets._get: the made-up answers, and what was asked."""

    def __init__(self, pages=PAGES, cleveland=CLEVELAND, met=(77, 78), rijks=1, dead=()):
        self.pages, self.cleveland, self.met, self.rijks, self.dead, self.asked = pages, cleveland, met, rijks, dead, []
        self.assert_called = None                               # (assets._no_net_in_tests: a stand-in is in place)

    def __call__(self, url, params=None, headers=None, timeout=30):
        self.asked.append((url, params))
        if any(d in url for d in self.dead):
            raise OSError('no answer')
        if 'commons.wikimedia' in url:
            return json.dumps({'query': {'pages': {str(p['pageid']): p for p in self.pages}}}).encode()
        if 'clevelandart' in url:
            return json.dumps(self.cleveland).encode()
        if url.endswith('/search'):
            return json.dumps({'total': len(self.met), 'objectIDs': list(self.met)}).encode()
        if '/objects/' in url:
            return json.dumps(MET[int(url.rsplit('/', 1)[1])]).encode()
        if url.endswith('/search/collection'):
            return json.dumps({'orderedItems': [{'id': f'https://id.example/{k}'} for k in range(self.rijks)]}).encode()
        if 'data.rijksmuseum' in url:
            return json.dumps(RIJKS).encode()
        return jpg()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.lib = self.dir / 'lib'
        self.records = {}

        def remember(aid, **info):
            self.records.setdefault(aid, {}).update({k: v for k, v in info.items() if v is not None})
            return self.records[aid]
        self.web = Web()
        self.patches = [mock.patch.object(assets, 'library', lambda: self.lib), mock.patch.object(assets, 'remember', remember),
                        mock.patch.object(assets, 'asset', lambda aid: self.records.get(aid) or {}),
                        mock.patch.object(assets, '_get', self.web), mock.patch.object(assets, 'WIKI_BUSY_WAITS', ()),
                        mock.patch.object(assets, 'WIKI_GAP_S', 0)]
        for p in self.patches:
            p.start()
        self.p = self.dir / 'sita'
        (self.p / 'transcript').mkdir(parents=True)
        save_json(self.p / 'project.json', DOC)

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def lines(self, *texts):
        save_json(self.p / 'transcript' / 'sentences.json', [{'n': k, 'text': t} for k, t in enumerate(texts, 1)])


class TooManyRequests(unittest.TestCase):
    """EK-032's trial: Wikimedia refused 24 of 50 big pictures (429), because all were asked for at once."""

    def ask(self, codes, asked=''):
        now, waits, codes = [0.0], [], list(codes)

        def sleep(s):
            waits.append(round(s, 1))
            now[0] += s

        def get(url, params=None, headers=None, timeout=30):
            code = codes.pop(0) if codes else 200
            if code != 200:
                raise urllib.error.HTTPError(url, code, 'no', {'Retry-After': asked}, None)
            return b'a picture'
        with mock.patch.object(assets, '_get', get), mock.patch.object(assets.time, 'sleep', sleep), \
                mock.patch.object(assets.time, 'monotonic', lambda: now[0]), mock.patch.object(assets, '_WIKI_NEXT', [0.0]):
            try:
                return oldsources._get('https://upload.wikimedia.org/sita.jpg', timeout=60), now[0]
            except urllib.error.HTTPError as e:
                return e.code, now[0]

    def test_one_thing_a_second(self):
        now, asked = [5.0], []

        def sleep(s):
            now[0] += s
        with mock.patch.object(assets, '_get', lambda *a, **k: asked.append(now[0])), mock.patch.object(assets.time, 'sleep', sleep), \
                mock.patch.object(assets.time, 'monotonic', lambda: now[0]), mock.patch.object(assets, '_WIKI_NEXT', [0.0]):
            for _ in range(3):
                assets.wiki_get('https://upload.wikimedia.org/sita.jpg')
        self.assertEqual(asked, [5.0, 6.0, 7.0])

    def test_it_waits_and_asks_again(self):
        self.assertEqual(self.ask([429, 429]), (b'a picture', 40.0))
        self.assertEqual(self.ask([429], asked='7'), (b'a picture', 7.0))        # as long as it asks for

    def test_it_ends_and_a_missing_picture_is_not_asked_again(self):
        self.assertEqual(self.ask([429] * 9), (429, 100.0))
        self.assertEqual(self.ask([404]), (404, 0.0))


class Years(unittest.TestCase):
    def test_a_year_as_the_museums_write_it(self):
        for text, want in (('1649', (1649, False)), ('c. 1590-95', (1590, True)), ('ca. 1580', (1580, True)), ('1616–17', (1616, True)),
                           ('16th century', (1550, True)), ('early 1800s', (1800, True)), ('323 BCE', (-323, False)),
                           ('about 50 BC', (-50, True)), ('2nd century BCE', (-150, True)), ('3rd-4th century', (250, True)),
                           ('2018-05-04 09:00', (2018, True)), ('Unknown date', (None, False)), ('', (None, False)), (None, (None, False))):
            y, about = oldsources.year_of(text)
            self.assertEqual(y, want[0], text)
            if text and text[0] != '2':
                self.assertEqual(about, want[1], text)

    def test_when_it_was_made_not_what_it_tells(self):
        self.assertEqual(oldsources.made_year('Hanuman, circa 1598 CE, a museum')[0], 1598)
        self.assertEqual(oldsources.made_year('painted in 1720 for a king')[0], 1720)
        self.assertEqual(oldsources.made_year('The siege of 1453, a painting')[0], None)

    def test_there_was_no_year_0(self):
        self.assertEqual(oldsources.years_between(-1, 1), 1)
        self.assertEqual(oldsources.gap_words(1580, 1453), '127 years after the 1453 he tells about')
        self.assertEqual(oldsources.gap_words(-300, 100), '399 years before the 100 he tells about')
        self.assertEqual(oldsources.gap_words(1460, 1453), '')
        self.assertEqual(oldsources.gap_words(None, 1453), '')


class Museums(Base):
    def test_commons(self):
        got = {p['title']: p for p in oldsources.commons('Hanuman Lanka')}
        first = got['Hanuman in Lanka, Ramayana manuscript.jpg']
        self.assertEqual((first['year'], first['licence'], first['where'], first['author'], first['small']),
                         (1649, 'Public domain', 'Wikimedia Commons', 'Valmiki Singh', False))
        self.assertTrue(Path(first['file']).exists())
        self.assertEqual(got['Hanuman painting, circa 1720.jpg']['year'], 1720)         # not the day of the upload
        self.assertIsNone(got['Lanka painting by hand.jpg']['year'])                    # nobody knows when it was painted
        self.assertEqual(got['Dhanushkodi beach.jpg']['year'], 2018)                    # a photo of today
        self.assertTrue(got['Hanuman small.jpg']['small'])
        self.assertNotIn('Hanuman robot.jpg', got)                                      # made by AI
        self.assertNotIn('Hanuman book scan.jpg', got)                                  # a licence that asks for more than a line
        rec = self.records[first['id']]
        self.assertIn('/3840px-', rec['big']['3840'])                                   # one of the widths Commons makes
        self.assertIn('/1920px-', rec['big']['1920'])
        self.assertNotIn('?', rec['big']['1920'])

    def test_the_three_museums(self):
        c = oldsources.cleveland('Rama')
        self.assertEqual([(p['title'], p['year'], p['licence']) for p in c], [('Rama and Sita enthroned', 1890, 'CC0')])
        m = oldsources.met('Ravana')
        self.assertEqual([(p['title'], p['year'], p['url']) for p in m], [('Ravana', -120, 'https://met.example/77')])
        r = oldsources.rijks('Lanka')
        self.assertEqual([(p['title'], p['year'], p['where']) for p in r], [('The bridge to Lanka', 1780, 'Rijksmuseum')])
        self.assertIn('/full/1280,/', self.web.asked[-1][0])

    def test_a_museum_that_does_not_answer_stops_nothing(self):
        self.web.dead = ('clevelandart', 'metmuseum')
        tried = []
        self.assertTrue(oldsources.find(['Hanuman Lanka'], tried))
        self.assertEqual([t.get('note') for t in tried if t['source'] in ('cleveland', 'met')], ['no answer', 'no answer'])

    def test_fewer_words_when_nothing_is_found(self):
        self.assertEqual(oldsources.shorter('the old bridge of Lanka and Rameswaram'), 'bridge Rameswaram')
        self.assertIsNone(oldsources.shorter('Hanuman Lanka'))
        self.web.cleveland = {'data': []}
        tried = []
        oldsources.find(['Hanuman burning Lanka palace'], tried)
        self.assertEqual([t['query'] for t in tried if t['source'] == 'cleveland'], ['Hanuman burning Lanka palace', 'Hanuman burning'])

    def test_small_ones_only_when_few_big_ones_came(self):
        self.assertFalse([p for p in oldsources.find(['Hanuman'], []) if p['small']])
        self.web.pages, self.web.cleveland, self.web.met, self.web.rijks = [PAGES[4]], {'data': []}, (), 0
        self.assertEqual([p['small'] for p in oldsources.find(['Hanuman'], [])], [True])

    def test_a_person_is_named_by_the_picture(self):
        self.assertEqual({p['title'] for p in oldsources.find(['Ravana'], [], 'Ravana')}, {'Ravana'})


ITEM = {'id': 'P01', 'type': 'broll', 'kind': 'image', 'what': 'Hanuman finds Sita', 'dur': 5.0, 'search': ['Hanuman Lanka'],
        'subject': {'type': 'art', 'title': 'Hanuman'}, 'anchor': {'line': 'L2', 'say': 'Hanuman'}}


class TheSearch(Base):
    def search(self, item, history, thorough=False):
        def rank(stills, texts):
            return [(s, 0.5 - k / 100, 1.0) for k, s in enumerate(stills)]
        stock = [{'asset': 'pexels:1', 'title': 'stock: x', 'official': True, 'fp': {}, 'video': 'a.mp4'}]
        clip = {'asset': 'pexels:1', 'title': 'stock: x', 'official': True, 'in': 0.0, 'out': 5.0, 'shot': [0.0, 5.0], 'at': 1.0,
                'score': 0.9, 'z': 4.0}
        calls = []
        with mock.patch.object(broll, 'stock_sources', lambda q, t: (calls.append('stock'), stock)[1]), \
                mock.patch.object(broll, '_video_sources', lambda *a, **k: (calls.append('youtube'), [])[1]), \
                mock.patch.object(oldsources, 'footage', lambda q, t: (calls.append('footage'), [])[1]), \
                mock.patch.object(broll, 'by_quality', lambda c, reorder=True: c), \
                mock.patch.object(broll, 'other_kind_of_source', lambda *a, **k: (calls.append('gif'), [])[1]), \
                mock.patch.object(moments, 'candidates', lambda *a, **k: ([dict(clip)], 'strong')), \
                mock.patch.object(moments, 'still_scores', rank):
            return broll.search_item(dict(item), {}, thorough=thorough, **({'history': history} if history is not None else {})), calls

    def test_old_pictures_come_first(self):
        f, calls = self.search(ITEM, {1: 1453, 2: 1453})
        self.assertEqual(calls, [])                                   # enough pictures: no stock, no YouTube
        c = f['candidates'][0]
        self.assertTrue(c['still'])
        self.assertEqual((c['old']['year'], c['old']['then']), (1649, '196 years after the 1453 he tells about'))
        self.assertEqual(f['status'], 'weak')                         # a picture always goes to the judge

    def test_a_place_has_its_old_pictures_and_how_it_is_today(self):
        f, calls = self.search({**ITEM, 'subject': {'type': 'place', 'title': 'Lanka'}}, {})
        self.assertEqual(calls, ['stock'])
        self.assertEqual([bool(c.get('still')) for c in f['candidates'][:4]], [True, True, True, False])
        self.assertEqual(f['status'], 'weak')                         # (a clear stock clip alone would skip the judge)

    def test_youtube_only_when_nothing_else_is_there(self):
        self.web.pages, self.web.cleveland, self.web.met, self.web.rijks = [], {'data': []}, (), 0
        self.assertEqual(self.search(ITEM, {})[1], ['footage', 'youtube'])
        self.web.pages = PAGES
        self.assertIn('youtube', self.search(ITEM, {}, thorough=True)[1])        # asked for by name: everything is looked at

    def test_any_other_video_is_searched_as_before(self):
        with mock.patch.object(oldsources, 'search', side_effect=AssertionError('a documentary only')), \
                mock.patch.object(assets, 'wikimedia', lambda q, n=8: [{'id': 'wikimedia:a.jpg', 'file': 'a.jpg', 'title': 'a'}]):
            f, _ = self.search(ITEM, None)
        self.assertEqual([c['asset'] for c in f['candidates']], ['wikimedia:a.jpg'])
        self.assertNotIn('old', f['candidates'][0])

    def test_the_switch(self):
        self.assertTrue(oldsources.on(self.p))
        with mock.patch.object(oldsources, 'settings', lambda: {'history_first': False}):
            self.assertFalse(oldsources.on(self.p))
            self.assertEqual(oldsources.planner_lines(self.p), [])
        save_json(self.p / 'project.json', {'genre': 'movie-review'})
        self.assertFalse(oldsources.on(self.p))

    def test_the_year_he_tells_about(self):
        self.lines('Ye kahani hai', 'saal 1453 mein', 'raja ke paas 5000 saal purana dhanush tha', '14 saal ka vanvas', 'phir 326 BCE aaya')
        self.assertEqual(oldsources.told_years(self.p), {2: 1453, 3: 1453, 4: 1453, 5: -326})
        self.assertEqual(oldsources.year_here(ITEM, {2: 1453}), 1453)
        self.assertEqual(oldsources.year_here({**ITEM, 'year': -326}, {2: 1453}), -326)
        self.assertIsNone(oldsources.year_here(ITEM, {}))


class TheJudgeAndTheBoard(Base):
    OLD = {'asset': 'wikimedia:h.jpg', 'still': True, 'file': 'h.jpg', 'title': 'Hanuman', 'c': 'C1', 'z': 1.0, 'score': 0.4,
           'old': {'year': 1580, 'about': True, 'where': 'Wikimedia Commons', 'text': 'Hanuman finds Sita', 'then': '127 years after the 1453 he tells about'}}

    def test_the_judge_reads_the_year_and_the_text(self):
        say = oldsources.judge_words(self.OLD)
        self.assertIn('from about 1580, Wikimedia Commons (127 years after the 1453 he tells about', say)
        self.assertIn('its text: "Hanuman finds Sita"', say)
        self.assertEqual(oldsources.judge_words({'still': True}), 'a picture')
        self.assertIn('soft on a full screen', oldsources.judge_words({'old': {'small': True, 'w': 900, 'h': 700}}))
        self.assertIn('a photo from 2018', oldsources.judge_words({'old': {'year': 2018, 'about': True}}))
        self.assertEqual(broll._source_kind(self.OLD), 'an old picture')

    def test_the_board_says_when_it_was_made(self):
        picks = {'picks': [{'item': 'P01', 'pick': 'C1', 'time_note': 'painted 127 years after the siege', 'details': [[0.2, 0.3]]}]}
        v = oldsources.placed(picks, self.OLD, 'P01')
        self.assertEqual(oldsources.seen_words(v['old'], v['old'].get('note')), 'from about 1580, Wikimedia Commons; painted 127 years after the siege')
        self.assertIn('127 years after the 1453', oldsources.seen_words(oldsources.placed({}, self.OLD, 'P01')['old']))
        self.assertEqual(oldsources.placed(picks, {'asset': 'yt:a'}, 'P01'), {})
        self.assertTrue(oldsources.moves_in({}, picks, 'P01'))
        self.assertFalse(oldsources.moves_in({}, picks, 'P02'))

    def test_a_film_scene_names_its_film(self):
        save_json(self.p / 'plan.json', {'items': [{'id': 'P05', 'subject': {'type': 'referenced_film', 'title': 'Ramayan', 'year': 1987}}]})
        tl = {'fps': 25, 'tracks': {'V2': [{'plan': 'P05', 'rec_f': 0, 'len_f': 100}], 'V3': []}}
        self.assertEqual([x[2] for x in oldsources.critic_facts(self.p, tl)], ['film_not_named'])
        tl['tracks']['V3'] = [{'rec_f': 10, 'len_f': 60, 'text': 'RAMAYAN (1987)'}]
        self.assertEqual(oldsources.critic_facts(self.p, tl), [])


class TheBigCopy(Base):
    def test_only_the_chosen_one_and_only_once(self):
        got = oldsources.commons('Hanuman')[0]
        n = len(self.web.asked)
        wide = oldsources.sharpen([(got['id'], got['file'], False)])[got['id']]
        self.assertTrue(wide.name.endswith('-1920.jpg'))
        self.assertIn('/1920px-', self.web.asked[-1][0])
        oldsources.sharpen([(got['id'], got['file'], False)])
        self.assertEqual(len(self.web.asked), n + 1)
        close = oldsources.big_file(got['id'], got['file'], close=True)
        self.assertTrue(close.name.endswith('-3840.jpg'))

    def test_the_huge_original_is_refused_the_1920_one_comes(self):
        """EK-032's trial: Wikimedia answers 429 for many originals, and gives the 1920 wide copy a moment later."""
        small, asked = self.dir / 'setu.jpg', []
        small.write_bytes(jpg())
        self.records['wikimedia:setu.jpg'] = {'big': {'1920': 'https://thumb.wikimedia.org/1920px-setu.jpg', '3840': 'https://upload.wikimedia.org/setu.jpg'}}

        def get(url, params=None, headers=None, timeout=30):
            asked.append(url)
            if 'upload' in url:
                raise urllib.error.HTTPError(url, 429, 'too many', {}, None)
            return b'x' * 9000
        with mock.patch.object(assets, '_get', get), mock.patch.object(assets.time, 'sleep', lambda s: None):
            got = oldsources.big_file('wikimedia:setu.jpg', small, close=True)
        self.assertEqual((got.name, len(asked)), ('setu-1920.jpg', 2))                # (the original asked for once, no long wait)

    def test_without_the_internet_the_small_one_stands_in(self):
        got = oldsources.commons('Hanuman')[0]
        self.web.dead = ('example',)
        with mock.patch('builtins.print'):
            self.assertEqual(oldsources.big_file(got['id'], got['file']), Path(got['file']))
        self.assertEqual(oldsources.big_file('mine:a.jpg', 'a.jpg'), Path('a.jpg'))


class Credits(Base):
    def credits(self, n=1):
        by = {'licence': 'CC BY-SA 4.0', 'licence_url': 'https://creativecommons.org/licenses/by-sa/4.0', 'where': 'Wikimedia Commons', 'old': True,
              'author': 'Valmiki Singh', 'clean': [0, 5]}
        return [{**by, 'item': f'P{k}', 'asset': f'wikimedia:{k}.jpg', 'title': f'Hanuman <{k}>', 'url': f'https://commons.wikimedia.org/?curid={k}'}
                for k in range(n)] + [
            {'item': 'P98', 'asset': 'cleveland:1', 'title': 'Rama', 'licence': 'CC0', 'where': 'The Cleveland Museum of Art', 'old': True,
             'author': None, 'clean': [5, 9], 'url': 'u'},
            {'item': 'P99', 'asset': 'wikimedia:x.jpg', 'title': 'x', 'licence': 'CC BY 2.0', 'author': 'Lav', 'clean': [9, 12], 'url': 'u'}]

    def posted(self, n):
        broll.write_credits(self.p, self.credits(n))
        save_json(self.p / 'final' / 'post-texts.json', {'youtube': {'title': 'Hanuman', 'description': 'Kahani'}})
        with mock.patch.object(post, 'chapters', lambda *a: ([], [])):
            return post.texts(self.p, {}, 100.0)

    def test_every_picture_that_needs_a_credit_is_in_the_posting_text(self):
        (self.p / 'final').mkdir()
        got, problems = self.posted(2)
        desc = got['youtube']['description']
        self.assertEqual(problems, [])
        self.assertIn('Pictures under CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0), cropped and moved for this video:', desc)
        self.assertIn('- Hanuman (0), Valmiki Singh, https://commons.wikimedia.org/?curid=0\n- Hanuman (1)', desc)    # YouTube refuses < and >
        self.assertIn('Free old pictures from: The Cleveland Museum of Art.', desc)
        self.assertIn('Pictures: Lav, CC BY 2.0 (Wikimedia Commons).', desc)             # any other video's pictures: as before

    def test_a_long_list_loses_its_titles_never_its_authors(self):
        (self.p / 'final').mkdir()
        got, problems = self.posted(75)
        desc = got['youtube']['description']
        self.assertEqual(problems, [])
        self.assertLess(len(desc), post.DESC_MAX)
        self.assertIn('- Valmiki Singh, https://commons.wikimedia.org/?curid=74', desc)

    def test_the_record_of_an_old_picture(self):
        self.assertEqual(oldsources.credit({'title': 'x'}), {})
        self.assertEqual(oldsources.credit({'old': True, 'where': 'The Met', 'year': 1580})['where'], 'The Met')


class NotPictured(Base):
    def test_a_prophet_or_a_guru_has_no_picture_chosen(self):
        def item(what, st='person', title=None):
            return {'id': 'P1', 'type': 'broll', 'what': what, 'subject': {'type': st, 'title': title or what}}
        for what in ('Guru Nanak Dev teaching', 'गुरु नानक देव', 'Prophet Muhammad in Medina', 'Guru Gobind Singh ji'):
            self.assertTrue(oldsources.not_pictured(item(what)), what)
        for it in (item('Guru Drona teaching Arjun'), item('Muhammad bin Tughlaq'), item('Guru Granth Sahib manuscript', 'thing'),
                   item('the Golden Temple, built under Guru Arjan', 'place')):
            self.assertIsNone(oldsources.not_pictured(it), it['what'])

    def test_a_place_stands_there_and_he_is_asked_once(self):
        items = [{'id': 'P1', 'type': 'broll', 'what': 'Guru Nanak on his travels', 'search': ['Guru Nanak'], 'subject': {'type': 'person', 'title': 'Guru Nanak'}}]
        self.assertIn('Golden Temple Amritsar', oldsources.plan_notes(items)[0])
        self.assertEqual(items[0]['no_picture_of'], 'Guru Nanak')
        asked = []
        with mock.patch.object(oldsources, 'find', lambda q, t, name=None: (asked.append((q, name)), [])[1]), \
                mock.patch.object(oldsources, 'footage', lambda q, t: []), mock.patch.object(broll, 'stock_sources', lambda q, t: []), \
                mock.patch.object(broll, '_video_sources', side_effect=AssertionError('never a picture of him')):
            oldsources.search(items[0], [])
            oldsources.search({**items[0], 'instead': 'Kartarpur'}, [])
        self.assertEqual(asked, [(['Golden Temple Amritsar', 'Guru Granth Sahib manuscript'], None), (['Kartarpur'], None)])
        save_json(self.p / 'plan.json', {'items': items})
        self.assertIn('You talk about Guru Nanak', oldsources.page_note(self.p))
        self.assertIn('You talk about Guru Nanak', oldsources.page_note(self.p))
        self.assertEqual(len(questions.load(self.p)), 1)
        questions.reply(self.p, 'theek hai')
        self.assertEqual(oldsources.page_note(self.p), '')

    def test_his_own_picture_is_always_used(self):
        items = [{'id': 'P1', 'type': 'broll', 'what': 'Guru Nanak', 'mine': 'nanak.jpg', 'subject': {'type': 'person'}}]
        self.assertEqual(oldsources.plan_notes(items), [])


if __name__ == '__main__':
    unittest.main()
