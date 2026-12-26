"""EK-032 phase 3: dates, places and a line of years in a documentary. Made-up Ramayan examples."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from editkaro import graphics, whenwhere as ww
from editkaro.common import save_json

LINES = ['Ye kahani Ayodhya se shuru hoti hai', 'Saal 1453 ki baat nahi, bahut purani', 'Dasve din Kumbhakaran gir gaya', 'Phir 1498 aur 1526 aaya',
         'और अयोध्या में दिवाली मनी', 'aur 326 BCE mein Sikandar']


def when(date='', place='', line='L2', **k):
    return {'id': 'G1', 'kind': 'when', 'words': {'date': date, 'place': place}, 'anchor': {'line': line, 'say': 'x'}, 'at': {'t': 5.0}, **k}


def years(ats, now, unit='year', **k):
    return {'id': k.pop('id', 'G2'), 'kind': 'years', 'unit': unit, 'now': now, 'at': {'t': k.pop('t', 10.0)},
            'points': [{'at': a, 'label': f'point {a}'} for a in ats], **k}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name)
        save_json(self.p / 'project.json', {'genre': 'documentary'})
        save_json(self.p / 'transcript' / 'sentences.json', [{'n': k, 'text': t} for k, t in enumerate(LINES, 1)])

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, *items, total=600.0):
        with mock.patch.object(graphics, 'ready', lambda: (True, '')):
            return graphics.check({'graphics': list(items)}, total, None, ww.Said(self.p))[0]


class TheMarks(Base):
    def test_only_in_a_documentary_or_a_voice_alone(self):
        self.assertTrue(ww.on(self.p))
        self.assertIn('when (date/place)', graphics.input_line(self.p))
        save_json(self.p / 'project.json', {'genre': 'movie-review'})
        self.assertFalse(ww.on(self.p))
        self.assertEqual(ww.polish_line(self.p), '')
        self.assertNotIn('when (', graphics.input_line(self.p))             # any other video's input: as it was
        self.assertNotIn('years', graphics.input_line(self.p))
        save_json(self.p / 'project.json', {'genre': 'other', 'voice_only': True})
        self.assertTrue(ww.on(self.p))

    def test_the_readers_marks_and_the_plans_changes(self):
        save_json(self.p / 'read' / 'reader.json', {'lines': [
            {'line': 'L1', 'mark': 'when', 'note': 'Ayodhya'}, {'line': 'L1', 'mark': 'scene', 'note': 'x'},
            {'line': 'L3', 'mark': 'when', 'note': 'Day 10 · Lanka'}, {'line': 'L4', 'mark': 'when'}]})
        self.assertEqual(ww.marks(self.p), {1: 'Ayodhya', 3: 'Day 10 · Lanka'})
        self.assertIn('L3 Day 10 · Lanka', ww.polish_line(self.p))
        self.assertEqual(len(ww.problems_of({'lines': [{'line': 'L4', 'mark': 'when'}]})), 1)
        save_json(self.p / 'brief.json', {'marks': [{'line': 'L3', 'mark': 'none'}, {'line': 'L2', 'mark': 'when', 'note': 'Lanka'}]})
        self.assertEqual(ww.marks(self.p), {1: 'Ayodhya', 2: 'Lanka'})


class OnlyWhatHeSays(Base):
    def test_a_date_or_a_place_he_says(self):
        self.assertEqual(self.problems(when('1453', '')), [])
        self.assertEqual(self.problems(when('1453', 'Ayodhya')), [])                          # said in the line before
        self.assertEqual(self.problems(when('about 326 BCE', '', 'L6')), [])

    def test_one_nobody_said_stops_with_its_words(self):
        got = self.problems(when('1455', 'Kishkindha'))
        self.assertEqual(len(got), 2)
        self.assertIn('"1455" is not said at L2', got[0])
        self.assertIn('"Kishkindha"', got[1])
        self.assertEqual(len(self.problems(when())), 1)                                       # an empty card
        self.assertEqual(self.problems(when('Day 10', '', 'L3'))[0].count('not said'), 1)     # "dasve din": in other words ...
        self.assertEqual(self.problems(when('Day 10', '', 'L3', said='L3')), [])              # ... the line he says it in
        self.assertEqual(len(self.problems(when('Day 10', '', 'L3', said='L99'))), 1)         # there is no such line

    def test_the_readers_mark_and_an_accepted_proof_count(self):
        save_json(self.p / 'read' / 'reader.json', {'lines': [{'line': 'L3', 'mark': 'when', 'note': 'Day 10 · Lanka'}]})
        self.assertEqual(self.problems(when('Day 10', 'Lanka', 'L3')), [])
        save_json(self.p / 'proof.json', {'facts': [{'state': 'ready', 'claim': 'the temple of 1528'}, {'state': 'blocked', 'claim': 'the year 1777'}]})
        self.assertEqual(self.problems(when('1528')), [])
        self.assertEqual(len(self.problems(when('1777'))), 1)


class TheLine(Base):
    def test_a_wrong_order_is_refused_with_the_two_years(self):
        got = self.problems(years([1453, 1526, 1498], 1526))
        self.assertEqual(len(got), 1)
        self.assertIn('out of order: 1498 comes after 1526', got[0])
        self.assertIn('from the oldest to the newest', got[0])
        self.assertIn('out of order', self.problems(years([1453, 1453, 1498], 1453))[0])

    def test_what_else_is_refused(self):
        self.assertIn('3 to 8 "points"', self.problems(years([1453, 1498], 1453))[0])
        self.assertIn('there was no year 0', self.problems(years([0, 1453, 1498], 1453))[0])
        self.assertIn('"now" must be one of its points', self.problems(years([1453, 1498, 1526], 1500))[0])
        self.assertIn('1777 is not said', self.problems(years([1453, 1498, 1777], 1453))[0])
        self.assertIn('names no years line', self.problems({'id': 'G9', 'kind': 'years', 'again': 'G8', 'now': 3, 'at': {'t': 3.0}})[0])
        self.assertIn('"unit" must be', self.problems(years([1453, 1498, 1526], 1453, unit='week'))[0])

    def test_a_good_one_and_the_same_line_later(self):
        first = years([-326, 1453, 1498, 1526], 1453)
        later = {'id': 'G5', 'kind': 'years', 'again': 'G2', 'now': 1526, 'at': {'t': 90.0}, 'words': {}}
        self.assertEqual(self.problems(first, later), [])
        a, b = ww.data(first, [first, later]), ww.data({**later}, [first, later])
        self.assertEqual((a['from'], a['to'], a['again']), (0, 1, False))
        self.assertEqual((b['from'], b['to'], b['again']), (1, 3, True))              # it goes on from where it stood
        self.assertEqual([p['x'] for p in a['points']], [p['x'] for p in b['points']])
        self.assertEqual(a['points'][0]['show'], '326 BCE')

    def test_days(self):
        it = years([1, 10, 11, 13, 18], 13, unit='day', words={'title': 'THE WAR IN LANKA'})
        self.assertEqual([p['show'] for p in ww.data(it, [it])['points']], ['Day 1', 'Day 10', 'Day 11', 'Day 13', 'Day 18'])

    def test_true_distances_or_a_break_you_can_see(self):
        self.assertEqual(ww.spread([1000, 1100, 1300, 1400]), ([0.0, 0.25, 0.75, 1.0], []))
        xs, cut = ww.spread([-326, 1192, 1453, 1498, 1526])
        self.assertEqual(cut, [0, 1])                                                  # the two long empty stretches
        self.assertAlmostEqual((xs[3] - xs[2]) / (xs[4] - xs[3]), 45 / 28, places=2)   # the rest keeps its true distances
        for ats in ([1, 2, 3, 4, 5, 6, 7, 1000], [1, 100, 101, 200, 201], [1, 2, 4, 8, 16, 32, 64, 128], [-2, 1, 3000], [1, 2, 3]):
            xs, cut = ww.spread(ats)
            self.assertEqual((xs[0], xs[-1], len(xs)), (0.0, 1.0, len(ats)))
            self.assertTrue(all(b - a >= min(ww.ROOM, .9 / (len(ats) - 1)) - 1e-3 for a, b in zip(xs, xs[1:])), (ats, xs))
        self.assertEqual(ww.spread([-1, 1, 2])[0], [0.0, 0.5, 1.0])                    # there was no year 0

    def test_the_line_comes_back_without_its_old_words(self):
        """The trial's critic read "Drona falls" at the moment Karna is killed: only the point he names now has its words."""
        page = (Path(graphics.__file__).parent.parent / 'assets' / 'graphics' / 'years.html').read_text(encoding='utf-8')
        self.assertIn('D.points[D.to].label', page)
        self.assertNotIn('D.points[D.from].label', page)

    def test_the_pages_font_has_the_labels_letters(self):
        self.assertIn('राम', graphics._words({'points': [{'show': '1987', 'label': 'राम'}]}))


if __name__ == '__main__':
    unittest.main()
