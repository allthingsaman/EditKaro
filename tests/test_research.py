"""1.5.0, the researcher (phase 3 of the plan "an editor that understands"): subjects from the B-roll plan, the
researchers' inputs and the check of their answers, the maps kept in the asset library, Gemini (only internet
sources, the free YouTube hours, the answer's shapes, several keys in turn), and the search with a subject's pool: the
W sources the judges look through whole, their maps, a W pick placed like any other."""
import json
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro import assets, broll, gemini, moments, research  # noqa: E402


def item(iid, at, kind='vibe', who='Hanuman (Dara Singh)', what='Hanuman smiling', dur=4.0, **kw):
    return {'id': iid, 'type': 'broll', 'kind': 'movie_clip', 'at': at, 'dur': dur, 'clip_kind': kind,
            'subject': {'type': 'referenced_film', 'title': 'Ramayan', 'year': 1987, 'who': who}, 'what': what,
            'anchor': {'line': 'L1', 'say': 'Hanuman ji'}, 'look_for': ['a man in a monkey costume'], **kw}


PLAN = {'items': [
    item('P1', 10.0, 'vibe', what='Hanuman smiling, a warm moment'),
    item('P2', 20.0, 'scene', what='Hanuman lifting the mountain', dur=5.0),
    {'id': 'P3', 'type': 'broll', 'kind': 'movie_clip', 'at': 30.0, 'dur': 3.0, 'clip_kind': 'vibe',
     'subject': {'type': 'person', 'title': 'Dara Singh'}, 'what': 'Dara Singh laughing on set'},
    {'id': 'P4', 'type': 'broll', 'kind': 'movie_clip', 'at': 40.0, 'dur': 3.0, 'clip_kind': 'scene',
     'subject': {'type': 'referenced_film', 'title': 'Sholay', 'year': 1975}, 'what': 'Sholay: the water tank scene'},
    {'id': 'P5', 'type': 'broll', 'kind': 'stock', 'at': 50.0, 'dur': 3.0, 'subject': {'type': 'place', 'title': 'a river'},
     'what': 'a river at dawn'},
    {'id': 'P6', 'type': 'keep_face', 'at': 60.0, 'dur': 3.0}]}


def _video(path, secs=20, fps=2, h=180, w=320):
    rng = np.random.default_rng(3)
    frames = [(rng.uniform(0, 255, (h, w, 3))).astype(np.uint8) for _ in range(secs * fps)]
    path.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{w}x{h}', '-r', str(fps),
                        '-i', '-', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', str(path)],
                       input=b''.join(f.tobytes() for f in frames), capture_output=True)
    assert p.returncode == 0, p.stderr
    return path


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.lib, self.pdir = root / 'lib', root / 'proj'
        self.lib.mkdir()
        (self.pdir / 'broll').mkdir(parents=True)
        (self.pdir / 'plan.json').write_text(json.dumps(PLAN), encoding='utf-8')
        (self.pdir / 'project.json').write_text(json.dumps({'genre': 'review'}), encoding='utf-8')
        self.patches = [mock.patch.object(assets, 'library', lambda: self.lib),
                        mock.patch.object(assets, 'keys', lambda: {}),
                        mock.patch.object(gemini, 'CACHE', root), mock.patch.object(assets, 'CACHE', root)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def source(self, aid='yt:fan', shots=((0.0, 4.0), (4.0, 9.0), (9.0, 14.0), (14.0, 20.0)), title='Hanuman best moments',
               source='youtube', video=True):
        folder = aid.replace(':', '/')
        if video:
            _video(self.lib / folder / ('search.mp4' if source == 'youtube' else 'video.mp4'))
        (self.lib / folder).mkdir(parents=True, exist_ok=True)
        (self.lib / folder / 'frames.json').write_text(json.dumps({'model': moments.SMALL, 'fps': 2.0, 'frames': [],
                                                                   'shots': [list(s) for s in shots]}), encoding='utf-8')
        np.save(self.lib / folder / 'frames.npy', np.zeros((1, 8), np.float16))      # a fingerprint made before
        assets.remember(aid, source=source, title=title, folder=folder, official=False)
        name = 'search.mp4' if source == 'youtube' else 'video.mp4'
        return {'asset': aid, 'title': title, 'official': False, 'fp': {'shots': [list(s) for s in shots]},
                'video': str(self.lib / folder / name), 'found': True}


class Subjects(Base):
    def test_grouped_by_the_actor_then_the_film(self):
        subs = research.subjects(self.pdir)
        self.assertEqual([g['key'] for g in subs], ['dara-singh', 'sholay-1975'])
        dara = subs[0]
        self.assertEqual([i['id'] for i in dara['items']], ['P1', 'P2', 'P3'])     # the character and the actor himself
        self.assertEqual(dara['names'], ['Hanuman', 'Dara Singh'])
        self.assertEqual(dara['whos'], ['Hanuman (Dara Singh)', 'Dara Singh'])
        self.assertEqual(dara['films'], [('Ramayan', 1987)])
        self.assertEqual(dara['need'], 'variety')
        self.assertEqual(subs[1]['need'], 'exact')
        self.assertEqual(research.need_of([item('P9', 1.0, 'vibe', dur=3.0)]), 'brief')
        self.assertEqual(research.need_of([item('P9', 1.0, 'vibe', dur=12.0)]), 'variety')
        self.assertIsNone(research.subject_of(PLAN['items'][4], {}))             # a river: no researcher

    def test_quick_and_deep(self):
        self.assertEqual(research.mode(self.pdir), 'deep')
        (self.pdir / 'project.json').write_text(json.dumps({'research': 'quick'}), encoding='utf-8')
        self.assertEqual(research.mode(self.pdir), 'quick')
        self.assertEqual(broll.research_inputs(self.pdir), [])

    def test_mentions(self):
        self.assertTrue(research.mentions('Hanuman (monkey costume), Ram', 'Hanuman'))
        self.assertTrue(research.mentions('Dara Singh on set', 'Dara Singh'))
        self.assertTrue(research.mentions('Ram laughing', 'Ram'))
        self.assertTrue(research.mentions('Sita in the forest', 'Sita Devi'))     # one telling word will do
        self.assertFalse(research.mentions('a doctor in a lab', 'Doctor Strange'))  # "doctor" alone names nobody
        self.assertFalse(research.mentions('', 'Hanuman'))


class InputsAndCheck(Base):
    def answer(self, **over):
        s = {'key': 'dara-singh', 'need': 'variety',
             'works': [{'title': 'Ramayan', 'year': 1987, 'why': 'his Hanuman'}],
             'links': [{'url': 'https://www.youtube.com/watch?v=AAAAAAAAAAA', 'kind': 'compilation', 'what': 'best moments',
                        'for': []},
                       {'url': 'https://giphy.com/gifs/ramayan-hanuman-CCCCCCCC', 'kind': 'gif', 'what': 'bowing',
                        'for': ['P1']}],
             'searches': ['Ramayan 1987 Hanuman best scenes'],
             'items': {'P2': {'look_for': ['a man in a monkey costume flying with a mountain'],
                              'fan_search': ['Ramayan Hanuman Sanjeevani scene'], 'gif_search': 'Hanuman mountain'}},
             'not_found': '', 'notes': ''}
        s.update(over)
        return s

    def write(self, *subjects, n=1):
        (research.rdir(self.pdir) / f'research-{n:02d}.json').write_text(json.dumps({'subjects': list(subjects)}),
                                                                         encoding='utf-8')

    def test_inputs_one_per_few_subjects_and_answers_kept_when_nothing_changed(self):
        with mock.patch.object(research, 'PER_HELPER', 1):
            paths = research.write_inputs(self.pdir)
        self.assertEqual([p.name for p in paths], ['research-01.txt', 'research-02.txt'])
        text = paths[0].read_text(encoding='utf-8')
        self.assertIn('SUBJECT dara-singh: Hanuman (Dara Singh) / Dara Singh', text)
        self.assertIn('NEEDS', text)
        self.assertIn('P2 at 0:20.0, 5.0 s, an exact scene: "Hanuman lifting the mountain"', text)
        self.assertIn('he says: "Hanuman ji"', text)
        self.assertIn('TOOLS', text)
        self.assertIn('WRITE: broll/research/research-01.json', text)
        self.assertNotIn('Sholay', text)
        self.write(self.answer())
        with mock.patch.object(research, 'PER_HELPER', 1):
            research.write_inputs(self.pdir)                                      # nothing changed: the answer stays
            self.assertTrue((research.rdir(self.pdir) / 'research-01.json').exists())
            research.write_inputs(self.pdir, again=True)                         # --again: new inputs, no answers
            self.assertFalse((research.rdir(self.pdir) / 'research-01.json').exists())
        research.write_inputs(self.pdir)                                          # fewer files now: old ones go
        self.assertEqual(sorted(p.name for p in research.rdir(self.pdir).glob('research-*.txt')), ['research-01.txt'])

    def test_check_names_each_problem(self):
        research.write_inputs(self.pdir)
        problems, _ = research.check(self.pdir, quiet=True)
        self.assertIn('research-01.json is missing', problems[0])
        self.write(self.answer(), {'key': 'sholay-1975', 'need': 'exact', 'links': [], 'searches': []})
        problems, _ = research.check(self.pdir, quiet=True)
        self.assertEqual(problems, [])
        bad = self.answer(need='lots', links=[{'url': 'https://www.youtube.com/results?search_query=hanuman', 'kind': 'video'},
                                              {'url': 'not a link', 'kind': 'gif'},
                                              {'url': 'https://youtu.be/AAAAAAAAAAA', 'kind': 'scene', 'for': ['P4']}],
                          searches=['a', 'b', 'c', 'd', 'e'], items={'P4': {}, 'P1': {'look_for': ['x'] * 4}})
        self.write(bad)
        problems, _ = research.check(self.pdir, quiet=True)
        text = '\n'.join(problems)
        for want in ('"need"', 'search or channel page', 'link kind', 'not a web address', 'not places of this subject',
                     'at most 4', 'item P4 is not a place', '"look_for"', 'subject sholay-1975 has no answer'):
            self.assertIn(want, text)

    def test_extras_steer_each_place(self):
        research.write_inputs(self.pdir)
        self.write(self.answer())
        x = research.extras(self.pdir)
        self.assertEqual(set(x), {'P1', 'P2', 'P3'})
        self.assertEqual(x['P2']['fan_search'], ['Ramayan Hanuman Sanjeevani scene'])
        self.assertEqual(x['P2']['gif_search'], 'Hanuman mountain')
        self.assertEqual(x['P1']['look_for'], [])
        self.assertEqual(x['P1']['stamp'], x['P2']['stamp'])
        self.write(self.answer(searches=['another search']))
        self.assertNotEqual(research.extras(self.pdir)['P1']['stamp'], x['P1']['stamp'])   # a new answer: search again

    def test_a_subject_may_say_which_video_site_it_lives_on(self):
        research.write_inputs(self.pdir)
        other = {'key': 'sholay-1975', 'need': 'exact', 'links': [], 'searches': []}
        self.write(self.answer(site='Dailymotion'), other)
        self.assertEqual(research.extras(self.pdir)['P1']['site'], 'dailymotion')
        self.assertEqual(research.check(self.pdir, quiet=True)[0], [])
        self.write(self.answer(site='vimeo'), other)
        self.assertIsNone(research.extras(self.pdir)['P1']['site'])
        self.assertIn('"site"', '\n'.join(research.check(self.pdir, quiet=True)[0]))
        self.write(self.answer())
        self.assertIsNone(research.extras(self.pdir)['P1']['site'])
        research.write_inputs(self.pdir)
        self.assertIn('Dailymotion', (research.rdir(self.pdir) / 'research-01.txt').read_text(encoding='utf-8'))

    def test_gather_the_pool(self):
        research.write_inputs(self.pdir)
        g = research.subjects(self.pdir)[0]
        got_links, got_searches = [], []

        def given(links, notes, found=False):
            got_links.append((links[0], found))
            if 'giphy' in links[0]:
                return [{'asset': 'giphy:CCCCCCCC', 'title': 'GIF', 'official': False, 'fp': {}, 'video': 'g.mp4',
                         'gif': True, 'found': True}], []
            return [{'asset': 'yt:AAAAAAAAAAA', 'title': 'best moments', 'official': False, 'fp': {}, 'video': 'a.mp4',
                     'found': True}], []

        def sources(queries, film, notes, per_query=2, names=None, fan=False, seen=None, **k):
            got_searches.append((list(queries), names, fan, set(seen)))
            return [{'asset': 'yt:BBBBBBBBBBB', 'title': 'Hanuman edit', 'official': False, 'fp': {}, 'video': 'b.mp4'}]
        with mock.patch.object(assets, 'given_sources', given), mock.patch.object(broll, '_video_sources', sources):
            videos, pictures = research.gather(self.pdir, g, self.answer(), {}, [], quiet=True)
        self.assertEqual(got_links[0], ('https://giphy.com/gifs/ramayan-hanuman-CCCCCCCC', True))  # a place's link first
        self.assertTrue(all(found for _, found in got_links))
        self.assertEqual(got_searches[0][1], [('Hanuman', None), ('Dara Singh', None)])
        self.assertIn('AAAAAAAAAAA', got_searches[0][3])                       # a fetched link is not searched again
        self.assertEqual([v['asset'] for v in videos], ['giphy:CCCCCCCC', 'yt:AAAAAAAAAAA', 'yt:BBBBBBBBBBB'])
        self.assertEqual(videos[0]['for'], ['P1'])
        with mock.patch.object(research, 'POOL_MAX', {'variety': 1}), mock.patch.object(assets, 'given_sources', given), \
                mock.patch.object(broll, '_video_sources', sources):
            videos, _ = research.gather(self.pdir, g, self.answer(), {}, [], quiet=True)
        self.assertEqual([v['asset'] for v in videos], ['giphy:CCCCCCCC'])     # enough: no more downloads
        many = self.answer(links=[{'url': f'https://youtu.be/{c * 11}', 'kind': 'scene', 'for': f} for c, f in
                                  (('A', ['P1']), ('B', ['P1']), ('C', ['P2']), ('D', ['P1', 'P2']))], searches=[])
        got_links.clear()

        def given2(links, notes, found=False):
            got_links.append(links[0])
            vid = links[0].rsplit('/', 1)[-1]
            return [{'asset': f'yt:{vid}', 'title': vid, 'official': False, 'fp': {}, 'video': 'x.mp4'}], []
        with mock.patch.object(research, 'POOL_MAX', {'variety': 1}), mock.patch.object(assets, 'given_sources', given2):
            videos, _ = research.gather(self.pdir, g, many, {}, [], quiet=True)
        self.assertEqual([v['asset'] for v in videos], ['yt:' + 'A' * 11, 'yt:' + 'C' * 11])   # past the cap: only
        self.assertEqual(videos[1]['for'], ['P2'])                                            # for a place with none


class Maps(Base):
    def test_kept_cleaned_and_snapped(self):
        self.source(video=False)
        n = research.save_map('yt:fan', [
            {'start': '0:03.6', 'end': 9.3, 'who': 'Hanuman', 'what': 'bows', 'mood': 'Calm', 'shot': 'close'},
            {'start': 9.2, 'end': 9.4, 'who': 'x', 'what': 'too short', 'mood': 'cute', 'shot': 'wide'},
            {'start': 14.2, 'end': 99, 'who': 'Ram', 'what': 'smiles', 'mood': 'happy', 'shot': 'tight'},
            'not a stretch'], 'gemini test', snap=True)
        self.assertEqual(n, 2)
        m = research.load_map('yt:fan')
        self.assertEqual(m['by'], 'gemini test')
        self.assertEqual([(s['a'], s['b']) for s in m['stretches']], [(4.0, 9.0), (14.0, 20.0)])   # snapped, clamped
        self.assertEqual(m['stretches'][0]['mood'], 'calm')
        self.assertEqual(m['stretches'][1]['mood'], 'other')
        self.assertEqual(m['stretches'][1]['shot'], '')
        self.assertIn('2 stretches', research.map_summary(m))
        self.assertEqual(research.library_for(['Hanuman']), ['yt:fan'])
        self.assertEqual(research.library_for(['Sholay']), [])
        self.assertEqual(research._secs('1:02:03'), 3723.0)
        self.assertIsNone(research._secs('soon'))

    def test_candidates_from_the_maps(self):
        src = self.source(video=False)
        research.save_map('yt:fan', [
            {'start': 0.0, 'end': 4.0, 'who': 'Hanuman', 'what': 'lifts the mountain and flies', 'mood': 'action', 'shot': 'wide'},
            {'start': 4.0, 'end': 9.0, 'who': 'Hanuman', 'what': 'smiling warmly at Ram', 'mood': 'charming', 'shot': 'close'},
            {'start': 9.0, 'end': 14.0, 'who': 'Hanuman', 'what': 'crying alone', 'mood': 'sad', 'shot': 'close'},
            {'start': 14.0, 'end': 20.0, 'who': 'Hanuman', 'what': 'smiling, the logo', 'mood': 'cute', 'shot': 'close',
             'bad': 'a logo'}], 'claude')
        names = ['Hanuman', 'Dara Singh']
        scene = research.map_candidates(item('P2', 1.0, 'scene', what='Hanuman lifting the mountain', dur=3.0), [src], names)
        self.assertEqual([c['in'] for c in scene], [0.0])                     # a scene: only a stretch with its words
        self.assertEqual(scene[0]['out'], 3.0)
        self.assertIn('lifts the mountain', scene[0]['mapped'])
        taken = set()
        vibe = research.map_candidates(item('P1', 1.0, 'vibe', what='Hanuman smiling warmly', dur=8.0), [src], names,
                                       playful=True, taken=taken)
        self.assertEqual(vibe[0]['in'], 4.0)                                   # the charming one first
        self.assertEqual(vibe[0]['out'], 9.0)                                  # a shorter stretch: all of it
        self.assertNotIn(9.0, [c['in'] for c in vibe])                         # never crying under a playful line
        self.assertNotIn(14.0, [c['in'] for c in vibe])                        # never a stretch marked bad
        again = research.map_candidates(item('P3', 1.0, 'vibe', what='Hanuman smiling warmly', dur=3.0), [src], names,
                                        playful=True, taken=taken, n=1)
        self.assertEqual(again[0]['in'], 4.0)                                  # still the best, though offered before
        self.assertEqual(research.map_candidates(item('P1', 1.0), [src], ['Sholay']), [])
        titled = item('P2', 1.0, 'scene', what='Ramayan Crying: the bridge to Lanka')         # a title's words are no
        titled['subject'] = {**titled['subject'], 'title': 'Ramayan Crying'}                   # match for "crying"
        self.assertEqual(research.map_candidates(titled, [src], names), [])
        research.save_map('yt:fan', [
            {'start': 0.0, 'end': 4.0, 'who': 'a monkey army', 'what': 'the bridge of floating stones over the sea',
             'mood': 'action', 'shot': 'wide'},
            {'start': 4.0, 'end': 9.0, 'who': 'a monkey army', 'what': 'resting on the sea shore', 'mood': 'calm', 'shot': 'wide'}],
            'claude')
        bridge = item('P2', 1.0, 'scene', what='the bridge of floating stones over the sea', dur=3.0)
        self.assertEqual([c['in'] for c in research.map_candidates(bridge, [src], names)], [0.0])   # 2+ words: in
        self.assertEqual(research.map_candidates({**bridge, 'clip_kind': 'vibe'}, [src], names), [])  # a mood: no


    def test_a_place_in_a_film_takes_that_film_or_that_character(self):
        film = self.source('yt:film', video=False, title='Ramayan (1987) episode 12')
        other = self.source('yt:other', video=False, title='Dara Singh wrestling match 1959')
        for aid in ('yt:film', 'yt:other'):
            research.save_map(aid, [{'start': 0.0, 'end': 4.0, 'who': 'Dara Singh', 'what': 'smiling warmly',
                                     'mood': 'charming', 'shot': 'close'}], 'gemini')
        names = ['Hanuman', 'Dara Singh']
        place = item('P1', 1.0, 'vibe', what='Hanuman smiling warmly')
        self.assertEqual([c['asset'] for c in research.map_candidates(place, [film, other], names)], ['yt:film'])
        person = {**place, 'subject': {'type': 'person', 'title': 'Dara Singh'}}           # the actor himself: any
        self.assertEqual(sorted(c['asset'] for c in research.map_candidates(person, [film, other], names)),
                         ['yt:film', 'yt:other'])
        research.save_map('yt:other', [{'start': 0.0, 'end': 4.0, 'who': 'Hanuman (Dara Singh)', 'what': 'smiling warmly',
                                        'mood': 'charming', 'shot': 'close'}], 'gemini')    # the stretch names him
        self.assertEqual(sorted(c['asset'] for c in research.map_candidates(place, [film, other], names)),
                         ['yt:film', 'yt:other'])

    def test_the_library_gives_the_sources_that_fit_the_places(self):
        self.source('yt:long', video=False, title='Hanuman all scenes')
        self.source('yt:scene', video=False, title='Hanuman lifts the mountain scene')
        research.save_map('yt:long', [{'start': float(i), 'end': i + 2.0, 'who': 'Hanuman', 'what': 'walks in the palace',
                                       'mood': 'calm', 'shot': 'wide'} for i in range(0, 20, 2)], 'claude')
        research.save_map('yt:scene', [{'start': 0.0, 'end': 4.0, 'who': 'Hanuman', 'what': 'lifts the mountain and flies',
                                        'mood': 'action', 'shot': 'wide'}], 'claude')
        names = ['Hanuman', 'Dara Singh']
        self.assertEqual(research.library_for(names, limit=1), ['yt:long'])                # by how often it names him
        places = [item('P2', 1.0, 'scene', what='Hanuman lifting the mountain')]
        self.assertEqual(research.library_for(names, limit=1, items=places), ['yt:scene'])  # by how it fits the places


class Gemini(Base):
    def test_on_only_with_a_key_and_not_switched_off(self):
        self.assertFalse(gemini.on(self.pdir))
        with mock.patch.object(assets, 'keys', lambda: {'gemini': 'K'}):
            self.assertTrue(gemini.on(self.pdir))
            with mock.patch.object(gemini, 'settings', lambda: {'gemini': False}):
                self.assertFalse(gemini.on(self.pdir))
            (self.pdir / 'project.json').write_text(json.dumps({'gemini': False}), encoding='utf-8')
            self.assertFalse(gemini.on(self.pdir))

    def test_never_his_recordings(self):
        self.source('yt:fan', video=False)
        self.source('x:123', source='x')
        assets.remember('own:1', source='recording', folder='own/1')
        assets.remember('web:abc', source='web', folder='../outside')
        _video(self.lib.parent / 'outside' / 'video.mp4', secs=1)                      # a file outside the library
        self.assertEqual(gemini.allowed('yt:fan'), (True, ''))
        self.assertEqual(gemini.allowed('x:123'), (True, ''))
        self.assertFalse(gemini.allowed('own:1')[0])
        self.assertFalse(gemini.allowed('web:abc')[0])
        self.assertFalse(gemini.allowed('nothing')[0])
        with mock.patch.object(gemini, '_call') as call:
            with self.assertRaises(gemini.GeminiError):
                gemini.map_source('own:1')
            call.assert_not_called()

    def test_a_youtube_video_by_its_link(self):
        self.source('yt:fan', video=False)
        sent = []
        answer = {'steps': [{'type': 'user_input'}, {'type': 'model_output', 'content': [
            {'type': 'text', 'text': '```json\n{"stretches": [{"start": 0, "end": 4, "who": "Hanuman", "what": "flies",'
                                     ' "mood": "action", "shot": "wide"}]}\n```'}]}]}

        def call(method, url, body=None, headers=None, timeout=0, raw=False, k=None):
            sent.append((method, url, body))
            return answer
        with mock.patch.object(assets, 'keys', lambda: {'gemini': 'K'}), mock.patch.object(gemini, '_call', call):
            st = gemini.map_source('yt:fan', ['Hanuman'], research.MOODS, research.SHOTS, dur=20.0)
        self.assertEqual(st[0]['what'], 'flies')
        method, url, body = sent[0]
        self.assertTrue(url.endswith('/v1beta/interactions'))
        self.assertEqual(body['input'][1], {'type': 'video', 'uri': 'https://www.youtube.com/watch?v=fan'})
        self.assertIs(body['store'], False)
        self.assertEqual(body['response_format']['mime_type'], 'application/json')
        self.assertIn('Hanuman', body['input'][0]['text'])
        self.assertIn('never from a face alone', body['input'][0]['text'])
        self.assertAlmostEqual(gemini.youtube_left('K'), gemini.YT_DAILY_S - 20.0)  # the free hours are counted
        with mock.patch.object(gemini, 'youtube_left', lambda k=None: 5.0), mock.patch.object(gemini, '_call', call), \
                mock.patch.object(assets, 'keys', lambda: {'gemini': 'K'}):
            with self.assertRaises(gemini.GeminiError):
                gemini.map_source('yt:fan', dur=20.0)

    def test_the_older_call_when_the_new_one_is_refused(self):
        self.source('yt:fan', video=False)
        urls = []

        def call(method, url, body=None, headers=None, timeout=0, raw=False, k=None):
            urls.append(url)
            if url.endswith('/interactions'):
                raise gemini.GeminiError('400 unknown name "input"')
            self.assertEqual(body['contents'][0]['parts'][0]['file_data']['file_uri'], 'https://www.youtube.com/watch?v=fan')
            return {'candidates': [{'content': {'parts': [{'text': '{"stretches": [{"start": 1, "end": 2}]}'}]}}]}
        with mock.patch.object(assets, 'keys', lambda: {'gemini': 'K'}), mock.patch.object(gemini, '_call', call):
            st = gemini.map_source('yt:fan', dur=20.0)
        self.assertEqual(st, [{'start': 1, 'end': 2}])
        self.assertIn(':generateContent', urls[1])

    def test_another_internet_clip_is_sent_as_a_file_and_deleted_after(self):
        self.source('x:123', source='x')
        sent = []

        def call(method, url, body=None, headers=None, timeout=0, raw=False, k=None):
            sent.append((method, url))
            if url.endswith('/upload/v1beta/files'):
                return b'', {'X-Goog-Upload-URL': 'https://upload.example/abc'}
            if url == 'https://upload.example/abc':
                self.assertEqual(headers['X-Goog-Upload-Command'], 'upload, finalize')
                return json.dumps({'file': {'name': 'files/abc', 'uri': 'https://g/files/abc', 'state': 'ACTIVE',
                                            'mimeType': 'video/mp4'}}).encode(), {}
            if url.endswith('/interactions'):
                self.assertEqual(body['input'][1]['uri'], 'https://g/files/abc')
                return {'output_text': '{"stretches": [{"start": 0, "end": 3}]}'}
            return {}
        with mock.patch.object(assets, 'keys', lambda: {'gemini': 'K'}), mock.patch.object(gemini, '_call', call):
            st = gemini.map_source('x:123')
        self.assertEqual(st, [{'start': 0, 'end': 3}])
        self.assertEqual(sent[-1], ('DELETE', f'{gemini.API}/v1beta/files/abc'))
        self.assertAlmostEqual(gemini.youtube_left('K'), gemini.YT_DAILY_S)      # not YouTube: not counted

    def test_reading_answers(self):
        self.assertEqual(gemini.text_of({'steps': [{'content': [{'text': 'a'}]}, {'content': [{'text': 'b'}]}]}), 'b')
        self.assertEqual(gemini.text_of({}), '')
        self.assertEqual(gemini.parse_json('Here: {"a": 1} done'), {'a': 1})
        with self.assertRaises(gemini.GeminiError):
            gemini.parse_json('no json')

    def test_giphy_links(self):
        self.assertEqual(assets.giphy_id('https://giphy.com/gifs/ramayan-hanuman-CCCCCCCC'), 'CCCCCCCC')
        self.assertEqual(assets.giphy_id('https://media.giphy.com/media/AbC123xyz/giphy.gif'), 'AbC123xyz')
        self.assertEqual(assets.giphy_id('https://media4.giphy.com/media/v1.Y2lk/AbC123xyz/giphy.mp4'), 'AbC123xyz')
        self.assertIsNone(assets.giphy_id('https://example.com/gifs/x-AbC123xyz'))
        self.assertEqual(assets.link_kind('https://giphy.com/gifs/AbC123xyz'), ('giphy', 'AbC123xyz'))


class ManyKeys(Base):
    """1.5.0: several free keys for one service (keys.json lists them in the order of use); a used-up key rests."""
    real_keys = staticmethod(assets.keys)
    KEYS = {'gemini': ['KEY-SIX', 'KEY-FIVE'], 'tmdb': 'TMDB-TWO', 'giphy': ['GIF-ONE', 'GIF-TWO', 'GIF-THREE']}
    ANSWER = {'output_text': '{"stretches": [{"start": 0, "end": 4}]}'}

    def test_keys_in_order_and_a_resting_key_left_out(self):
        with mock.patch.object(assets, 'keys', lambda: self.KEYS):
            self.assertEqual(assets.key_list('gemini'), ['KEY-SIX', 'KEY-FIVE'])
            self.assertEqual(assets.key_list('tmdb'), ['TMDB-TWO'])               # one key as text, as before
            self.assertEqual(assets.key_list('pexels'), [])
            self.assertEqual(gemini.key(), 'KEY-SIX')
            assets.rest_key('gemini', 'KEY-SIX', 100)
            self.assertEqual(assets.keys_now('gemini'), ['KEY-FIVE'])
            self.assertEqual(gemini.key(), 'KEY-FIVE')
            self.assertTrue(gemini.on(self.pdir))                                  # still on
            self.assertNotIn('KEY-SIX', (Path(self.tmp.name) / assets.RESTING).read_text(encoding='utf-8'))
            later = time.time() + 101
            with mock.patch.object(assets.time, 'time', lambda: later):           # rested: back in its place
                self.assertEqual(assets.keys_now('gemini'), ['KEY-SIX', 'KEY-FIVE'])

    def test_the_tests_never_read_the_real_keys(self):
        import os
        (Path(self.tmp.name) / 'keys.json').write_text('{"giphy": "GIF-ONE"}', encoding='utf-8')
        with mock.patch.object(assets, 'keys', self.real_keys):
            with mock.patch.dict(os.environ, {'EDITKARO_KEYS': ''}):
                self.assertEqual(assets.key_list('giphy'), ['GIF-ONE'])
            with mock.patch.dict(os.environ, {'EDITKARO_KEYS': 'off'}):
                self.assertEqual(assets.key_list('giphy'), [])

    def test_what_a_refusal_means(self):
        day = {'status': 'RESOURCE_EXHAUSTED', 'details': [{'violations': [
            {'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier'}]}]}
        self.assertEqual(gemini._kind(429, day), 'day')
        self.assertEqual(gemini._kind(429, {'message': 'Resource has been exhausted. Please retry in 40s.'}), 'minute')
        self.assertEqual(gemini._kind(400, {'message': 'API key not valid. Please pass a valid API key.'}), 'key')
        self.assertIsNone(gemini._kind(400, {'message': 'Unknown name "input"'}))
        self.assertEqual(gemini._kind(503, {'message': 'gemini-4-hydrogen is currently experiencing high demand'}), 'busy')
        self.assertEqual(gemini.rest_for('minute'), gemini.MINUTE_REST_S)
        self.assertTrue(300 <= gemini.rest_for('day') <= 24 * 3600 + 300)         # until Google's new free day

    def test_a_used_up_key_rests_and_the_next_one_maps_it(self):
        self.source('yt:fan', video=False)
        used = []

        def call(method, url, body=None, headers=None, timeout=0, raw=False, k=None):
            used.append(k)
            if k == 'KEY-SIX':
                raise gemini.GeminiError('429 quota', kind='day')
            return self.ANSWER
        with mock.patch.object(assets, 'keys', lambda: self.KEYS), mock.patch.object(gemini, '_call', call):
            self.assertEqual(gemini.map_source('yt:fan', dur=20.0), [{'start': 0, 'end': 4}])
            self.assertEqual(used, ['KEY-SIX', 'KEY-FIVE'])                        # no older call on a used-up key
            self.assertEqual(assets.keys_now('gemini'), ['KEY-FIVE'])
            self.assertAlmostEqual(gemini.youtube_left('KEY-FIVE'), gemini.YT_DAILY_S - 20.0)
            self.assertAlmostEqual(gemini.youtube_left('KEY-SIX'), gemini.YT_DAILY_S)
            used.clear()
            gemini.map_source('yt:fan', dur=20.0)
            self.assertEqual(used, ['KEY-FIVE'])                                   # the resting key isn't tried

    def test_each_key_has_its_own_youtube_hours_and_all_used_up_says_so(self):
        self.source('yt:fan', video=False)
        used = []

        def call(method, url, body=None, headers=None, timeout=0, raw=False, k=None):
            used.append(k)
            return self.ANSWER
        with mock.patch.object(assets, 'keys', lambda: self.KEYS), mock.patch.object(gemini, '_call', call):
            gemini._count_youtube(gemini.YT_DAILY_S - 10, 'KEY-SIX')
            gemini.map_source('yt:fan', dur=20.0)
            self.assertEqual(used, ['KEY-FIVE'])
            gemini._count_youtube(gemini.YT_DAILY_S, 'KEY-FIVE')
            with self.assertRaisesRegex(gemini.GeminiError, 'YouTube hours'):
                gemini.map_source('yt:fan', dur=20.0)

    def test_google_busy_waits_and_asks_again_with_the_same_key(self):
        self.source('yt:fan', video=False)
        used, slept = [], []

        def call(method, url, body=None, headers=None, timeout=0, raw=False, k=None):
            used.append(k)
            if len(used) < 3:
                raise gemini.GeminiError('503 high demand', kind=gemini._kind(503, {'message': 'currently experiencing high demand'}))
            return self.ANSWER
        with mock.patch.object(assets, 'keys', lambda: self.KEYS), mock.patch.object(gemini, '_call', call), \
                mock.patch.object(gemini.time, 'sleep', slept.append):
            self.assertEqual(gemini.map_source('yt:fan', dur=20.0), [{'start': 0, 'end': 4}])
            self.assertEqual(assets.keys_now('gemini'), ['KEY-SIX', 'KEY-FIVE'])  # no key rests
        self.assertEqual(used, ['KEY-SIX'] * 3)                                    # busy is no reason to change keys
        self.assertEqual(slept, list(gemini.BUSY_WAITS[:2]))

        models = []

        def main_busy(method, url, body=None, headers=None, timeout=0, raw=False, k=None):
            models.append(body['model'])
            if body['model'] == gemini.MODEL:
                raise gemini.GeminiError('503 busy', kind='busy')
            return self.ANSWER
        slept.clear()
        info = {}
        with mock.patch.object(assets, 'keys', lambda: self.KEYS), mock.patch.object(gemini, '_call', main_busy), \
                mock.patch.object(gemini.time, 'sleep', slept.append), mock.patch.object(gemini, 'settings', lambda: {}):
            gemini.map_source('yt:fan', dur=20.0, info=info)                       # the main model stays busy
        self.assertEqual(models, [gemini.MODEL] * (len(gemini.BUSY_WAITS) + 1) + [gemini.BUSY_MODEL])
        self.assertEqual(info['model'], gemini.BUSY_MODEL)

        def always(method, url, body=None, headers=None, timeout=0, raw=False, k=None):
            raise gemini.GeminiError('503 busy', kind='busy')
        slept.clear()
        with mock.patch.object(assets, 'keys', lambda: self.KEYS), mock.patch.object(gemini, '_call', always), \
                mock.patch.object(gemini.time, 'sleep', slept.append), \
                mock.patch.object(gemini, 'settings', lambda: {'gemini_model_busy': ''}):
            with self.assertRaisesRegex(gemini.GeminiError, '503'):
                gemini.map_source('yt:fan', dur=20.0)                              # then the judges map it
        self.assertEqual(slept, list(gemini.BUSY_WAITS))

    def test_one_map_waits_five_minutes_at_most(self):
        """2.1.0 (the owner): Google sometimes never answers; the search waited 10 minutes each time. One map, every
        try included, waits MAP_WAIT at most, then the judges map it."""
        self.source('yt:fan', video=False)
        clock, asked = [1000.0], []

        class Answer:
            headers = {}

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps(ManyKeys.ANSWER).encode('utf-8')

        def urlopen(req, timeout=None):
            asked.append(timeout)
            return Answer()
        with mock.patch.object(assets, 'keys', lambda: self.KEYS), \
                mock.patch.object(gemini.urllib.request, 'urlopen', urlopen), \
                mock.patch.object(gemini.time, 'monotonic', lambda: clock[0]):
            self.assertEqual(gemini.map_source('yt:fan', dur=20.0), [{'start': 0, 'end': 4}])
        self.assertTrue(asked and all(t <= gemini.MAP_WAIT for t in asked))       # not the 10 minutes of TIMEOUT
        self.assertIsNone(getattr(gemini._LIMIT, 'end', None))                    # other questions keep TIMEOUT

        slept = []

        def busy(method, url, body=None, headers=None, timeout=0, raw=False, k=None):
            clock[0] += 100                                                       # each try takes 100 s
            raise gemini.GeminiError('503 busy', kind='busy')

        def sleep(s):
            slept.append(s)
            clock[0] += s
        with mock.patch.object(assets, 'keys', lambda: self.KEYS), mock.patch.object(gemini, '_call', busy), \
                mock.patch.object(gemini.time, 'sleep', sleep), mock.patch.object(gemini.time, 'monotonic', lambda: clock[0]):
            with self.assertRaisesRegex(gemini.GeminiError, '503'):
                gemini.map_source('yt:fan', dur=20.0)                              # 100 + 20 + 100 + 60 + 100: stop
        self.assertEqual(slept, [20, 60])                                          # never the third wait or model

        clock[0] = 5000.0
        gemini._LIMIT.end = 4999.0                                                 # its 5 minutes are over
        try:
            with mock.patch.object(gemini.urllib.request, 'urlopen', urlopen), \
                    mock.patch.object(gemini.time, 'monotonic', lambda: clock[0]):
                with self.assertRaisesRegex(gemini.GeminiError, 'no answer in 5 minutes'):
                    gemini._call('POST', 'https://example.invalid/x', {}, k='KEY-SIX')
                asked.clear()
                gemini._call('DELETE', 'https://example.invalid/x', k='KEY-SIX')  # its clip is still taken back
                self.assertEqual(asked, [gemini.TIMEOUT])
        finally:
            gemini._LIMIT.end = None

    def test_a_refused_key_rests_and_a_plain_error_stops(self):
        self.source('yt:fan', video=False)

        def refused(method, url, body=None, headers=None, timeout=0, raw=False, k=None):
            if k == 'KEY-SIX':
                raise gemini.GeminiError('400 API key not valid', kind='key')
            raise gemini.GeminiError('500 internal')
        with mock.patch.object(assets, 'keys', lambda: self.KEYS), mock.patch.object(gemini, '_call', refused):
            with self.assertRaisesRegex(gemini.GeminiError, '500'):
                gemini.map_source('yt:fan', dur=20.0)
            self.assertEqual(assets.keys_now('gemini'), ['KEY-FIVE'])             # a plain error rests no key

    def test_giphy_keys_in_turn(self):
        asked = []

        def get(url, params=None, headers=None, timeout=30):
            asked.append(params['api_key'])
            if params['api_key'] == 'GIF-ONE':
                raise urllib.error.HTTPError(url, 429, 'Too Many Requests', {}, None)
            return json.dumps({'data': []}).encode()
        with mock.patch.object(assets, 'keys', lambda: self.KEYS), mock.patch.object(assets, '_get', get):
            self.assertEqual(assets.giphy('hanuman flying'), [])
            self.assertEqual(asked, ['GIF-ONE', 'GIF-TWO'])
            asked.clear()
            assets.giphy('hanuman laughing')
            self.assertEqual(asked, ['GIF-TWO'])                                   # the hour's searches used up: rests
            self.assertEqual(assets.key_of('tmdb'), 'TMDB-TWO')

    def test_a_pools_maps_a_few_at_once_and_a_failure_goes_to_the_judges(self):
        srcs = [self.source('yt:one', video=False), self.source('yt:two', video=False),
                self.source('yt:old', video=False), self.source('yt:three', video=False)]
        research.save_map('yt:old', [{'start': 0, 'end': 4, 'who': 'Hanuman', 'what': 'flies', 'mood': 'action',
                                      'shot': 'wide'}], 'claude')
        asked = []

        def fake(aid, names=(), moods=(), shots=(), dur=None, info=None):
            asked.append(aid)
            if aid == 'yt:two':
                raise gemini.GeminiError('no answer (timed out)')
            if aid == 'yt:three':
                raise KeyError('anything else')                                   # never stops the search
            return [{'start': 0, 'end': 4, 'who': 'Hanuman', 'what': 'laughs', 'mood': 'funny', 'shot': 'close'}]
        with mock.patch.object(assets, 'keys', lambda: self.KEYS), mock.patch.object(gemini, 'map_source', fake):
            left = research.map_pool(self.pdir, {'names': ['Hanuman']}, srcs, quiet=True)
        self.assertEqual(sorted(asked), ['yt:one', 'yt:three', 'yt:two'])        # a mapped source isn't asked again
        self.assertEqual(sorted(left), ['yt:three', 'yt:two'])
        self.assertTrue(research.load_map('yt:one')['by'].startswith('gemini'))
        self.assertEqual(research.load_map('yt:old')['by'], 'claude')

    def test_a_library_source_is_never_his_link_in_another_video(self):
        self.source('yt:old')
        assets.remember('yt:old', given=True)                                     # his link for an earlier video
        got = research.library_source('yt:old')
        self.assertTrue(got['library'])
        self.assertNotIn('given', got)

    def test_tmdb_second_address_when_the_first_drops(self):
        asked = []

        def get(url, params=None, headers=None, timeout=30):
            asked.append(url)
            if 'themoviedb' in url:
                raise urllib.error.URLError('connection reset')
            return b'{"results": []}'
        with mock.patch.object(assets, '_get', get):
            self.assertEqual(assets._tmdb('/search/movie', {'query': 'Sholay'}), b'{"results": []}')
        self.assertEqual(asked, ['https://api.themoviedb.org/3/search/movie', 'https://api.tmdb.org/3/search/movie'])

    def test_commons_too_busy_asks_again(self):
        """2.1.0: Commons' search says "too busy" now and then; that is not "no pictures" (the fresh test)."""
        busy = json.dumps({'error': {'code': 'cirrussearch-too-busy-error', 'info': 'Search is currently too busy.'}}).encode()
        found = json.dumps({'query': {'pages': {'1': {'index': 1, 'title': 'File:Dara Singh 1960.jpg', 'imageinfo': [
            {'mime': 'image/jpeg', 'thumburl': 'https://upload.example/dara.jpg', 'descriptionurl': 'https://c.example/d',
             'extmetadata': {'Artist': {'value': 'Someone'}, 'LicenseShortName': {'value': 'CC BY-SA 4.0'}}}]}}}}).encode()
        answers, slept = [busy, busy, found, b'JPEG'], []

        pace = mock.patch.multiple(assets, WIKI_GAP_S=0.0, _WIKI_NEXT=[0.0])       # (its own second between two askings: test_oldsources)

        def get(url, params=None, headers=None, timeout=30):
            return answers.pop(0)
        with mock.patch.object(assets, '_get', get), mock.patch.object(assets.time, 'sleep', slept.append), pace:
            got = assets.wikimedia('Dara Singh')
        self.assertEqual([g['title'] for g in got], ['Dara Singh 1960.jpg'])
        self.assertEqual(slept, list(assets.WIKI_BUSY_WAITS[:2]))
        answers[:], slept[:] = [busy] * 5, []
        with mock.patch.object(assets, '_get', get), mock.patch.object(assets.time, 'sleep', slept.append), pace:
            self.assertEqual(assets.wikimedia('Dara Singh'), [])                   # busy every time: nothing, no hang
        self.assertEqual(slept, list(assets.WIKI_BUSY_WAITS))


class ThePoolInTheSearch(Base):
    def setUp(self):
        super().setUp()
        research.write_inputs(self.pdir)
        (research.rdir(self.pdir) / 'research-01.json').write_text(json.dumps({'subjects': [
            {'key': 'dara-singh', 'need': 'variety', 'links': [], 'searches': []},
            {'key': 'sholay-1975', 'need': 'exact', 'links': [], 'searches': []}]}), encoding='utf-8')
        self.src = self.source()

    def finds(self):
        c1 = {'c': 'C1', 'asset': 'yt:fan', 'title': 'Hanuman best moments', 'official': False, 'video': self.src['video'],
              'in': 2.0, 'out': 5.0, 'shot': [0.0, 4.0], 'at': 2.0, 'z': 1.0}
        return {'P1': {'status': 'weak', 'candidates': [dict(c1)]}, 'P2': {'status': 'none', 'candidates': []},
                'P3': {'status': 'weak', 'candidates': [dict(c1)]}}

    def test_w_sources_sheets_maps_and_a_w_pick(self):
        finds = self.finds()
        subs = {g['key']: g for g in research.subjects(self.pdir)}
        answers = research.load(self.pdir)
        pools = {'dara-singh': {'videos': [self.src], 'pictures': []}}
        broll.whole_sources(self.pdir, finds, pools, subs, answers)
        self.assertEqual([c['c'] for c in finds['P2']['candidates']], ['W1'])    # nothing found: the pool's source still
        self.assertEqual(finds['P2']['candidates'][0]['out'], 5.0)               # its place's length
        self.assertEqual(finds['P1']['subject'], 'dara-singh')
        reg = json.loads((research.rdir(self.pdir) / 'pools.json').read_text(encoding='utf-8'))
        self.assertEqual(reg['_w'], {'yt:fan': 'W1'})
        self.assertEqual(reg['dara-singh']['videos'], ['yt:fan'])
        other = self.source('yt:two', title='Hanuman edit 2')
        broll.whole_sources(self.pdir, finds, {'dara-singh': {'videos': [other, self.src], 'pictures': []}}, subs, answers)
        self.assertEqual([c['c'] for c in finds['P2']['candidates']], ['W2', 'W1'])   # a W number never changes
        broll.whole_sources(self.pdir, finds, {}, subs, answers)                       # a pool from pools.json
        self.assertEqual(sorted(c['c'] for c in finds['P2']['candidates']), ['W1', 'W2'])
        (self.pdir / 'broll' / 'finds.json').write_text(json.dumps(finds), encoding='utf-8')

        broll.sheets(self.pdir, PLAN, finds)
        text = (self.pdir / 'broll' / 'judge-01.txt').read_text(encoding='utf-8')
        self.assertTrue(text.startswith('SUBJECT dara-singh: Hanuman (Dara Singh): places P1, P2, P3'))
        self.assertIn('never the same stretch twice', text)
        self.assertIn('WHOLE W1 "Hanuman best moments"', text)
        self.assertIn('broll/sheets/W-dara-singh-W1-1.jpg', text)
        self.assertIn('MAPS:', text)
        self.assertIn('ALSO: W2, W1', text)
        self.assertTrue((self.pdir / 'broll' / 'sheets' / 'W-dara-singh-W1-1.jpg').exists())

        (self.pdir / 'broll' / 'judge-01.json').write_text(json.dumps({
            'picks': [{'item': 'P2', 'pick': 'W1', 'in': 9.5, 'out': 13.5, 'sure': True, 'why': 'the mountain'}],
            'quick_check': {'ok': [], 'reject': []},
            'maps': [{'source': 'W1', 'stretches': [{'start': 9.0, 'end': 14.0, 'who': 'Hanuman', 'what': 'lifts the mountain',
                                                     'mood': 'action', 'shot': 'wide'}]}]}), encoding='utf-8')
        picks = broll.merge_picks(self.pdir)
        self.assertEqual(research.load_map('yt:fan')['by'], 'claude')                 # kept for every later video
        v = broll.verdict(PLAN['items'][1], finds['P2'], picks)
        self.assertEqual((v['state'], v['cand']['asset'], v['in'], v['out']), ('pick', 'yt:fan', 9.5, 13.5))
        v = broll.verdict(PLAN['items'][1], finds['P2'], {'picks': [], 'quick_check': {'ok': [], 'reject': []}})
        self.assertEqual(v['state'], 'nothing')                                        # never a W's first seconds unjudged

        broll.sheets(self.pdir, PLAN, finds)                                           # mapped now: not shown whole again
        text = (self.pdir / 'broll' / 'judge-01.txt').read_text(encoding='utf-8')
        self.assertIn('MAPPED W1', text)
        self.assertNotIn('WHOLE W1', text)
        self.assertIn('WHOLE W2', text)
        with mock.patch.object(broll, 'WHOLE_PER_PLACE', 0):                           # no room left: its best shots only
            broll.sheets(self.pdir, PLAN, finds)
        text = (self.pdir / 'broll' / 'judge-01.txt').read_text(encoding='utf-8')
        self.assertNotIn('WHOLE W2', text)
        self.assertNotIn('MAPS:', text)
        self.assertNotIn('ALSO: W', text)                                               # only the W shown whole

    def test_search_item_with_the_pool(self):
        research.save_map('yt:fan', [{'start': 4.0, 'end': 9.0, 'who': 'Hanuman', 'what': 'smiling warmly at Ram',
                                      'mood': 'charming', 'shot': 'close'}], 'claude')
        seen = []

        def cands(srcs, texts, dur, want_text=False, n=6):
            seen.append(([s['asset'] for s in srcs], list(texts)))
            return [], 'none'
        gif = {'asset': 'giphy:G1', 'title': 'GIF', 'official': False, 'fp': {}, 'video': self.src['video'], 'gif': True,
               'for': ['P1'], 'found': True}
        extra = {'pool': [self.src, gif], 'pictures': [], 'fan_search': ['Hanuman smile edit'], 'gif_search': 'Hanuman smile',
                 'look_for': ['a smiling man in a monkey costume'], 'names': ['Hanuman', 'Dara Singh'], 'playful': True,
                 'taken': set()}
        fan = []
        with mock.patch.object(broll, 'steps_on', lambda: False), \
                mock.patch.object(broll, '_video_sources', lambda q, *a, **k: fan.append(list(q)) or []), \
                mock.patch.object(moments, 'candidates', cands), mock.patch.object(assets, 'tmdb_images', lambda *a, **k: []), \
                mock.patch.object(broll, 'by_quality', lambda c, reorder=True: c), \
                mock.patch.object(broll, 'gif_candidates', lambda *a, **k: []):
            f = broll.search_item(item('P1', 10.0, 'vibe', what='Hanuman smiling warmly'), {}, extra)
        self.assertIn('yt:fan', seen[0][0])                                            # the pool is searched too
        self.assertNotIn('giphy:G1', seen[0][0])
        self.assertIn('a smiling man in a monkey costume', seen[0][1])                 # the researcher's look_for
        self.assertIn(['Hanuman smile edit'], fan)                                     # its fan search
        self.assertEqual(f['status'], 'weak')
        mapped = [c for c in f['candidates'] if c.get('mapped')]
        self.assertEqual((mapped[0]['in'], mapped[0]['out']), (4.0, 8.0))
        self.assertIn('giphy:G1', [c['asset'] for c in f['candidates']])               # the GIF meant for this place
        self.assertIn('found by the researcher', broll._source_kind(mapped[0]))


if __name__ == '__main__':
    unittest.main()
