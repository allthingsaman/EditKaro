"""1.0.0: Hinglish captions spelled the way creators type (ClipKaro's table), and the caption check."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from editkaro import captions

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
