"""EK-018: the library gives its best. A low-quality library clip (small, soft, watermarked, filmed in a cinema hall) never
covers a place: a better copy is searched first and the low one comes last; and a moment covers a place only when it is
that person, in that film. All made up (Ramayan names); your own library is never opened."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import assets, broll, fresh, library, libraryfirst as lfirst, linknames, lowquality, moments, quality, research  # noqa: E402
from tests import test_library as tl  # noqa: E402

SHARP = {'detail': 0.4, 'soft': False}
LEAP = [(10.0, 15.0, 'Hanuman', 'Hanuman leaps over the ocean', 'action', 'wide')]


class LowBase(tl.LibraryFirstBase):
    """The made-up library with one more thing: a small cinema copy of the leap instead of the good one."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(lowquality, 'settings', lambda: self.cfg)
        p.start()
        self.addCleanup(p.stop)

    def plan(self, *items):
        (self.pdir / 'plan.json').write_text(json.dumps({'items': list(items)}), encoding='utf-8')
        return items[0]

    def only(self, *keep):
        """The library holds only these of the made-up sources."""
        with library.connect(write=True) as con:
            for (aid,) in con.execute('SELECT id FROM sources').fetchall():
                if aid not in keep:
                    con.execute('DELETE FROM moments WHERE source = ?', (aid,))
                    con.execute('DELETE FROM sources WHERE id = ?', (aid,))

    def cinema(self, height=278):
        self.source('yt:hall', 'Ramayan (1987) Hanuman leap', LEAP)
        library.remember('yt:hall', {'height': height, 'quality': SHARP})

    def place(self, key='dara-singh', iid='P2'):
        return lfirst.cover(self.pdir, self.snap())[key]['places'][iid]


class TheGrade(unittest.TestCase):
    def test_what_makes_a_source_low(self):
        g = quality.grade
        self.assertEqual(g({'height': 1080, 'quality': SHARP})[0], 'good')
        self.assertEqual(g({'height': 480, 'quality': SHARP})[0], 'ok')
        self.assertEqual(g({})[0], 'ok')                                                 # not measured yet: not low
        self.assertEqual(g({'height': 360, 'quality': SHARP}), ('low', 'only 360p'))
        self.assertEqual(g({'height': 1080, 'quality': {'detail': 0.1, 'soft': True}})[0], 'low')
        self.assertEqual(g({'height': 1080, 'title': 'Ramayan theatre response HDCAM'})[0], 'low')
        self.assertEqual(g({'height': 1080, 'title': 'The cinema of Ramayan'})[0], 'ok')

    def test_a_watermark_makes_only_an_unofficial_upload_low(self):
        q = {'detail': 0.4, 'soft': False, 'mark': 'top-right'}
        self.assertEqual(quality.grade({'height': 1080, 'quality': q}), ('low', 'a watermark top-right'))
        self.assertEqual(quality.grade({'height': 1080, 'quality': q, 'official': True})[0], 'ok')

    def test_a_mark_wins_over_the_numbers_both_ways(self):
        self.assertEqual(quality.grade({'height': 1080, 'quality': SHARP}, {'low': True, 'why': 'filmed in a cinema'}),
                         ('low', 'filmed in a cinema'))
        self.assertEqual(quality.grade({'height': 278}, {'low': False})[0], 'ok')


class TheMarks(LowBase):
    def test_the_command_marks_a_source_by_name_title_or_link_and_takes_it_back(self):
        aid, text = self.say(lowquality.mark, 'yt:leap', 'filmed in a cinema')
        self.assertEqual(aid, 'yt:leap')
        self.assertIn('low quality (filmed in a cinema)', text)
        self.assertEqual(self.snap().is_low('yt:leap'), 'filmed in a cinema')
        self.say(lowquality.mark, 'Ravan laughs', 'soft')                                 # words of its title
        self.assertEqual(self.snap().is_low('yt:laugh'), 'soft')
        self.say(lowquality.mark, 'leap', None, low=False)                                # the id without its site
        self.assertEqual(self.snap().is_low('yt:leap'), '')
        aid, text = self.say(lowquality.mark, 'Ramayan 1987', 'x')                        # three fit: none is marked
        self.assertIsNone(aid)
        self.assertIn('more than one fits', text)
        self.assertIsNone(self.say(lowquality.mark, 'no such film', 'x')[0])

    def test_a_link_the_library_does_not_hold_is_marked_for_the_day_it_comes(self):
        aid, text = self.say(lowquality.mark, 'https://x.com/someone/status/1234567890', 'filmed in a cinema')
        self.assertEqual(aid, 'x:1234567890')
        self.assertIn('not in the library yet', text)
        library.remember(aid, {'title': 'post on X: the leap', 'height': 1080, 'folder': 'x/1234567890'})   # it comes in
        self.assertEqual(self.snap().is_low(aid), 'filmed in a cinema')

    def test_a_judges_mark_never_replaces_one_by_hand(self):
        self.say(lowquality.mark, 'yt:leap', None, low=False)
        self.assertFalse(lowquality.set_mark('yt:leap', True, 'looks poor', by='a judge'))
        self.assertTrue(lowquality.set_mark('yt:laugh', True, 'filmed in a cinema hall', by='a judge'))
        self.assertEqual(set(self.snap().low), {'yt:laugh'})

    def test_a_judge_says_low_in_its_notes_and_the_library_keeps_it(self):
        finds = {'P2': {'candidates': [{'c': 'W3', 'asset': 'yt:leap', 'whole': True}]}}
        judged = [{'about': [{'c': 'W3', 'text': 'the leap, shaky', 'low': 'filmed in a cinema hall'}]}]
        self.assertGreaterEqual(lfirst.keep_judge_notes(self.pdir, judged, finds), 2)
        self.assertEqual(self.snap().is_low('yt:leap'), 'filmed in a cinema hall')

    def test_the_list_says_which_and_why_and_the_command_line_shows_it(self):
        self.cinema()
        self.say(lowquality.mark, 'yt:laugh', 'filmed in a cinema')
        with mock.patch.object(sys, 'argv', ['library', '--low']):
            _, text = self.say(library.main)
        self.assertIn('2 low-quality source(s)', text)
        self.assertIn('yt:hall  "Ramayan (1987) Hanuman leap"  only 278p (measured), 1 moment(s)', text)
        self.assertIn('filmed in a cinema (marked by you', text)
        with mock.patch.object(sys, 'argv', ['library', '--not-low', 'yt:hall']):
            self.say(library.main)
        self.assertNotIn('yt:hall', lowquality.grades())

    def test_a_small_gif_or_picture_is_not_low_unless_marked(self):
        library.remember('giphy:bow', {'source': 'giphy', 'title': 'Hanuman bows', 'height': 270})
        self.assertNotIn('giphy:bow', self.snap().low)
        self.assertNotIn('giphy:bow', lowquality.grades())
        self.assertNotIn('giphy:bow', lowquality.listing())
        self.say(lowquality.mark, 'giphy:bow', 'filmed in a cinema')
        self.assertIn('giphy:bow', self.snap().low)

    def test_a_database_of_before_gets_the_mark_column_and_the_table(self):
        import sqlite3
        con = sqlite3.connect(':memory:')
        con.executescript(library.TABLES)
        self.assertNotIn('low', {r[1] for r in con.execute('PRAGMA table_info(sources)')})
        library._schema(con)
        self.assertIn('low', {r[1] for r in con.execute('PRAGMA table_info(sources)')})
        self.assertEqual(con.execute('SELECT COUNT(*) FROM better_copies').fetchone()[0], 0)
        con.close()


class ALowOneNeverCovers(LowBase):
    def setUp(self):
        super().setUp()
        self.only('yt:laugh')
        self.item = self.plan(tl._item('P2', 20.0, 'scene', what='Hanuman leaps over the ocean'))

    def test_a_small_cinema_copy_does_not_cover_and_an_official_one_of_the_same_scene_does(self):
        self.cinema()
        p = self.place()
        self.assertFalse(p['good'])
        self.assertEqual((p['low']['asset'], p['low']['low']), ('yt:hall', 'only 278p'))
        self.source('yt:official', 'Ramayan (1987): Hanuman crosses the ocean', LEAP, official=True)
        library.remember('yt:official', {'height': 1080, 'quality': SHARP})
        p = self.place()
        self.assertEqual((p['best']['asset'], p['low']), ('yt:official', None))

    def test_the_setting_off_is_as_before(self):
        self.cinema()
        self.cfg['library_low_last'] = False
        self.assertEqual(self.place()['best']['asset'], 'yt:hall')

    def test_a_source_nobody_measured_is_measured_before_it_covers(self):
        self.source('yt:new', 'Ramayan (1987) Hanuman leap', LEAP)
        with mock.patch.object(quality, 'measure', lambda video: {'detail': 0.05, 'soft': True}):
            p = self.place()
        self.assertIn('soft', p['low']['low'])
        self.assertIn('quality', assets.asset('yt:new'))                                 # measured once, kept

    def test_the_dry_run_says_a_better_copy_is_searched_first(self):
        self.cinema()
        nums, text = self.say(lfirst.dry_run, self.pdir)
        self.assertIn('P2 Hanuman leaps over the ocean: better quality searched first', text)
        self.assertIn('comes last (low quality: only 278p)', text)
        self.assertEqual((nums['covered'], nums['low']), (0, 1))

    def test_the_researcher_is_asked_for_the_same_moment_in_better_quality(self):
        self.cinema()
        text = research.write_inputs(self.pdir)[0].read_text(encoding='utf-8')
        self.assertIn('find the same moment in better quality, official uploads first: P2 (Hanuman leaps over the ocean)', text)

    def test_low_moments_come_last_and_one_at_most(self):
        self.cinema()
        self.source('yt:hall2', 'Ramayan (1987) Hanuman leap again', LEAP)
        library.remember('yt:hall2', {'height': 240, 'quality': SHARP})
        self.source('yt:weak', 'Ramayan (1987) the ocean', [(0.0, 5.0, 'Hanuman', 'Hanuman stands at the ocean', 'calm', 'wide')])
        snap = self.snap()
        top, _ = snap.rank(self.item, ['Hanuman', 'Dara Singh'], ['Ramayan'], True)
        self.assertEqual([bool(c['low']) for c in top], [False, True])                   # better words, and still last


class TheSearch(LowBase):
    def setUp(self):
        super().setUp()
        self.only('yt:laugh')
        self.cinema()
        self.item = self.plan(tl._item('P2', 20.0, 'scene', what='Hanuman leaps over the ocean'))

    def src(self, aid, official=False, **kw):
        return {'asset': aid, 'title': f'{aid} Hanuman Ramayan', 'official': official, 'fp': {'shots': []}, 'video': 'v.mp4', **kw}

    def search(self, found, matches, item=None, **extra):
        """search_item with made-up search results (found: the better-copy search's) and picture matches."""
        snap = self.snap()
        g = research.subjects(self.pdir)[0]
        names, films = snap.names_for(g)
        item = item or self.item
        top, _ = snap.rank(item, names, films, True, set())
        ex = {'pool': [self.src('yt:hall', library=True, found=True)], 'names': names, 'films': films, 'playful': True,
              'taken': set(), 'snapshot': snap, 'is_low': snap.is_low, 'adjust': lfirst.adjuster(snap, names, films),
              'low': lfirst.best_and_low(snap, item, top)[1], **extra}
        asked = []

        def videos(queries, film, notes, **kw):
            asked.append((list(queries), bool(kw.get('fan'))))
            return [] if kw.get('fan') else found
        with mock.patch.object(broll, '_step_sources', lambda *a, **k: ([], {'steps': [], 'hits': [], 'enough': False})), \
                mock.patch.object(broll, '_video_sources', videos), mock.patch.object(moments, 'candidates', matches), \
                mock.patch.object(broll, 'by_quality', lambda c, reorder=True: c), \
                mock.patch.object(assets, 'tmdb_images', lambda *a, **k: []), \
                mock.patch.object(broll, 'gifs_alongside', lambda *a, **k: False), \
                mock.patch.object(broll, 'other_kind_of_source', lambda *a, **k: []):
            return broll.search_item(item, {}, ex), asked

    @staticmethod
    def matching(z, status):
        def candidates(sources, texts, dur, want_text=False, n=6):
            c = [{'asset': s['asset'], 'title': s['title'], 'official': s['official'], 'in': 0.0, 'out': 3.0, 'shot': [0.0, 5.0],
                  'at': 1.0, 'score': 0.3, 'z': z} for s in sources]
            return c, status if c else 'none'
        return candidates

    def test_the_same_moment_is_searched_in_better_quality_with_its_own_words(self):
        f, asked = self.search([], self.matching(1.0, 'weak'))
        q = asked[0][0][0]
        self.assertFalse(asked[0][1])                                                    # not a fan search: official first
        self.assertTrue(q.startswith('Hanuman Ramayan leaps'), q)
        self.assertIn('ocean', q)

    def test_with_nothing_better_the_low_one_goes_to_the_judge_marked(self):
        f, _ = self.search([], self.matching(1.0, 'weak'))
        self.assertEqual([(c['asset'], c.get('low')) for c in f['candidates']], [('yt:hall', 'only 278p')])
        self.assertEqual(f['status'], 'weak')
        self.assertIn('LOW QUALITY, from your library (only 278p): only if nothing better',
                      broll._quality(f['candidates'][0], assets.index()))

    def test_among_unclear_finds_it_is_the_last_one_on_the_sheet(self):
        many = [self.src(f'yt:n{k}') for k in range(5)]
        f, _ = self.search(many, self.matching(1.0, 'weak'))
        self.assertEqual([c['asset'] for c in f['candidates']][:broll.SHEET_SHOWN], ['yt:n0', 'yt:n1', 'yt:n2', 'yt:hall'])

    def test_a_clear_better_copy_leaves_the_low_one_out(self):
        f, _ = self.search([self.src('yt:official', True)], self.matching(4.0, 'strong'))
        self.assertEqual([c['asset'] for c in f['candidates']], ['yt:official'])
        self.assertEqual(f['status'], 'strong')

    def test_a_clear_match_that_is_low_itself_is_never_a_quick_check(self):
        cands, status = broll.low_last([{'asset': 'yt:hall'}, {'asset': 'yt:n1'}], 'strong', [], self.snap().is_low)
        self.assertEqual(([c['asset'] for c in cands], status), (['yt:n1', 'yt:hall'], 'weak'))

    def test_his_own_link_is_never_moved_down(self):
        cands, status = broll.low_last([{'asset': 'yt:hall'}, {'asset': 'yt:n1'}], 'strong', [], self.snap().is_low, {'yt:hall'})
        self.assertEqual(([c['asset'] for c in cands], status), (['yt:hall', 'yt:n1'], 'strong'))
        self.assertNotIn('low', cands[0])

    def test_a_library_only_place_never_shows_a_low_one(self):
        self.source('yt:good', 'Ramayan (1987) Hanuman and the ocean', LEAP)
        library.remember('yt:good', {'height': 1080, 'quality': SHARP})
        f, asked = self.search([], self.matching(1.0, 'weak'), library_only=True,
                               pool=[self.src('yt:hall', library=True), self.src('yt:good', library=True)])
        self.assertEqual([c['asset'] for c in f['candidates']], ['yt:good'])
        self.assertEqual(asked, [])                                                      # no internet search

    def test_the_pictures_of_a_source_named_by_its_title_reach_the_judge(self):
        titled = self.src('yt:titled', library=True, by_title=True, **{'for': ['P2']})

        def candidates(sources, texts, dur, want_text=False, n=6):                       # the others match better
            z = {'yt:titled': 0.5}
            c = [{'asset': s['asset'], 'title': s['title'], 'official': False, 'in': 0.0, 'out': 3.0, 'shot': [0.0, 5.0], 'at': 1.0,
                  'score': 0.3, 'z': z.get(s['asset'], 1.0)} for s in sources]
            return sorted(c, key=lambda c: -c['z'])[:4 if n > 1 else 1], 'weak'
        f, _ = self.search([self.src(f'yt:n{k}') for k in range(5)], candidates, pool=[titled], low=None)
        self.assertIn('yt:titled', [c['asset'] for c in f['candidates']][:broll.SHEET_SHOWN])


class TheBetterCopy(LowBase):
    def setUp(self):
        super().setUp()
        self.only('yt:laugh')
        self.cinema()
        self.plan(tl._item('P2', 20.0, 'scene', what='Hanuman leaps over the ocean'))
        self.source('yt:official', 'Ramayan official', [(0.0, 9.0, 'Ram', 'Ram walks', 'calm', 'wide')], official=True)
        library.remember('yt:official', {'height': 1080, 'quality': SHARP})
        finds = {'P2': {'library_low': {'asset': 'yt:hall', 'title': 'x', 'a': 10.0, 'b': 15.0, 'why': 'only 278p'},
                        'candidates': [{'c': 'C1', 'asset': 'yt:official'}, {'c': 'C2', 'asset': 'yt:hall', 'low': 'only 278p'}]}}
        (self.pdir / 'broll' / 'finds.json').write_text(json.dumps(finds), encoding='utf-8')

    def judge(self, pick, same=True):
        (self.pdir / 'broll' / 'judge-01.json').write_text(json.dumps({'picks': [
            {'item': 'P2', 'pick': pick, 'sure': True, 'why': 'the leap', **({'same_scene': True} if same else {})}]}), encoding='utf-8')
        return lowquality.better_found(self.pdir)

    def test_a_better_copy_is_listed_once_however_many_moments_it_shows(self):
        self.judge('C1')
        with library.connect() as con:
            for at in (1.0, 4.0, 7.0):
                con.execute("INSERT INTO better_copies (low, start_s, better, project, item, how) VALUES "
                            "('yt:hall', ?, 'yt:official', '*', '*', 'same pictures')", (at,))
        said = lowquality.listing()
        self.assertEqual(said.count('(the same pictures'), 1)
        self.assertIn('(the same pictures, 3 moments)', said)

    def test_the_library_says_what_replaced_it_and_does_not_offer_the_scene_again(self):
        lines = self.judge('C1')
        self.assertIn('P2: a better copy, "Ramayan official", instead of the library\'s "Ramayan (1987) Hanuman leap" (only 278p)',
                      lines)
        self.assertIn('a better copy was found: yt:official', lowquality.listing())
        self.assertIsNone(self.place()['low'])                                           # another video, the same scene
        with library.connect() as con:                                                   # ... and its files and record stay
            self.assertEqual(con.execute("SELECT status FROM sources WHERE id = 'yt:hall'").fetchone()[0], 'ok')

    def test_when_the_judge_does_not_say_the_same_scene_it_waits_only_at_that_place(self):
        self.judge('C1', same=False)                                                     # EK-024: not sure = not the same
        self.assertIsNone(self.snap('another-video').better_copy('yt:hall', 10.0, {'id': 'P2'}))
        self.assertEqual(self.snap('proj').better_copy('yt:hall', 10.0, {'id': 'P2'}), 'yt:official')
        self.cfg['library_climb'] = False                                                # the way back: as EK-018
        self.judge('C1', same=False)
        self.assertEqual(self.snap('another-video').better_copy('yt:hall', 10.0, {'id': 'P2'}), 'yt:official')

    def test_for_a_mood_it_waits_only_at_that_place(self):
        self.plan(tl._item('P2', 20.0, 'vibe', what='Hanuman leaps, strong and proud'))
        self.judge('C1')
        self.assertIsNone(self.snap('another-video').better_copy('yt:hall', 10.0, {'id': 'P2'}))
        self.assertEqual(self.snap('proj').better_copy('yt:hall', 10.0, {'id': 'P2'}), 'yt:official')

    def test_nothing_is_linked_when_the_low_one_was_chosen_or_the_choice_changes_back(self):
        self.assertEqual(self.judge('C2'), [])
        self.judge('C1')
        self.assertEqual(self.judge('C2'), [])
        self.assertEqual(self.place()['low']['asset'], 'yt:hall')

    def test_a_better_copy_that_went_away_no_longer_hides_the_low_one(self):
        from editkaro import library_files as lf
        self.judge('C1')
        lf.mark_gone('yt:official', 'Private video')
        (self.lib / 'yt/official/search.mp4').unlink()
        self.assertEqual(self.place()['low']['asset'], 'yt:hall')


class TheClimb(LowBase):
    """EK-024: from a clip filmed in a cinema to the official one, one step up in each of three made-up videos."""
    ITEM = tl._item('P2', 20.0, 'scene', what='Hanuman leaps over the ocean')

    def setUp(self):
        super().setUp()
        for p in (mock.patch.dict('os.environ', {'EDITKARO_FRESH': ''}), mock.patch.object(fresh, 'settings', lambda: self.cfg),
                  mock.patch.object(assets, 'youtube_search', self.youtube)):
            p.start()
            self.addCleanup(p.stop)
        self.hits, self.asked = [], []
        self.only('yt:laugh')
        self.plan(self.ITEM)
        lfirst.record_subjects(self.pdir)
        self.source('yt:hall', 'Ramayan (1987) Hanuman leap', LEAP)
        library.remember('yt:hall', {'height': 1080, 'quality': SHARP})
        lowquality.set_mark('yt:hall', True, 'filmed in a cinema')

    def youtube(self, q, **kw):
        self.asked.append(q)
        return [dict(h) for h in self.hits]

    def video(self, name):
        """A new video of his with the same place: (is it covered, its low clip)."""
        self.pdir = self.root / name
        (self.pdir / 'broll').mkdir(parents=True)
        (self.pdir / 'project.json').write_text('{}', encoding='utf-8')
        self.plan(self.ITEM)
        p = self.place()
        return p['good'], (p['low'] or {}).get('asset')

    def judged(self, better, **rec):
        """The search of this video brought a better one, and the judge chose it as the same scene."""
        low, snap = self.place()['low'], self.snap(self.pdir.name)                        # (the library as the search saw it)
        self.source(better, 'Ramayan (1987) Hanuman leaps', LEAP, official=bool(rec.get('official')))
        library.remember(better, {'quality': SHARP, **rec})
        f = {'library_low': {'asset': low['asset'], 'title': 'x', 'a': low['a'], 'b': low['b'], 'why': low['low']}, 'tried': [
            {'source': 'youtube', 'query': 'Hanuman Ramayan leaps ocean scene'}], 'candidates': [{'c': 'C1', 'asset': better}]}
        (self.pdir / 'broll' / 'finds.json').write_text(json.dumps({'P2': f}), encoding='utf-8')
        (self.pdir / 'broll' / 'judge-01.json').write_text(json.dumps({'picks': [
            {'item': 'P2', 'pick': 'C1', 'sure': True, 'same_scene': True}]}), encoding='utf-8')
        fresh.after_search(self.pdir, [self.ITEM], {'P2': f}, {}, snap, {'P2'}, quiet=True)
        return lowquality.better_found(self.pdir)

    def rung(self):
        with library.connect() as con:
            return next((r['step'], r['best']) for r in lowquality.ladder(con) + [{'name': 'Hanuman', 'step': 3, 'best': None}] if r['name'] == 'Hanuman')

    def test_from_step_0_to_1_to_3_and_the_old_clips_stay(self):
        self.assertEqual(self.rung(), (0, 'yt:hall'))
        self.assertEqual(self.video('video-1'), (False, 'yt:hall'))
        self.assertEqual(len(self.judged('yt:small', height=360)), 1)                    # clearer, still low
        self.assertEqual(self.rung(), (1, 'yt:small'))
        self.assertEqual(self.video('video-2'), (False, 'yt:small'))                      # searched again: not there yet
        self.assertEqual(len(self.judged('yt:official', height=1080, official=True)), 1)
        self.assertEqual(self.rung(), (3, None))                                          # the clearest official one
        self.assertEqual(self.video('video-3'), (True, None))
        self.assertEqual(fresh.climbing([self.ITEM], self.snap('video-3'), 'video-3'), [])
        with library.connect() as con:
            self.assertEqual({r[0] for r in con.execute("SELECT status FROM sources WHERE id IN ('yt:hall', 'yt:small')")}, {'ok'})
            self.assertEqual([tuple(r) for r in con.execute('SELECT who, project, step, best FROM climbs ORDER BY rowid')],
                             [('character:hanuman', 'video-1', 0, 'yt:hall'), ('character:hanuman', 'video-2', 1, 'yt:small')])

    def test_the_list_says_how_far_each_one_got(self):
        self.video('video-1')
        self.judged('yt:small', height=360)
        text = lowquality.listing()
        self.assertIn('filmed in a cinema (marked by you', text)
        self.assertIn('1 moment(s), step 0', text)
        self.assertIn('step 1 of 3  Hanuman (Ramayan (1987)): low quality, best yt:small; last searched', text)
        self.assertIn('in video-1: 1 found', text)

    def test_a_clear_clip_covers_and_an_official_one_is_searched_beside_it(self):
        self.source('yt:fan', 'Ramayan (1987) Hanuman leaps, fan pack', LEAP)
        library.remember('yt:fan', {'height': 1080, 'quality': SHARP})
        self.assertEqual(self.video('video-1'), (True, None))                             # step 2: covered
        self.hits = [{'id': 'fanfanfan01', 'title': 'Hanuman edit', 'channel': 'a fan', 'official': False, 'duration': 60.0},
                     {'id': 'studio00001', 'title': 'Hanuman leaps | Ramayan (1987)', 'channel': 'T-Series', 'official': True, 'duration': 60.0},
                     {'id': 'studio00002', 'title': 'Ram and Sita | Ramayan (1987)', 'channel': 'T-Series', 'official': True, 'duration': 60.0}]
        snap = self.snap('video-1')
        doc, text = self.say(fresh.run, self.pdir, [self.ITEM], snap, {'P2'})
        self.assertEqual(self.asked, ['Hanuman Ramayan official clip'])
        self.assertEqual([(v['id'], v['for'], v['why']) for v in doc['videos']], [('studio00001', ['P2'], 'climb')])
        self.assertIn('Hanuman (Ramayan): the best clip in your library is "clear, not official"', text)
        self.assertEqual(fresh.words(doc['videos'][0]), 'searched because your library has no official clip of Hanuman yet')
        self.say(fresh.run, self.pdir, [self.ITEM], snap, {'P2'})
        self.assertEqual(len(self.asked), 1)                                              # once a video ...
        self.video('video-2')
        self.say(fresh.run, self.pdir, [self.ITEM], self.snap('video-2'), {'P2'})
        self.assertEqual(len(self.asked), 2)                                              # ... and in every video

    def test_off_and_while_youtube_refuses_nothing_is_searched(self):
        self.source('yt:fan', 'Ramayan (1987) Hanuman leaps, fan pack', LEAP)
        self.video('video-1')
        with mock.patch('editkaro.youtube.resting', lambda: True):
            self.say(fresh.run, self.pdir, [self.ITEM], self.snap('video-1'), {'P2'})
        self.cfg['library_climb'] = False
        self.assertFalse(fresh.climb_on(self.pdir))
        self.say(fresh.run, self.pdir, [self.ITEM], self.snap('video-1'), {'P2'})
        self.assertEqual(self.asked, [])
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM climbs').fetchone()[0], 0)

    def test_his_low_link_with_a_name_waits_for_that_person_and_comes_last(self):
        self.only('yt:laugh')
        library.remember('x:123', {'source': 'x', 'url': 'https://x.com/a/status/123', 'folder': 'x/123'})      # nothing said who
        (self.lib / 'x/123').mkdir(parents=True)
        (self.lib / 'x/123/video.mp4').write_bytes(b'v')
        lowquality.set_mark('x:123', True, 'filmed in a cinema')
        self.assertEqual(self.video('video-1'), (False, None))
        self.assertEqual(self.rung()[1], None)
        self.assertTrue(linknames.keep('x:123', 'Hanuman (Dara Singh)', 'Ramayan (1987)'))
        self.assertEqual(self.video('video-2'), (False, 'x:123'))
        self.assertEqual(self.rung(), (0, 'x:123'))
        self.assertIn('"your link: Hanuman (Dara Singh) in Ramayan (1987)"', lowquality.listing())
        q = broll.better_query(self.ITEM, {}, self.place()['low'])
        self.assertTrue(q.startswith('Hanuman Ramayan leaps'), q)
        other = tl._item('P2', 20.0, 'scene', who='Ravan (Arvind Trivedi)', what='Ravan laughs')
        self.plan(other)
        self.assertIsNone(self.place('arvind-trivedi')['low'])                           # somebody else's place

    def test_a_still_picture_may_stand_in_for_a_clip_filmed_in_a_cinema(self):
        cands = [{'asset': f'yt:n{k}'} for k in range(4)] + [{'asset': 'tmdb:1', 'still': True}]
        low = [{'asset': 'yt:hall', 'low': 'filmed in a cinema'}]
        got, _ = broll.low_last([dict(c) for c in cands], 'weak', [dict(c) for c in low], self.snap().is_low, (), lambda aid: True)
        self.assertEqual([c['asset'] for c in got][:broll.SHEET_SHOWN], ['yt:n0', 'yt:n1', 'tmdb:1', 'yt:hall'])
        self.assertTrue(got[2]['instead'])
        got, _ = broll.low_last([dict(c) for c in cands], 'weak', [dict(c) for c in low], self.snap().is_low)
        self.assertEqual([c['asset'] for c in got][:broll.SHEET_SHOWN], ['yt:n0', 'yt:n1', 'yt:n2', 'yt:hall'])


class TheRightPerson(LowBase):
    def test_a_shared_first_name_is_somebody_else(self):
        self.assertFalse(lfirst.names_moment('Ram Kumar', 'Ram Gopal', 'a talk show'))
        self.assertFalse(lfirst.names_moment('Ram Kumar', 'Ram Gopal', 'Ramayan (1987)', ['Ramayan']))   # another surname
        self.assertTrue(lfirst.names_moment('Gopal', 'Ram Gopal', 'Ramayan (1987)', ['Ramayan']))        # his film
        self.assertFalse(lfirst.names_moment('Gopal', 'Ram Gopal', 'Krishna Leela', ['Ramayan']))        # another film
        self.assertTrue(lfirst.names_moment('Gopal Ram (in the forest)', 'Ram Gopal', 'x'))

    def test_the_dry_run_says_not_covered_when_the_moment_names_another_person(self):
        self.only('yt:laugh')
        self.plan(tl._item('P2', 20.0, 'scene', who='Gopal Verma', what='Gopal smiling at the river'))
        self.source('yt:show', 'A morning show', [(0.0, 5.0, 'Gopal Sharma', 'Gopal smiling at the river', 'cute', 'close')])
        nums, text = self.say(lfirst.dry_run, self.pdir)
        self.assertEqual(nums['covered'], 0)
        self.assertIn('P2 Gopal smiling at the river: not covered: no good library moment ("Gopal Sharma" in the library is '
                      'another person', text)

    def test_the_right_character_in_the_wrong_film_does_not_cover_a_named_film(self):
        self.only('yt:laugh')
        self.plan(tl._item('P2', 20.0, 'scene', who='Hanuman', film=('Hanuman Returns', 2007),
                           what='Hanuman Returns (2007): Hanuman leaps over the ocean'))
        self.source('yt:other', 'Ramayan 1987 best scenes', LEAP)
        cov = next(iter(lfirst.cover(self.pdir, self.snap()).values()))
        self.assertFalse(cov['places']['P2']['good'])
        self.source('yt:own', 'Hanuman Returns (2007) the ocean scene', LEAP)
        cov = next(iter(lfirst.cover(self.pdir, self.snap()).values()))
        self.assertEqual(cov['places']['P2']['best']['asset'], 'yt:own')

    def test_another_role_of_the_same_actor_is_not_this_character(self):
        self.only('yt:laugh')
        ravan = tl._item('P1', 10.0, 'vibe', who='Ravan (Arvind Trivedi)', what='Ravan laughing')
        sage = tl._item('P2', 20.0, 'vibe', who='Vikram (Arvind Trivedi)', film=('Vikram aur Betaal', 1985), what='Vikram laughing')
        self.plan(sage, ravan)
        lfirst.record_subjects(self.pdir)                                                # one actor, two roles, two films
        snap = self.snap()
        self.assertIn('ravan', snap.other_roles(sage))
        self.assertNotIn('', snap.other_roles(sage))                                     # (a spelling in Devanagari)
        self.assertNotIn('vikram', snap.other_roles(sage))
        names, films = snap.names_for({'key': 'x', 'names': ['Vikram', 'Arvind Trivedi'], 'films': [('Vikram aur Betaal', 1985)]})
        self.assertFalse(snap.is_them(sage, 'Ravan', 'Ramayan 1987: Ravan laughs', names, films))
        self.assertTrue(snap.is_them(sage, 'Vikram', 'Vikram aur Betaal full episode', names, films))
        self.assertTrue(snap.is_them(ravan, 'Ravan', 'Ramayan 1987: Ravan laughs', ['Ravan', 'Arvind Trivedi'], ['Ramayan']))

    def test_the_pool_takes_only_sources_that_name_the_person(self):
        self.source('yt:show', 'A morning show', [(0.0, 5.0, 'Gopal Sharma', 'Gopal smiling', 'cute', 'close')])
        self.assertEqual(research.library_for(['Gopal Verma']), [])
        self.assertEqual(research.library_for(['Gopal Sharma']), ['yt:show'])


class NamedByItsTitle(LowBase):
    def setUp(self):
        super().setUp()
        self.only('yt:laugh')
        self.item = self.plan(tl._item('P2', 20.0, 'scene', what='Hanuman carrying the mountain to Lakshman'))
        self.video('yt:titled', 'Ramayan 1987: Hanuman brings the mountain')
        self.video('yt:other', 'Krishna lifts the mountain')

    def video(self, aid, title, **kw):
        folder = aid.replace(':', '/')
        (self.lib / folder).mkdir(parents=True, exist_ok=True)
        (self.lib / folder / 'search.mp4').write_bytes(b'v')
        library.remember(aid, {'source': 'youtube', 'title': title, 'folder': folder, **kw})      # never mapped

    def test_the_librarys_own_titles_are_named_before_the_internet(self):
        _, text = self.say(lfirst.dry_run, self.pdir)
        self.assertIn('in the library by title, looked through first: "Ramayan 1987: Hanuman brings the mountain"', text)
        self.assertNotIn('Krishna lifts', text)

    def test_a_low_or_a_deleted_one_is_not_named(self):
        library.remember('yt:titled', {'height': 240})
        self.assertEqual(self.place()['titles'], [])
        library.remember('yt:titled', {'height': 1080})
        self.assertEqual([t['asset'] for t in self.place()['titles']], ['yt:titled'])
        (self.lib / 'yt/titled/search.mp4').unlink()
        self.assertEqual(self.place()['titles'], [])

    def test_a_place_that_says_its_film_gets_that_films_trailer_and_no_other_films_videos(self):
        self.plan(tl._item('P2', 20.0, 'scene', who='Hanuman', film=('Lanka Rising', 2030),
                           what='Lanka Rising (2030) trailer: Hanuman lands in the court'))
        self.video('yt:trailer', 'Lanka Rising | Final Trailer | In Theaters', official=True)
        self.video('yt:song', 'Lanka Rising | Song Promo', official=True)                  # official, of the film: last
        self.video('yt:fan', 'Lanka Rising fan theories')                                  # shares nothing: not named
        self.video('yt:court', 'Hanuman in the court, Ramayan 1987')                       # another film's court
        titles = next(iter(lfirst.cover(self.pdir, self.snap()).values()))['places']['P2']['titles']
        self.assertEqual([t['asset'] for t in titles], ['yt:trailer', 'yt:song'])

    def test_it_joins_the_pool_for_that_place_and_costs_no_gemini(self):
        g = research.subjects(self.pdir)[0]
        fake = lambda aid: {'asset': aid, 'title': aid, 'official': False, 'fp': {'shots': []}, 'video': 'v', 'library': True}  # noqa: E731
        with mock.patch.object(research, 'library_source', fake):
            (videos, _), _ = self.say(research.gather, self.pdir, g, {'need': 'exact'}, {}, [])
        self.assertEqual([(v['asset'], v.get('by_title'), v['for']) for v in videos], [('yt:titled', True, ['P2'])])
        from editkaro import gemini
        with mock.patch.object(gemini, 'on', lambda pdir: True), \
                mock.patch.object(gemini, 'map_source', side_effect=AssertionError('Gemini was asked')):
            left = research.map_pool(self.pdir, g, videos, quiet=True)
        self.assertEqual(left, {'yt:titled': 'named by its title'})

    def test_the_judge_reads_which_sources_they_are(self):
        import numpy as np
        f = {'status': 'weak', 'library_titles': ['yt:titled'], 'candidates': [
            {'c': 'W4', 'asset': 'yt:titled', 'title': 'Hanuman brings the mountain', 'whole': True}]}
        with mock.patch.object(broll, '_cand_cell', lambda c, want: np.zeros((broll.TH + 24, broll.CW, 3), np.uint8)):
            _, lines = broll._choose_block('P2', self.item, f, {'assets': {}}, self.root)
        self.assertIn('  IN YOUR LIBRARY, by title (the moment may be in it): W4 "Hanuman brings the mountain"', lines)


class TheCriticIsTold(LowBase):
    def test_placed_low_clips_the_worst_first_each_source_once(self):
        self.only('yt:leap', 'yt:laugh', 'yt:old')
        library.remember('yt:leap', {'height': 360})
        library.remember('yt:old', {'height': 240, 'given': True})
        self.say(lowquality.mark, 'yt:laugh', 'filmed in a cinema')
        media = {k: {'asset': f'yt:{k}'} for k in ('leap', 'laugh', 'old', 'fine')}
        v2 = [{'media': k, 'rec_f': n * 100, 'plan': f'P{n}'} for n, k in enumerate(('leap', 'laugh', 'old', 'fine', 'leap'), 1)]
        v2.append({'media': 'old', 'rec_f': 900, 'plan': 'P9', 'still': True})
        got = lowquality.placed({'tracks': {'V2': v2}, 'media': media})
        self.assertEqual([(it['plan'], why, given) for it, why, given in got],
                         [('P2', 'filmed in a cinema', False), ('P3', 'only 240p', True), ('P1', 'only 360p', False)])

    def test_it_is_a_could_so_it_costs_no_points(self):
        from editkaro import critic, findings
        self.assertEqual(critic.KINDS['low_quality'][0], 'could')
        self.assertEqual(critic.AREA_OF['low_quality'], 'broll')
        self.assertIn('low_quality', findings.KINDS)


if __name__ == '__main__':
    unittest.main()
