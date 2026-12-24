"""2.0.0: moving graphics: the pages filled in (size, length, colours, font, words), where each sits (away from his
face, above the logo and a pop-up), polish.json's check, the pictures kept between builds, a long topic tag cut into
its arrival, one held picture and its leaving, the build onto V6 with its click sounds, Resolve's sixth track, the
engine's quiet switches, and (when the engine is installed) one real render: see-through pictures."""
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

from editkaro import export, graphics, polish  # noqa: E402
from tests.test_polish import FakeResolve, tl  # noqa: E402


def page_of(d):
    return (Path(d) / 'index.html').read_text(encoding='utf-8')


class Pages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / 'home'
        gs = self.home / 'node_modules' / 'gsap' / 'dist'
        gs.mkdir(parents=True)
        (gs / 'gsap.min.js').write_text('/* gsap */', encoding='utf-8')
        self.patch = mock.patch.object(graphics, 'HOME', self.home)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def compose(self, kind, data=None, **kw):
        return graphics.compose(kind, data, Path(self.tmp.name) / kind, kw.pop('W', 3840), kw.pop('H', 2160),
                                kw.pop('fps', '60/1'), **kw)

    def test_every_value_filled_in_every_template(self):
        self.assertEqual(len(graphics.KINDS), 12)
        for kind in graphics.KINDS:
            self.assertTrue((graphics.TEMPLATES / f'{kind}.html').is_file(), kind)
            d = self.compose(kind)
            page = page_of(d)
            self.assertEqual(re.findall(r'\{\{[A-Z0-9_]+\}\}', page), [], kind)
            self.assertIn('data-width="3840"', page)
            self.assertIn('data-fps="60"', page)
            self.assertIn(f'data-duration="{graphics.KINDS[kind]["dur"]:.3f}"', page)
            self.assertIn('--u: 2.00000px', page)                  # 1080ths of the short side: 2 px at 4K
            self.assertIn('<script src="ek.js">', page)
            for f in ('gsap.min.js', 'font.ttf', 'ek.js'):
                self.assertTrue((d / f).is_file(), (kind, f))
            for w in graphics.KINDS[kind]['need']:                  # its sample words are filled in
                self.assertIn(f'"{w}": ', page)
            self.assertNotIn('http', re.sub(r'<!--.*?-->', '', page, flags=re.S).replace(
                'http://www.w3.org/2000/svg', ''))                   # nothing from the internet

    def test_without_a_place_it_gets_its_usual_one(self):
        page = page_of(self.compose('title'))
        self.assertIn('"ax": "left", "x": 0.05, "ay": "bottom", "y": 0.08', page)    # bottom left, with padding
        page = page_of(self.compose('title', {'ax': 'right', 'x': 0.95}))
        self.assertIn('"ax": "right", "x": 0.95', page)                              # a given place is kept

    def test_a_vertical_video_is_sized_by_its_width(self):
        self.assertIn('--u: 1.00000px', page_of(self.compose('nametag', W=1080, H=1920)))

    def test_the_sample_words_are_the_made_up_ramayan_ones(self):
        words = json.dumps([K['data'] for K in graphics.KINDS.values()], ensure_ascii=False)
        self.assertIn('Ramayan', words)
        for w in ('Doom', 'doom', 'Marvel', 'Avengers'):
            self.assertNotIn(w, words)

    def test_editkaros_colours_without_a_brand_and_the_brands_when_given(self):
        page = page_of(self.compose('subscribe'))
        self.assertIn('background: #FFD60A', page)               # the yellow button
        self.assertIn('"label": "SUBSCRIBE"', page)
        page = page_of(self.compose('subscribe', colours={'accent': (200, 30, 50), 'background': (29, 27, 58)}))
        self.assertIn('background: #C81E32', page)
        self.assertIn('#lab1 { color: #FFFFFF', page)            # white words on the deep red button

    def test_the_words_and_a_logo(self):
        logo = Path(self.tmp.name) / 'mine.png'
        logo.write_bytes(b'png')
        d = self.compose('title', {'title': 'Ram </script> Ravan', 'kicker': 'PART 2'}, logo=logo)
        page = page_of(d)
        data = json.loads(re.search(r'const D = (\{.*?\});', page).group(1).replace('<\\/', '</'))
        self.assertEqual((data['title'], data['kicker']), ('Ram </script> Ravan', 'PART 2'))
        self.assertNotIn('Ram </script>', page)                  # can't end the page's script early
        self.assertEqual(data['logo'], 'logo.png')
        self.assertTrue((d / 'logo.png').is_file())

    def test_hindi_words_get_a_font_with_hindi_letters(self):
        self.assertEqual(graphics.font_file('टीम रामायण').name, 'Poppins-ExtraBold.ttf')
        self.assertEqual(graphics.font_file('TEAM RAMAYAN').name, 'Montserrat-ExtraBold.ttf')

    def test_unknown_kind(self):
        with self.assertRaises(ValueError):
            self.compose('fireworks')


class Placement(unittest.TestCase):
    """The owner (2026-12-13): the title "on bottom left of the screen with some padding" (it was at his neck)."""

    def test_the_title_sits_bottom_left_with_padding(self):
        self.assertEqual(graphics.place('title', {}, (0.5, 0.4), 1920, 1080),
                         {'ax': 'left', 'x': 0.05, 'ay': 'bottom', 'y': 0.08})

    def test_away_from_his_face_and_above_the_logo_and_a_pop_up(self):
        got = graphics.place('nametag', {}, (0.3, 0.45), 1920, 1080)            # his face on the left: the right side
        self.assertEqual((got['ax'], got['x'], got['y']), ('right', 0.95, 0.08))
        got = graphics.place('nametag', {}, (0.3, 0.45), 1920, 1080, logo_corner='bottom-right')
        self.assertAlmostEqual(got['y'], 0.19)                                  # above the logo on that side
        self.assertEqual(graphics.place('rank', {'side': 'left'}, (0.3, 0.45), 1920, 1080)['ax'], 'left')
        self.assertAlmostEqual(graphics.place('title', {}, None, 1920, 1080, text_low=True)['y'], 0.21)
        self.assertEqual(graphics.place('stat', {}, (0.35, 0.4), 1920, 1080)['ax'], 'right')
        self.assertEqual(graphics.place('quote', {}, (0.65, 0.4), 1920, 1080)['ax'], 'left')
        self.assertEqual(graphics.place('subscribe', {}, (0.5, 0.4), 1920, 1080)['ax'], 'centre')
        self.assertEqual(graphics.place('topic', {}, None, 1920, 1080, logo_corner='top-left')['ax'], 'right')

    def test_a_bigger_number_still_stops_short_of_his_face(self):
        """EK-020: the plan said "My rating, big" and the number had one size. "size" makes the whole card bigger (2:
        twice), in the room beside his face and no further."""
        usual = graphics.place('stat', {}, (0.7, 0.4), 1920, 1080)
        self.assertNotIn('room', usual)
        big = graphics.place('stat', {'size': 1.5}, (0.7, 0.4), 1920, 1080)
        self.assertEqual((big['ax'], big['x'], big['y']), (usual['ax'], usual['x'], usual['y']))
        self.assertAlmostEqual(big['room'], 0.7 - graphics.FACE_HALF - 0.05)    # from the edge up to his face
        self.assertAlmostEqual(graphics.place('stat', {'size': 1.5}, (0.5, 0.4), 1920, 1080)['room'], 0.31)

    def test_three_words_left_and_right_of_his_head(self):
        """EK-020: three words behind his head can't be read when he covers the middle one: "split" keeps them out of
        the part his head covers; without the room for it (he sits at the side, a vertical video) they stay as usual."""
        usual = graphics.place('behind', {}, (0.5, 0.4), 1920, 1080)
        self.assertNotIn('gap', usual)
        got = graphics.place('behind', {'split': True}, (0.52, 0.4), 1920, 1080)
        self.assertEqual([round(x, 2) for x in got['gap']], [0.38, 0.66])
        self.assertEqual(got['y'], usual['y'])
        self.assertNotIn('gap', graphics.place('behind', {'split': True}, (0.25, 0.4), 1920, 1080))
        self.assertNotIn('gap', graphics.place('behind', {'split': True}, (0.5, 0.4), 1080, 1920))

    def test_beside_the_face_a_mark_where_asked_and_vertical_videos(self):
        e = graphics.place('emoji', {}, (0.4, 0.45), 1920, 1080)
        self.assertAlmostEqual(e['x'], 0.57)                                    # on the roomier side of his face
        self.assertAlmostEqual(e['y'], 0.33)
        m = graphics.place('mark', {'where': [0.7, 0.3]}, None, 1920, 1080)
        self.assertEqual((m['px'], m['py']), (0.7, 0.3))
        v = graphics.place('title', {}, (0.5, 0.4), 1080, 1920)                 # high up, centred, clear of the apps
        self.assertEqual((v['ax'], v['ay'], v['y']), ('centre', 'top', polish.V_TEXT_Y))


def checked(graphics_items, total_s=60.0):
    """polish.check on a made-up 60 s video whose words are 'w0 w1 ...' at one a second; -> (plan, problems, notes)."""
    words = [{'w': f'w{k}', 's': float(k), 'e': k + 0.6, 'p': 1.0} for k in range(int(total_s))]
    lines = [{'n': n + 1, 'i0': n * 10, 'i1': n * 10 + 9} for n in range(int(total_s) // 10)]
    t = tl(1, piece_f=int(total_s * 25))
    t['tracks']['V1'][0].update({'src_in': 0.0, 'src_out': total_s, 'rec_range': [0.0, total_s]})
    with tempfile.TemporaryDirectory() as d:
        pdir = Path(d)
        (pdir / 'transcript').mkdir()
        (pdir / 'transcript' / 'words.json').write_text(json.dumps(words), encoding='utf-8')
        (pdir / 'transcript' / 'sentences.json').write_text(json.dumps(lines), encoding='utf-8')
        (pdir / 'timeline.json').write_text(json.dumps(t), encoding='utf-8')
        (pdir / 'polish.json').write_text(json.dumps({'graphics': graphics_items}), encoding='utf-8')
        with mock.patch.object(polish, 'sound_catalog', return_value=[]), \
                mock.patch.object(polish, 'music_tracks', return_value={}), \
                mock.patch.object(graphics, 'ready', return_value=(True, '')):
            return polish.check(pdir, quiet=True)


def g(gid, kind, line, say, **more):
    return {'id': gid, 'kind': kind, 'anchor': {'line': line, 'say': say}, **more}


class PlanCheck(unittest.TestCase):
    def test_a_good_plan(self):
        plan, problems, notes = checked([
            g('G01', 'nametag', 'L1', 'w2', words={'name': 'Dara Singh', 'role': 'Hanuman, Ramayan (1987)'}),
            g('G02', 'topic', 'L2', 'w10', words={'kicker': 'PART 2', 'text': "RAVAN'S LANKA"},
              until={'line': 'L4', 'say': 'w39'}),
            g('G03', 'subscribe', 'L5', 'w44'),
            g('G04', 'mark', 'L3', 'w25', where=[0.7, 0.4], shape='arrow', words={'label': 'YEH DEKHO'})])
        self.assertEqual(problems, [])
        self.assertAlmostEqual(plan['graphics'][0]['at']['t'], 2.0)
        self.assertAlmostEqual(plan['graphics'][1]['until_t'], 39.6)            # the end of "w39"
        self.assertEqual(graphics.span(plan['graphics'][1]), (10.0, 39.6))      # a topic tag starts on its word
        self.assertEqual(graphics.span(plan['graphics'][0]), (1.7, 5.1))        # others land as he says it

    def test_the_problems(self):
        _, problems, _ = checked([
            g('G01', 'fireworks', 'L1', 'w1'),
            g('G02', 'nametag', 'L1', 'w2', words={'role': 'only a role'}),
            g('G03', 'title', 'L2', 'w11', words={'title': 'X' * 40}),
            g('G04', 'rank', 'L3', 'w21', words={'number': '#1', 'name': 'Hanuman', 'colour': 'red'}),
            g('G05', 'stat', 'L4', 'w31', words={'value': '78'}, dur=1),
            g('G06', 'quote', 'L5', 'w41', words={'text': 'Jai'}, until={'say': 'w45'}),
            g('G07', 'mark', 'L6', 'w51', shape='star'),
            g('G08', 'like', 'L6', 'w55', mode='share')])
        got = sorted(p.split(':')[0] for p in problems)
        self.assertEqual(got, ['G01', 'G02', 'G03', 'G04', 'G05', 'G06', 'G07', 'G07', 'G08'])
        self.assertTrue(any('needs "words": {"name"' in p for p in problems))
        self.assertTrue(any('longer than 32 letters' in p for p in problems))

    def test_the_size_of_a_number(self):
        for size, wrong in ((2, 0), (0.7, 0), (5, 1), ('big', 1), (True, 1)):
            _, problems, _ = checked([g('G01', 'stat', 'L1', 'w2', words={'value': '8', 'suffix': '/10'}, size=size)])
            self.assertEqual(len(problems), wrong, (size, problems))
        self.assertIn('"size" must be', problems[0])

    def test_three_words_behind_his_head(self):
        """EK-020: SITA AUR RAM, one a line: his head hides AUR. --check says so, and how to mend it."""
        for words, more, noted in (('SITA AUR RAM', {}, True), ('SITA AUR RAM', {'stack': False}, True),
                                   ('SITA AUR RAM', {'split': True}, False), ('JAI HANUMAN', {}, False),
                                   ('RAVAN', {}, False)):
            _, problems, notes = checked([g('G01', 'behind', 'L1', 'w2', words={'text': words}, **more)])
            self.assertEqual(problems, [])
            self.assertEqual(any('"split": true' in n for n in notes), noted, (words, more, notes))
        for kind, words, more in (('behind', {'text': 'SITA AUR RAM'}, {'split': 'yes'}),
                                  ('behind', {'text': 'SITA AUR RAM'}, {'split': True, 'stack': True}),
                                  ('behind', {'text': 'RAVAN'}, {'split': True}),
                                  ('title', {'title': 'SITA AUR RAM'}, {'split': True})):
            _, problems, _ = checked([g('G01', kind, 'L1', 'w2', words=words, **more)])
            self.assertTrue(any('split' in p for p in problems), (kind, more, problems))

    def test_two_in_the_same_place_at_once(self):
        _, problems, _ = checked([g('G01', 'nametag', 'L1', 'w2', words={'name': 'Dara Singh'}),
                                  g('G02', 'subscribe', 'L1', 'w4'),
                                  g('G03', 'emoji', 'L1', 'w3', words={'emoji': '\U0001F602'}),
                                  g('G04', 'topic', 'L1', 'w3', words={'text': 'PART 1'})])
        self.assertEqual(len(problems), 1)                                      # only the two at the bottom
        self.assertTrue(problems[0].startswith('G01 and G02'))

    def test_notes_too_many_asks_too_many_graphics_and_no_engine(self):
        items = [g(f'G{k:02d}', 'subscribe', f'L{k + 1}', f'w{k * 10 + 1}') for k in range(4)]
        _, problems, notes = checked(items, total_s=60.0)
        self.assertEqual(problems, [])
        self.assertTrue(any('feels pushy' in n for n in notes))
        many = [g(f'G{k:02d}', 'emoji', f'L{k // 2 + 1}', f'w{(k // 2) * 10 + 2 + (k % 2) * 5}',
                  words={'emoji': '\U0001F602'}) for k in range(8)]
        _, _, notes = checked(many, total_s=60.0)
        self.assertTrue(any('may feel busy' in n for n in notes))
        with mock.patch.object(graphics, 'ready', return_value=(False, 'Node.js is not installed')):
            self.assertTrue(any('Node.js' in n for n in graphics.check({'graphics': items[:1]})[1]))


def fake_render(page_dir, frames_dir=None, mov=True):
    """Stands in for the engine: a run of small see-through pictures (as many as the page's length asks)."""
    from PIL import Image
    html = (Path(page_dir) / 'index.html').read_text(encoding='utf-8')
    n = round(float(re.search(r'data-duration="([^"]+)"', html).group(1)) *
              float(eval(graphics.fps_text(re.search(r'data-fps="([^"]+)"', html).group(1)))))
    frames_dir = Path(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    for k in range(1, n + 1):
        Image.new('RGBA', (8, 8), (255, 214, 10, min(255, k * 20))).save(frames_dir / f'frame_{k:06d}.png')
    mov_path = frames_dir.with_suffix('.mov')
    if mov:
        mov_path.write_bytes(b'mov')
    fake_render.calls += 1
    return {'pattern': str(frames_dir / 'frame_%06d.png'), 'first': 1, 'last': n, 'frames': n,
            'mov': str(mov_path) if mov else None, 'seconds': 0.1}


fake_render.calls = 0


def fake_mov(frames_dir, first, fps):
    out = Path(frames_dir).with_suffix('.mov')
    out.write_bytes(b'mov')
    return str(out)


class Drawn(Pages):
    """The pictures kept between builds, and a long topic tag cut short."""

    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(graphics, 'render', side_effect=fake_render),
                  mock.patch.object(graphics, 'to_mov', side_effect=fake_mov),
                  mock.patch.object(graphics, 'ready', return_value=(True, ''))):
            p.start()
            self.addCleanup(p.stop)
        fake_render.calls = 0

    def test_kept_when_nothing_changed(self):
        out = Path(self.tmp.name) / 'G01'
        a = graphics.make('nametag', {'name': 'Dara Singh'}, out, 640, 360, 25)
        self.assertEqual((a['frames'], fake_render.calls), (85, 1))             # 3.4 s at 25 fps
        b = graphics.make('nametag', {'name': 'Dara Singh'}, out, 640, 360, 25)
        self.assertTrue(b.get('cached'))
        self.assertEqual(fake_render.calls, 1)
        graphics.make('nametag', {'name': 'Hanuman'}, out, 640, 360, 25)         # new words: drawn again
        graphics.make('nametag', {'name': 'Hanuman'}, out, 640, 360, 25, colours={'accent': (200, 30, 50)})
        self.assertEqual(fake_render.calls, 3)

    def test_a_long_topic_tag_is_drawn_short(self):
        got = graphics.make_held('topic', {'text': "RAVAN'S LANKA"}, Path(self.tmp.name) / 'G02', 640, 360, 25, 60.0)
        self.assertEqual(fake_render.calls, 1)
        self.assertEqual(got['in']['frames'], 18)                               # 0.7 s in
        self.assertEqual(got['out']['frames'], 10)                              # its last 0.4 s
        self.assertAlmostEqual(got['hold_s'], 60.0 - 28 / 25)
        self.assertTrue(Path(got['still']).is_file())
        self.assertTrue(Path(got['in']['pattern'] % 18).is_file() and Path(got['out']['pattern'] % 10).is_file())
        again = graphics.make_held('topic', {'text': "RAVAN'S LANKA"}, Path(self.tmp.name) / 'G02', 640, 360, 25, 90.0)
        self.assertTrue(again.get('cached'))                                    # a longer hold costs nothing
        self.assertEqual(fake_render.calls, 1)
        self.assertAlmostEqual(again['hold_s'], 90.0 - 28 / 25)

    def test_changed_words_get_a_new_file_name(self):
        """EK-020: Resolve and the picture caches know a file by its name: a graphic with other words is another file,
        and the one an older timeline in Resolve plays is still there."""
        out = Path(self.tmp.name) / 'G01'
        a = graphics.make('nametag', {'name': 'Dara Singh'}, out, 640, 360, 25)
        b = graphics.make('nametag', {'name': 'Hanuman'}, out, 640, 360, 25)
        self.assertNotEqual(a['mov'], b['mov'])
        self.assertNotEqual(a['pattern'], b['pattern'])
        self.assertTrue(all(Path(x['mov']).is_file() and Path(x['pattern'] % x['last']).is_file() for x in (a, b)))
        self.assertEqual(graphics.make('nametag', {'name': 'Hanuman'}, out, 640, 360, 25)['mov'], b['mov'])

        held = Path(self.tmp.name) / 'G02'
        a = graphics.make_held('topic', {'text': "RAVAN'S LANKA"}, held, 640, 360, 25, 60.0)
        b = graphics.make_held('topic', {'text': 'KISHKINDHA'}, held, 640, 360, 25, 60.0)
        for x, y in ((a['in']['mov'], b['in']['mov']), (a['in']['pattern'], b['in']['pattern']),
                     (a['out']['mov'], b['out']['mov']), (a['still'], b['still'])):
            self.assertNotEqual(x, y)
        self.assertTrue(Path(a['still']).is_file() and Path(a['in']['pattern'] % 1).is_file())

    def test_the_pictures_of_an_earlier_build_are_kept_under_their_old_names(self):
        """A project built before EK-020 (frames/, frames.mov): nothing changed, so nothing is drawn again."""
        out = Path(self.tmp.name) / 'G01'
        got = graphics.make('nametag', {'name': 'Dara Singh'}, out, 640, 360, 25)
        old = out / 'frames'
        Path(got['pattern']).parent.rename(old)
        Path(got['mov']).rename(out / 'frames.mov')
        made = json.loads((out / 'made.json').read_text(encoding='utf-8'))
        made['got'].update(pattern=str(old / 'frame_%06d.png'), mov=str(out / 'frames.mov'))
        (out / 'made.json').write_text(json.dumps(made), encoding='utf-8')
        again = graphics.make('nametag', {'name': 'Dara Singh'}, out, 640, 360, 25)
        self.assertEqual((again.get('cached'), Path(again['mov']).name), (True, 'frames.mov'))


class OnV6(Drawn):
    def lay(self, items, t=None, **kw):
        t = t or tl(4)                                                          # 16 s at 25 fps, 640x360
        fps = 25
        for it in items:
            it.setdefault('at', {'t': it.pop('t'), 't_end': 0, 't_word_end': 0})
        report, media = [], {}

        def add_media(mid, path, kind, **more):
            t['media'][mid] = media[mid] = {'path': str(path), 'kind': kind, 'polish': True, **more}
        cues = graphics.lay(Path(self.tmp.name) / 'p', {'graphics': items}, t, kw.pop('centres', {}), None, None,
                            add_media, lambda s: int(round(s * fps)), 16.0, report, quiet=True)
        return t, cues, report, media

    def test_graphics_and_their_clicks(self):
        t, cues, report, media = self.lay([
            {'id': 'G01', 'kind': 'subscribe', 't': 4.0},
            {'id': 'G02', 'kind': 'title', 't': 9.0, 'words': {'title': 'TEAM RAMAYAN'}}])
        v6 = t['tracks']['V6']
        self.assertEqual([(x['id'], x['rec_f'], x['len_f']) for x in v6], [('G01', 90, 85), ('G02', 217, 90)])
        m = media['gfx-G01']
        self.assertTrue(m['frames_pattern'].endswith('frame_%06d.png'))
        self.assertEqual((m['frames_first'], m['frames_last']), (1, 85))
        self.assertEqual([(c[0], c[1], c[5]) for c in cues],
                         [(4.63, 'click', 'start'), (5.49, 'click', 'start'), (9.1, 'whoosh', None)])
        self.assertTrue(any('graphic G02: title' in r for r in report))
        _, _, report, _ = self.lay([{'id': 'G01', 'kind': 'subscribe', 't': 4.0}])
        self.assertIn('kept from the last build', report[-1])

    def test_exactly_the_shortest_length_is_kept(self):
        """EK-020: a rank asked for 2.5 s (the shortest) on a word at 6.305 s is 2.4999 s long after the sums: it was
        dropped as "too close to the end". A graphic the end of the video really cuts short still is."""
        words = {'number': '#1', 'name': 'Hanuman'}
        for at in (6.305, 6.334, 9.4, 13.8):
            t, _, report, _ = self.lay([{'id': 'G01', 'kind': 'rank', 't': at, 'dur': 2.5, 'words': words}])
            self.assertEqual([(x['id'], x['len_f']) for x in t['tracks']['V6']], [('G01', 62)], (at, report))
        t, _, report, _ = self.lay([{'id': 'G01', 'kind': 'rank', 't': 14.5, 'dur': 2.5, 'words': words}])
        self.assertEqual(t['tracks']['V6'], [])
        self.assertIn('too close to the end', report[0])

    def test_a_topic_for_a_whole_part(self):
        t, cues, _, media = self.lay([{'id': 'G03', 'kind': 'topic', 't': 2.0, 'until_t': 14.0,
                                       'words': {'text': "RAVAN'S LANKA"}}])
        v6 = t['tracks']['V6']
        self.assertEqual([x['rec_f'] for x in v6], [50, 68, 340])
        self.assertEqual(sum(x['len_f'] for x in v6), 300)                     # 12 s in all
        self.assertEqual(media['gfx-G03-hold']['kind'], 'still')
        self.assertEqual(cues, [])

    def test_without_the_engine_the_edit_goes_on(self):
        with mock.patch.object(graphics, 'ready', return_value=(False, 'Node.js is not installed')):
            t, cues, report, _ = self.lay([{'id': 'G01', 'kind': 'subscribe', 't': 4.0}])
        self.assertEqual((t['tracks']['V6'], cues), ([], []))
        self.assertTrue(report[0].startswith('! moving graphics: Node.js'))

    def test_no_motion_graphics_for_one_video_or_all(self):
        """2.0.0, step 9: "no motion graphics" (project.json "graphics": false), settings "graphics": false for all."""
        p = Path(self.tmp.name) / 'p'
        p.mkdir(exist_ok=True)
        (p / 'project.json').write_text(json.dumps({'graphics': False}), encoding='utf-8')
        t, cues, report, _ = self.lay([{'id': 'G01', 'kind': 'subscribe', 't': 4.0}])
        self.assertEqual((t['tracks']['V6'], cues), ([], []))
        self.assertIn('off for this video', report[0])
        self.assertIn('OFF for this video', graphics.input_line(p))
        (p / 'project.json').write_text('{}', encoding='utf-8')
        self.assertTrue(graphics.on(p))
        self.assertNotIn('OFF', graphics.input_line(p))
        with mock.patch.object(graphics, 'settings', lambda: {'graphics': False}):
            self.assertFalse(graphics.on(p))
            self.assertFalse(graphics.on())

    def test_resolve_gets_them_on_the_graphics_track(self):
        from editkaro import resolve_build
        t, _, _, _ = self.lay([{'id': 'G03', 'kind': 'topic', 't': 2.0, 'until_t': 14.0,
                                'words': {'text': "RAVAN'S LANKA"}}])
        with mock.patch.object(export, 'has_sound', return_value=True):
            plan = export.resolve_plan(t, 'My video (EditKaro)', False)
        g6 = [c for c in plan['clips'] if c['track_kind'] == 'video' and c['track'] == 6]
        self.assertEqual(len(g6), 3)
        self.assertEqual([bool(c.get('sequence')) for c in g6], [True, False, True])   # the held picture: a still
        self.assertEqual((plan['video_tracks'], plan['video_names'][5]), (6, 'Graphics'))
        self.assertTrue(resolve_build.build(FakeResolve(), plan))
        self.assertEqual(export.fcp7_xml(t, 'x', False).count('G03-in'), 0)    # (the .mov's own name is used)


class WordsBehindHisHead(unittest.TestCase):
    """2.0.0 step 4: big words behind his head, cut around him with the background blur's outline."""

    def test_where_and_in_which_colour(self):
        import numpy as np
        got = graphics.place('behind', {}, (0.52, 0.4), 1920, 1080)
        self.assertEqual((got['ax'], got['x'], got['ay']), ('centre', 0.5, 'middle'))
        self.assertAlmostEqual(got['y'], 0.27)                                  # across the top of his head
        light = np.full((90, 160, 3), 235, np.uint8)                            # a light wall: dark words
        self.assertEqual(graphics.fill_for(light, (0.05, 0.1, 0.95, 0.4)), '#0C0C10')
        dark = np.full((90, 160, 3), 30, np.uint8)                              # a dark wall: the accent
        self.assertEqual(graphics.fill_for(dark, (0.05, 0.1, 0.95, 0.4)), '#FFD60A')
        self.assertEqual(graphics.fill_for(dark, (0.05, 0.1, 0.95, 0.4), {'accent': (200, 30, 50)}), '#FFFFFF')

    def test_the_outline_follows_a_zoom(self):
        import numpy as np
        a = np.zeros((100, 200), np.float32)
        a[45:55, 115:125] = 1.0                                                 # a spot at (0.6, 0.5) of the recording
        plain = graphics.to_screen(a, None, 400, 200)
        self.assertGreater(plain[100, 240], 0.9)
        zoomed = graphics.to_screen(a, {'scale': 2.0, 'cx': 0.6, 'cy': 0.5}, 400, 200)
        self.assertGreater(zoomed[100, 200], 0.9)                               # the zoom's centre: the screen's middle
        self.assertGreater((zoomed > 0.5).sum(), 3 * (plain > 0.5).sum())      # and twice as big each way

    def timeline(self):
        t = tl(2, piece_f=10, W=64, H=36)                                       # two pieces of 10 frames at 25 fps
        t['zooms'] = [{'f0': 10, 'f1': 20, 'scale': 2.0, 'cx': 0.5, 'cy': 0.5, 'kind': 'punch'}]
        return t

    def words(self, d, n=20):
        import cv2
        import numpy as np
        f = Path(d) / 'words'
        f.mkdir(parents=True)
        for k in range(1, n + 1):
            cv2.imwrite(str(f / f'frame_{k:06d}.png'), np.full((36, 64, 4), 255, np.uint8))
        return {'pattern': str(f / 'frame_%06d.png'), 'first': 1, 'last': n, 'frames': n}

    def test_a_hole_shaped_like_him_in_every_picture(self):
        import cv2
        import numpy as np
        from editkaro import bgblur

        def frames(path, t, n, w, h, fps=None):
            for _ in range(n):
                yield np.zeros((h, w, 3), np.uint8)

        class Finder:                                                           # "him": the middle fifth of the picture
            calls = 0

            def __call__(self, rgb):
                Finder.calls += 1
                h, w = rgb.shape[:2]
                a = np.zeros((h, w), np.float32)
                a[:, 2 * w // 5:3 * w // 5] = 1.0
                return a
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(graphics, '_frames', side_effect=frames), \
                mock.patch.object(graphics, '_outline', side_effect=Finder), \
                mock.patch.object(graphics, 'to_mov', side_effect=fake_mov):
            t = self.timeline()
            got = graphics.cut_out(t, 0, self.words(d), Path(d) / 'G01', 64, 36)
            self.assertEqual((got['first'], got['last'], got['frames']), (1, 20, 20))
            first = cv2.imread(got['pattern'] % 1, cv2.IMREAD_UNCHANGED)[..., 3]
            last = cv2.imread(got['pattern'] % 20, cv2.IMREAD_UNCHANGED)[..., 3]
            self.assertEqual(int(first[18, 32]), 0)                             # he is in front: the words cut away
            self.assertEqual(int(first[18, 4]), 255)                            # beside him: the words
            self.assertLess((first < 128).sum(), (last < 128).sum())           # zoomed: he is twice as wide
            self.assertEqual(int(last[18, 4]), 255)
            self.assertEqual(Finder.calls, 20 + 2 * (bgblur.WARM - 1))          # each piece: the model warmed first
            again = graphics.cut_out(t, 0, self.words(Path(d) / 'b'), Path(d) / 'G01', 64, 36)
            self.assertTrue(again.get('cached'))
            self.assertEqual(Finder.calls, 20 + 2 * (bgblur.WARM - 1))
            t['zooms'][0]['scale'] = 1.5                                        # a new zoom: cut again
            graphics.cut_out(t, 0, self.words(Path(d) / 'c'), Path(d) / 'G01', 64, 36)
            self.assertGreater(Finder.calls, 20 + 2 * (bgblur.WARM - 1))

    def test_never_where_b_roll_covers_him(self):
        _, problems, _ = checked([g('G01', 'behind', 'L1', 'w2', words={'text': 'RAVAN'})])
        self.assertEqual(problems, [])
        problems, _ = graphics.check({'graphics': [{'id': 'G01', 'kind': 'behind', 'words': {'text': 'RAVAN'},
                                                    'at': {'t': 2.0}}]}, 60.0, lambda a, b: 1.0)
        self.assertTrue(problems and 'B-roll covers him' in problems[0])

    def test_two_words_stacked_one_a_line(self):
        """2.1.0 (the owner: one word a line, "attached", RAM above LAKSHMAN): "stack" puts each word of
        the words behind his head on its own line, the lines touching; only that kind, and only true or false."""
        _, problems, _ = checked([g('G01', 'behind', 'L1', 'w2', words={'text': 'RAM LAKSHMAN'}, stack=True)])
        self.assertEqual(problems, [])
        _, problems, _ = checked([g('G01', 'behind', 'L1', 'w2', words={'text': 'RAM LAKSHMAN'}, stack='yes')])
        self.assertTrue(problems and 'true or false' in problems[0])
        _, problems, _ = checked([g('G02', 'title', 'L1', 'w2', words={'title': 'RAM LAKSHMAN'}, stack=True)])
        self.assertTrue(any('only words behind his head' in p for p in problems))
        self.assertIn('stack', graphics.KINDS['behind']['opts'])          # it reaches the page's data (D.stack)
        page = (Path(graphics.__file__).parent.parent / 'assets' / 'graphics' / 'behind.html').read_text(encoding='utf-8')
        self.assertIn('D.stack', page)

    def test_split_reaches_the_page(self):
        drawn = {'frames': 75, 'pattern': 'x/frame_%06d.png', 'first': 1, 'last': 75, 'mov': 'x.mov'}
        for centre, split in ((0.5, True), (0.2, False)):
            with tempfile.TemporaryDirectory() as d, \
                    mock.patch.object(graphics, 'ready', return_value=(True, '')), \
                    mock.patch.object(graphics, 'screen_frame', return_value=None), \
                    mock.patch.object(graphics, 'make', return_value=drawn) as made, \
                    mock.patch.object(graphics, 'cut_out', return_value=drawn):
                t = tl(1, piece_f=200)
                report = []
                graphics.lay(Path(d), {'graphics': [{'id': 'G01', 'kind': 'behind', 'words': {'text': 'SITA AUR RAM'},
                                                     'split': True, 'at': {'t': 2.0}}]}, t, {0: (centre, 0.4)}, None,
                             None, lambda mid, path, kind, **more: t['media'].update({mid: {'path': path}}),
                             lambda x: int(round(x * 25)), 8.0, report, quiet=True)
            data = made.call_args[0][1]
            self.assertEqual(('gap' in data, bool(data.get('stack'))), (split, not split), data)
            self.assertEqual(any('no room' in r for r in report), not split, report)

    def test_built_onto_v6_with_its_colour(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(graphics, 'ready', return_value=(True, '')), \
                mock.patch.object(graphics, 'screen_frame', return_value=np.full((36, 64, 3), 240, np.uint8)), \
                mock.patch.object(graphics, 'make', return_value={'frames': 75}) as made, \
                mock.patch.object(graphics, 'cut_out', return_value={'pattern': 'x/frame_%06d.png', 'first': 1,
                                                                     'last': 75, 'frames': 75, 'mov': 'x.mov'}):
            t = self.timeline()
            t['tracks']['V1'][0]['len_f'] = t['tracks']['V1'][1]['len_f'] = 100
            t['tracks']['V1'][1]['rec_f'] = 100
            t['frames'] = 200
            report, cues = [], None

            def add_media(mid, path, kind, **more):
                t['media'][mid] = {'path': str(path), 'kind': kind, **more}
            cues = graphics.lay(Path(d), {'graphics': [{'id': 'G01', 'kind': 'behind', 'words': {'text': 'RAVAN'},
                                                         'at': {'t': 2.0}}]}, t, {}, None, None, add_media,
                                lambda x: int(round(x * 25)), 8.0, report, quiet=True)
        self.assertEqual(made.call_args[0][1]['fill'], '#0C0C10')               # dark words on his light wall
        self.assertEqual([(x['id'], x['rec_f'], x['len_f']) for x in t['tracks']['V6']], [('G01', 42, 75)])
        self.assertEqual([c[1] for c in cues], ['whoosh'])
        with mock.patch.object(graphics, 'ready', return_value=(True, '')), \
                mock.patch.object(graphics, 'screen_frame', side_effect=OSError('no outline model')):
            report = []
            graphics.lay(Path(tempfile.gettempdir()) / 'ek-none', {'graphics': [{'id': 'G01', 'kind': 'behind',
                         'words': {'text': 'RAVAN'}, 'at': {'t': 2.0}}]}, t, {}, None, None, add_media,
                         lambda x: int(round(x * 25)), 8.0, report, quiet=True)
        self.assertTrue(report[0].startswith('! graphic G01 (behind): OSError'))   # left out, the edit goes on

    def test_its_own_colour(self):
        """2.1.0 (the owner: big words in a costume's colour): one graphic in its own colour; the others keep the video's."""
        problems, _ = graphics.check({'graphics': [
            {'id': 'G01', 'kind': 'behind', 'words': {'text': 'RAVAN'}, 'colour': 'green'},
            {'id': 'G02', 'kind': 'behind', 'words': {'text': 'LANKA'}, 'colour': '#2e5e3a'}]})
        self.assertEqual([p.split(':')[0] for p in problems], ['G01'])
        self.assertIn('"colour" must be like', problems[0])
        drawn = {'frames': 75, 'pattern': 'x/frame_%06d.png', 'first': 1, 'last': 75, 'mov': 'x.mov'}
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(graphics, 'ready', return_value=(True, '')), \
                mock.patch.object(graphics, 'screen_frame') as looked, \
                mock.patch.object(graphics, 'make', return_value=drawn) as made, \
                mock.patch.object(graphics, 'cut_out', return_value=drawn):
            t = self.timeline()
            t['tracks']['V1'][0]['len_f'] = t['tracks']['V1'][1]['len_f'] = 100
            t['tracks']['V1'][1]['rec_f'] = 100
            t['frames'] = 200

            def add_media(mid, path, kind, **more):
                t['media'][mid] = {'path': str(path), 'kind': kind, **more}
            mine = {'accent': (255, 214, 10), 'text': (255, 255, 255)}
            graphics.lay(Path(d), {'graphics': [
                {'id': 'G01', 'kind': 'behind', 'words': {'text': 'BAJRANG BALI'}, 'colour': '#2e5e3a', 'at': {'t': 2.0}},
                {'id': 'G02', 'kind': 'rank', 'words': {'number': '#1', 'name': 'Hanuman'}, 'colour': '#C8102E',
                 'at': {'t': 3.0}},
                {'id': 'G03', 'kind': 'rank', 'words': {'number': '#2', 'name': 'Ravan'}, 'at': {'t': 4.4}}]},
                t, {}, mine, None, add_media, lambda x: int(round(x * 25)), 8.0, [], quiet=True)
        by = {(c[0][1].get('number') or c[0][0]): c for c in made.call_args_list}    # (drawn a few at a time: EK-016)
        behind, own, plain = by['behind'], by['#1'], by['#2']
        self.assertEqual(behind[0][1]['fill'], '#2E5E3A')                       # its colour, the wall not looked at
        looked.assert_not_called()
        self.assertEqual(own[0][7]['accent'], (200, 16, 46))                    # a badge in its own accent
        self.assertEqual(own[0][7]['text'], (255, 255, 255))                    # the rest as the video's
        self.assertEqual(plain[0][7], mine)                                     # the next one: the video's colours


class Engine(unittest.TestCase):
    def test_the_engine_runs_quietly(self):
        e = graphics.env()
        for k in ('HYPERFRAMES_NO_TELEMETRY', 'DO_NOT_TRACK', 'HYPERFRAMES_NO_UPDATE_CHECK',
                  'HYPERFRAMES_NO_OPTIONAL_INSTALL', 'HYPERFRAMES_NO_CAPTURE_DOTENV'):
            self.assertEqual(e[k], '1')

    def test_without_node_it_says_what_to_do(self):
        with mock.patch.object(graphics, 'node_version', return_value=None):
            ok, why = graphics.ready()
        self.assertFalse(ok)
        self.assertIn('Node.js', why)
        with mock.patch.object(graphics, 'node_version', return_value=(20, 11)):
            self.assertIn('too old', graphics.ready()[1])

    def test_install_sets_it_up_only_with_node(self):
        """2.0.0, step 9: install.py sets the engine up when Node.js 22.19+ is here; else one line, and it goes on."""
        import subprocess
        said = []
        quiet = mock.patch('builtins.print', lambda *a, **k: said.append(' '.join(map(str, a))))
        with quiet, mock.patch.object(graphics, 'node_version', return_value=(20, 11)), \
                mock.patch.object(graphics, 'setup') as setup:
            self.assertFalse(graphics.install_step())
            setup.assert_not_called()
        self.assertIn('22.19 or newer (20.11 found)', said[-1])
        with quiet, mock.patch.object(graphics, 'node_version', return_value=None), mock.patch.object(graphics, 'setup'):
            self.assertFalse(graphics.install_step())
        self.assertIn('(not found)', said[-1])
        with quiet, mock.patch.object(graphics, 'node_version', return_value=(22, 20)), \
                mock.patch.object(graphics, 'setup') as setup:
            self.assertTrue(graphics.install_step())
            setup.assert_called_once()
        self.assertEqual(said[-1], '[ok] moving graphics engine')
        with quiet, mock.patch.object(graphics, 'node_version', return_value=(22, 20)), \
                mock.patch.object(graphics, 'setup', side_effect=subprocess.CalledProcessError(1, 'npm')):
            self.assertFalse(graphics.install_step())
        self.assertIn('could not be set up', said[-1])

    def test_frame_rates(self):
        self.assertEqual(graphics.fps_text('60/1'), '60')
        self.assertEqual(graphics.fps_text('30000/1001'), '30000/1001')
        self.assertEqual(graphics.fps_text(25), '25')


@unittest.skipUnless(os.environ.get('EDITKARO_FULL') and graphics.ready()[0],
                     'test --full only, with the graphics engine installed (python run.py graphics --setup)')
class RealRender(unittest.TestCase):
    def test_a_small_title_renders_see_through(self):
        import numpy as np
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            got = graphics.make('title', {'title': 'TEAM RAMAYAN'}, Path(d) / 'g', 640, 360, 12, dur=1.0, mov=False)
            self.assertEqual(got['frames'], 12)
            last = np.asarray(Image.open(Path(got['pattern'] % got['last'])))
            mid = np.asarray(Image.open(Path(got['pattern'] % 8)))
            self.assertEqual(last.shape[2], 4)
            self.assertEqual(int(mid[0, 0, 3]), 0)                # the corner is see-through
            self.assertGreater(int(mid[..., 3].max()), 200)       # the card is drawn

    def drawn(self, d, kind, words, **item):
        """The columns and the rows (shares of the picture) a graphic covers once it is all there."""
        import numpy as np
        from PIL import Image
        data = {**words, **item, **graphics.place(kind, item, (0.5, 0.4), 640, 360)}
        got = graphics.make(kind, data, Path(d) / f'{kind}{len(item)}', 640, 360, 6, dur=3.0, mov=False)
        a = np.asarray(Image.open(Path(got['pattern'] % 12)))[..., 3] > 200
        return np.nonzero(a.any(axis=0))[0] / 640, np.nonzero(a.any(axis=1))[0] / 360

    def test_a_bigger_number(self):
        """EK-020: "size": the whole card is bigger, and still stops short of his face."""
        with tempfile.TemporaryDirectory() as d:
            words = {'value': '8', 'suffix': '/10', 'label': 'Rating', 'bar': 0.8}
            (x1, y1), (x2, y2) = self.drawn(d, 'stat', words), self.drawn(d, 'stat', words, size=2)
            self.assertGreater(y2[-1] - y2[0], 1.3 * (y1[-1] - y1[0]))
            self.assertLessEqual(x2[-1], 0.5 - graphics.FACE_HALF + 0.01)

    def test_split_words(self):
        """EK-020: three words on both sides of his head, nothing where it is."""
        with tempfile.TemporaryDirectory() as d:
            x, _ = self.drawn(d, 'behind', {'text': 'SITA AUR RAM'}, split=True)
            self.assertFalse(((x > 0.365) & (x < 0.635)).any())
            self.assertTrue((x < 0.36).any() and (x > 0.64).any())


if __name__ == '__main__':
    unittest.main()
