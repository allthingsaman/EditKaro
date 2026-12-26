"""EK-032 phase 4: maps whose every border, place and way has a source. A made-up small world, made-up pages, no internet."""
import gc
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import mapdata, mapdraw, maps
from editkaro.common import load_json, save_json

INDIA = load_json(Path(__file__).parent / 'data' / 'india_outline.json')['ring']
PAGE = 'https://example.org/ramayan'
WAY = 'Ram went from Ayodhya to Chitrakoot and then on to Panchavati in the south'


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


def feature(ring, **props):
    return {'type': 'Feature', 'properties': props, 'geometry': {'type': 'Polygon', 'coordinates': [ring]}}


def world(folder, india=INDIA, more=()):
    """A small world as the real files are written: one land, one river, a lake and a reservoir, India and a neighbour, some old states."""
    folder = Path(folder)
    river = {'type': 'Feature', 'properties': {'featurecla': 'River', 'name': 'Sarayu', 'scalerank': 2},
             'geometry': {'type': 'MultiLineString', 'coordinates': [[[79, 29], [83, 26]]]}}
    files = {
        'land': [feature(box(60, 5, 100, 45), featurecla='Land')],
        'rivers': [river],
        'lakes': [feature(box(76, 20, 77, 21), featurecla='Lake', name='An old lake', scalerank=0),
                  feature(box(80, 20, 81, 21), featurecla='Reservoir', name='A dam', scalerank=0)],
        'countries': [feature(india, NAME='India', ADMIN='India', NAME_EN='India'), feature(box(60, 24, 66, 30), NAME='Madra', ADMIN='Madra'), *more],
        'towns': [{'type': 'Feature', 'properties': {'name': n, 'latitude': a, 'longitude': b, 'adm0name': 'India', 'adm1name': s, 'scalerank': 3},
                   'geometry': None} for n, a, b, s in (('Ayodhya', 26.8, 82.2, 'Uttar Pradesh'), ('Mithila', 26.35, 86.07, 'Bihar'))],
    }
    paths = {}
    for name, fs in files.items():
        paths[name] = folder / f'{name}.geojson'
        paths[name].write_text(json.dumps({'type': 'FeatureCollection', 'features': fs}), encoding='utf-8')
    states = [('Kosala', -600, -501, box(81, 26, 83, 28)), ('Kosala', -500, -401, box(80, 25, 84, 28)), ('Kosala', -400, -350, box(79, 24, 86, 29)),
              ('Videha', 1200, 1300, box(85, 25, 87, 27)), ('Lanka', -20, 40, box(79, 7, 82, 10))]
    rows = [json.dumps(feature(r, Name=n, FromYear=a, ToYear=b, Area=1.0, Type='POLITY', Wikipedia='')) for n, a, b, r in states]
    paths['borders'] = folder / 'cliopatria.zip'
    with zipfile.ZipFile(paths['borders'], 'w') as z:
        z.writestr('cliopatria.geojson', '{\n"type": "FeatureCollection",\n"features": [\n' + ',\n'.join(rows) + '\n]\n}\n')
    return paths


class World(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.home = mock.patch.object(mapdata, 'HOME', Path(cls.tmp.name) / 'maps')
        cls.home.start()
        mapdata._open.clear()
        mapdata.pack(world(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        mapdata._open.clear()
        gc.collect()                                    # (Windows: a file that is still open can't be deleted)
        cls.home.stop()
        cls.tmp.cleanup()

    def checked(self, things, pages=None, **m):
        return maps.Checked({'id': 'MP1', 'anchor': {'line': 'L1'}, 'things': things, **m}, pages)

    def refused(self, words, things, pages=None, **m):
        c = self.checked(things, pages, **m)
        self.assertTrue(any(words in p for p in c.problems), c.problems)
        return c


def area(source, name='Kosala', **k):
    return {'kind': 'area', 'name': name, 'source': source, **k}


def town(name, **k):
    return {'kind': 'place', 'name': name, 'source': f'naturalearth:{name}', **k}


def pages(state='said', at=None, quote=WAY, title='The way'):
    return {maps._key(PAGE, quote): {'state': state, 'title': title, 'at': at}}


class ASourceIsAMust(World):
    def test_a_border_without_a_source_stops_the_map_with_its_name(self):
        self.refused('area "Kosala" has no source', [area('')], year=-450)

    def test_rams_way_to_lanka_without_a_source_is_refused(self):
        self.refused('Ayodhya to Lanka" has no source', [town('Ayodhya'), {'kind': 'route', 'stops': ['Ayodhya', 'Lanka']}])

    def test_a_border_never_comes_from_a_page(self):
        self.refused('never from a page', [area(PAGE, quote=WAY)], pages(), year=-450)

    def test_a_state_nobody_knows_tells_what_there_is(self):
        self.refused('python run.py map --find', [area('cliopatria:Kishkindha')], year=-450)

    def test_a_place_needs_a_sentence_that_names_it(self):
        x = {'kind': 'place', 'name': 'Panchavati', 'at': [20.0, 73.8], 'source': PAGE}
        self.refused('"quote" is missing', [x])
        self.refused('does not name Panchavati', [{**x, 'quote': 'Nobody is named in this sentence'}])
        self.refused('is not on https://example.org', [{**x, 'quote': WAY}], pages('missing'))
        self.assertEqual(self.checked([{**x, 'quote': WAY}], pages()).problems, [])

    def test_a_name_spelled_another_way_there(self):
        q = 'Kampilya was the capital of the south'
        x = {'kind': 'place', 'name': 'Kampil', 'at': [27.6, 79.3], 'source': PAGE, 'quote': q}
        self.assertEqual(self.checked([x], pages(quote=q)).problems, [])
        self.refused('does not name Kampilla', [{**x, 'name': 'Kampilla'}], pages(quote=q))
        self.assertEqual(self.checked([{**x, 'name': 'Kampilla', 'also': ['Kampilya']}], pages(quote=q)).problems, [])

    def test_a_dot_far_from_where_its_page_puts_it_is_a_mistake(self):
        x = {'kind': 'place', 'name': 'Panchavati', 'at': [28.0, 73.8], 'source': PAGE, 'quote': WAY}
        self.refused('km from where its own page puts it', [x], pages(at=[20.0, 73.8]))
        x.pop('at')
        c = self.checked([x], pages(at=[20.0, 73.8]))
        self.assertEqual((c.problems, c.places[0]['lat']), ([], 20.0))

    def test_a_dot_nobody_can_check_is_told(self):
        c = self.checked([{'kind': 'place', 'name': 'Panchavati', 'at': [20.0, 73.8], 'source': PAGE, 'quote': WAY}], pages())
        self.assertIn('look whether the dot is right', ' '.join(c.notes))

    def test_a_page_that_does_not_open_is_told_not_hidden(self):
        c = self.checked([{'kind': 'place', 'name': 'Panchavati', 'at': [20.0, 73.8], 'source': PAGE, 'quote': WAY}])
        self.assertEqual(c.problems, [])
        self.assertIn('not read by code yet', ' '.join(c.notes))

    def test_a_way_needs_every_stop_on_the_map_and_in_the_sentence(self):
        far = {'kind': 'place', 'name': 'Chitrakoot', 'at': [25.2, 80.9], 'source': PAGE, 'quote': WAY}
        way = {'kind': 'route', 'stops': ['Ayodhya', 'Chitrakoot'], 'source': PAGE, 'quote': WAY}
        c = self.checked([way, town('Ayodhya'), far], pages())
        self.assertEqual((c.problems, len(c.routes)), ([], 1))
        self.refused('Chitrakoot is not a place of this map', [way, town('Ayodhya')], pages())
        self.refused('does not name Mithila', [{**way, 'stops': ['Ayodhya', 'Mithila']}, town('Ayodhya'), town('Mithila')], pages())
        self.refused('needs a page that names its stops', [{**way, 'source': 'naturalearth:Ayodhya'}, town('Ayodhya'), far], pages())

    def test_the_pages_are_opened_once_and_a_closed_one_again(self):
        with tempfile.TemporaryDirectory() as d:
            m = [{'things': [{'kind': 'place', 'name': 'Chitrakoot', 'source': PAGE, 'quote': WAY}]}]
            with mock.patch.object(maps, 'open_page', side_effect=OSError('403')):
                self.assertEqual(next(iter(maps.ask_pages(d, m).values()))['state'], 'closed')
            page = {'title': 'x', 'text': 'Before. Ram went from Ayodhya (Hindi: अयोध्या (ayodhya)) to Chitrakoot[12] and then on to Panchavati in the south.',
                    'at': None}
            with mock.patch.object(maps, 'open_page', return_value=page) as opened:
                self.assertEqual(next(iter(maps.ask_pages(d, m).values()))['state'], 'said')
                maps.ask_pages(d, m)
                self.assertEqual(opened.call_count, 1)

    def test_an_address_in_the_own_network_is_never_opened(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(maps, 'open_page') as opened:
            maps.ask_pages(d, [{'things': [{'source': 'http://192.168.1.1/x', 'quote': WAY}]}])
            self.assertFalse(opened.called)


class IndiasOutline(World):
    def test_it_holds_the_seven_places(self):
        self.assertEqual(mapdata.outside_india([np.array(INDIA)]), [])
        self.assertEqual([p[0] for p in mapdata.INDIA], ['Gilgit', 'Skardu', 'Muzaffarabad', 'Siachen', 'Shaksgam', 'Aksai Chin', 'Tawang'])
        self.assertTrue(mapdata.check_india())

    def test_another_outline_is_never_used(self):
        without_north = [[x, min(y, 34.0)] for x, y in INDIA]
        self.assertEqual(len(mapdata.outside_india([np.array(without_north)])), 6)
        for india, more in ((without_north, ()), (INDIA, [feature(box(91, 27, 92.5, 28.5), NAME='Madra', ADMIN='Madra')])):
            with tempfile.TemporaryDirectory() as d, mock.patch.object(mapdata, 'HOME', Path(d) / 'maps'), \
                    mock.patch('sys.stderr', io.StringIO()) as err:
                with self.assertRaises(SystemExit):
                    mapdata.pack(world(d, india, more))
                self.assertIn('no map of today is drawn from it', err.getvalue())
                self.assertFalse(mapdata.ready())
                mapdata._open.clear()
                gc.collect()
        mapdata._open.clear()

    def test_it_is_looked_at_before_every_map_of_today(self):
        with tempfile.TemporaryDirectory() as d:
            save_json(Path(d) / 'maps.json', {'maps': [{'id': 'MP1', 'anchor': {'line': 'L1'}, 'today': True, 'things': [town('Ayodhya')]}]})
            with mock.patch.object(mapdata, 'check_india', side_effect=SystemExit) as looked, self.assertRaises(SystemExit):
                maps.check(d)
            self.assertTrue(looked.called)


class TheYears(World):
    def test_the_shape_that_holds_in_the_year(self):
        self.assertEqual({k: mapdata.border('Kosala', -450)[k] for k in ('from', 'to', 'about')}, {'from': -500, 'to': -401, 'about': None})

    def test_near_is_about_and_far_is_nothing(self):
        self.assertEqual(mapdata.border('Videha', 1190)['about'], 1200)
        self.assertEqual(mapdata.border('Videha', 1320)['about'], 1300)
        self.assertIsNone(mapdata.border('Videha', 1326))

    def test_there_is_no_year_zero(self):
        self.assertEqual(mapdata.border('Lanka', -44)['about'], -20)
        self.assertIsNone(mapdata.border('Lanka', 66))
        self.assertEqual(mapdata.border('Kosala', -325)['about'], -350)
        self.assertIsNone(mapdata.border('Kosala', -324))
        self.assertEqual([maps.year_of(y) for y in (1453, '1453', '600 BC', '300 BCE', '50 AD', 0, 'long ago', None)],
                         [1453, 1453, -600, -300, 50, None, None, None])
        self.assertEqual([maps.year_words(y) for y in (-600, 50, 1453)], ['600 BC', '50 AD', '1453'])

    def test_about_stands_on_the_screen_with_the_year_the_border_is_of(self):
        c = self.checked([area('cliopatria:Videha', 'Videha')], year=1190)
        self.assertEqual((c.shown_years(), c.source_line()), ([('1200', True)], 'Borders: Cliopatria, about 1200'))

    def test_no_border_for_the_year_draws_the_places_only(self):
        c = self.checked([area('cliopatria:Videha', 'Videha'), town('Mithila')], year=1100)
        self.assertEqual((c.problems, c.areas, len(c.places)), ([], [], 1))
        self.assertIn('no border is known within 25 years', c.notes[0])
        self.assertEqual(c.source_line(), 'Map: Natural Earth')

    def test_years_go_forwards(self):
        self.refused('must go forwards', [area('cliopatria:Kosala')], years=[-450, -550])
        self.assertEqual(self.checked([area('cliopatria:Kosala:-500')], years=[-550, -450]).problems, [])
        self.refused('the source names the shape of 1200', [area('cliopatria:Kosala:1200')], year=-450)


class ThenIsNotNow(World):
    def test_an_old_border_is_never_on_a_map_of_today(self):
        self.refused('never drawn on a map of today', [area('cliopatria:Kosala')], today=True)
        self.refused('only one of today, year', [area('cliopatria:Kosala')], today=True, year=-450)

    def test_todays_border_is_never_on_a_map_of_the_past(self):
        self.refused('not drawn on a map of the past', [area('naturalearth:India', 'India')], year=1500)

    def test_from_1947_on_no_border_of_the_old_file(self):
        c = self.checked([area('cliopatria:Videha', 'Videha'), town('Mithila')], year=1950)
        self.assertEqual(c.areas, [])
        self.assertIn('from 1947 on', c.notes[0])

    def test_only_a_map_of_today_has_todays_countries_and_dams(self):
        now = maps.scene(self.checked([town('Ayodhya')], today=True), 320, 180, 6.0)
        then = maps.scene(self.checked([town('Ayodhya')], year=-450), 320, 180, 6.0)
        self.assertEqual((bool(now['lines']), now['reservoirs'], bool(now['lit'])), (True, True, True))
        self.assertEqual((then['lines'], then['reservoirs'], then['lit']), (None, False, []))


class TheDrawing(World):
    def test_the_globe_becomes_flat_and_back(self):
        x, y = mapdraw.flat([(82.2, 26.8)], (78.0, 22.0))[0]
        lon, lat = mapdraw.back(x, y, (78.0, 22.0))
        self.assertAlmostEqual(lon, 82.2, 6)
        self.assertAlmostEqual(lat, 26.8, 6)
        self.assertGreater(x, 0)
        self.assertLess(y, 0)                           # (north is up)

    def test_all_of_it_is_in_the_picture_in_both_shapes(self):
        pts = np.array(INDIA)
        for shape in ((16, 9), (9, 16)):
            middle, (w, h) = mapdraw.fit(pts, shape)
            p = np.abs(mapdraw.flat(pts, middle))
            self.assertLess(p[:, 0].max(), w / 2)
            self.assertLess(p[:, 1].max(), h / 2)

    def test_a_ring_is_cut_at_the_edge(self):
        got = mapdraw._clip(np.array(box(-10, -10, 10, 10)[:4], float), (0, 0, 5, 5))
        self.assertEqual((got.min(), got.max()), (0, 5))

    def test_a_state_grows_over_its_years_and_a_way_is_drawn(self):
        far = {'kind': 'place', 'name': 'Chitrakoot', 'at': [25.2, 80.9], 'source': PAGE, 'quote': WAY}
        c = self.checked([area('cliopatria:Kosala'), town('Ayodhya'), far,
                          {'kind': 'route', 'stops': ['Ayodhya', 'Chitrakoot'], 'source': PAGE, 'quote': WAY}], pages(), years=[-550, -450, -380])
        self.assertEqual(c.problems, [])
        spec = maps.scene(c, 480, 270, 9.0, None, {'accent': (255, 0, 0), 'accent2': (0, 0, 255)})
        s = mapdraw.Scene(spec, 480, 270, 9.0)
        ends = [y['at'] + mapdraw.GROW_S + 0.05 for y in spec['years']]

        def red(t):
            img = s._land_at(*s._state_at(t)[:2]).astype(int)
            return int(((img[..., 2] - img[..., 1]) > 60).sum())
        grown = [red(0.0)] + [red(t) for t in ends]
        self.assertEqual(grown[0], 0)
        self.assertTrue(grown[0] < grown[1] < grown[2] < grown[3], grown)
        self.assertTrue(red(ends[0] + 0.01) <= red(spec['years'][1]['at'] + mapdraw.GROW_S / 2) <= grown[2])
        self.assertEqual(s.frame(9.0).shape, (270, 480, 3))
        self.assertGreater(int(np.abs(s.frame(0.0).astype(int) - s.frame(9.0)).max()), 60)

    def test_each_thing_comes_on_its_word_or_one_after_another(self):
        c = self.checked([area('cliopatria:Kosala'), town('Ayodhya', say='Ayodhya'), town('Mithila')],
                         years=[-550, {'year': -450, 'say': 'baad mein'}])
        ys, ps, _ = maps.times(c, 10.0, {'Ayodhya': 6.5, 'baad mein': 4.0}.get)
        self.assertEqual((ys[1], ps[0]), (4.0, 6.5))
        ys, ps, _ = maps.times(c, 3.0, lambda say: None)
        self.assertTrue(all(0 < t <= 2.1 for t in ys + ps))


class InTheEdit(World):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = Path(self.d.name)
        save_json(self.p / 'maps.json', {'maps': [
            {'id': 'MP1', 'anchor': {'line': 'L1', 'say': 'Kosala'}, 'title': 'Kosala', 'year': -450, 'things': [area('cliopatria:Kosala')]},
            {'id': 'MP2', 'anchor': {'line': 'L2', 'say': 'Lanka'}, 'things': [town('Ayodhya'), {'kind': 'route', 'stops': ['Ayodhya', 'Lanka']}]}]})

    def tearDown(self):
        self.d.cleanup()

    def test_a_map_is_a_place_of_its_own_and_gone_when_off(self):
        plan = maps.into_plan(self.p, {'items': [{'id': 'P1', 'type': 'broll'}, {'id': 'MP1', 'type': 'map', 'removed_by_you': True}]})
        by = {it['id']: it for it in plan['items']}
        self.assertEqual(list(by), ['P1', 'MP1', 'MP2'])
        self.assertTrue(by['MP1']['removed_by_you'])
        self.assertIn('has no source', by['MP2']['not_shown'])
        with mock.patch.object(maps, 'settings', lambda: {'maps': False}):
            self.assertEqual([it['id'] for it in maps.into_plan(self.p, plan)['items']], ['P1'])

    def test_a_page_he_gave_for_it_takes_its_place(self):
        plan = maps.into_plan(self.p, {'items': [{'id': 'MP1', 'type': 'proof', 'was': 'map'}]})
        self.assertEqual([it['id'] for it in plan['items']], ['MP1', 'MP2'])

    def test_a_video_without_maps_is_left_alone(self):
        with tempfile.TemporaryDirectory() as d:
            plan = {'items': [{'id': 'P1', 'type': 'broll'}]}
            self.assertEqual(maps.into_plan(d, plan), {'items': [{'id': 'P1', 'type': 'broll'}]})
            self.assertEqual((maps.planner_lines(d), maps.critic_lines(d, {'tracks': {}})), ([], []))

    def test_a_map_whose_words_are_over_too_soon_is_told(self):
        short = {'id': 'MP1', 'type': 'map', 'at': 61.0, 'dur': 4.0, 'needs_s': 8.5}
        self.assertIn('4 s for a map that needs 8', maps.plan_notes([short])[0])
        fine = [{**short, 'dur': 8.0}, {**short, 'dropped': 'cut'}, {**short, 'not_shown': 'no source'}, {'id': 'P1', 'type': 'broll', 'at': 1.0, 'dur': 1.0}]
        self.assertEqual(maps.plan_notes(fine), [])

    def test_what_could_not_be_drawn_is_told(self):
        it = {'id': 'MP2', 'type': 'map', 'what': 'Map: Lanka', 'at': 4.0}
        self.assertIsNone(maps.candidate(self.p, it))
        line = maps.place_lines(self.p, [it], {'tracks': {'V2': []}})[0]
        self.assertIn('"Ayodhya to Lanka" has no source', line)

    def test_the_storyboard_and_the_critic_read_its_sources(self):
        plan = maps.into_plan(self.p, {'items': []})
        save_json(self.p / 'plan.json', plan)
        words = maps.beat_words(self.p, {}, plan['items'][0])
        self.assertIn('Cliopatria: Kosala', words)
        self.assertIn('NOT DRAWN', maps.beat_words(self.p, {}, plan['items'][1]))
        tl = {'media': {'b1': {'asset': 'map:x/MP1'}}, 'tracks': {'V2': [{'media': 'b1', 'plan': 'MP1', 'rec_in': 3.0}]}}
        self.assertIn('Kosala (450 BC)', maps.critic_lines(self.p, tl)[1])

    def test_the_storyboard_says_how_long_it_really_is_there(self):
        it = maps.into_plan(self.p, {'items': []})['items'][0]
        self.assertIn('full screen, 7 s', maps.beat_words(self.p, {'src_in': 0.0, 'src_out': 7.0}, it))

    def test_its_still_on_the_storyboard_is_the_whole_map(self):
        from editkaro.storyboard import still_times
        tl = {'fps': '25/1', 'duration': 30.0, 'media': {'a1': {'asset': 'map:x/MP1'}, 'a2': {'asset': 'wikimedia:x'}},
              'tracks': {'V2': [{'media': 'a1', 'plan': 'MP1', 'rec_f': 100, 'len_f': 150}, {'media': 'a2', 'plan': 'P1', 'rec_f': 250, 'len_f': 150}]}}
        t = still_times(tl, [{'n': 1, 't': 4.0, 'end': 10.0, 'ids': ['MP1']}, {'n': 2, 't': 10.0, 'end': 16.0, 'ids': ['P1']}])
        self.assertAlmostEqual(t[0], 9.8)
        self.assertLess(t[1], 11.0)

    def test_a_map_has_its_room_before_a_picture_that_overlaps_it(self):
        from editkaro.broll import lay_out
        plan = [{'id': 'P1', 'type': 'broll', 'priority': 1, 'at': 0.3}, {'id': 'MP1', 'type': 'map', 'priority': 1, 'at': 1.1}]
        wanted = [{'id': it['id'], 'priority': maps.turn(it), 't0': it['at'], 't1': it['at'] + 5.0, 'min': 1.5, 'max': 7.0, 'cand_len': 30.0,
                   'least': 1.5} for it in plan]
        placed, missed = lay_out(wanted, [], [], [], 20.0)
        self.assertEqual(([p[0] for p in placed], [m[0] for m in missed]), (['MP1'], ['P1']))

    def test_the_licence_line_only_with_old_borders(self):
        c = {'item': 'MP1', 'clean': [0, 5]}
        old = maps.credit(self.p, {'id': 'MP1', 'what': 'Map: Kosala'}, c)
        lines = maps.description_lines([old])
        self.assertIn('CC BY 4.0', lines[0])
        self.assertIn('simplified', lines[0])
        self.assertEqual(maps.description_lines([{'map': {'old': False, 'links': []}}]), [maps.EARTH_LINE])
        self.assertEqual(maps.description_lines([{'asset': 'yt:x'}]), [])


class TheFiles(unittest.TestCase):
    def test_only_the_very_same_file_is_taken(self):
        import hashlib
        data = b'land and sea' * 100
        with tempfile.TemporaryDirectory() as d:
            to = Path(d) / 'x.geojson'

            def answer(body, status=200):
                r = io.BytesIO(body)
                r.status = status
                return mock.patch('urllib.request.urlopen', return_value=r)
            sha = hashlib.sha256(data).hexdigest()
            with answer(b'x' * len(data)), self.assertRaises(OSError):
                mapdata._fetch('https://example.org/x', to, len(data), sha)
            self.assertFalse(to.exists())
            with answer(data[:500]), self.assertRaises(OSError):          # the line broke: what came is kept ...
                mapdata._fetch('https://example.org/x', to, len(data), sha)
            with answer(data[500:], 206) as asked:                        # ... and it goes on from there
                mapdata._fetch('https://example.org/x', to, len(data), sha)
            self.assertEqual(asked.call_args[0][0].get_header('Range'), 'bytes=500-')
            self.assertEqual(to.read_bytes(), data)


if __name__ == '__main__':
    unittest.main()
