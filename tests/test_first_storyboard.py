"""2.1.0 tests: the storyboard before B-roll, before any search (the owner, 2026-12-14: "storyboard is kind of your
whole plan ... with all the purple screen where you are going to use b-roll"): the purple sketch, every line he says,
the cold open and the TV beep, the video's name, his answers from the page (a box per beat, one Submit, safe), the
search waiting for his yes, what came out different on the final storyboard, his asks kept for learning, and the pile
of photos ("one photo come, second photo come with more zoom but on tilted angle ... until it
will cover the whole screen"). No speech model, no internet: a made-up project and small made-up pictures.

    python run.py test
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import broll, firstboard, fit, learn  # noqa: E402
from editkaro import storyboard as sb  # noqa: E402
from tests.test_storyboard import project  # noqa: E402

FACE = (0.5, 0.42)


def item(iid, line, say, what, dur=4.0, **more):
    return {'id': iid, 'type': 'broll', 'anchor': {'line': line, 'say': say}, 'what': what, 'dur': dur,
            'dur_range': [dur - 1, dur + 1], 'subject': {'type': 'person'}, 'look_for': [what], 'priority': 2, **more}


def planned(d, ring_style=None):
    """The made-up project with a B-roll plan: a clip at line 2, a picture beside him at line 4, a GIF at line 6, his
    face kept at line 8, and four photos at line 10 (a ring, or ring_style)."""
    pdir, words, tl = project(d)
    (pdir / 'broll').mkdir()
    ring = [item(f'P{10 + k}', 'L10', 'Line number 10', f'actress {k + 1} smiling', dur=2.0 if k == 3 else 0.3,
                 layout='ring', ring='R1', lag=0.3 * k, **({'ring_style': ring_style} if ring_style else {}),
                 **({} if k == 3 else {'dur_range': [0.2, 0.5]})) for k in range(4)]   # short steps, the last one long
    plan = {'version': 1, 'items': [
        item('P1', 'L2', 'Line number 2', 'Hanuman leaps across the sea', dur=5.0),
        item('P2', 'L4', 'Line number 4', 'a poster of Ramayan (1987)', layout='side', asked=True),
        {'id': 'G1', 'type': 'gif_slot', 'anchor': {'line': 'L6', 'say': 'Line number 6'}, 'emotion': 'laughing',
         'describe': 'a big laugh', 'dur': 2.0},
        {'id': 'K1', 'type': 'keep_face', 'anchor': {'line': 'L8', 'say': 'Line number 8'}, 'what': 'the punchline',
         'dur': 3.0}] + ring}
    (pdir / 'plan.json').write_text(json.dumps(plan))
    (pdir / 'brief.json').write_text(json.dumps({'understood': 'A fun review.', 'effects': [
        {'line': 'L12', 'what': 'hearts from your hands', 'why': 'you make a heart'}]}))
    return pdir, words, tl


class PhotoPile(unittest.TestCase):
    def test_the_photos_grow_tilt_and_cover_the_screen_at_the_end(self):
        W, H = 3840, 2160
        for n in (1, 3, 5, 8, 10, 14):
            bs = broll.ring_boxes(n, W, H, 'pile')
            self.assertEqual(len(bs), n)
            self.assertTrue(all(b['pile'] for b in bs))
            self.assertEqual(broll._pile_mask(bs, W / H), 1.0, f'{n} photos leave the screen open')
            self.assertEqual([b['h'] for b in bs], sorted(b['h'] for b in bs))   # each one a little bigger
        bs = broll.pile_boxes(10, W, H)
        tilts = [b['angle'] for b in bs]
        self.assertTrue(all(tilts) and all(a * b < 0 for a, b in zip(tilts[:5], tilts[1:5])))   # left, right, in turn
        self.assertLessEqual(abs(tilts[-1]), broll.PILE_LAST_TILT)
        self.assertTrue(abs(bs[-1]['cx'] - FACE[0]) < 1e-6 and abs(bs[-1]['cy'] - FACE[1]) < 1e-6)   # the last: his face

        def on_face(b):
            from PIL import Image, ImageDraw
            m = Image.new('L', (192, 108), 0)
            ImageDraw.Draw(m).polygon(broll.pile_corners(b, 192, 108), fill=255)
            return m.getpixel((int(FACE[0] * 192), int(FACE[1] * 108))) > 0
        self.assertFalse(any(on_face(b) for b in bs[:5]))                  # the first ones: around him, not on him
        self.assertTrue(on_face(bs[-1]))
        self.assertNotIn('pile', broll.ring_boxes(10, W, H)[0])            # the ring as before

    def test_the_last_picture_is_all_photos_and_the_first_shows_his_face(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            W, H = 642, 362
            boxes = broll.ring_boxes(8, W, H, 'pile')
            media, v2 = {}, []
            for k in range(8):
                p = Path(d) / f'p{k}.jpg'
                Image.new('RGB', (300, 400), (30 * k, 200, 90)).save(p)
                media[f'a{k}'] = {'path': str(p), 'kind': 'still'}
                v2.append({'media': f'a{k}', 'src_in': 0.0, 'src_out': 0.2, 'rec_f': 10 + 5 * k, 'len_f': 5,
                           'layout': 'ring', 'ring': 'R1', 'ring_style': 'pile', 'box': boxes[k], 'plan': f'P{k}'})
            t = {'fps': '25/1', 'width': W, 'height': H, 'frames': 100, 'media': media, 'tracks': {'V2': v2},
                 'markers': []}
            got, n = fit.with_rings(t, Path(d) / 'rings')
            self.assertEqual(n, 1)
            alpha = [np.asarray(Image.open(got['media'][it['media']]['path']))[:, :, 3] for it in got['tracks']['V2']]
            self.assertEqual(int(alpha[-1].min()), 255)                    # the whole screen, photos
            self.assertEqual(int(alpha[0][int(H * FACE[1]), int(W * FACE[0])]), 0)   # his face seen at first
            first = np.asarray(Image.open(got['media'][got['tracks']['V2'][0]['media']]['path']))
            ys, xs = np.nonzero(first[:, :, 3] > 200)
            corner = first[ys.min(), xs[ys == ys.min()].min()]
            self.assertGreater(int(corner[:3].min()), 200)                 # a printed photo: a white border

    def test_the_cards_speak_to_the_creator(self):
        """EK-020: the purple cards are read by the creator himself, and said "The owner's favourite Hanuman edit": the
        planner is told to write "Your ...", and the plan's check names a card that doesn't."""
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            pdir, _, _ = planned(d)
            plan = json.loads((pdir / 'plan.json').read_text())
            shown = [it for it in plan['items'] if it.get('what')]
            shown[0]['what'] = "The owner's favourite Hanuman edit"
            (pdir / 'plan.json').write_text(json.dumps(plan))
            with mock.patch('builtins.print') as said:
                _, problems = broll.check_plan(pdir)
            notes = [str(c.args[0]) for c in said.call_args_list if 'Your ...' in str(c.args[0])]
            self.assertEqual((problems, len(notes)), ([], 1))
            self.assertIn(shown[0]['id'], notes[0])
            shown[0]['what'] = 'Your favourite Hanuman edit'
            (pdir / 'plan.json').write_text(json.dumps(plan))
            with mock.patch('builtins.print') as said:
                broll.check_plan(pdir)
            self.assertFalse(any('Your ...' in str(c.args[0]) for c in said.call_args_list))
        agent = (ROOT / '.claude' / 'agents' / 'editkaro-broll-planner.md').read_text(encoding='utf-8')
        self.assertIn('"Your ..."', agent)

    def test_the_plan_takes_a_pile_and_the_words_say_so(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, _, _ = planned(d, ring_style='pile')
            plan, problems = broll.check_plan(pdir, quiet=True)
            self.assertEqual(problems, [])
            bad = json.loads((pdir / 'plan.json').read_text())
            bad['items'][-1]['ring_style'] = 'heap'
            (pdir / 'plan.json').write_text(json.dumps(bad))
            self.assertTrue(any('ring_style' in p for p in broll.check_plan(pdir, quiet=True)[1]))
        text, style = firstboard.say_ring([{'id': 'P1', 'what': 'a', 'ring_style': 'pile'}, {'id': 'P2', 'what': 'b'}])
        self.assertEqual(style, 'pile')
        self.assertIn('until they cover the whole screen', text)


class FirstStoryboard(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.pdir, _, self.tl = planned(self.d.name, ring_style='pile')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x2060c0:s=640x360:r=25:d=60',
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(Path(self.d.name) / 'raw.mp4')], check=True)
        on = mock.patch('editkaro.firstboard.settings', return_value={'first_storyboard': True})
        on.start()
        self.addCleanup(on.stop)

    def sketched(self):
        with mock.patch('builtins.print'):
            return firstboard.sketch(self.pdir)

    def build(self):
        with mock.patch('builtins.print'), mock.patch('editkaro.bgblur.attach', return_value=None):
            return sb.build(self.pdir, first=True)

    def test_the_sketch_lays_every_planned_picture_out_as_a_purple_card(self):
        tl = self.sketched()
        v2 = {it['plan']: it for it in tl['tracks']['V2']}
        self.assertEqual(sorted(v2), ['P1', 'P10', 'P11', 'P12', 'P13', 'P2'])
        self.assertTrue(all(it['sketch'] for it in v2.values()) and firstboard.has_sketch(tl))
        self.assertEqual(v2['P2']['layout'], 'side')
        self.assertTrue(all(v2[f'P1{k}']['ring_style'] == 'pile' and v2[f'P1{k}']['box']['pile'] for k in range(4)))
        self.assertTrue(all(Path(tl['media'][it['media']]['path']).exists() for it in v2.values()))
        self.assertEqual([m['id'] for m in tl['markers'] if m['color'] == 'blue'], ['G1'])
        self.assertTrue(tl['broll']['sketch'])
        self.assertTrue(json.loads((self.pdir / 'timeline.json').read_text())['broll']['sketch'])   # saved

    def test_the_beats_say_the_whole_plan_and_every_line_said(self):
        tl = self.sketched()
        bs = sb.beats(self.pdir, tl)
        said = ' | '.join(w for b in bs for w in b['what'])
        self.assertIn('To find: Hanuman leaps across the sea (full screen, 5.0 s; P1)', said)
        self.assertIn('To find: a poster of Ramayan (1987) (in a box beside you', said)
        self.assertIn('To find: 4 photos, piling up, tilted, until they cover the whole screen', said)
        self.assertIn('I choose who, unless you name them', said)
        self.assertIn('GIF slot G1', said)
        pile = next(b for b in bs if 'P10' in b['ids'])
        self.assertTrue({'P10', 'P11', 'P12', 'P13'} <= set(pile['ids']))
        lines = [ln for b in bs for ln, _ in b['script']]
        self.assertEqual(sorted(set(lines), key=lambda x: int(x[1:])), [f'L{k}' for k in range(1, 13)])   # all of them
        first = next(b for b in bs if b['script'])
        self.assertEqual(first['script'][0], ('L1', 'Line number 1 says something worth hearing.'))

    def test_the_page_has_his_words_a_box_per_beat_and_the_videos_name(self):
        from PIL import Image
        self.sketched()
        with mock.patch('builtins.print'):
            sb.set_name(self.pdir, 'Ramayana review')
        bs = self.build()
        d = self.pdir / 'storyboard'
        page = (d / 'pre-broll-storyboard.html').read_text(encoding='utf-8')
        self.assertIn('<title>Ramayana review: storyboard before B-roll</title>', page)
        self.assertEqual(page.count('<textarea data-n='), len(bs))
        self.assertIn('Line number 7 says something worth hearing', page)
        self.assertIn('Name them here', page)                                # the pile: who, if he wants
        self.assertIn('Looks good, go ahead', page)
        self.assertIn('Send my changes', page)
        self.assertIn('<meta name="ek" content="">', page)                    # no key in the file itself
        self.assertTrue((d / 'pre-broll-storyboard.txt').read_text(encoding='utf-8').startswith(
            'Ramayana review: storyboard before B-roll'))
        made = json.loads((d / 'first.json').read_text(encoding='utf-8'))
        self.assertEqual(made['name'], 'Ramayana review')
        n = next(b['n'] for b in bs if 'P1' in b['ids'])
        r, g, b = Image.open(d / 'first' / f'B{n:03d}.jpg').convert('RGB').getpixel((320, 30))
        self.assertTrue(r < 110 and b > 120 and g < 60, (r, g, b))           # the purple card over him
        self.assertEqual(sb.video_name(self.pdir.parent / 'fresh-test'), 'Fresh Test')

    def test_a_piles_beat_shows_every_photo_landed_so_far(self):
        import numpy as np
        from PIL import Image
        bs = (self.sketched(), self.build())[1]
        n = next(b['n'] for b in bs if 'P10' in b['ids'])
        px = np.asarray(Image.open(self.pdir / 'storyboard' / 'first' / f'B{n:03d}.jpg').convert('RGB')).astype(int)
        him = (abs(px[:, :, 0] - 32) < 25) & (abs(px[:, :, 1] - 96) < 25) & (abs(px[:, :, 2] - 192) < 25)
        self.assertLess(him.mean(), 0.02)                                    # the whole screen is photos by then

    def test_the_hook_shows_its_own_ring_with_his_face_seen(self):
        import numpy as np
        from PIL import Image
        plan = json.loads((self.pdir / 'plan.json').read_text())
        for it in plan['items']:
            if it.get('layout') == 'ring':
                it['ring_style_cold_open'] = 'edge'                   # "in the hook my face is important too"
        (self.pdir / 'plan.json').write_text(json.dumps(plan))
        tl = self.sketched()
        self.assertTrue(all(v.get('box_cold_open') and not v['box_cold_open'].get('pile')
                            for v in tl['tracks']['V2'] if v.get('ring')))
        tl['cold_open'] = {'lines': ['L10', 'L11'], 't0': 45.0, 't1': 55.0, 'say': 'Line number 10 says'}
        (self.pdir / 'timeline.json').write_text(json.dumps(tl))
        bs = self.build()
        self.assertGreater(bs[0]['still_t'], 45.6)                        # when the ring's last photo is on

        def him(n):
            px = np.asarray(Image.open(self.pdir / 'storyboard' / 'first' / f'B{n:03d}.jpg').convert('RGB')).astype(int)
            return ((abs(px[:, :, 0] - 32) < 25) & (abs(px[:, :, 1] - 96) < 25) & (abs(px[:, :, 2] - 192) < 25)).mean()
        self.assertGreater(him(1), 0.3)                                    # the hook: photos at the edges, him seen
        self.assertLess(him(next(b['n'] for b in bs if 'P10' in b['ids'])), 0.02)   # in its place: the pile

    def test_the_cold_open_and_the_tv_beep_are_beats_of_their_own(self):
        from PIL import Image
        tl = self.sketched()
        tl['cold_open'] = {'lines': ['L5', 'L6'], 't0': 20.0, 't1': 30.0, 'say': 'Line number 5 says',
                           'break': {'path': 'tv.mp4', 'duration': 1.0, 'yours': False}}
        (self.pdir / 'timeline.json').write_text(json.dumps(tl))
        bs = self.build()
        self.assertEqual([b['ids'][0] for b in bs[:3]], ['cold_open', 'tv_break', 'opening'])
        self.assertEqual([ln for ln, _ in bs[0]['script']], ['L5', 'L6'])
        self.assertEqual(bs[1]['script'], [])
        self.assertIn('colour bars with a beep', bs[1]['what'][0])
        r, g, b = Image.open(self.pdir / 'storyboard' / 'first' / 'B002.jpg').convert('RGB').getpixel((10, 10))
        self.assertTrue(r > 150 and g > 150 and b > 150, (r, g, b))          # the first bar: grey-white

    def test_a_sketch_never_reaches_resolve_or_a_video(self):
        from editkaro import render
        self.sketched()
        with self.assertRaises(SystemExit), mock.patch('sys.stderr'):
            sb.build(self.pdir)                                              # the final storyboard: not yet
        with self.assertRaises(SystemExit) as e, mock.patch('sys.stderr'):
            render.render(self.pdir, anyway=True)
        self.assertIn('sketch', str(e.exception.code or '') + ' sketch')
        for what in ('export', 'resolve', 'critic'):
            with self.assertRaises(SystemExit), mock.patch('sys.stderr'):
                firstboard.refuse_sketch(json.loads((self.pdir / 'timeline.json').read_text()), self.pdir, what)

    def test_the_search_waits_for_his_yes(self):
        st = firstboard.status
        self.assertIsNone(firstboard.gate(self.pdir))                        # no approved plan: an "add B-roll" alone
        with mock.patch('editkaro.brief.approved', return_value={'approved': 'x'}):
            self.assertEqual(st(self.pdir), 'none')
            self.assertIn('broll p --sketch', firstboard.gate(self.pdir))
            self.sketched()
            self.build()
            self.assertEqual(st(self.pdir), 'waiting')
            self.assertIn('--first --approve', firstboard.gate(self.pdir))
            with mock.patch('builtins.print'):
                firstboard.approve(self.pdir, 'go ahead')
            self.assertEqual(st(self.pdir), 'approved')
            self.assertIsNone(firstboard.gate(self.pdir))
            ap = json.loads((self.pdir / 'storyboard' / 'first-approved.json').read_text())
            self.assertTrue(any('P1' in b['ids'] for b in ap['beats']))
            with mock.patch('editkaro.firstboard.settings', return_value={'first_storyboard': False}):
                (self.pdir / 'storyboard' / 'first-approved.json').unlink()
                self.assertIsNone(firstboard.gate(self.pdir))

    def test_a_changed_plan_needs_a_new_first_storyboard_before_the_yes(self):
        self.sketched()
        self.build()
        plan = json.loads((self.pdir / 'plan.json').read_text())
        plan['items'][1]['layout'] = 'full'                                   # "Beat 3: full screen"
        (self.pdir / 'plan.json').write_text(json.dumps(plan))
        self.sketched()
        self.assertEqual(firstboard.status(self.pdir), 'changed')
        with self.assertRaises(SystemExit), mock.patch('sys.stderr'):
            firstboard.approve(self.pdir)

    def test_the_last_storyboard_names_what_came_out_different(self):
        self.sketched()
        self.build()
        with mock.patch('builtins.print'):
            firstboard.approve(self.pdir, 'go ahead')
        tl = json.loads(json.dumps(self.tl))
        tl['media']['a1'] = {'path': str(Path(self.d.name) / 'raw.mp4'), 'kind': 'asset'}
        tl['tracks']['V2'] = [{'media': 'a1', 'plan': 'P2', 'rec_f': 500, 'len_f': 100, 'label': 'P2 a poster',
                               'src_in': 0.0, 'src_out': 4.0},
                              {'media': 'a1', 'plan': 'P31', 'rec_f': 1000, 'len_f': 50, 'label': 'P31 the critic asked',
                               'src_in': 0.0, 'src_out': 2.0}]
        tl['markers'] = [{'by': 'broll', 'color': 'purple', 'id': 'P1', 'frame': 250, 'at': 10.0, 'what': 'x'}]
        diff = firstboard.differences(self.pdir, tl)
        texts = ' | '.join(x for _, x in diff)
        self.assertIn('P1 (Hanuman leaps across the sea): no good clip found yet', texts)
        self.assertIn('P10 (actress 1 smiling): left out', texts)
        self.assertIn('P31: new since the first storyboard', texts)
        self.assertNotIn('P2 (', texts)                                       # placed as planned: not named
        (self.pdir / 'timeline.json').write_text(json.dumps(tl))
        with mock.patch('builtins.print'), mock.patch('editkaro.storyboard.settings', return_value={}), \
                mock.patch('editkaro.bgblur.attach', return_value=None):
            sb.build(self.pdir)
        page = (self.pdir / 'storyboard' / 'storyboard.html').read_text(encoding='utf-8')
        self.assertIn('Different from the storyboard before B-roll', page)
        self.assertIn('<title>P: final storyboard (with B-roll)</title>', page)
        self.assertIn('DIFFERENT from the storyboard before B-roll: Beat',
                      (self.pdir / 'storyboard' / 'storyboard.txt').read_text(encoding='utf-8'))

    def test_the_search_command_stops_before_the_yes(self):
        with mock.patch('editkaro.brief.approved', return_value={'approved': 'x'}), \
                mock.patch('sys.argv', ['broll', str(self.pdir)]), \
                mock.patch('editkaro.broll.search_all') as search, mock.patch('sys.stderr'):
            with self.assertRaises(SystemExit):
                broll.main()
            search.assert_not_called()
            with mock.patch('sys.argv', ['broll', str(self.pdir), '--sketch']), mock.patch('builtins.print'):
                broll.main()                                                 # the sketch is never stopped
            search.assert_not_called()
            with mock.patch('sys.argv', ['broll', str(self.pdir), '--anyway']):
                broll.main()
            search.assert_called_once()


class AnswersFromThePage(unittest.TestCase):
    """His answers on the page: only this computer, only with the key, only the page's own; nothing else served."""

    def setUp(self):
        import threading
        from http.server import ThreadingHTTPServer
        from editkaro import boardserver
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.pdir, _, _ = planned(self.d.name, ring_style='pile')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x2060c0:s=640x360:r=25:d=60',
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(Path(self.d.name) / 'raw.mp4')], check=True)
        with mock.patch('builtins.print'), mock.patch('editkaro.bgblur.attach', return_value=None):
            firstboard.sketch(self.pdir)
            self.bs = sb.build(self.pdir, first=True)
        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), None)
        self.board = boardserver.Board(self.pdir, True, port=self.httpd.server_address[1])
        self.httpd.RequestHandlerClass = boardserver.handler(self.board)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.port, self.key = self.board.port, self.board.key

    def ask(self, method, path, body=None, host=None, cookie=True, key=True, origin=True, length=None):
        import http.client
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        h = {'Host': host or f'127.0.0.1:{self.port}'}
        if cookie:
            h['Cookie'] = f'ekboard={self.key}'
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            h.update({'Content-Type': 'application/json', 'Content-Length': str(length or len(data))})
            if key:
                h['x-editkaro'] = self.key if key is True else key
            if origin:
                h['Origin'] = origin if isinstance(origin, str) else f'http://127.0.0.1:{self.port}'
        else:
            data = None
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        out = (r.status, r.getheader('Content-Type'), r.getheader('Set-Cookie'), r.read())
        c.close()
        return out

    def test_the_page_opens_only_with_the_key(self):
        self.assertEqual(self.ask('GET', '/', cookie=False)[0], 403)
        self.assertEqual(self.ask('GET', '/?k=wrong', cookie=False)[0], 403)
        code, _, cookie, _ = self.ask('GET', f'/?k={self.key}', cookie=False)
        self.assertEqual(code, 303)
        self.assertIn('HttpOnly', cookie)
        self.assertIn('SameSite=Strict', cookie)
        code, kind, _, body = self.ask('GET', '/')
        self.assertEqual(code, 200)
        self.assertIn(f'<meta name="ek" content="{self.key}">', body.decode('utf-8'))
        self.assertEqual(self.ask('GET', '/', host='evil.example:80')[0], 403)          # another name for this computer
        self.assertEqual(self.ask('GET', '/first/B001.jpg')[1], 'image/jpeg')
        (self.board.page.parent / 'W01.m4a').write_bytes(b'x')                          # (EK-033: only the page of `unclear` plays sounds)
        for path in ('/first.json', '/../timeline.json', '/first/../first.json', '/stills/B001.jpg', '/first/x.jpg', '/W01.m4a'):
            self.assertEqual(self.ask('GET', path)[0], 404, path)

    def test_his_answers_are_saved_with_what_each_beat_was(self):
        n = next(b['n'] for b in self.bs if 'P10' in b['ids'])
        self.assertEqual(self.ask('POST', '/submit', {'replies': [{'n': n, 'reply': 'x'}]}, key=False)[0], 403)
        self.assertEqual(self.ask('POST', '/submit', {'replies': [{'n': n, 'reply': 'x'}]}, key='nope')[0], 403)
        self.assertEqual(self.ask('POST', '/submit', {'replies': [{'n': n, 'reply': 'x'}]},
                                  origin='http://evil.example')[0], 403)
        self.assertEqual(self.ask('POST', '/submit', {'replies': [{'n': n, 'reply': 'x'}]}, cookie=False)[0], 403)
        self.assertEqual(self.ask('POST', '/submit', {'replies': [{'n': 999, 'reply': 'x'}]})[0], 400)
        self.assertEqual(self.ask('POST', '/submit', {'replies': 'all good'})[0], 400)
        self.assertEqual(self.ask('POST', '/submit', b'{}', length=2_000_000)[0], 413)
        self.assertFalse(self.board.sent.is_set())
        self.assertEqual(self.ask('POST', '/draft', {'general': 'half typed', 'replies': [{'n': n, 'reply': 'Kat'}]})[0], 200)
        self.assertIn('half typed', self.ask('GET', '/')[3].decode('utf-8'))                # a closed tab loses nothing
        ok = self.ask('POST', '/submit', {'approve': False, 'general': 'fewer sounds',
                                          'replies': [{'n': n, 'reply': 'Use Sita and Mandodari photos'},
                                                      {'n': 1, 'reply': '   '}]})
        self.assertEqual(ok[0], 200)
        self.assertTrue(self.board.sent.wait(5))                                            # (set just after the answer)
        got = json.loads((self.pdir / 'storyboard' / 'first-replies.json').read_text(encoding='utf-8'))
        self.assertEqual(got['page'], 'first')
        self.assertEqual(len(got['replies']), 1)                                            # the empty one left out
        self.assertEqual(got['replies'][0]['line'], 'L10')
        self.assertIn('P10', got['replies'][0]['ids'])
        self.assertFalse((self.pdir / 'storyboard' / 'first-replies-draft.json').exists())
        self.assertEqual(len((self.pdir / 'storyboard' / 'answers-history.jsonl').read_text(encoding='utf-8')
                             .splitlines()), 1)
        text = firstboard.replies_text(self.pdir)
        self.assertIn('ALL: fewer sounds', text)
        self.assertIn(f'Beat {n} ', text)
        self.assertIn('Use Sita and Mandodari photos', text)

    def test_no_answer_closes_the_page_after_the_wait(self):
        from editkaro import boardserver
        with mock.patch('builtins.print') as say:
            self.assertIsNone(boardserver.serve(self.pdir, first=True, open_browser=False, wait=0.3))
        self.assertIn('no answer', ' '.join(str(c.args[0]) for c in say.call_args_list))


class HisAsksKeptForLearning(unittest.TestCase):
    def test_an_ask_is_kept_with_the_line_it_was_about(self):
        from editkaro import studio
        with tempfile.TemporaryDirectory() as d:
            pdir, _, tl = planned(d)
            (pdir / 'storyboard').mkdir()
            (pdir / 'storyboard' / 'first.json').write_text(json.dumps(
                {'beats': [{'n': 4, 't': 15.0, 'line': 'L4', 'words': 'Line number 4 says', 'ids': ['P2']}]}))
            with mock.patch('builtins.print'):
                learn.asked(pdir, 'keep my face here, no picture', 'Beat 4', 'first storyboard')
                learn.asked(pdir, 'the song louder at the end', 'L12', 'after resolve')
                learn.asked(pdir, 'no zoom there', '0:25')
            rows = [json.loads(x) for x in (pdir / 'studio' / 'corrections.jsonl').read_text(encoding='utf-8').splitlines()]
            self.assertEqual([r['context']['line'] for r in rows], ['L4', 'L12', 'L6'])
            self.assertEqual(rows[0]['action'], 'first storyboard')
            self.assertTrue(rows[1]['context']['say'].startswith('Line number 12'))
            text = studio.corrections_text(pdir)
            self.assertIn('asked first storyboard Beat 4 -> keep my face here, no picture', text)
            self.assertIn('L6', text.splitlines()[2])


class PileClipIsOneFrame(unittest.TestCase):
    def test_a_clip_in_a_pile_is_drawn_from_the_frame_the_edit_uses(self):
        """A trailer in a pile of photos stays one frame in the edit (fit.with_rings): the storyboard and the critic's
        pictures show that frame, never the trailer playing on to its title card."""
        from PIL import Image
        tl = {'fps': '30/1', 'width': 1920, 'height': 1080, 'zooms': [], 'markers': [],
              'media': {'c': {'path': 'trailer.mp4', 'kind': 'asset'}},
              'tracks': {'V1': [], 'V2': [{'media': 'c', 'src_in': 2.0, 'src_out': 2.5, 'rec_f': 300, 'len_f': 15,
                                           'ring': 'R1', 'layout': 'ring',
                                           'box': {'cx': 0.5, 'cy': 0.5, 'w': 0.3, 'h': 0.4, 'scale': 0.3, 'pile': True}},
                                          {'media': 'c', 'src_in': 9.0, 'src_out': 9.5, 'rec_f': 360, 'len_f': 15,
                                           'ring': 'R1', 'layout': 'ring',
                                           'box': {'cx': 0.4, 'cy': 0.4, 'w': 0.3, 'h': 0.4, 'scale': 0.3, 'pile': True}}]}}
        asked = []

        def grab(path, t, w):
            asked.append(round(t, 3))
            return Image.new('RGB', (64, 36), (200, 50, 50))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sb, '_grab', grab):
            sb.still(Path(d), tl, 12.4)                 # 2.4 s after the first photo landed, the pile still on
        self.assertEqual(asked, [2.2, 9.2])            # each clip's one frame, not 2.0 + 2.4 = 4.4 s into the trailer


class HookListsOnlyItsLines(unittest.TestCase):
    """2.1.0 (the owner's final storyboard): the hook's beat listed the line before it, whose last word ends a moment
    after the hook starts; it isn't heard there, so it isn't listed."""

    def test_the_line_before_the_hook_is_not_listed_in_it(self):
        words = [{'w': w} for w in ('Before', 'hook.', 'Yaar', 'listen', 'to', 'this.', 'After.')]
        line = lambda n, ws, a, b: ({'n': n}, ws, a, b)   # noqa: E731
        rows = [line(5, [0, 1], 6.0, 10.075),           # ends 0.075 s inside the hook
                line(6, [2], 10.1, 10.3),               # a short line, all of it in the hook
                line(7, [3, 4, 5], 10.3, 18.9),
                line(8, [6], 19.0, 22.0)]
        tl = {'duration': 30.0, 'fps': '25', 'tracks': {'V2': []}, 'cold_open': {'t0': 10.0, 't1': 19.0}}
        evs = [(0.0, 'Cold open', ['cold_open']), (25.0, 'a zoom', ['Z1'])]
        with mock.patch.object(sb, '_rows', return_value=(words, rows)), \
                mock.patch.object(sb, 'events', return_value=evs):
            bs = sb.beats(Path('.'), tl)
        hook = next(b for b in bs if 'cold_open' in b['ids'])
        self.assertEqual([ln for ln, _ in hook['script']], ['L6', 'L7'])


class BeatShowsItsClip(unittest.TestCase):
    """2.1.0 (the owner's final storyboard: "I didn't see any Sadie Sink image"): a beat that starts with a sound a
    moment before its clip showed his face; its still is taken a little into the clip."""

    def test_the_still_is_taken_inside_the_clip_that_starts_after_the_sound(self):
        tl = {'fps': '25', 'duration': 60.0, 'tracks': {'V2': [
            {'plan': 'P3', 'rec_f': 260, 'len_f': 75},       # 10.4-13.4 s
            {'plan': 'P4', 'rec_f': 500, 'len_f': 50, 'ring': 'R1'},
            {'plan': 'P5', 'rec_f': 750, 'len_f': 50}]}}     # 30.0-32.0 s, from the beat's start
        bs = [{'t': 9.8, 'end': 14.0, 'ids': ['S03', 'P3', 'T11']},   # the sound 0.6 s before the clip
              {'t': 20.0, 'end': 22.0, 'ids': ['P4']},
              {'t': 30.0, 'end': 33.0, 'ids': ['P5']},
              {'t': 40.0, 'end': 42.0, 'ids': ['Z1']}]
        t = sb.still_times(tl, bs)
        self.assertAlmostEqual(t[0], 10.8, places=3)    # 0.4 s into P3, not 10.2 (his face)
        self.assertAlmostEqual(t[1], 20.4, places=3)    # a pile: as before (its last photo is on by then)
        self.assertAlmostEqual(t[2], 30.4, places=3)    # a clip at the beat's start: as before
        self.assertAlmostEqual(t[3], 40.4, places=3)

    def test_a_moving_graphic_is_shown_when_it_is_complete(self):
        """EK-020: a rating's still was taken 0.4 s into it, while its number was still counting up."""
        from editkaro import graphics
        for kind, K in graphics.KINDS.items():          # arrived before the shortest one starts to leave
            self.assertLessEqual(K['full'], (K['dur'] if K.get('held') else K['range'][0]) - 0.5, kind)

        def g(gid, kind, at, ln, **more):
            return {'id': gid, 'graphic': kind, 'kind': 'graphic', 'rec_f': round(at * 25), 'len_f': round(ln * 25), **more}
        tl = {'fps': '25', 'duration': 100.0, 'tracks': {
            'V2': [{'plan': 'P1', 'rec_f': 250, 'len_f': 100}, {'plan': 'P2', 'rec_f': 1000, 'len_f': 25}],
            'V6': [g('G01', 'stat', 10.2, 3.2), g('G02', 'title', 20.0, 3.6), g('G03', 'topic', 30.0, 0.72),
                   g('G03', 'topic', 30.72, 20.0), g('G04', 'rank', 40.0, 2.52)]}}
        bs = [{'t': 10.0, 'end': 14.0, 'ids': ['P1', 'G01']}, {'t': 20.0, 'end': 20.9, 'ids': ['G02']},
              {'t': 30.0, 'end': 33.0, 'ids': ['G03']}, {'t': 40.0, 'end': 43.0, 'ids': ['P2', 'G04']},
              {'t': 50.0, 'end': 53.0, 'ids': ['Z1']}]
        t = sb.still_times(tl, bs)
        full = {k: K['full'] for k, K in graphics.KINDS.items()}
        self.assertGreaterEqual(full['stat'], 1.5)                          # its number has counted up by then
        self.assertAlmostEqual(t[0], 10.2 + full['stat'], places=3)         # over its clip (10-14 s)
        self.assertAlmostEqual(t[1], 20.0 + full['title'], places=3)        # complete, though the next beat has begun
        self.assertAlmostEqual(t[2], 30.0 + full['topic'], places=3)        # a long tag: its held picture
        self.assertTrue(40.4 <= t[3] < 41.0, t[3])                          # a 1 s clip in the beat: still on
        self.assertAlmostEqual(t[4], 50.4, places=3)


if __name__ == '__main__':
    unittest.main()
