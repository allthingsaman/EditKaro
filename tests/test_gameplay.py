"""EK-051: good gameplay counts too, even when he says nothing; the story decides, and nothing is forced in. Made-up seconds of a game about Lanka,
and the made-up stream of EK-046 (tests/data/lanka-stream.json). No model, no real video.

    python run.py test -k GoodGameplay
"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import autopilot, gamecut, gameplay, morevideos, stream, streamscan as ss  # noqa: E402
from editkaro.common import imwrite, load_json, save_json, settings  # noqa: E402
from tests.test_morevideos import DATA, make_stream, quiet  # noqa: E402
from tests.test_stream import choice, scene, talk  # noqa: E402

OFF = {**settings(), 'gaming_gameplay': False}


def seconds(n=600, change=12.0, bright=90.0):
    return {'change': np.full(n * ss.FPS, change, np.float32), 'bright': np.full(n * ss.FPS, bright, np.float32), 'cam': np.full(n * ss.FPS, 2.0, np.float32)}


def put(x, a, b, v):
    x[a * ss.FPS:b * ss.FPS] = v


class GoodGameplayStretches(unittest.TestCase):
    """Where he plays and says little: a sentence every ten seconds, and none from 93 to 160."""
    words = [w for w in talk(0, 600) if w['e'] < 100 or w['s'] > 160]

    def found(self, arrays=None, look=None, words=None, **more):
        look = {'loud': [-30.0] * 600, 'text': [], **(look or {})}
        return gameplay.stretches(arrays or seconds(), look, self.words if words is None else words, [], 600.0, **more)

    def test_a_silent_guard_counts_and_a_loud_fight_is_named_as_loud(self):
        got = self.found()                                      # Hanuman comes over the wall and nobody hears him: nothing is loud
        self.assertEqual([(s['a'], s['b'], s['loud']) for s in got], [(93.0, 160.0, False)])
        got = self.found(look={'loud': [-30.0] * 100 + [-8.0] * 60 + [-30.0] * 440})
        self.assertTrue(got[0]['loud'])
        self.assertIn('he plays and says little for', gameplay.marks(got)[0][1])
        self.assertIn('the game is loud', gameplay.marks(got)[0][1])

    def test_a_shout_does_not_end_it_and_talk_does(self):
        shout = [*self.words, {'w': 'arre', 's': 130.0, 'e': 131.0}]
        self.assertEqual(len(self.found(words=shout)), 1)
        self.assertEqual(self.found(words=talk(0, 600, every=4.0)), [])                      # (he talks all the time: nothing to point at)
        self.assertEqual(self.found(laughs=[(100, 160, 0.9)]), [])                           # a laugh is his
        self.assertEqual(self.found(unheard=[(100, 160)]), [])                               # and so is speech nobody could write down

    def test_menus_film_scenes_the_dark_and_a_still_picture_are_left_out(self):
        for name, value in (('change', 0.5), ('bright', 5.0)):
            x = seconds()
            put(x[name], 95, 165, value)
            self.assertEqual(self.found(x), [], name)
        looks = list(range(96, 164, 4))
        self.assertEqual(self.found(look={'text': [[t, {'sub': [f'Line number {t} of the king.']}] for t in looks]}), [])    # the game's characters speak
        self.assertEqual(len(self.found(look={'text': [[t, {'sub': ['Go to the gate of Lanka']}] for t in looks]})), 1)      # a task that stays is no film scene
        self.assertEqual(len(self.found(look={'text': [[t, {'sub': [f'Line {t} of the king.']}] for t in looks[::4]]})), 1)  # a line now and then: he plays on
        calm = seconds()
        put(calm['change'], 95, 165, 5.0)
        self.assertEqual(self.found(calm, {'text': [[t, {'n': 60}] for t in looks]}), [])
        self.assertEqual(self.found(bars_at=looks), [])
        self.assertEqual(gameplay.stretches(seconds(), {'loud': []}, self.words, [(90.0, 170.0)], 600.0), [])
        self.assertEqual(gameplay.stretches({k: np.full(2400, np.nan) for k in ('change', 'bright')}, {'loud': []}, self.words, [], 600.0), [])     # only a sound file

    def test_black_bars(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        p = {'width': 1920, 'height': 1080, 'duration': 20.0, 'genre': 'gaming', 'gaming': True, 'webcam': {'x': 1500, 'y': 600, 'w': 400, 'h': 480, 'shape': 'rect'},
             'sources': [{'path': 'x.mp4', 'duration': 20.0, 'offset': 0.0, 'width': 1920, 'height': 1080}]}
        (tmp / 'stream' / 'pics').mkdir(parents=True)
        for k, bars in ((1, False), (2, True), (3, False)):
            img = np.full((540, 960, 3), 120, np.uint8)
            if bars:
                img[:50] = img[-50:] = 0
                img[300:540, 750:950] = 200                     # his webcam reaches into the bar: it doesn't count
            imwrite(tmp / 'stream' / 'pics' / f'B{k:04d}.jpg', img)
        self.assertEqual(gameplay.bars(tmp, p), [4.0])
        shutil.rmtree(tmp / 'stream' / 'pics')
        self.assertEqual(gameplay.bars(tmp, p), [4.0])          # (kept)

    def test_the_liveliest_get_the_closer_pictures_up_to_a_limit(self):
        play = [{'a': a, 'b': a + 300.0, 'loud': False, 'lively': v} for a, v in ((0.0, 0.2), (400.0, 0.9), (800.0, 0.5))]
        self.assertEqual(gameplay.closer(play, 2400.0, stream.PIC_S), [(400.0, 700.0), (800.0, 1100.0)])
        self.assertEqual(len(gameplay.closer(play, 9000.0, stream.PIC_S)), 3)

    def test_the_sheets_look_closer_there_and_nowhere_else(self):
        w = stream.Whole.__new__(stream.Whole)
        w.marks, w.lines, w.words = [(130.0, 'explosion')], [], []
        before = stream.sheet_times(w, 0, 240)
        self.assertEqual(len(before), 20)
        w.close = [(100.0, 148.0)]
        got = stream.sheet_times(w, 0, 240)
        self.assertEqual(sum(100 <= t < 148 for t in got), 12)
        self.assertEqual(len({round(t / ss.LOOK_S) for t in got if 100 <= t < 148}), 12)       # (never the same picture twice)
        self.assertLessEqual(len(got), 20 + 9)
        self.assertEqual(got[:8], before[:8])

    def test_the_lines_say_it_also_when_it_began_in_the_part_before(self):
        w = stream.Whole.__new__(stream.Whole)
        w.play = [{'a': 100.0, 'b': 160.0, 'loud': True, 'lively': 1.0}]
        w.marks, w.lines = gameplay.marks(w.play), [{'s': 90.0, 'e': 99.0, 'text': 'chup chaap andar'}, {'s': 161.0, 'e': 164.0, 'text': 'ho gaya'}]
        self.assertIn('[1:40 he plays and says little for 60 s, the game is loud]', '\n'.join(stream.part_text(w, 80, 200)))
        self.assertIn('[2:10 he plays and says little for 30 s, the game is loud]', '\n'.join(stream.part_text(w, 130, 200)))


class GoodGameplayRated(unittest.TestCase):
    ok = {'from': '10:00', 'to': '12:00', 'what': 'You climb the wall of Lanka', 'kind': 'tense', 'strength': 2, 'gameplay': 4,
          'show': [['10:40', '10:52', 'the guard falls without a sound.']]}

    def test_the_second_number_and_the_best_seconds(self):
        got, wrong = stream.check_scenes({'scenes': [self.ok]}, 600, 1200, True)
        self.assertEqual((wrong, got[0]['gameplay'], got[0]['show'], got[0]['strength']), ([], 4, [[640.0, 652.0, 'the guard falls without a sound']], 2))
        for bad, says in (({'gameplay': 7}, 'gameplay'), ({'gameplay': None}, 'gameplay'), ({'show': [['9:00', '9:20', 'x']]}, 'show'), ({'show': [['10:40', '10:50']]}, 'show'),
                          ({'kind': 'nothing'}, 'give it the kind it has')):
            self.assertIn(says, ' '.join(stream.check_scenes({'scenes': [{**self.ok, **bad}]}, 600, 1200, True)[1]), bad)
        self.assertEqual(stream.check_scenes({'scenes': [{'from': '10:00', 'to': '12:00', 'what': 'walks', 'kind': 'nothing', 'strength': 1}]}, 600, 1200, True)[1], [])

    def test_a_loud_dull_one_gives_nothing(self):
        got, _ = stream.check_scenes({'scenes': [{**self.ok, 'gameplay': 1}]}, 600, 1200, True)
        self.assertEqual(got[0]['show'], [])
        r = {**scene(1, 0, 100, 2), 'by_words': 2, 'gameplay': 1}
        self.assertEqual((gameplay.for_it(r), gameplay.seen_line(r)), (False, ''))

    def test_who_was_not_asked_is_not_checked(self):            # (a stream read before, or the switch)
        got, wrong = stream.check_scenes({'scenes': [{**self.ok, 'gameplay': 99}]}, 600, 1200)
        self.assertEqual((wrong, 'gameplay' in got[0], 'show' in got[0]), ([], False, False))

    def test_a_middle_never_takes_the_best_seconds(self):
        self.assertEqual(gameplay.without([[0, 100, 'walks']], [(40, 60)]), [[0, 40, 'walks'], [60, 100, 'walks']])
        self.assertEqual(gameplay.without([[0, 100, 'walks'], [200, 210, 'x']], [(90, 205)]), [[0, 90, 'walks'], [205, 210, 'x']])
        self.assertEqual(gameplay.without([[45, 50, 'walks']], [(40, 60)]), [])
        lines = [{'s': 38.0, 'e': 41.0}]
        self.assertEqual(stream.whole_lines(10, 40.5, lines), (10, 41.05))                      # most of the line is inside: it goes whole
        self.assertEqual(stream.whole_lines(10, 40.5, lines, [(40.5, 60, 'the guard falls')]), (10, 37.95))    # it reaches into the best seconds: it stays whole

    def test_the_best_seconds_count_as_playing_time(self):
        w = stream.Whole.__new__(stream.Whole)
        w.words, w.look = [{'w': 'a', 's': 10.0, 'e': 12.0}], {}
        self.assertAlmostEqual(w.plays(0, 60, (), [[30, 45, 'the guard falls']]) - w.plays(0, 60), 15.0, 1)
        self.assertEqual(w.plays(0, 60, (), [[9.8, 12.35, 'x']]), w.plays(0, 60))              # (not twice)
        self.assertLessEqual(w.plays(0, 60, (), [[0, 60, 'x']]), 60)

    def test_they_stay_in_the_tight_cut(self):
        n = 240
        scan = {'fps': 4.0, 'change': [9.0] * n, 'dark': [90.0] * n, 'cam': None, 'loud': [-30.0] * n, 'sounds': [], 'shows': [[t, {}, {}] for t in np.arange(1.0, 60.0, 2.0)]}
        words = [{'w': 'a', 's': 5.0, 'e': 7.0}, {'w': 'd', 's': 50.0, 'e': 52.0}]
        show = [(20.0, 32.0, 'the guard falls')]
        for spans in (gamecut.tight_gaps(scan, words, 60.0, show=show), [q['range'] for q in gamecut.stretches(scan, words, 60.0, tight=True, show=show)]):
            self.assertTrue(spans)
            self.assertFalse([s for s in spans if s[0] < 32.0 and s[1] > 20.0], spans)
        said = '\n'.join(gamecut.text({'game': {'list': [], 'fails': [], 'gameplay': [[20.0, 32.0, 'the guard falls']]}}))
        self.assertIn('GOOD GAMEPLAY', said)
        project = {'stream': {'show': [[20.0, 32.0, 'the guard falls']]}}
        self.assertEqual(gameplay.held(project), show)
        with mock.patch.object(gameplay, 'settings', lambda: OFF):
            self.assertEqual(gameplay.held(project), [])


def played(n, a, b, words=2, look=4, secs=60.0, **more):
    return {**scene(n, a, b, max(words, look), secs=secs, **more), 'by_words': words, 'gameplay': look, 'show': [[a + 10, a + 22, 'the guard falls']]}


class GoodGameplayChoice(unittest.TestCase):
    rows = [scene(1, 100, 200, 4), scene(2, 300, 400, 4, 'story'), played(3, 500, 600), scene(5, 900, 1000, 5, 'win')]

    def wrong(self, ids, most=None, **more):
        return ' | '.join(stream.check_choice(choice(ids, **more), self.rows, (), True, most))

    def test_it_stays_out_only_with_a_reason_and_the_room_is_said(self):
        self.assertIn('S3 is good gameplay', self.wrong([1, 2, 5]))
        self.assertIn('S3 is good gameplay', self.wrong([1, 2, 5], spare=['S3']))               # (on the reserve list and no word about it: that is how one was lost)
        self.assertIn('there is room: 5:00', self.wrong([1, 2, 5], most=480))
        self.assertNotIn('there is room', self.wrong([1, 2, 5], most=200))
        self.assertEqual(self.wrong([1, 2, 5], left_out=[{'id': 'S3', 'why': 'a great climb, but it belongs to another mission'}]), '')

    def test_who_comes_in_for_it_does_something_in_the_story(self):
        self.assertIn('"does"', self.wrong([1, 2, 3, 5]))
        doc = choice([1, 2, 3, 5])
        doc['scenes'][2]['does'] = 'the only way in after the gate was shut'
        self.assertEqual(stream.check_choice(doc, self.rows), [])

    def test_a_joke_that_is_also_good_to_watch_needs_no_such_word(self):
        rows = [*self.rows[:2], played(3, 500, 600, words=4), self.rows[3]]
        self.assertEqual(stream.check_choice(choice([1, 2, 3, 5]), rows), [])

    def test_a_further_video_is_only_told_its_own_story(self):
        self.assertEqual(stream.check_choice(choice([1, 2, 5]), self.rows, (), False), [])

    def test_a_joke_is_never_pushed_out_by_it(self):
        rows = [scene(1, 0, 100, 4, secs=60), scene(2, 100, 200, 3, secs=60), played(3, 200, 300, secs=60), scene(4, 300, 400, 4, secs=60)]
        self.assertEqual(stream.fit(rows, [1, 2, 3, 4], [], 180)[0], {1, 2, 4})
        self.assertEqual(stream.fit(rows, [1, 2, 3, 4], [], 180, must=[3])[0], {1, 3, 4})       # (the story falls apart without it: the helper says so)

    def test_code_never_adds_one_by_itself(self):
        doc = stream.make(None, self.rows, choice([1, 2, 5], spare=['S3']), 240)
        self.assertEqual([r['n'] for r in doc['rows'] if r['take']], [1, 2, 5])

    def test_what_he_reads(self):
        doc = stream.make(None, self.rows, choice([1, 2, 5], left_out=[{'id': 'S3', 'why': 'it belongs to another mission'}]), 180)
        self.assertIn('Good gameplay that stays out: 3. Scene 3 (8:20): it belongs to another mission.', '\n'.join(stream.owner_lines(doc, 6000)))
        self.assertEqual(gameplay.message(doc), 'Good gameplay left out: "Scene 3" (8:20: it belongs to another mission)')
        c = choice([1, 2, 3, 5])
        c['scenes'][2]['does'] = 'the only way in'
        doc = stream.make(None, self.rows, c, 240)
        self.assertIn('in the story: the only way in', '\n'.join(stream.owner_lines(doc, 6000)))
        self.assertEqual(gameplay.message(doc), 'In for its gameplay: "Scene 3" (8:20: the only way in)')
        self.assertEqual(gameplay.message(stream.make(None, [scene(1, 0, 100, 4)], choice([1]), 60)), '')


class GoodGameplayStream(unittest.TestCase):
    """The made-up stream: the third part was read with the second number."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for m in (mock.patch.object(morevideos, 'OUTPUT', self.tmp), mock.patch.object(autopilot, 'OUTPUT', self.tmp), mock.patch('editkaro.funfresh.tell', return_value=None)):
            m.start()
            self.addCleanup(m.stop)

    def stream(self, name='lanka', rate=True, **project):
        """S44 (building, without a word) is worth watching: strength 2, gameplay 4. S52 is a loud, dull fight."""
        p = make_stream(self.tmp / name, first=False, **project)
        if rate:
            parts, d = load_json(p / 'stream' / 'parts.json'), p / 'stream'
            n = 0
            for q in parts:
                q['gameplay'] = True
                doc = load_json(d / f"{q['name']}.json")
                for x in doc['scenes']:
                    n += 1
                    x['gameplay'] = 1 if x['kind'] == 'nothing' else 2
                    if n == 44:
                        x.update(kind='tense', strength=2, gameplay=4, what='You run over the ropes with the last stone while they burn behind you', why='one step more and you are in the sea',
                                 show=[['1:19:10', '1:19:34', 'the rope burns through behind your foot']], skip=[['1:19:00', '1:22:00', 'more stones']])
                save_json(d / f"{q['name']}.json", doc)
            save_json(d / 'parts.json', parts)
        return p

    def choose(self, p, take=True, **more):
        doc = json.loads(json.dumps(DATA['choice']))
        for x in doc['opening']:                            # (EK-052: a part of the opening says what is seen in it)
            x['seen'] = 'the bridge breaks in the middle'
        doc.update(more)
        if take:
            at = next(i for i, x in enumerate(doc['scenes']) if x['id'] == 'S47')
            doc['scenes'].insert(at, {'id': 'S44', 'why': 'you just make it', 'does': 'the third bridge nearly goes too', 'must': True})
        else:
            doc['left_out'].append({'id': 'S44', 'why': 'the storm says the same, and better'})
        save_json(p / 'stream' / 'choice.json', doc)
        return doc

    def flow(self, p, breaks=(), rather='same', also=()):
        """The answer of the one who reads both: breaks at S44 with these words, or not."""
        key = load_json(p / 'stream' / 'flow-key.json')
        of = {s: a for a, s in key['letters'].items()}
        at = lambda version, n: next(k for k, v in key['places'].items() if k.startswith(of[version]) and v == n)
        versions = {a: {'question': 'q', 'breaks': []} for a in key['letters']}
        for why, missing in breaks:
            versions[of['with']]['breaks'].append({'at': at('with', 44), 'why': why, 'missing': missing})
        for version, n, why, *missing in also:
            versions[of[version]]['breaks'].append({'at': at(version, n), 'why': why, **({'missing': missing[0]} if missing else {})})
        save_json(p / 'stream' / 'flow.json', {'versions': versions, 'rather': of.get(rather, rather), 'why': 'I always knew what you wanted'})

    def ticked(self, p):
        return [r['n'] for r in load_json(stream.path_of(p))['rows'] if r['take']]

    def test_the_better_number_counts_and_the_helpers_who_choose_see_it(self):
        p = self.stream()
        w = stream.Whole(p, quiet=True)
        rows, missing, wrong = stream.scenes(w)
        self.assertEqual((missing, wrong), ([], []))
        r = rows[43]
        self.assertEqual((r['strength'], r['by_words'], r['gameplay']), (4, 2, 4))
        self.assertEqual([x[:2] for x in r['skip']], [[4740.0, 4750.0], [4774.0, 4920.0]])      # the middle goes, the best seconds don't
        self.assertGreaterEqual(r['secs'], 24)
        self.assertEqual((rows[8]['strength'], rows[51]['strength']), (5, 2))                    # a joke keeps its number; the dull loud fight stays dull
        line = stream.scene_lines(w, rows)
        self.assertIn('GAMEPLAY 4 (without it: 2): the rope burns through behind your foot (1:19:10 to 1:19:34).', '\n'.join(line))
        self.assertIn('never a ticket', stream.choose_input(w, rows)[0].read_text(encoding='utf-8'))
        self.choose(p, take=False)
        quiet(stream.step, p)
        self.assertIn('GAMEPLAY 4', morevideos.more_input(w, rows)[0].read_text(encoding='utf-8'))
        text = morevideos.judge_input(w, rows)[0].read_text(encoding='utf-8')
        self.assertNotIn('GAMEPLAY', text)

    def test_a_stream_read_before_opens_as_before(self):
        p = self.stream(rate=False)
        self.choose(p, take=False)
        with mock.patch.object(gameplay, 'settings', lambda: OFF):
            quiet(stream.step, p)
            before = load_json(stream.path_of(p))
        stream.path_of(p).unlink()
        _, said = quiet(stream.step, p)
        after = load_json(stream.path_of(p))
        self.assertEqual({k: v for k, v in before.items() if k != 'made'}, {k: v for k, v in after.items() if k != 'made'})
        self.assertNotIn('gameplay', said.lower())

    def test_the_switch_and_a_walkthrough_give_the_inputs_of_before(self):
        def texts(p, off=False):
            (p / 'stream' / 'parts.json').unlink(missing_ok=True)
            flat = seconds(int(DATA['total']))
            with mock.patch.object(ss, 'scan', return_value=flat), mock.patch.object(stream, 'sheets', lambda w, a, b, stem: [f'{len(stream.sheet_times(w, a, b))}.jpg']), \
                    mock.patch.object(gameplay, 'settings', lambda: OFF if off else {**OFF, 'gaming_gameplay': True}):
                w = stream.Whole(p, quiet=True)
                stream.read_inputs(w)
            return [f.read_text(encoding='utf-8') for f in sorted((p / 'stream').glob('read-*.txt'))], load_json(p / 'stream' / 'parts.json')
        p = self.stream('lanka')
        on, parts = texts(p)
        self.assertIn('GAMEPLAY: give every scene its second number too', on[0])
        self.assertIn('he plays and says little', ''.join(on))
        self.assertTrue(all(q['gameplay'] for q in parts))
        off, parts = texts(p, off=True)
        self.assertFalse([t for t in off if 'GAMEPLAY' in t or 'says little' in t])
        self.assertFalse(any('gameplay' in q for q in parts))
        walk = make_stream(self.tmp / 'walk', first=False, stream_whole={'to': '10-15', 'kind': 'walkthrough'})
        self.assertEqual(texts(walk), texts(walk, off=True))
        rated = self.stream('again')                            # ... and what was rated already counts as before
        self.choose(rated, take=False)
        with mock.patch.object(gameplay, 'settings', lambda: OFF):
            rows = stream.scenes(stream.Whole(rated, quiet=True))[0]
        self.assertEqual((rows[43]['strength'], 'gameplay' in rows[43]), (2, False))

    def test_without_such_a_scene_nobody_is_asked(self):
        p = self.stream()
        self.choose(p, take=False)
        (_, doc), said = quiet(stream.step, p)
        self.assertNotIn('JOB: FLOW', said)
        self.assertFalse((p / 'stream' / 'flow-input.txt').exists())
        self.assertIn('Good gameplay that stays out: 44.', said)

    def test_he_reads_the_list_himself_when_he_wants_to(self):
        p = self.stream(autopilot=False)
        self.choose(p)
        got, said = quiet(stream.step, p)
        self.assertIsNotNone(got)
        self.assertNotIn('flow-input', said)

    def test_on_autopilot_somebody_who_knows_nothing_reads_the_story_first(self):
        p = self.stream()
        self.choose(p)
        got, said = quiet(stream.step, p)
        self.assertIsNone(got)
        self.assertIn('editkaro-video-judge', said)
        text = (p / 'stream' / 'flow-input.txt').read_text(encoding='utf-8')
        self.assertIn('VERSION A', text)
        self.assertIn('VERSION B', text)
        self.assertEqual(text.count('You run over the ropes'), 1)                               # one version has it, the other doesn't
        self.assertIn('To see: the rope burns through behind your foot.', text)
        for word in ('GAMEPLAY', 'gameplay', 'nearly goes too', 'without', 'S44'):              # nothing says what it is about, or why the scene is in
            self.assertNotIn(word, text)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as err:
            quiet(stream.approve, p)
        self.assertIn('nobody has read yet', err.getvalue() or 'nobody has read yet')
        self.flow(p)
        (_, doc), said = quiet(stream.step, p)
        self.assertIn(44, self.ticked(p))
        self.assertIn('the story flows with its gameplay', said)
        with mock.patch.object(gameplay, 'flow_input', side_effect=AssertionError('asked twice')):
            quiet(stream.step, p)
        dst, _ = quiet(stream.approve, p)
        pj = load_json(dst / 'project.json')['stream']
        self.assertEqual([x[2] for x in pj['show']], ['the rope burns through behind your foot'])
        self.assertAlmostEqual(pj['show'][0][1] - pj['show'][0][0], 24.0, 1)
        self.assertEqual([x['does'] for x in pj['scenes'] if x.get('does')], ['the third bridge nearly goes too'])
        said = [r['what'] for r in autopilot.rows(dst)]
        self.assertTrue([x for x in said if x.startswith('In for its gameplay: "You run over the ropes') and 'the third bridge nearly goes too' in x], said)

    def test_one_that_breaks_the_story_goes_out_with_its_reason(self):
        p = self.stream()
        self.choose(p)
        quiet(stream.step, p)
        self.flow(p, [('you run over ropes, and nobody said there are any', 'why there are ropes again')], 'without')
        (_, doc), said = quiet(stream.step, p)
        self.assertNotIn(44, self.ticked(p))
        self.assertIn('44 goes out, it breaks the story', said)
        self.assertIn('why there are ropes again', said)
        self.assertIn('it broke the story: you run over ropes', gameplay.message(doc))
        self.assertIn('stays out', '\n'.join(stream.owner_lines(doc, 6600)))
        self.assertEqual(set(self.ticked(p)) >= {43, 47, 50}, True)
        dst, _ = quiet(stream.approve, p)
        self.assertNotIn('show', load_json(dst / 'project.json')['stream'])

    def test_one_that_joins_two_others_stays(self):
        p = self.stream()
        self.choose(p)
        quiet(stream.step, p)
        self.flow(p, [('a long run', '')], 'same', also=[('without', 47, 'suddenly there is a storm and you stand somewhere else')])
        _, said = quiet(stream.step, p)
        self.assertIn(44, self.ticked(p))
        self.assertIn('NOTE 44 stays although', said)

    def test_what_else_it_stumbled_over_is_told_and_not_changed(self):
        p = self.stream()
        self.choose(p)
        quiet(stream.step, p)
        before = self.ticked(p)
        self.flow(p, also=[('with', 19, 'who is this soldier?')])
        _, said = quiet(stream.step, p)
        self.assertEqual(self.ticked(p), before)
        self.assertIn('also stumbled over 19', said)
        self.assertNotIn('not in the video before it', said)

    def test_what_is_missing_there_is_told_with_the_scenes_that_could_be_it(self):
        p = self.stream()
        self.choose(p)
        quiet(stream.step, p)
        before = self.ticked(p)
        left = [r['n'] for r in load_json(stream.path_of(p))['rows'] if not r['take'] and r['strength'] >= 2]
        n = next(n for n in before if n not in (44, before[0]) and any(max(x for x in before if x < n) < m < n for m in left))
        self.flow(p, also=[('with', n, 'suddenly he is hurt', 'the moment he is hit')])
        (_, doc), said = quiet(stream.step, p)
        self.assertEqual(self.ticked(p), before)
        self.assertIn('What was missing: the moment he is hit', said)
        near = [m for m in left if max(x for x in before if x < n) < m < n]
        self.assertIn(f"bring it in: python run.py stream lanka --take {near[0] if len(near) == 1 else '<its number>'}\n", said)
        for m in near[-3:]:
            self.assertIn(f'{m}. ', said[said.index('not in the video before it'):])
        self.assertEqual(doc['flow']['also'], {str(n): 'suddenly he is hurt'})

    def test_an_answer_that_contradicts_itself_goes_back(self):
        p = self.stream()
        self.choose(p)
        quiet(stream.step, p)
        self.flow(p, (), 'without')
        with self.assertRaises(SystemExit):
            quiet(stream.step, p)
        key = load_json(p / 'stream' / 'flow-key.json')
        self.assertIn('would rather watch', ' '.join(gameplay.check_flow(load_json(p / 'stream' / 'flow.json'), key, [44])))
        self.assertTrue(gameplay.check_flow({'versions': {}}, key, [44]))
        self.assertTrue(gameplay.check_flow({'versions': {'A': {'breaks': [{'at': 'B1', 'why': 'x'}]}, 'B': {'breaks': []}}, 'rather': 'same'}, key, [44]))


if __name__ == '__main__':
    unittest.main()
