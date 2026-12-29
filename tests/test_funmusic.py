"""EK-045, more music: a piece is checked before it goes on the shelf (it plays, it is no copy, nobody sings in it), and the shelf offers what
his videos did not have yet. Made-up tunes in a folder of the test; nothing online, no model, never his own library.

    python run.py test
"""
import sys
import unittest
import wave
from datetime import datetime
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun, funfetch, funlib, funmusic  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_fun import Work, ff  # noqa: E402

SR = 22050


def tune(path, seed, s=30, bpm=120, before=0.0, quiet=None, loud=0.5):
    """A made-up tune: chords from a list of its own, a click on every beat. before: seconds of silence first; quiet: (from, to) without a sound."""
    rng = np.random.default_rng(seed)
    beat, x = int(SR * 60 / bpm), np.zeros(int(SR * s))
    for k, a in enumerate(range(0, len(x) - beat, beat)):
        if k % 2 == 0:
            notes = 220 * 2 ** (rng.choice(12, 3, replace=False) / 12)
        t = np.arange(beat) / SR
        x[a:a + beat] += sum(np.sin(2 * np.pi * n * t) for n in notes) / 3 * np.exp(-2 * t) * 0.6
        x[a:a + 600] += rng.normal(0, 0.5, 600) * np.exp(-np.arange(600) / 120)
    if quiet:
        x[int(quiet[0] * SR):int(quiet[1] * SR)] = 0
    x = np.concatenate([np.zeros(int(before * SR)), x]) * loud
    with wave.open(str(path), 'wb') as w:
        w.setparams((1, 2, SR, 0, 'NONE', ''))
        w.writeframes((np.clip(x, -1, 1) * 32000).astype(np.int16).tobytes())
    return path


class TheCheck(Work):
    def test_a_beat_is_counted(self):
        for bpm in (90, 128):
            f = funmusic.facts(tune(self.dir / f'{bpm}.wav', 1, bpm=bpm))
            self.assertLess(min(abs(f['bpm'] / bpm - k) for k in (0.5, 1, 2)), 0.03, (bpm, f['bpm']))
            self.assertGreater(f['beat'], 0.12)

    def test_the_same_piece_saved_differently(self):
        a = tune(self.dir / 'a.wav', 1)
        ff('-i', a, '-af', 'volume=0.4,adelay=2300', '-ar', 44100, '-c:a', 'libmp3lame', '-b:a', '64k', self.dir / 'copy.mp3')
        one, copy, other = (funmusic.facts(p) for p in (a, self.dir / 'copy.mp3', tune(self.dir / 'b.wav', 2)))
        self.assertGreater(funmusic.alike(one['notes'], copy['notes']), funmusic.SAME)
        self.assertLess(funmusic.alike(one['notes'], other['notes']), funmusic.SAME)
        self.assertIn('the same piece as pushpak', funmusic.why_not(copy, {'pushpak': one}))
        self.assertEqual(funmusic.why_not(other, {'pushpak': one}), '')

    def test_what_stays_out(self):
        self.assertIn('s long', funmusic.why_not(funmusic.facts(tune(self.dir / 'a.wav', 1, s=3))))
        self.assertIn('silen', funmusic.why_not(funmusic.facts(tune(self.dir / 'b.wav', 1, quiet=(10, 17)))))
        silent = self.dir / 'c.wav'
        ff('-f', 'lavfi', '-i', 'anullsrc=r=22050:cl=mono:d=20', silent)
        self.assertIn('silent', funmusic.why_not(funmusic.facts(silent)))
        sung = {**funmusic.facts(tune(self.dir / 'd.wav', 1)), 'voice': 0.4}
        self.assertIn('sings', funmusic.why_not(sung))
        self.assertEqual(funmusic.why_not(sung, voice=True), '')           # (a chant he asked for)

    def test_warnings_only(self):
        f = {'s': 60, 'beat': 0.05, 'moods': {'sad': 0.03, 'tender': 0.02, 'happy': 0.001}}
        self.assertEqual(funmusic.doubts(f, 'chase'), ['hardly a beat in it', 'sounds sad or tender to the sound model'])
        self.assertEqual(funmusic.doubts(f, 'sad'), [])

    def test_fetched_music_is_checked_and_made_small(self):
        fun.save({'id': 'pushpak', 'name': 'Pushpak', 'what': 'Epic', 'feeling': 'win', 'kind': 'music', 's': 30, 'in': 0, 'path': str(tune(self.dir / 'pushpak.wav', 1))})
        funfetch.home().mkdir(parents=True, exist_ok=True)
        said = {'mood': 'chase', 'credit': '"Vanar Sena" by Nala', 'licence': 'CC BY 4.0', 'page': 'https://x.example/p'}
        for k, seed in (('new', 2), ('copy', 1), ('again', 2)):
            tune(funfetch.home() / f'{k}.wav', seed, before=1.0 if k == 'copy' else 0)
            funfetch.keep(**{k: {'url': f'https://x.example/{k}', 'title': {'new': 'Vanar Sena'}.get(k, k), 'file': f'{k}.wav', 'bpm': 120, **said}})
        heard = []
        self.assertEqual(funfetch.take_music(say=heard.append), 1)
        rows = {r['id']: r for r in funlib.rows()}
        self.assertEqual(set(rows), {'pushpak', 'vanar-sena'})
        r = rows['vanar-sena']
        self.assertEqual((Path(r['path']).suffix, Path(r['path']).parent.name, r['credit'], r['source']), ('.mp3', 'chase', said['credit'], said['page']))
        self.assertTrue(Path(r['path']).exists())
        self.assertEqual(r['fetch'], {'url': 'https://x.example/new', 'way': 'file', 'piece': None})      # (removed with the library, it comes back the same way)
        self.assertEqual(sum('left out' in x and 'the same piece as' in x for x in heard), 2)          # (of what is there, and of what came with it)
        self.assertEqual({k: v['bpm'] for k, v in funmusic.known().items()}['vanar-sena'], 120)
        self.assertEqual(funfetch.take_music(say=heard.append), 0)                                      # (each is decided once)
        self.assertIn('MUSIC: 2 pieces by 2 makers', funmusic.report()[0])
        self.assertIn('about 120 beats a minute; nala; new', '\n'.join(funmusic.report('chase')))

    def test_what_he_threw_out_does_not_come_back(self):
        fun.save({'id': 'pushpak', 'name': 'Pushpak', 'what': 'Epic', 'feeling': 'win', 'kind': 'music', 's': 30, 'in': 0, 'gone': True, 'path': str(tune(self.dir / 'pushpak.wav', 1))})
        left, good = funmusic.check({'x': (tune(self.dir / 'x.wav', 1), {})}, say=lambda s: None)
        self.assertEqual((list(left), good), (['x'], {}))

    def test_the_facts_are_made_once(self):
        fun.save({'id': 'pushpak', 'name': 'Pushpak', 'what': 'Epic', 'feeling': 'win', 'kind': 'music', 's': 30, 'in': 0, 'path': str(tune(self.dir / 'pushpak.wav', 1))})
        first = funmusic.of_the_shelf(funlib.rows(), say=lambda s: None)
        with mock.patch.object(funmusic, 'facts', side_effect=AssertionError('measured again')):
            self.assertEqual(funmusic.of_the_shelf(funlib.rows()), first)
        self.assertEqual(set(load_json(funmusic.file_())['pieces']), {'pushpak'})


class TheOrder(Work):
    def piece(self, name, maker='Narad', mood='sad', **more):
        f = self.dir / f'{name}.mp3'
        f.touch()
        return fun.save({'id': name, 'name': name, 'what': f'Calm, Somber. {name} by the river.', 'feeling': mood, 'kind': 'music', 's': 90.0, 'path': str(f), 'credit': f'"{name}" by {maker}\nCC BY 4.0', **more})

    def video(self, name, day, *things):
        with mock.patch.object(funlib.datetime, 'datetime', mock.Mock(now=lambda: datetime(2026, 1, day))):
            funlib.used(name, [{'id': f'M{k}', 'item': t} for k, t in enumerate(things)])

    def ids(self, project='lanka-10min'):
        return [r['id'] for r in funlib.in_order(fun.shelf(), project)]

    def test_the_least_used_first(self):
        for n in ('angad', 'bali', 'chandra', 'dhanush'):
            self.piece(n)
        for k, had in enumerate((('angad', 'bali'), ('angad',), (), (), ()), 1):
            self.video(f'stream-{k}-10min', k, *had, 'chandra' if k > 2 else 'nobody')
        self.assertEqual(self.ids(), ['dhanush', 'bali', 'angad', 'chandra'])       # (new; in one video; in two; in his last three videos)

    def test_two_versions_are_one_video(self):
        for n in ('angad', 'bali', 'chandra', 'dhanush'):
            self.piece(n)
        self.video('setu-15min', 1, 'angad')
        for k in range(2, 5):
            self.video(f'lanka-10min{"-%d" % k if k > 2 else ""}', k, 'bali')
        self.assertEqual(set(funlib.lately('new-10min')), {'angad', 'bali'})
        self.assertEqual(funlib.lately('lanka-10min-9'), {'angad': 'setu-15min'})   # (its own older version doesn't count against it)
        with mock.patch.object(funmusic, 'settings', lambda: {'music_new_first': False}):
            self.assertEqual(set(funlib.lately('new-10min')), {'bali'})             # (as before: three versions filled all three places)

    def test_not_two_of_one_maker_side_by_side(self):
        for k in range(4):
            self.piece(f'narad-{k}')
        for k in range(2):
            self.piece(f'tumburu-{k}', maker='Tumburu')
        for project in ('a-10min', 'b-10min', 'c-10min'):
            first = [i[:-2] for i in self.ids(project)][:4]
            self.assertTrue(all(a != b for a, b in zip(first, first[1:])), first)

    def test_every_video_begins_with_another_one_but_always_the_same(self):
        for k in range(12):
            self.piece(f'piece-{k:02}')
        self.assertEqual(self.ids('a-10min'), self.ids('a-10min'))
        self.assertEqual(self.ids('a-10min'), self.ids('a-10min-2'))
        self.assertGreater(len({self.ids(f'video-{k}-10min')[0] for k in range(8)}), 3)

    def test_his_own_come_first_and_fading_ones_last(self):
        self.piece('angad', state='fading')
        self.piece('bali')
        self.piece('chandra', mine=True)
        self.assertEqual(self.ids(), ['chandra', 'bali', 'angad'])

    def test_switched_off_is_as_before(self):
        for n in ('dhanush', 'chandra', 'bali', 'angad'):
            self.piece(n)
        self.video('setu-15min', 1, 'angad')
        with mock.patch.object(funmusic, 'settings', lambda: {'music_new_first': False}):
            self.assertEqual(self.ids(), ['bali', 'chandra', 'dhanush', 'angad'])
            self.assertEqual(fun._short(fun.by_id('bali')), 'bali (90.0 s): Calm, Somber. bali by the river.')

    def test_a_piece_in_a_few_words(self):
        self.assertEqual(fun._short(self.piece('bali')), 'bali: calm, somber')
        self.assertEqual(fun._short(self.piece('setu', what='TV drama, big brass. The bridge is built.', s=31.0)), 'setu (31 s): TV drama, big brass')
        self.assertLessEqual(len(funmusic.short({'name': 'x', 'what': 'a very long line about the bridge of stones over the sea and more'})), 44)

    def test_whose_it_is(self):
        self.assertEqual([funmusic.maker_of({'credit': c}) for c in ('"Setu" Nala (nala.example)\nCC', '"Setu" by Nala\nCC', 'Setu, by Nala\nCC')], ['nala'] * 3)
        self.assertEqual(funmusic.maker_of({'source': 'https://x.example'}), 'https://x.example')


if __name__ == '__main__':
    unittest.main()
