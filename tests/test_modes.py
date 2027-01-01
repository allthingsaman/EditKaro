"""EK-048: basic, standard, advanced: what each mode switches, and who is stronger. Made-up Ramayan projects; never your settings.

    python run.py test
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import autopilot, broll, common, critic, fun, funjokes, ingest, jokes, modes, proof, proofpages, research, timing  # noqa: E402
from editkaro.common import DEFAULT_SETTINGS, load_json, save_json  # noqa: E402
from tests.test_broll_check import item, project as broll_project  # noqa: E402
from tests.test_funjokes import IDEAS, Jokes, entry  # noqa: E402
from tests.test_library import PLAN3, LibraryFirstBase, _item, lfirst  # noqa: E402

SAME = {k: DEFAULT_SETTINGS[k] for k in modes.TABLE}                    # what each switch was before the modes
ALWAYS = ('min_score', 'max_pause', 'pad', 'cut_fillers', 'export_kbps', 'autopilot', 'critic_hears_cut', 'background_blur', 'plan_first', 'first_storyboard')


def said(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        got = f(*a, **k)
    return got, out.getvalue()


def main_of(module, *args):
    with mock.patch.object(sys, 'argv', ['x', *args]):
        return said(module.main)[1]


class Made(unittest.TestCase):
    """A made-up project, and a private settings file of a made-up creator."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name) / 'setu'
        self.p.mkdir()
        self.mine = Path(self.tmp.name) / 'mine.json'
        self.enterContext(mock.patch.dict(os.environ, {'EDITKARO_LOCAL_SETTINGS': str(self.mine)}))
        os.environ.pop('EDITKARO_SETTINGS', None)
        self.project()

    def tearDown(self):
        self.tmp.cleanup()

    def project(self, **more):
        save_json(self.p / 'project.json', {'name': 'setu', 'title': 'Ram Setu', **more})

    def his(self, **more):
        save_json(self.mine, more)

    def all(self):
        return {k: v for k, v, _ in modes.every(self.p)}


class WhoIsStronger(Made):
    def test_advanced_is_what_editkaro_did_before(self):
        self.project(mode='advanced')
        self.assertEqual(self.all(), SAME)

    def test_each_mode(self):
        self.project(mode='basic')
        self.assertEqual(self.all(), {'broll_only': 'named', 'research': 'library', 'proof_cards': False, 'critic': False, 'max_fix_rounds': 1, 'viewer_looks': 0, 'strangers': 1, 'joke_versions': 1,
                                      'fun_from_picture': False, 'film_shelves': False, 'joke_designs': False, 'gaming_music_looks': False})
        self.project(mode='standard')
        self.assertEqual(self.all(), {**SAME, 'research': 'library', 'max_fix_rounds': 1, 'viewer_looks': 1, 'strangers': 1, 'joke_versions': 1})

    def test_no_mode_and_off_are_every_switch_as_it_was_one_by_one(self):
        for more in ({}, {'mode': 'off'}, {'mode': 'lightning'}):
            self.project(**more)
            now = common.settings()
            for k in set(DEFAULT_SETTINGS) - {'mode'}:
                self.assertEqual(modes.value(self.p, k), now[k], k)
            self.assertEqual(self.all(), SAME)
            self.assertEqual({who for _, _, who in modes.every(self.p)}, {'default'})

    def test_a_wish_then_his_settings_then_the_mode_then_the_default(self):
        self.assertEqual(modes.decided(self.p, 'max_fix_rounds'), (3, 'default'))
        self.project(mode='basic')
        self.assertEqual(modes.decided(self.p, 'max_fix_rounds'), (1, 'mode'))
        self.his(max_fix_rounds=2, critic=True)
        self.assertEqual(modes.decided(self.p, 'max_fix_rounds'), (2, 'yours'))
        self.assertIs(modes.value(self.p, 'critic'), True)
        self.project(mode='basic', max_fix_rounds=0, critic=False)
        self.assertEqual(modes.decided(self.p, 'max_fix_rounds'), (0, 'video'))
        self.assertIs(modes.value(self.p, 'critic'), False)

    def test_a_plain_default_in_settings_json_is_weaker_than_the_mode(self):
        root = Path(self.tmp.name) / 'app'
        root.mkdir()
        save_json(root / 'settings.json', {'critic': False, 'mode': 'standard'})
        with mock.patch.object(common, 'ROOT', root), mock.patch.object(modes, 'ROOT', root):
            self.assertEqual(modes.decided(self.p, 'critic'), (False, 'default'))                  # (no mode: as before)
            self.project(mode='standard')
            self.assertEqual(modes.decided(self.p, 'critic'), (True, 'mode'))
            self.assertIn('put it into settings.local.json', '\n'.join(modes.told(self.p)))         # ... and he is told where it would count
            self.his(critic=False)
            self.assertEqual(modes.decided(self.p, 'critic'), (False, 'yours'))

    def test_the_settings_file_of_a_trial_counts_as_his(self):
        trial = Path(self.tmp.name) / 'trial.json'
        save_json(trial, {'critic': False})
        self.project(mode='advanced')
        with mock.patch.dict(os.environ, {'EDITKARO_SETTINGS': str(trial)}):
            self.assertEqual(modes.decided(self.p, 'critic'), (False, 'yours'))

    def test_a_kind_of_video_with_a_mode_of_its_own(self):
        both = {'default': 'advanced', 'gaming': 'standard'}
        for genre, name in ((None, 'advanced'), ('review', 'advanced'), ('gaming', 'standard')):
            self.project(mode=both, **({'genre': genre} if genre else {}))
            self.assertEqual(modes.of(self.p), name, genre)
        self.project(mode={'gaming': 'basic'}, genre='review')                                        # (no default named: the app's own)
        self.assertEqual(modes.of(self.p), DEFAULT_SETTINGS['mode'])

    def test_his_words_for_a_mode(self):
        for word, name in (('basic', 'basic'), ('Quick', 'basic'), ('save my limit', 'basic'), ('basic mode', 'basic'), ('STANDARD mode', 'standard'), ('deep', 'advanced'),
                           ('best quality', 'advanced'), ('advanced', 'advanced'), ('off', 'off'), (None, 'off'), (False, 'off'), ('', 'off')):
            self.assertEqual(modes.clean(word), name, word)
        for word in ('quick B-roll', 'only the mistakes out', 'fast', 7):
            self.assertIsNone(modes.clean(word), word)


class TheProject(Made):
    def test_a_new_project_writes_the_setting_down(self):
        self.assertEqual(modes.first(), 'standard')                                                    # (settings.json as it comes)
        self.his(mode='advanced')
        self.assertEqual(modes.first(), 'advanced')
        self.his(mode={'default': 'deep', 'gaming': 'standard'})
        self.assertEqual(modes.first(), {'default': 'advanced', 'gaming': 'standard'})
        self.his(mode='turbo')
        got, text = said(modes.first)
        self.assertEqual(got, 'off')
        self.assertIn('"turbo" is no mode', text)

    def test_his_word_in_the_middle_is_remembered(self):
        self.project(mode={'default': 'advanced', 'gaming': 'standard'}, genre='gaming')
        self.assertEqual(modes.choose(self.p, 'save my limit'), 'basic')
        p = load_json(self.p / 'project.json')
        self.assertEqual((p['mode'], [w['mode'] for w in p['mode_was']]), ('basic', ['standard']))
        modes.choose(self.p, 'basic')                                                                   # (the same again: nothing new)
        self.assertEqual(load_json(self.p / 'project.json'), p)
        self.assertRegex(modes.history_line(self.p), r'^mode: basic \(standard until \d\d \w+ \d\d:\d\d\)$')
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            modes.choose(self.p, 'turbo')

    def test_an_old_project_gets_its_first_mode_without_a_history(self):
        modes.choose(self.p, 'basic')
        self.assertEqual(load_json(self.p / 'project.json'), {'name': 'setu', 'title': 'Ram Setu', 'mode': 'basic'})
        self.project()
        self.assertEqual(modes.history_line(self.p), 'mode: none, every switch as the settings say')

    def test_the_command(self):
        with mock.patch.object(modes, 'project_dir', lambda name: self.p):
            self.project(mode='advanced')
            save_json(self.p / 'timeline.json', {'duration': 9.0})
            (self.p / 'critic').mkdir()
            save_json(self.p / 'critic' / 'fixes.json', {'round': 1})
            text = main_of(modes, 'setu', 'save', 'my', 'limit')
        self.assertIn('what is done stays', text)
        self.assertIn('python run.py critic setu --stop', text)
        self.assertIn('basic mode (advanced before)', text)
        self.assertRegex(text, r'critic +no +the mode')
        self.his(mode='advanced')
        self.assertIn('your next video: advanced', main_of(modes))
        self.assertRegex(main_of(modes), r'joke_versions +1 +1 +3')

    def test_timing_says_it(self):
        self.project(mode='standard')
        (self.p / 'timing.jsonl').write_text(json.dumps({'command': 'cut', 'start': '2026-12-30T10:00:00', 'seconds': 4}) + '\n', encoding='utf-8')
        with mock.patch.object(timing, 'project_dir', lambda name: self.p):
            self.assertTrue(main_of(timing, 'setu').rstrip().endswith('mode: standard'))

    def test_ingest_writes_it_and_leaves_an_old_project_alone(self):
        out, voice = Path(self.tmp.name) / 'output', Path(self.tmp.name) / 'raw.mp4'
        voice.write_bytes(b'x')
        info = {'duration': 9.0, 'width': 1920, 'height': 1080, 'fps': '25/1'}
        src = {'path': str(voice.resolve()), 'name': 'raw.mp4', 'duration': 9.0, 'width': 1920, 'height': 1080, 'fps': '25/1', 'codec': 'h264', 'audio_codec': 'aac', 'vfr': False, 'mic_track': None}
        with mock.patch.object(ingest, 'OUTPUT', out), mock.patch.object(ingest, 'probe', lambda p: info), mock.patch.object(ingest, 'describe', lambda p: dict(src)), \
                mock.patch.object(ingest, 'write_audio16k', lambda s, f: None), mock.patch('editkaro.voiceonly.recording', lambda p, *a: (p, {})):
            new, _ = said(ingest.ingest, [str(voice)], 'setu')
            self.assertEqual(load_json(new / 'project.json')['mode'], 'standard')
            self.his(mode='basic')                                                                       # (his setting changes later: this video keeps its own)
            said(ingest.ingest, [str(voice)], 'setu')
            self.assertEqual(modes.of(new), 'standard')
            old = {k: v for k, v in load_json(new / 'project.json').items() if k != 'mode'}
            save_json(new / 'project.json', old)
            said(ingest.ingest, [str(voice)], 'setu')
            self.assertEqual(load_json(new / 'project.json'), old)                                       # begun before the modes: stays as it was


class TheFirstMessage(Made):
    def test_what_it_says(self):
        self.project()
        self.assertEqual(modes.line(self.p), '')
        self.project(mode='basic', genre='review')
        text = modes.line(self.p)
        for part in ('Mode: basic.', 'where you name nobody', 'proof cards', "the critic's look", 'say "standard mode" or "advanced mode" for more'):
            self.assertIn(part, text)
        for part in ('joke', 'stranger', 'round of repairs'):                                             # (nothing of a gaming video; no rounds without a critic)
            self.assertNotIn(part, text)
        self.project(mode='basic', genre='gaming')
        self.assertIn('music and effects over the picture', modes.line(self.p))
        self.assertNotIn('proof cards', modes.line(self.p))
        self.project(mode='advanced')
        self.assertIn('Nothing is left out', modes.line(self.p))

    def test_a_wish_is_not_called_left_out(self):
        self.project(mode='basic', critic=True)
        self.assertNotIn("the critic's look", modes.line(self.p))
        self.assertIn('more than one round of repairs', modes.line(self.p))
        self.project(mode='standard', research='quick', joke_versions='many', genre='gaming')             # (a strange value stops nothing)
        self.assertIn('a second look by strangers', modes.line(self.p))


class TheChecksKnowNoMode(Made):
    # the modules that may ask for the mode; a check, the cut or the sound asking for it would be a mistake (EK-048)
    MAY = {'modes', 'ingest', 'stream', 'alongside', 'timing', 'critic', 'autopilot', 'research', 'libraryfirst', 'broll', 'proof', 'proofpages', 'fun', 'funjokes', 'funseen', 'funshelves', 'strangers'}
    MEASURED = ('qa', 'timeline', 'takes', 'export', 'render', 'captions', 'fixword', 'lookfirst', 'together', 'screenlook', 'gamecut', 'voice', 'final')

    def test_who_asks(self):
        ask = {f.stem for f in (ROOT / 'editkaro').glob('*.py') if re.search(r'import .*\bmodes\b|\bmodes\.(value|decided|of|every)\(', f.read_text(encoding='utf-8'))}
        self.assertEqual(ask - self.MAY, set())
        self.assertEqual({m for m in self.MEASURED if not (ROOT / 'editkaro' / f'{m}.py').exists()}, set())
        self.assertEqual(ask & set(self.MEASURED), set())

    def test_the_settings_and_everything_outside_the_table_are_the_same_in_all_three(self):
        self.assertEqual(set(ALWAYS) & set(modes.TABLE), set())
        others = set(DEFAULT_SETTINGS) - set(modes.TABLE) - {'mode'}
        for name in modes.NAMES:
            self.project(mode=name)
            self.assertEqual({k: modes.value(self.p, k) for k in others}, {k: common.settings()[k] for k in others})
            self.assertEqual(critic.rounds_cfg(self.p)[0], 9.5)                                            # the score to reach

    def test_the_table_is_whole(self):
        self.assertEqual(set(modes.TABLE) - set(DEFAULT_SETTINGS), set())
        self.assertEqual({len(v) for v in modes.TABLE.values()}, {len(modes.NAMES)})
        self.assertEqual(set(modes.GAMING) | set(modes.TALKING) | {'critic', 'max_fix_rounds'}, set(modes.TABLE))


class TheCriticAndAutopilot(Made):
    def setUp(self):
        super().setUp()
        self.tl = {'duration': 20.0, 'fps': '25/1', 'frames': 500, 'width': 1920, 'height': 1080, 'media': {}, 'markers': [], 'gaming': True,
                   'zooms': [{'f0': 0, 'f1': 50, 'kind': 'punch', 'scale': 1.2}], 'tracks': {'V1': [{'rec_f': 0, 'len_f': 500, 'rec_range': [0.0, 20.0], 'rec_in': 0.0, 'media': 'm'}], 'V2': []}}
        save_json(self.p / 'timeline.json', self.tl)

    def stream(self, **more):
        self.project(genre='gaming', stream={'from': 'lanka'}, autopilot=True, **more)

    def test_rounds_and_looks(self):
        for name, rounds, looks in (('basic', 1, 0), ('standard', 1, 1), ('advanced', 3, 2), ('off', 3, 2)):
            self.stream(mode=name)
            self.assertEqual((critic.rounds_cfg(self.p), critic.looks(self.p)), ((9.5, rounds), looks), name)

    def test_the_line_about_the_stranger(self):
        self.stream(mode='standard')
        self.assertIn('look 1 of at most 1', critic.stranger_line(self.p, self.tl, 0))
        self.assertIn('no editkaro-viewer helper', critic.stranger_line(self.p, self.tl, 1))
        self.stream(mode='basic')
        self.assertIn('basic mode', critic.stranger_line(self.p, self.tl, 0))
        self.stream()
        self.assertIn('look 2 of at most 2', critic.stranger_line(self.p, self.tl, 1))
        self.assertEqual(critic.stranger_line(self.p, {**self.tl, 'gaming': None}, 0), '')                  # (no game: no stranger)

    def test_autopilot_asks_for_the_checks_of_the_mode_and_for_no_less(self):
        for name, wants in (('basic', []), ('standard', ['critic', 'stranger']), ('advanced', ['critic', 'stranger']), ('off', ['critic', 'stranger'])):
            self.stream(mode=name)
            left = '\n'.join(autopilot.missing(self.p))
            self.assertEqual([w for w in ('critic', 'stranger') if w in left], wants, name)
            self.assertIn('the automatic checks are missing', left)                                        # in every mode
            self.assertIn('the storyboard of this edit', left)
        self.stream(mode='basic', critic=True)
        self.assertIn('the critic has not finished', '\n'.join(autopilot.missing(self.p)))
        self.assertNotIn('stranger', '\n'.join(autopilot.missing(self.p)))
        self.stream(mode='basic', viewer_looks=1)                                                           # (only the stranger, by his wish)
        self.assertEqual([w for w in ('has not finished', 'stranger') if w in '\n'.join(autopilot.missing(self.p))], ['stranger'])

    def test_the_message_at_the_end_says_it(self):
        self.stream(mode='basic')
        self.assertIn('Mode: basic.', '\n'.join(autopilot.report(self.p)))
        self.stream()
        self.assertNotIn('Mode:', '\n'.join(autopilot.report(self.p)))


class TheProof(Made):
    def test_basic_makes_none_by_itself(self):
        self.project(mode='basic')
        self.assertFalse(proof.on(self.p))
        self.assertIn('never use the mark `fact`', proof.reader_line(self.p))
        self.project(mode='standard')
        self.assertTrue(proof.on(self.p))
        self.assertEqual(proof.reader_line(self.p), '')

    def test_a_page_he_gave_and_a_card_that_is_there_stay(self):
        self.project(mode='basic')
        doc = {'version': 1, 'next': 3, 'facts': [{'id': 'PR1', 'line': 'L1', 'claim': 'the bridge took five days', 'source': 'https://example.org/setu', 'by': 'you'},
                                                   {'id': 'PR2', 'line': 'L2', 'claim': 'the bridge is 48 km long'}]}
        proof.save(self.p, doc)
        self.assertTrue(proof.on(self.p))
        with mock.patch.object(proofpages, 'sync', lambda pdir: doc):
            self.assertEqual(proofpages.search_input(self.p), (None, 0))                                    # ... and nobody searches for the other one
        self.project(mode='basic', proof_cards=False)                                                        # his own "no proof cards" is a no
        self.assertFalse(proof.on(self.p))


class TheLibraryAlone(LibraryFirstBase):
    """"research": "library": no researchers; the library first, then each place's own search."""

    def setUp(self):
        super().setUp()
        plan = json.loads(json.dumps(PLAN3))
        plan['items'].append(_item('P5', 50.0, 'scene', what='Hanuman carrying the mountain to Lakshman'))
        self.plan(plan)
        self.mode('standard')

    def plan(self, plan):
        (self.pdir / 'plan.json').write_text(json.dumps(plan), encoding='utf-8')

    def mode(self, name, **more):
        p = load_json(self.pdir / 'project.json', {}) or {}
        save_json(self.pdir / 'project.json', {**p, 'mode': name, **more})

    def cover(self):
        return load_json(research.rdir(self.pdir) / lfirst.COVER_FILE)

    def test_the_three_ways(self):
        for name, way in (('basic', 'library'), ('standard', 'library'), ('advanced', 'deep'), ('off', 'deep')):
            self.mode(name)
            self.assertEqual(research.mode(self.pdir), way)
        self.mode('standard', research='quick')
        self.assertEqual(research.mode(self.pdir), 'quick')
        self.mode('basic', research='deep')
        self.assertEqual(research.mode(self.pdir), 'deep')

    def test_every_subject_has_an_answer_and_no_helper_an_input(self):
        k, n = lfirst.without_researchers(self.pdir)
        self.assertEqual((k, n), (1, 2))
        doc = self.cover()
        self.assertEqual({s['key']: bool(s.get('library_first')) for s in doc['subjects']}, {'arvind-trivedi': True, 'dara-singh': False})
        self.assertEqual(doc['library_only'], ['P1', 'P2', 'P3', 'P4'])                                       # P5 goes to the internet
        self.assertEqual(lfirst.skipped_keys(self.pdir), {'arvind-trivedi'})
        self.assertEqual(sorted(research.extras(self.pdir)), ['P1', 'P2', 'P3', 'P4', 'P5'])
        self.assertEqual(list(research.rdir(self.pdir).glob('research-*.txt')), [])

    def test_an_answer_stays_as_it_is_so_nothing_is_searched_again(self):
        lfirst.without_researchers(self.pdir)
        before, stamps = self.cover(), {i: x['stamp'] for i, x in research.extras(self.pdir).items()}
        lfirst.without_researchers(self.pdir)
        self.assertEqual(self.cover(), before)
        plan = load_json(self.pdir / 'plan.json')
        plan['items'].append(_item('P6', 60.0, 'vibe', who='Sita (Deepika)', what='Sita in the garden'))
        self.plan(plan)
        lfirst.without_researchers(self.pdir)                                                                  # a new person: only she is added
        now = {i: x['stamp'] for i, x in research.extras(self.pdir).items()}
        self.assertEqual({i: now[i] for i in stamps}, stamps)
        self.assertIn('P6', now)
        self.assertTrue(set(before['library_only']) <= set(self.cover()['library_only']))

    def test_a_researchers_answer_from_before_the_change_stays(self):
        self.mode('advanced')
        research.write_inputs(self.pdir)
        links = [{'url': 'https://example.org/mountain', 'kind': 'scene', 'for': ['P5']}]
        save_json(research.rdir(self.pdir) / 'research-01.json', {'subjects': [{'key': 'dara-singh', 'need': 'variety', 'links': links, 'searches': []}]})
        (research.rdir(self.pdir) / lfirst.COVER_FILE).unlink()
        self.mode('basic')
        lfirst.without_researchers(self.pdir)
        self.assertEqual(research.load(self.pdir)['dara-singh']['links'], links)
        lfirst.library_only_ids(self.pdir)                                                                      # (the file made again: the same)
        self.assertEqual(research.load(self.pdir)['dara-singh']['links'], links)

    def test_back_to_the_researchers(self):
        lfirst.without_researchers(self.pdir)
        self.mode('advanced')
        self.assertEqual([p.name for p in research.write_inputs(self.pdir)], ['research-01.txt'])
        self.assertEqual([s['key'] for s in self.cover()['subjects']], ['arvind-trivedi'])


class OnlyWhoHeNames(unittest.TestCase):
    """"broll_only": "named"."""
    ITEMS = [item('P1', 'L1', 'Ramayan'), item('P2', 'L2', 'Lanka', subject={'type': 'place'}, what='a city by the sea'),
             item('P3', 'L3', 'Kumbhkaran', subject={'type': 'thing', 'title': 'Ram Setu Racing'}), item('P4', 'L4', 'yuddh', subject={'type': 'art'}, asked=True),
             item('P5', 'L4', 'Ravan', subject={'type': 'thing'}, mine='map.jpg'),
             {'id': 'G1', 'type': 'gif_slot', 'anchor': {'line': 'L3', 'say': 'sota'}, 'dur': 1.5, 'emotion': 'sleepy', 'describe': 'a giant who sleeps'},
             {'id': 'K1', 'type': 'keep_face', 'anchor': {'line': 'L5', 'say': 'verdict'}, 'dur': 3.0}]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pdir = broll_project(self.tmp.name, json.loads(json.dumps(self.ITEMS)))
        (self.pdir / 'mine').mkdir()
        (self.pdir / 'mine' / 'map.jpg').write_bytes(b'x')

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, **more):
        save_json(self.pdir / 'project.json', {'name': 'lanka', 'genre': 'movie-review', **more})

    def left(self):
        (plan, _), text = said(broll.check_plan, self.pdir)
        return [it['id'] for it in plan['items'] if it.get('dropped')], text

    def test_what_goes_and_what_stays(self):
        self.put(mode='basic')
        gone, text = self.left()
        self.assertEqual(gone, ['P2', 'G1'])                                          # a mood picture and a GIF; what he named or asked for stays
        self.assertIn('2 left out (basic mode', text)
        self.put(mode='standard')
        self.assertEqual(self.left()[0], [])                                          # ... and it comes back when the mode changes
        self.put(broll_only='named')                                                  # the switch by itself, without a mode
        self.assertEqual(self.left()[0], ['P2', 'G1'])

    def test_a_named_film_where_nobody_speaks_of_it_is_told(self):
        items = [item('P1', 'L1', 'Ramayan'), item('P2', 'L5', 'verdict'), item('P3', 'L4', 'yuddh'), item('P4', 'L4', 'Ravan', subject={'type': 'person', 'who': 'Raavan'})]
        save_json(self.pdir / 'plan.json', {'version': 1, 'items': items})
        (self.pdir / 'read').mkdir()
        save_json(self.pdir / 'read' / 'reader.json', {'lines': [{'line': 'L4', 'mark': 'scene'}]})
        self.put(mode='basic')
        gone, text = self.left()
        self.assertEqual(gone, [])
        self.assertIn("1 place where the name isn't said just before: P2.", text)     # (L4 is a scene he describes; "Raavan" is his "Ravan")
        self.put(mode='standard')
        self.assertNotIn("isn't said just before", self.left()[1])

    def test_what_was_searched_before_the_change_stays(self):
        self.put(mode='basic')
        save_json(self.pdir / 'broll' / 'finds.json', {'P2': {'candidates': []}})
        self.assertEqual(self.left()[0], ['G1'])

    def test_never_for_a_voice_alone(self):
        self.put(mode='basic', voice_only=True)
        tl = load_json(self.pdir / 'timeline.json')
        self.assertTrue(broll.named_only(self.pdir, tl))
        with mock.patch('editkaro.voiceonly.no_face', lambda t: True):
            self.assertFalse(broll.named_only(self.pdir, tl))

    def test_the_planner_is_told(self):
        def head():
            with mock.patch('editkaro.facecheck.check', lambda *a, **k: {'stretches': []}):
                said(broll.plan_input, self.pdir)
            return (self.pdir / 'broll' / 'plan-input.txt').read_text(encoding='utf-8')
        self.put()
        before = head()
        self.assertNotIn('ONLY WHERE HE NAMES SOMEONE', before)
        self.put(mode='advanced')
        self.assertEqual(head(), before)
        self.put(mode='standard')
        self.assertEqual(head(), before)
        self.put(mode='basic')
        self.assertIn(broll.NAMED_LINE, head())


class TheFun(Jokes):
    """"joke_designs", "gaming_music_looks" and "joke_versions": each by itself, and with the modes."""

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.object(jokes, 'on', lambda: True))
        for m in (fun, modes):
            self.enterContext(mock.patch.object(m, 'settings', lambda: self.cfg))
        self.base = load_json(self.p / 'project.json') or {}

    def text(self, **more):
        save_json(self.p / 'project.json', {**self.base, **more})
        return '\n'.join(fun.lines(self.p, self.tl))

    def test_the_writers_input(self):
        before = self.text()
        self.assertIn('TEXTS THAT ARE A THING', before)
        self.assertIn('"music" ("mood"', before)
        self.assertEqual(self.text(mode='advanced'), before)
        standard = self.text(mode='standard')
        self.assertNotIn('IDEAS FOR A WRITTEN JOKE', standard)
        self.assertIn('TEXTS THAT ARE A THING', standard)
        self.assertIn('MUSIC belongs to a moment', standard)
        basic = self.text(mode='basic')
        for gone in ('TEXTS THAT ARE A THING', '"music" ("mood"', '"look" ("look"', 'MUSIC belongs', 'IDEAS FOR A WRITTEN JOKE', '[music:', ', music: ', 'look: '):
            self.assertNotIn(gone, basic)
        for there in ('WRITTEN JOKES ARE PLAIN LETTERS', 'NO MUSIC AND NO EFFECTS', '"meme"', '"comment"', 'WHAT KIND OF MOMENT'):
            self.assertIn(there, basic)

    def test_each_switch_by_itself(self):
        letters = self.text(joke_designs=False)
        self.assertIn('WRITTEN JOKES ARE PLAIN LETTERS', letters)
        self.assertIn('MUSIC belongs to a moment', letters)
        quiet = self.text(gaming_music_looks=False)
        self.assertIn('NO MUSIC AND NO EFFECTS', quiet)
        self.assertIn('TEXTS THAT ARE A THING', quiet)

    def test_the_check_refuses_what_the_mode_has_not_unless_he_asked(self):
        drawn = {'id': 'U1', 'kind': 'joke', 'text': 'Pul: 5 din', 'design': 'bill', 'data': {'rows': [['Pul', '5 din']]}, 'item': 'dhol', 'anchor': {'line': 'L1', 'say': 'sea'}}
        self.text(mode='basic')
        self.assertIn('written jokes are plain letters in this video (basic mode)', ' '.join(self.check(drawn)[0]))
        self.assertNotIn('plain letters', ' '.join(self.check({**drawn, 'asked': True})[0]))
        self.assertNotIn('plain letters', ' '.join(self.check({**drawn, 'design': 'block', 'data': {}})[0]))
        look = {'id': 'U2', 'kind': 'look', 'look': 'shake', 'anchor': {'line': 'L1', 'say': 'sea'}}
        self.assertIn('U2: no effects over the picture', ' '.join(self.check(look)[0]))
        self.tl['stops'] = [{'id': 'U1'}]                                                # built before the mode changed: stays
        self.assertFalse([p for p in fun._not_in_this_mode(self.p, [drawn], [{**drawn}], self.tl)])
        self.text(mode='standard')
        self.assertNotIn('effects over the picture', ' '.join(self.check(look)[0]))

    def test_what_the_judge_chose_stays_when_the_mode_changes(self):
        self.text(mode='advanced')
        self.ask(entry())
        self.answer(U1=IDEAS[1]['text'])
        self.text(mode='basic')
        self.assertEqual(funjokes.wanted(self.p), 1)
        self.assertEqual(funjokes.settle(self.p, [entry()])[0][0]['text'], IDEAS[1]['text'])
        self.assertEqual(funjokes.open_ones(self.p, [entry()]), [])


if __name__ == '__main__':
    unittest.main()
