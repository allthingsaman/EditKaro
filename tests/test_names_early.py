"""2.1.0: the names check right after takes (captions --names) and the NOTE for a name with no picture."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from editkaro import broll, captions


def W(w, s):
    return {'w': w, 's': s, 'e': s + 0.3, 'p': 0.99}


SAID = ['Aaj', 'Ram', 'ki', 'baat.', 'Ravan', 'bahut', 'bura', 'tha.', 'Ram', 'ne', '14', 'saal', 'jungle', 'mein',
        'kaate', 'aur', 'do', 'hazaar', 'log', 'aaye.', 'Phir', 'sita', 'mili', 'aur', 'Ravan', 'hara.']
WORDS = [W(w, i * 1.0) for i, w in enumerate(SAID)]


def project(d, reader=None, refs=None):
    d = Path(d)
    (d / 'transcript').mkdir(parents=True)
    (d / 'transcript' / 'words.json').write_text(json.dumps(WORDS), encoding='utf-8')
    (d / 'project.json').write_text(json.dumps({'references': refs or []}), encoding='utf-8')
    if reader:
        (d / 'read').mkdir()
        (d / 'read' / 'reader.json').write_text(json.dumps(reader), encoding='utf-8')
    return d


class Names(unittest.TestCase):
    def test_names_numbers_grouped_with_times(self):
        with tempfile.TemporaryDirectory() as t:
            d = project(Path(t) / 'p')
            names, nums = captions.names_list(d)
            nd = dict(names)
            self.assertEqual(nd['Ravan'], [4.0, 24.0])
            self.assertNotIn('Aaj', nd)                       # starts a sentence
            self.assertNotIn('Phir', nd)
            self.assertEqual(dict(nums)['14'], [10.0])
            self.assertEqual(dict(nums)['do hazaar'], [16.0])  # with the word before it

    def test_known_name_found_even_without_its_capital(self):
        with tempfile.TemporaryDirectory() as t:
            d = project(Path(t) / 'p', reader={'subjects': [{'name': 'Sita', 'kind': 'character'}]})
            self.assertIn('sita', dict(captions.names_list(d)[0]))   # shown as heard: the capital is missing

    def test_report_is_short_and_has_the_fixword_line(self):
        with tempfile.TemporaryDirectory() as t:
            d = project(Path(t) / 'p')
            text = '\n'.join(captions.names_report(d))
            self.assertIn('Ravan x2: 0:04.0, 0:24.0', text)
            self.assertIn('fixword p "wrong" "right" --at', text)


class NoPicture(unittest.TestCase):
    def plan(self, what):
        return {'items': [{'id': 'B1', 'type': 'broll', 'what': what, 'look_for': [], 'subject': {'who': ''}}]}

    def test_note_when_a_character_has_no_item_and_none_when_named(self):
        reader = {'subjects': [{'name': 'Sita', 'kind': 'character'}, {'name': 'Ram', 'kind': 'character'},
                               {'name': 'Ramayan', 'kind': 'film'}]}
        with tempfile.TemporaryDirectory() as t:
            d = project(Path(t) / 'p', reader=reader)
            got = dict(broll.names_without_picture(d, self.plan('Ram with his bow'), None))
            self.assertEqual(list(got), ['Sita', 'Ravan'])    # Ram is shown (whole word), a film needs none, Ravan is said twice
            self.assertEqual(got['Sita'], [21.0])
            self.assertEqual([n for n, _ in broll.names_without_picture(d, self.plan('Sita and Ram and Ravan'), None)], [])

    def test_a_dropped_item_does_not_count_and_whole_words_only(self):
        reader = {'subjects': [{'name': 'Ram', 'kind': 'character'}]}
        with tempfile.TemporaryDirectory() as t:
            d = project(Path(t) / 'p', reader=reader)
            plan = self.plan('the Ramayan poster')
            self.assertIn('Ram', [n for n, _ in broll.names_without_picture(d, plan, None)])
            plan = self.plan('Ram'); plan['items'][0]['dropped'] = 'cut'
            self.assertIn('Ram', [n for n, _ in broll.names_without_picture(d, plan, None)])

    def test_without_a_reader_names_said_twice(self):
        with tempfile.TemporaryDirectory() as t:
            d = project(Path(t) / 'p')
            got = [n for n, _ in broll.names_without_picture(d, self.plan('Ram'), None)]
            self.assertEqual(got, ['Ravan'])                  # Ram is shown; Ravan is said twice; Sita once


if __name__ == '__main__':
    unittest.main()
