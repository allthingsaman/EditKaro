"""EK-041: a video made to entertain: no numbers but the moment, music that starts and stops with it, looks, a viewer's comment (never made up,
never a name), labels, an ending card, the chat of a stream. Made-up things drawn by ffmpeg; no internet, no model.

    python run.py test
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import chat, fun, funlib, funscene as fs, stream  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_fun import H, W, OnTheTimeline, TheRules, Work, colour_at, ff, frames_of  # noqa: E402

F, X = {'event': 'F01'}, {'event': 'X1'}


class Free(TheRules):
    """The rules' own tests run again in a video that is made to entertain, those about numbers aside."""

    def setUp(self):
        super().setUp()
        save_json(self.dir / 'project.json', {'stream': {'from': 'lanka'}})

    test_two_things_too_close = test_never_more_than_edited_videos_have = test_his_gaming_card_says_how_many_and_how_long = None
    test_a_stop_waits_for_the_end_of_the_sentence = None      # (its freeze has no sound)

    def sound(self, name='dhol', **more):
        return self.row(name, kind='sound', path=str(self.dir / f'{name}.wav'), **{'s': 1.0, **more})

    def test_which_videos(self):
        self.assertTrue(fun.entertaining(self.dir))
        with mock.patch.object(fun, 'settings', lambda: {'gaming_entertainment': False}):
            self.assertFalse(fun.entertaining(self.dir))
        save_json(self.dir / 'project.json', {'stream': {'from': 'lanka'}, 'gaming_kind': 'walkthrough'})
        self.assertFalse(fun.entertaining(self.dir))
        save_json(self.dir / 'project.json', {'gaming_kind': 'entertainment'})
        self.assertTrue(fun.entertaining(self.dir))
        save_json(self.dir / 'project.json', {})
        self.assertFalse(fun.entertaining(self.dir))

    def test_no_number_but_a_sound_with_every_joke(self):
        for k in range(6):
            self.sound(f'dhol{k}', s=2.0)
        many = [{'id': f'U{k}', 'kind': 'joke', 'text': f'joke {k}', 's': 1.0, 'item': f'dhol{k}', 'anchor': F, 'after': k * 1.2} for k in range(6)]
        self.assertEqual(self.check(*many, dur=180.0)[1], [])
        self.assertIn('without a sound', self.check({'id': 'U1', 'kind': 'joke', 'text': 'a', 'anchor': F})[1][0])
        self.row('mute', kind='full', sound=False, s=2.6)
        self.row('conch', kind='sound', s=1.0)
        clip = {'id': 'U1', 'kind': 'meme', 'item': 'mute', 'anchor': F}
        self.assertIn('a clip without sound', self.check(clip)[1][0])
        self.assertIn('is not a sound', self.check({**clip, 'with': 'mute'})[1][0])
        jobs, problems, _ = self.check({**clip, 'with': 'conch'})
        self.assertEqual((problems, jobs[0]['heard']['id']), ([], 'conch'))
        self.assertEqual(self.check({**clip, 'sound': False})[1], [])
        self.assertEqual(self.check({'id': 'U1', 'kind': 'black', 'sound': False, 'anchor': F})[1], [])
        save_json(self.dir / 'project.json', {'stream': {'from': 'lanka'}, 'gaming_kind': 'walkthrough'})
        self.assertIn('at most 2', ' '.join(self.check(*many, dur=180.0)[1]))

    def test_one_thing_on_the_picture_at_a_time(self):
        a, b = {'id': 'U1', 'kind': 'look', 'look': 'sad', 's': 3.0, 'anchor': F}, {'id': 'U2', 'kind': 'emoji', 'text': '😂', 'anchor': F, 'after': 2.0}
        self.assertIn('U2 starts while U1', self.check(a, b)[1][0])
        self.assertEqual(self.check(a, {**b, 'after': 3.0})[1], [])

    def test_a_boom_not_over_and_over(self):
        self.sound()
        two = [{'id': 'U1', 'kind': 'sound', 'item': 'dhol', 'anchor': F}, {'id': 'U2', 'kind': 'sound', 'item': 'dhol', 'anchor': F, 'after': 8.0}]
        self.assertIn('8 s before', self.check(*two)[1][0])
        self.assertEqual(self.check(two[0], {**two[1], 'anchor': X})[1], [])

    def test_a_still_picture_longer_than_its_sound_is_told(self):
        self.sound()                                            # (1 s)
        frozen = {'id': 'U1', 'kind': 'freeze', 'item': 'dhol', 'text': 'bas ek phal', 'anchor': X}
        self.assertRegex(' '.join(self.check({**frozen, 's': 3.0})[2]), r'U1 \(.*\): silent at its end')
        self.assertNotIn('silent at its end', ' '.join(self.check({**frozen, 's': 2.0})[2]))

    def test_stops_may_come_close_together(self):               # (his words, 27 Dec 2026: "don't hold back": the situation decides, no number)
        self.row(kind='full', s=2.0)
        got = self.check({'id': 'U1', 'kind': 'black', 'sound': False, 's': 1.0, 'anchor': F}, {'id': 'U2', 'kind': 'meme', 'item': 'duck', 'anchor': F, 'after': 4.0})
        self.assertEqual(got[1], [])
        self.assertNotIn('too often', ' '.join(got[2]))

    def test_what_the_last_videos_had_is_told(self):
        self.row(feeling='fail', kind='full', s=2.0)
        self.row('goose', feeling='fail', kind='full', s=2.0)
        funlib.used('kishkindha', [{'id': 'U1', 'item': 'duck'}])
        notes = self.check({'id': 'U1', 'kind': 'meme', 'item': 'duck', 'anchor': F})[2]
        self.assertIn('duck was in kishkindha too: another one? goose', ' '.join(notes))
        self.row('raagini', feeling='sad', strict='a strict owner')
        self.assertIn('known to be strict', ' '.join(self.check({'id': 'U1', 'kind': 'meme', 'item': 'raagini', 'anchor': F})[2]))

    def tune(self, name, mood):
        return self.row(name, kind='music', feeling=mood, path=str(self.dir / f'{name}.mp3'), s=90.0, **{'in': 0.0})

    def test_music_ends_with_its_moment(self):
        self.tune('veena', 'sad')
        self.tune('shankh', 'sad')
        self.sound(s=2.0)
        m = {'id': 'M1', 'kind': 'music', 'mood': 'sad', 'anchor': F}
        joke = {'id': 'U1', 'kind': 'joke', 'text': 'bas', 'item': 'dhol', 'anchor': F, 'after': 6.0}
        jobs, problems, _ = self.check(m, joke)
        self.assertEqual((problems, jobs[0]['s'], jobs[0]['stop']), ([], fs.MUSIC_S, False))
        self.assertAlmostEqual(self.check({**m, 'until': 'U1'}, joke)[0][0]['s'], 6.0 - fs.BEFORE_HIT)
        self.assertAlmostEqual(self.check({**m, 'until': X})[0][0]['s'], 60.0)       # (a minute at most)
        self.assertAlmostEqual(self.check({**m, 'until': 4})[0][0]['s'], 4.0)
        self.assertAlmostEqual(self.check({**m, 'anchor': {'line': 'L1', 'say': 'over'}, 'until': {'line': 'L1', 'say': 'today'}})[0][0]['s'], 13.95 - 11.45)
        self.assertIn('not another one', self.check({**m, 'until': 'U9'})[1][0])
        self.assertIn('too soon', self.check({**m, 'until': 0.3})[1][0])
        two = self.check(m, {**m, 'id': 'M2', 'after': 5.0})
        self.assertIn('M2: M1 still plays', two[1][0])
        self.assertNotEqual(two[0][0]['item'], two[0][1]['item'])                      # (never the same tune twice by itself)

    def test_music_that_isnt_there(self):
        m = {'id': 'M1', 'kind': 'music', 'anchor': F}
        self.assertIn('which music', self.check({**m, 'mood': 'spicy'})[1][0])
        jobs, problems, notes = self.check({**m, 'mood': 'love'})
        self.assertEqual((jobs, problems), ([], []))
        self.assertIn('no love music', notes[0])

    def test_a_comment_is_never_made_up(self):
        c = {'id': 'U1', 'kind': 'comment', 'anchor': F}
        self.assertIn('never made up', self.check({**c, 'text': 'bhai lanka mein aag laga do'})[1][0])
        self.assertEqual(self.check({**c, 'anchor': {'line': 'L1', 'say': 'today'}, 'text': 'jump over the big sea'})[1], [])      # (he read it out)
        with mock.patch.object(chat, 'texts', lambda p: ['bhai lanka mein aag laga do 🔥']):
            self.assertEqual(self.check({**c, 'text': 'bhai lanka mein aag laga do'})[1], [])

    def test_the_last_card(self):
        self.sound(s=2.0)
        jobs, problems, _ = self.check({'id': 'U1', 'kind': 'endcard', 'text': 'Ram Ram', 'item': 'dhol'})
        self.assertEqual((problems, jobs[0]['t'], jobs[0]['stop']), ([], 600.0, True))

    def test_the_brief(self):
        self.row(words='quack quack')
        self.tune('veena', 'sad')
        tl = {'duration': 600.0}
        with mock.patch.object(fun, 'on', lambda *a: True):
            text = '\n'.join(fun.lines(self.dir, tl))
            save_json(self.dir / 'project.json', {'stream': {'from': 'lanka'}, 'gaming_kind': 'walkthrough'})
            before = '\n'.join(fun.lines(self.dir, tl))
        for x in ('NO number', 'fake_sad', 'chase', 'MUSIC, sad: veena', 'CLIPS, funny: duck', '"quack quack"'):
            self.assertIn(x, text)
        self.assertIn('At most in these 10 minutes', before)
        self.assertNotIn('NO number', before)


class TheMoments(unittest.TestCase):
    def test_every_row_can_be_done(self):
        rows = fun.moments()
        self.assertGreaterEqual(len(rows), 25)
        for r in rows:
            self.assertEqual(len(r['choices']), 3, r['moment'])
            self.assertIn(r['feeling'], (*fun.FEELINGS, ''), r['moment'])
            self.assertIn(r['music'], (*funlib.MOODS, ''), r['moment'])
            look = r['look'].split()
            self.assertTrue(not look or look[0] in fs.LOOKS and (len(look) == 1 or look[1] in fs.TINTS), r['moment'])
        doc = (ROOT / 'docs' / 'knowledge' / 'gaming.md').read_text(encoding='utf-8')
        for r in rows:
            self.assertIn(f"| {r['means']} |", doc, 'the table in gaming.md is fun.table()')


class Laid(OnTheTimeline):
    test_a_joke_a_black_cut_a_freeze_and_a_sound = test_a_sticker_may_stop_the_video_too = test_what_falls_over_the_whole_picture_fills_it = test_off_leaves_nothing = None

    def test_the_licence_of_one_maker_is_said_once(self):
        got = fun.by_maker('"Veena" by Narad, CC BY 4.0\n"Mridang" by Narad, CC BY 4.0\n"Shankh" by Tumburu, his own licence\n"Veena" by Narad, CC BY 4.0\nThanks to Narad')
        self.assertEqual(got, '"Veena", "Mridang" by Narad, CC BY 4.0\n"Shankh" by Tumburu, his own licence\nThanks to Narad')

    def test_music_a_look_a_comment_and_a_label(self):
        f = self.dir / 'veena.wav'
        ff('-f', 'lavfi', '-i', 'sine=330:d=12', f)
        self.row('veena', kind='music', feeling='sad', path=str(f), s=12.0, credit='"Veena" by Narad,\nCC BY 4.0', **{'in': 0.0})
        self.sticker('hanuman')
        items = [{'id': 'M1', 'kind': 'music', 'mood': 'sad', 'anchor': F, 's': 4.0}, {'id': 'U1', 'kind': 'look', 'look': 'tint', 'colour': 'red', 's': 1.0, 'anchor': F, 'after': 0.5},
                 {'id': 'U2', 'kind': 'comment', 'text': 'lanka jala do', 's': 1.0, 'anchor': X}, {'id': 'U3', 'kind': 'meme', 'item': 'hanuman', 'label': 'Chat', 's': 1.0, 'anchor': X, 'after': 2.0}]
        with mock.patch.object(chat, 'texts', lambda p: ['lanka jala do']), mock.patch.object(fs, 'pictures', lambda t, f0, n, w, h: (np.full((h, w, 3), 90, np.uint8) for _ in range(n))):
            tl, sounds, report = self.build(items)
        self.assertEqual([(x['id'], x['rec_f'], x['len_f'], x['kind']) for x in tl['tracks']['A2']], [('M1', 125, 100, 'fun_music')], report)
        self.assertEqual([(x['id'], x['fun']) for x in tl['tracks']['V6']], [('U1', 'look'), ('U2', 'comment'), ('U3', 'meme')], report)
        look = tl['media']['fun-U1']
        self.assertEqual(frames_of(look['path']), 25)
        self.assertNotIn('frames_pattern', look)
        r, g, b = colour_at(look['path'], 20)
        self.assertGreater(r, g + 40)
        self.assertEqual(fun.description_credits(self.dir), 'Music:\n"Veena" by Narad, CC BY 4.0')
        rows = fun.story_rows(tl)
        self.assertIn('Sad music, 4 s: veena', [x[1] for x in rows])
        self.assertEqual(self.build(items[:1])[0]['tracks']['A2'][0]['len_f'], 100)      # (built again: once, not twice)

    def test_the_bed_makes_room(self):
        tl = {'fps': '25/1', 'tracks': {'A2': [{'rec_f': 100, 'len_f': 50, 'kind': 'fun_music'}, {'rec_f': 480, 'len_f': 50, 'kind': 'fun_music'}]}}
        got = fun.around({'media': 'bed', 'rec_f': 0, 'len_f': 500, 'src_in': 0.0, 'src_out': 20.0}, tl)
        self.assertEqual([(x['rec_f'], x['len_f'], x['src_in'], x['src_out']) for x in got], [(0, 100, 0.0, 4.0), (150, 330, 6.0, 19.2)])
        self.assertEqual(len(fun.around({'media': 'bed', 'rec_f': 0, 'len_f': 500, 'src_in': 0.0, 'src_out': 20.0}, {'fps': '25/1', 'tracks': {}})), 1)

    def test_every_look_keeps_the_size(self):
        pic = np.random.default_rng(1).integers(0, 255, (H, W, 3), np.uint8)
        for look in fs.LOOKS:
            out = list(fs.look_frames([pic] * 12, {'look': look, 's': 0.4}, W, H, 25))
            self.assertEqual((len(out), out[-1].shape, out[-1].dtype), (10, (H, W, 3), np.uint8), look)
        grey = list(fs.look_frames([pic] * 12, {'look': 'sad', 's': 0.4, 'weather': 'none'}, W, H, 25))[-1].astype(int)
        self.assertLess(np.abs(grey[..., 0] - grey[..., 2]).max(), 3)

    def test_a_name_is_never_on_a_comment(self):
        a, b = fs.comment_picture('lanka jala do', W * 4, H * 4), fs.comment_picture('lanka jala do ' * 6, W * 4, H * 4)
        self.assertGreater(b.shape[0], a.shape[0])
        self.assertEqual(a.shape[2], 4)
        self.assertEqual(fs.labels_of({'label': [{'text': str(k)} for k in range(5)]})[-1][0], '2')


class HowLoud(Work):
    def test_under_his_words_and_nearer_in_his_pauses(self):
        import soundfile as sf
        f = self.dir / 'veena.wav'
        ff('-f', 'lavfi', '-i', 'sine=330:d=12', f)
        out = fs.write_music({'path': str(f), 'max_m': -20.0}, 100.0, 6.0, [(100.0, 102.0), (102.3, 103.0)], self.dir / 'm.wav')
        x, sr = sf.read(str(out))
        self.assertEqual(len(x), 6 * sr)

        def db(a, b):
            return 20 * np.log10(np.sqrt(np.mean(np.square(x[int(a * sr):int(b * sr)]))) + 1e-9)
        self.assertAlmostEqual(db(3.8, 4.5) - db(0.5, 1.5), fs.PAUSE_DB - fs.UNDER_DB, delta=0.8)
        self.assertAlmostEqual(db(2.05, 2.25), db(0.5, 1.5), delta=0.8)                 # (a breath doesn't bring it up)

    def test_a_chase_starts_where_it_is_loud(self):
        f = self.dir / 'run.wav'
        ff('-f', 'lavfi', '-i', 'aevalsrc=if(lt(t\\,1)\\,0\\,if(lt(t\\,5)\\,0.2\\,0.5))*sin(2*PI*330*t):s=48000:d=12', f)
        self.assertAlmostEqual(fs.music_start(f), 0.95, delta=0.12)
        self.assertAlmostEqual(fs.music_start(f, 'chase'), 4.95, delta=0.12)


class TheChat(Work):
    LIVE = [{'replayChatItemAction': {'videoOffsetTimeMsec': str(ms), 'actions': [{'addChatItemAction': {'item': {kind: {
        'authorName': {'simpleText': 'Vibhishan'}, 'message': {'runs': runs}, **more}}}}]}} for ms, kind, runs, more in (
            (65000, 'liveChatTextMessageRenderer', [{'text': '@Sugriv lanka jala do bhai '}, {'emoji': {'emojiId': '🔥'}}], {}),
            (5000, 'liveChatPaidMessageRenderer', [{'text': 'setu kab banega'}], {'purchaseAmountText': {'simpleText': '₹40'}}),
            (7000, 'liveChatViewerEngagementMessageRenderer', [{'text': 'Live chat replay is on.'}], {}))]

    def test_words_and_times_no_names(self):
        got = chat.without_names(chat.read_live_chat([json.dumps(x) for x in self.LIVE] + ['not json']))
        self.assertEqual(got, [{'t': 5.0, 'text': 'setu kab banega', 'paid': '₹40'}, {'t': 65.0, 'text': 'lanka jala do bhai 🔥'}])
        self.assertEqual(chat.read_rechat([{'content_offset_seconds': 3, 'message': {'body': 'jai ho'}}, {'message': {}}]), [{'t': 3.0, 'text': 'jai ho'}])

    def test_kept_once_and_found_from_the_video(self):
        s = self.dir / 'lanka'
        save_json(s / 'project.json', {'stream_whole': {'link': 'https://example.org/watch?v=abc'}}) if s.mkdir() is None else None
        (self.dir / 'lanka-10min').mkdir()
        save_json(self.dir / 'lanka-10min' / 'project.json', {'stream': {'from': 'lanka'}})
        calls = []
        with mock.patch.object(chat, 'fetch', lambda link: calls.append(link) or [{'t': 1.0, 'text': 'setu kab banega'}]), mock.patch('builtins.print'):
            chat.ensure(s)
            chat.ensure(s)
        self.assertEqual(len(calls), 1)
        self.assertEqual(chat.texts(self.dir / 'lanka-10min'), ['setu kab banega'])
        self.assertNotIn('Vibhishan', chat.file_of(s).read_text(encoding='utf-8'))

    def test_a_site_that_doesnt_answer_stops_nothing(self):
        save_json(self.dir / 'project.json', {'stream_whole': {'link': 'x'}})
        with mock.patch.object(chat, 'fetch', side_effect=RuntimeError('no internet')), mock.patch('builtins.print'):
            self.assertEqual(chat.ensure(self.dir), [])
        self.assertFalse(chat.file_of(self.dir).exists())

    def test_the_page_of_a_stream(self):
        self.assertEqual(chat.link_of({'sources': [{'path': 'D:/x/aB3_efG-hij.mp4'}]}), 'https://www.youtube.com/watch?v=aB3_efG-hij')
        self.assertIsNone(chat.link_of({'sources': [{'path': 'D:/x/my holiday.mp4'}]}))

    def test_what_he_answers(self):
        words = [{'w': w, 's': 70 + 0.4 * k} for k, w in enumerate('achha lanka jala do bhai bol raha hai'.split())]
        m = [{'t': 65.0, 'text': 'lanka jala do bhai'}, {'t': 66.0, 'text': 'hello hello'}, *({'t': 60.0 + k / 9, 'text': f'spam {k}'} for k in range(40))]
        got = chat.marks(sorted(m, key=lambda x: x['t']), words, 0.0, 120.0)
        self.assertEqual(got, [(65.0, 'a viewer writes: "lanka jala do bhai", he answers')])
        self.assertEqual(chat.marks(m[1:2], words, 0.0, 120.0), [(66.0, 'a viewer writes: "hello hello"')])


class WhichKind(unittest.TestCase):
    def test_a_stream_entertains_until_he_says_walkthrough(self):
        with mock.patch.object(stream, 'settings', lambda: {}):
            self.assertTrue(stream.entertains({}))
            self.assertFalse(stream.entertains({'stream_whole': {'kind': 'walkthrough'}}))
        with mock.patch.object(stream, 'settings', lambda: {'gaming_entertainment': False}):
            self.assertFalse(stream.entertains({}))
            self.assertTrue(stream.entertains({'stream_whole': {'kind': 'entertainment'}}))


if __name__ == '__main__':
    unittest.main()
