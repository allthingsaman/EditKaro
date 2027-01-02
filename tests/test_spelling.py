"""1.0.0: Hinglish captions spelled the way creators type (ClipKaro's table), and the caption check."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from editkaro import captions, fixword
from editkaro.common import load_json, save_json

HINGLISH = 'Hub84/faster-whisper-hinglish-prime'


def W(w, s):
    return {'w': w, 's': s, 'e': s + 0.3, 'p': 0.99}


class Respell(unittest.TestCase):
    def test_textbook_spellings_become_house_spellings_punctuation_and_capitals_kept(self):
        t = {k: v for k, v in captions.RESPELL.items() if v != k}
        self.assertEqual(captions.respelled('nahin,', t), 'nahi,')
        self.assertEqual(captions.respelled('Achchha!', t), 'Accha!')
        self.assertEqual(captions.respelled('"kyonki', t), '"kyunki')
        self.assertEqual(captions.respelled('film', t), 'film')                 # not in the table: as heard
        self.assertEqual(captions.respelled('नहीं', t), 'नहीं')                   # Devanagari: as heard
        self.assertEqual(captions.respelled('nahin', {}), 'nahin')               # no table: as heard

    def test_only_for_the_hinglish_model_s_transcript_and_switchable(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'project.json').write_text(json.dumps({'asr_model': HINGLISH}), encoding='utf-8')
            with mock.patch.object(captions, 'settings', return_value={}):
                self.assertEqual(captions.spelling(pdir).get('vahaan'), 'wahan')
            with mock.patch.object(captions, 'settings', return_value={'captions_respell': False}):
                self.assertEqual(captions.spelling(pdir), {})
            (pdir / 'project.json').write_text(json.dumps({'asr_model': 'large-v3-turbo'}), encoding='utf-8')
            with mock.patch.object(captions, 'settings', return_value={}):
                self.assertEqual(captions.spelling(pdir), {})                    # English letters = English words

    def test_a_word_claude_corrected_is_spelled_like_the_others(self):
        """EK-055: nine "nahin" beside nineteen "nahi" in one video: every corrected word kept the way it was typed."""
        t = {**captions.RESPELL, **captions.RESPELL_MORE}
        words = [W('kuchh', 0.0), W('ismen', 1.0), W('pagle', 2.0), W('Raam', 3.0)]
        show = lambda ws: [captions._word(w, 'as_heard', t) for w in ws]
        for i, right in enumerate(('kuchh', 'Ismen', 'paagal', 'Raam')):
            words, _ = fixword.replace_at(words, i, 1, right, True, fixword.CLAUDE)
        self.assertEqual(show(words), ['kuch', 'Ismein', 'pagal', 'Raam'])        # (a name stays as it was written)
        his = words
        for i, right in enumerate(('kuchh', 'Ismen', 'paagal')):
            his, _ = fixword.replace_at(his, i, 1, right, True)
        self.assertEqual(show(his)[:3], ['kuchh', 'Ismen', 'paagal'])             # (he typed it himself: letter for letter, also over Claude's)
        self.assertEqual(show([{**W('kuchh', 0.0), 'fixed': True}]), ['kuchh'])   # (a video from before stays as it is)
        self.assertEqual(show([W('Bhaagy', 0.0)]), ['Bhagya'])

    def test_whose_correction_it_is(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'lanka'
            for args, by in (((), 'EditKaro'), (('--as-written',), None), (('--his',), None)):
                save_json(pdir / 'project.json', {'asr_model': HINGLISH, 'sources': []})
                save_json(pdir / 'transcript' / 'words.json', [W('kuch', 0.0), W('bhi', 0.4)])
                with mock.patch.object(fixword, 'project_dir', lambda name: pdir), mock.patch('sys.argv', ['fixword', 'lanka', 'kuch', 'kuchh', *args]), \
                        mock.patch('editkaro.heardnames.learn', return_value=[]), contextlib.redirect_stdout(io.StringIO()):
                    fixword.main()
                self.assertEqual(load_json(pdir / 'transcript' / 'words.json')[0].get('by'), by)

    def test_a_word_the_model_gave_no_length_stays_in_the_captions(self):
        tl = {'fps': '25', 'width': 1280, 'height': 720, 'frames': 250,
              'tracks': {'V1': [{'id': 1, 'rec_f': 0, 'len_f': 250, 'range': [0.0, 10.0], 'src': 'S1', 'src_in': 0.0}]}}
        def none(w, s):
            return {'w': w, 's': s, 'e': s, 'p': 0.9}
        words = [W('Sita', 1.0), none('ki', 1.4), W('khoj', 1.5), W('Lanka.', 5.0), *[none(x, 6.0) for x in 'Lanka jal gayi. Lanka jal'.split()], W('gayi.', 6.5)]
        with mock.patch('editkaro.broll.clean_at', lambda t, s: s):
            self.assertEqual([c[2] for c in captions.cues(tl, words, script='as_heard', table={})], ['Sita ki khoj', 'Lanka.', 'gayi.'])
            self.assertEqual([w['w'] for _, _, w in captions.kept_words(tl, words)], ['Sita', 'khoj', 'Lanka.', 'gayi.'])      # (the listening check: as before)

    def test_the_caption_check_lists_each_line_with_its_recording_second(self):
        tl = {'fps': '25', 'width': 1280, 'height': 720, 'frames': 250,
              'tracks': {'V1': [{'media': 'm1', 'src_in': 10.0, 'src_out': 20.0, 'rec_f': 0, 'len_f': 250}]}}
        words = [W('Vahaan', 10.5), W('kuchh', 10.9), W('nahin', 11.3), W('tha.', 11.7), W('Dune', 14.0), W('dekhi.', 14.4)]
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'transcript').mkdir()
            (pdir / 'transcript' / 'words.json').write_text(json.dumps(words), encoding='utf-8')
            (pdir / 'project.json').write_text(json.dumps({'asr_model': HINGLISH}), encoding='utf-8')
            with mock.patch.object(captions, 'settings', return_value={}), \
                    mock.patch('editkaro.broll.word_span', lambda tl, w: (w['s'] - 10.0, w['e'] - 10.0)):
                lines = captions.check_lines(pdir, tl)
        self.assertEqual([(r, t) for r, c, t in lines], [(10.5, 'Wahan kuch nahi tha.'), (14.0, 'Dune dekhi.')])


if __name__ == '__main__':
    unittest.main()
