"""EK-032 phase 1: a recording that is only his voice. A sound file starts a project like any video, nothing looks for a face, and
no second of the finished edit is without a picture: a picture stays longer, then another part of it, then a card with the date he
says, then a red card on the storyboard. Made-up lines, drawn pictures, a drawn tone for the voice: no model, no internet.

    python run.py test
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import voiceonly as vo  # noqa: E402

FPS = Fraction(30)
FFMPEG = bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))


def s(x):
    return int(round(x * 30))


def spans(*rows):
    return [{'a': s(a), 'b': s(b), 'still': kind == 'still', 'held': kind == 'page'} for a, b, kind in rows]


def covered(got, new, total):
    """Every frame once: no hole, nothing twice."""
    at = 0
    for a, b in sorted([(x['a'], x['b']) for x in got] + [(n['a'], n['b']) for n in new]):
        if a != at:
            return False
        at = b
    return at == s(total)


class EverySecondHasAPicture(unittest.TestCase):
    def close(self, rows, total, **k):
        got, new = vo.close(spans(*rows), s(total), FPS, **k)
        self.assertTrue(covered(got, new, total), (got, new))
        return got, new

    def test_a_picture_stays_until_the_next_one(self):
        got, new = self.close([(0, 4, 'still'), (6.5, 10, 'still')], 10)
        self.assertEqual(new, [])
        self.assertEqual(got[0]['b'], s(6.5))

    def test_nine_seconds_at_most_then_another_part_of_it(self):
        got, new = self.close([(0, 4, 'still'), (14, 20, 'still')], 20)
        self.assertEqual([n['how'] for n in new], ['detail'])
        self.assertEqual(new[0]['of'], 0)
        self.assertLessEqual(got[0]['b'] - got[0]['a'], s(9))
        self.assertLessEqual(new[0]['b'] - new[0]['a'], s(9))

    def test_a_long_hole_ends_red_and_never_empty(self):
        got, new = self.close([(0, 4, 'still'), (40, 44, 'still')], 44)
        self.assertEqual([n['how'] for n in new], ['detail', 'hole'])
        self.assertEqual(got[1]['a'], s(38))                 # the next one comes two seconds early, no more

    def test_a_date_he_says_becomes_a_card_before_a_red_one(self):
        got, new = self.close([(0, 4, 'still'), (40, 44, 'still')], 44, card=lambda a, b: '1498')
        self.assertEqual([n['how'] for n in new], ['detail', 'card', 'hole'])
        self.assertEqual(new[1]['text'], '1498')

    def test_the_start_the_end_and_a_video_without_any_picture(self):
        got, new = self.close([(3, 8, 'still')], 12)
        self.assertEqual((got[0]['a'], got[0]['b']), (0, s(8)))
        self.assertEqual([n['how'] for n in new], ['detail'])
        _, new = self.close([], 7)
        self.assertEqual([(n['how'], n['of']) for n in new], [('hole', None)])

    def test_a_film_scene_ends_when_it_ends(self):
        got, new = self.close([(0, 5, 'still'), (5, 9, 'video'), (9.5, 14, 'video'), (20, 24, 'video')], 24)
        self.assertEqual([n['how'] for n in new], ['held', 'detail'])     # half a second held, then its last picture, closer
        self.assertEqual(new[1]['of'], 2)
        _, new = self.close([(0, 5, 'video'), (5, 9, 'still'), (9, 14, 'video'), (20, 24, 'video')], 24)
        self.assertEqual([(n['how'], n['of']) for n in new], [('detail', 1)])                 # a painting near it: a part of that

    def test_a_page_stands_still_at_its_end(self):
        _, new = self.close([(0, 5, 'page'), (8, 12, 'video')], 12)
        self.assertEqual([(n['how'], n['a'], n['b']) for n in new], [('held', s(5), s(8))])

    def test_a_sketch_has_no_details(self):
        _, new = self.close([(0, 4, 'still'), (14, 20, 'still')], 20, details=False)
        self.assertEqual([n['how'] for n in new], ['hole'])

    def test_what_is_left_uncovered(self):
        self.assertEqual(vo.uncovered([(0, 4), (4.2, 8), (9, 10)], 12), [(8, 9), (10, 12)])
        self.assertEqual(vo.uncovered([], 5), [(0.0, 5)])


class ThePlan(unittest.TestCase):
    def timeline(self, total=30.0):
        return {'voice_only': True, 'fps': '30/1', 'width': 1920, 'height': 1080, 'duration': total, 'frames': s(total), 'markers': [],
                'media': {'m1': {'path': 'v.mov', 'kind': 'raw'}},
                'tracks': {'V1': [{'media': 'm1', 'src_in': 0.0, 'src_out': total, 'rec_f': 0, 'len_f': s(total), 'rec_in': 0.0,
                                   'rec_range': [0.0, total]}], 'V2': []}}

    def test_the_holes_say_which_words_have_no_picture(self):
        words = [{'w': w, 's': 16.0 + k, 'e': 16.5 + k, 'part': 0} for k, w in enumerate('Bharat ne khadau maangi'.split())]
        lines = [{'n': 7, 'i0': 0, 'i1': 3}]
        plan = {'items': [{'id': 'P01', 'type': 'broll', 'at': 0.4, 'dur': 5}, {'id': 'P02', 'type': 'broll', 'at': 24.0, 'dur': 6}]}
        with mock.patch('editkaro.broll.word_kept', lambda t, w: True), \
                mock.patch('editkaro.broll.word_span', lambda t, w: (w['s'], w['e'])):
            holes = vo.plan_holes(Path('.'), plan, self.timeline(), words, lines)
        self.assertEqual([(a, b) for a, b, _ in holes], [(9.0, 24.0)])
        self.assertIn('L7 "Bharat ne khadau maangi"', holes[0][2])

    def test_small_pictures_and_the_face_go(self):
        items = [{'id': 'P01', 'type': 'broll', 'layout': 'corner'}, {'id': 'K1', 'type': 'keep_face'}, {'id': 'G1', 'type': 'gif_slot'},
                 {'id': 'P02', 'type': 'broll'}]
        notes = vo.tidy_plan(items)
        self.assertEqual(items[0]['layout'], 'full')
        self.assertTrue(items[1]['dropped'] and items[2]['dropped'])
        self.assertNotIn('dropped', items[3])
        self.assertEqual(len(notes), 2)

    def test_a_clip_is_fetched_long_enough(self):
        want = [{'id': 'a', 't0': 0.5, 't1': 4.0, 'max': 5}, {'id': 'b', 't0': 7.0, 't1': 9.0, 'max': 5}]
        vo.stretch(want, 30.0)
        self.assertEqual([(w['t0'], w['t1']) for w in want], [(0.0, 7.0), (7.0, 16.0)])

    def test_the_card_says_only_what_he_says(self):
        self.assertEqual(vo.card_text([(3, 'woh 1498 mein aaye')]), '1498')
        self.assertIsNone(vo.card_text([(3, 'woh 18 din ka yuddh tha')]))
        self.assertEqual(vo.card_text([(3, 'us subah')], {3: ('when', 'Day 13')}), 'Day 13')

    def test_other_videos_are_left_alone(self):
        tl = {**self.timeline(), 'voice_only': False}
        before = json.dumps(tl, sort_keys=True)
        self.assertEqual(vo.fill(Path('.'), tl), [])
        self.assertEqual(json.dumps(tl, sort_keys=True), before)
        self.assertEqual((vo.planner_lines(tl), vo.polish_line(tl), vo.critic_line(tl), vo.critic_facts(tl), vo.page_note(tl),
                          vo.hole_events(tl), vo.last_picture(tl)), ([], None, None, [], '', [], None))
        self.assertFalse(vo.no_face(tl))
        self.assertTrue(vo.no_face({'gaming': {'webcam': None}}))

    def test_a_story_tellers_pause_stays(self):
        cfg = {'max_pause': 0.6, 'pad': 0.25}
        self.assertEqual(vo.settings_for({}, cfg), cfg)
        self.assertEqual(vo.settings_for({'voice_only': True}, cfg), {'max_pause': 1.2, 'pad': 0.5})

    def test_a_sound_file_is_refused_when_he_says_so(self):
        info = {'audio': [{'codec': 'mp3'}]}
        self.assertTrue(vo.is_voice(info))
        self.assertFalse(vo.is_voice({**info, 'width': 1920}))
        with mock.patch.object(vo, 'settings', lambda: {'voice_only': False}):
            self.assertFalse(vo.is_voice(info))


class TheMove(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.img = np.full((900, 1200, 3), 120, np.uint8)
        self.img[560:760:8, 760:1000] = 10                    # a busy part, right and low
        self.img[120:240:6, 180:380] = 240                    # a second one, left and high

    def test_the_busiest_parts(self):
        from editkaro import stillmove
        a, b = stillmove.busiest(self.img, 2)
        self.assertGreater(a[0], 0.5)
        self.assertGreater(a[1], 0.5)
        self.assertLess(b[0], 0.5)

    def test_never_outside_the_picture_and_never_standing_still(self):
        from editkaro import stillmove as sm
        for w, h, W, H in ((1200, 900, 1920, 1080), (900, 1400, 1920, 1080), (1200, 900, 1080, 1920), (900, 1400, 1080, 1920)):
            for detail in (None, (0.9, 0.1)):
                for inward in (True, False):
                    m = sm.path_of(w, h, W, H, 6.0, inward, (0.8, 0.7), detail)
                    closest = max(m['z'])
                    size = (W * closest * 1.2, H * closest * 1.4) if m['fill'] else (W * closest, H * closest)
                    first, last = (sm.window(m, e, size, (0, 0, *size), W, H, closest) for e in (0.0, 1.0))
                    for x, y, ww, wh in (first, last):
                        self.assertTrue(x >= 0 and y >= 0 and x + ww <= size[0] + 1e-6 and y + wh <= size[1] + 1e-6, (w, h, detail))
                    self.assertGreater(abs(first[2] - last[2]) / first[2], 0.1)
                    self.assertEqual(last[2] < first[2], inward)

    def test_shapes(self):
        from editkaro.stillmove import fills
        self.assertTrue(fills(1600, 1200, 1920, 1080))         # an old photo fills the frame
        self.assertFalse(fills(700, 1000, 1920, 1080))         # a tall painting is shown whole
        self.assertTrue(fills(700, 1000, 1080, 1920))          # ... but fills a vertical video


@unittest.skipUnless(FFMPEG, 'no ffmpeg')
class FromVoiceToExport(unittest.TestCase):
    LINES = [(0.6, 'Ye kahani Ayodhya se shuru hoti hai'), (4.0, 'Dasharath ke chaar bete the'), (7.0, 'Phir Ram van chale gaye'),
             (10.0, 'Unke saath Sita aur Lakshman bhi gaye'), (13.6, 'Aur Bharat ne khadau maang li thi'),
             (17.0, 'Chaudah saal tak wahi raaja rahi')]

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.d = Path(self.dir.name)
        self.enterContext(mock.patch.dict(os.environ, {'EDITKARO_CARD': 'off', 'EDITKARO_NO_RESOLVE_INSTALL': '1'}))
        self.voice = self.d / 'meri aawaz.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=f=190:d=22:sample_rate=44100', str(self.voice)],
                       check=True)

    def picture(self, name, w, h, colour):
        from PIL import Image, ImageDraw
        img = Image.new('RGB', (w, h), colour)
        d = ImageDraw.Draw(img)
        for k in range(12):
            d.ellipse([w * 0.6 + 9 * k, h * 0.3 + 7 * k, w * 0.6 + 9 * k + 40, h * 0.3 + 7 * k + 40], fill=(255 - 20 * k, 20 * k, 90))
        (self.pdir / 'mine').mkdir(exist_ok=True)
        img.save(self.pdir / 'mine' / name)

    def frame(self, tl, sec):
        """What the edit shows at a second: the clip on V2 that covers it, that very frame."""
        import cv2
        f = s(sec)
        it = next(v for v in tl['tracks']['V2'] if v['rec_f'] <= f < v['rec_f'] + v['len_f'])
        cap = cv2.VideoCapture(tl['media'][it['media']]['path'])
        cap.set(cv2.CAP_PROP_POS_FRAMES, f - it['rec_f'])
        ok, img = cap.read()
        cap.release()
        self.assertTrue(ok, (sec, it))
        return img

    def test_start_to_end(self):
        from editkaro import (bgblur, broll, critic, cut, export, firstboard, gestures, ingest, look, polish, qa, reader, storyboard,
                              takes)
        from editkaro.common import load_json, save_json
        from editkaro.transcribe import write_transcript
        self.enterContext(mock.patch.object(ingest, 'OUTPUT', self.d))
        self.enterContext(mock.patch.object(vo, 'SIZE', (640, 360)))
        pdir = self.pdir = ingest.ingest([str(self.voice)], 'kahani')
        project = load_json(pdir / 'project.json')
        self.assertEqual((project['voice_only'], project['genre'], project['width'], project['fps']), (True, 'documentary', 640, '30/1'))
        self.assertAlmostEqual(project['duration'], 22.0, delta=0.05)
        self.assertEqual(project['sources'][0]['name'], 'meri aawaz.wav')
        self.assertEqual(ingest.ingest([str(self.voice)], 'kahani'), pdir)          # the same file again: nothing is redone
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.voice), '-f', 's16le', '-'], capture_output=True).stdout
        kept = subprocess.run(['ffmpeg', '-v', 'error', '-i', project['sources'][0]['path'], '-map', '0:a', '-f', 's16le', '-'],
                              capture_output=True).stdout
        self.assertEqual(raw, kept)                                                 # his sound, sample for sample

        words = [{'w': w + ('.' if k == len(t.split()) - 1 else ''), 's': round(a + 0.4 * k, 3), 'e': round(a + 0.4 * k + 0.34, 3),
                  'p': 0.95, 'part': 0} for a, t in self.LINES for k, w in enumerate(t.split())]
        write_transcript(pdir, words, project)
        save_json(pdir / 'sounds.json', {'v': 1, 'model': True, 'clap': [], 'cough': [], 'laughter': [], 'noise': [], 'music': []})
        save_json(pdir / 'cut.json', {'decisions': []})
        save_json(pdir / 'takes.json', {'v': takes.TAKES_V, 'groups': []})
        with mock.patch.object(sys, 'argv', ['cut', str(pdir)]), mock.patch('editkaro.cut.project_dir', lambda *_: pdir):
            cut.main()
        tl = load_json(pdir / 'timeline.json')
        self.assertTrue(tl['voice_only'])
        self.assertIsNone(export.v1_pieces(tl)[-1]['zoom'])                          # nothing zooms a dark picture

        no_face = mock.patch('editkaro.vision.faces', side_effect=AssertionError('looked for a face'))
        self.enterContext(no_face)
        reader.make(pdir, quiet=True)
        text = (pdir / 'read' / 'read-input.txt').read_text(encoding='utf-8')
        self.assertIn('VOICE ONLY', text)
        self.assertIn('SHEETS: none', text)
        broll.plan_input(pdir, quiet=True)
        text = (pdir / 'broll' / 'plan-input.txt').read_text(encoding='utf-8')
        self.assertIn('Every second has a picture', text)
        self.assertNotIn('clean seconds of his face', text)

        self.picture('raja.png', 900, 600, (150, 90, 40))
        self.picture('van.png', 500, 800, (40, 110, 60))
        an = {'type': 'broll', 'subject': {'type': 'art'}, 'look_for': 'x', 'dur': 3.0, 'dur_range': [2, 5]}
        save_json(pdir / 'plan.json', {'items': [
            {'id': 'P01', 'anchor': {'line': 'L1', 'say': 'Ye kahani'}, 'what': 'Dasharath in his hall', 'mine': 'raja.png', **an},
            {'id': 'P02', 'anchor': {'line': 'L2', 'say': 'chaar bete'}, 'what': 'The forest', 'mine': 'van.png', 'layout': 'corner', **an},
            {'id': 'K1', 'type': 'keep_face', 'anchor': {'line': 'L3', 'say': 'Ram'}, 'dur': 2}]})
        _, problems = broll.check_plan(pdir, quiet=True)
        self.assertEqual(problems, [])
        tl = firstboard.sketch(pdir, quiet=True)
        self.assertEqual(vo.open_frames(tl), [])
        self.assertTrue(tl['holes'])                                                 # the plan is too short: a red card
        save_json(pdir / 'polish.json', {'brand': {'logo': False, 'outro': False}, 'hold_end': {'s': 0.5}})
        polish.build(pdir, quiet=True)
        beats = storyboard.build(pdir, quiet=True, first=True)
        red = next(b for b in beats if 'hole-1' in b['ids'])
        self.assertIn('NO PICTURE HERE', ' '.join(red['what']))
        page = (pdir / 'storyboard' / 'pre-broll-storyboard.html').read_text(encoding='utf-8')
        self.assertIn('Red cards', page)
        self.assertIn(f'data-src="{red["n"]}"', page)                                # a box to paste a link or a file

        for name, what in (('assets.save_index', lambda *_: None), ('assets.index', lambda: {'assets': {}}),
                           ('broll.backup_library', lambda *_: None)):                # (his library is never opened)
            self.enterContext(mock.patch('editkaro.' + name, what))
        broll.place(pdir, quiet=True)
        save_json(pdir / 'polish.json', {**load_json(pdir / 'polish.json'), 'look_first': [{'anchor': {'line': 'L2', 'say': 'chaar bete'}, 'why': 'a joke about a religion'}]})
        polish.build(pdir, quiet=True)
        tl = load_json(pdir / 'timeline.json')
        self.assertEqual(vo.open_frames(tl), [])
        self.assertEqual([r['why'] for r in tl['look_first']], ['a joke about a religion'])       # EK-041
        self.assertEqual({v.get('fill') for v in tl['tracks']['V2']}, {None, 'detail', 'hole'} if tl['holes'] else {None, 'detail'})
        self.assertEqual(tl['zooms'], [])
        import numpy as np
        for k in range(int(tl['duration'])):
            self.assertGreater(np.percentile(self.frame(tl, k + 0.5), 99), 60, f'black at {k} s')
        a, b = self.frame(tl, 0.2), self.frame(tl, 2.4)
        self.assertGreater(float(np.abs(a.astype(int) - b.astype(int)).mean()), 0.2)  # the photo moves
        held = tl['media']['hold']['path']
        import cv2
        ok, img = cv2.VideoCapture(held).read()
        self.assertGreater(np.percentile(img, 99), 60)                               # the freeze at the end: the last picture
        storyboard.build(pdir, quiet=True)
        self.assertIn('LOOK AT THIS BEFORE YOU UPLOAD', (pdir / 'storyboard' / 'storyboard.txt').read_text(encoding='utf-8'))
        self.assertEqual(storyboard.status(pdir, tl), 'waiting')
        critic.make(pdir, quiet=True)                                                # none of these looks for a face
        said = (pdir / 'critic' / 'r1' / 'critic-input.txt').read_text(encoding='utf-8')
        self.assertIn('VOICE ONLY', said)
        self.assertNotIn('HIS FACE ON SCREEN', said)
        self.assertFalse(bgblur.question_due(pdir, tl))
        self.assertFalse(bgblur.wanted(pdir))
        self.assertIsNone(gestures.ensure(pdir, quiet=True))
        self.assertFalse(look.wanted(pdir))
        with mock.patch.object(export, 'resolve_voices', lambda *a, **k: {}):         # (a tone is no voice to clean)
            export.export(pdir, originals=True, quiet=True)
        fail, check, ok = [], [], []
        qa.broll_checks(pdir, load_json(pdir / 'timeline.json'), 1 / 30, fail, check, ok)
        self.assertEqual(fail, [])
        self.assertTrue(any('seconds has a picture' in x for x in ok), ok)
        edit = load_json(pdir / 'resolve' / 'edit.json')
        self.assertTrue(any(c.get('path', '').endswith('.mp4') or 'moving' in str(c) for c in edit['clips']))


if __name__ == '__main__':
    unittest.main()
