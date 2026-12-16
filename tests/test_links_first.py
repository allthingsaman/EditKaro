"""2.1.0, "your links first": his links are always among the first 4 candidates the judge sees, a reference in
project.json reaches every place of that person (whole words only), and a new link marks only those places to be
searched again. Made-up Ramayan names and links."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro import broll  # noqa: E402


def cand(asset, at=0.0):
    return {'asset': asset, 'at': at, 'title': asset}


def place(iid, who=None, title=None, what='a scene', **kw):
    subj = {k: v for k, v in (('who', who), ('title', title)) if v}
    return {'id': iid, 'what': what, 'subject': subj, **kw}


PROJECT = {'references': [{'for': 'Sita', 'url': 'https://youtu.be/sita1'},
                          {'for': 'Hanuman (Dara Singh)', 'url': 'https://youtu.be/hanu1'}]}


class GivenFirst(unittest.TestCase):
    def test_a_given_link_pushed_to_the_bottom_comes_back_into_the_first_four(self):
        cands = [cand('a'), cand('b'), cand('c'), cand('d'), cand('mine1')]
        out = broll.given_first(cands, {'mine1'})
        self.assertIn('mine1', [c['asset'] for c in out[:4]])
        self.assertEqual(out[0]['asset'], 'a')                     # the best other find stays first
        self.assertEqual(len(out), 5)                              # nothing lost

    def test_a_link_with_no_candidate_gets_its_best_moment(self):
        out = broll.given_first([cand('a'), cand('b'), cand('c'), cand('d')], {'m'}, [cand('m', 3.0)])
        self.assertIn('m', [c['asset'] for c in out[:4]])

    def test_each_of_two_links_is_there_and_one_other_find_stays(self):
        cands = [cand('a'), cand('b'), cand('c'), cand('d'), cand('m1'), cand('m2')]
        out = broll.given_first(cands, {'m1', 'm2'})
        top = [c['asset'] for c in out[:4]]
        self.assertIn('m1', top)
        self.assertIn('m2', top)
        self.assertEqual(top[0], 'a')

    def test_nothing_changes_without_links(self):
        cands = [cand('a'), cand('b')]
        self.assertEqual(broll.given_first(cands, set()), cands)


class References(unittest.TestCase):
    def test_a_reference_reaches_every_place_of_that_person_and_no_other(self):
        sita = [place('P1', who='Sita (Deepika)'), place('P2', who='Sita'), place('P3', what='Sita at the river')]
        other = [place('P4', who='Ram (Arun Govil)'), place('P5', title='Ramayan')]
        for it in sita:
            self.assertEqual(broll.reference_links(it, PROJECT), ['https://youtu.be/sita1'], it['id'])
        for it in other:
            self.assertEqual(broll.reference_links(it, PROJECT), [], it['id'])

    def test_whole_words_only_ram_is_not_ramayan(self):
        proj = {'references': [{'for': 'Ram', 'url': 'https://youtu.be/ram1'}]}
        self.assertEqual(broll.reference_links(place('P1', title='Ramayan'), proj), [])
        self.assertEqual(broll.reference_links(place('P2', who='Ram (Arun Govil)'), proj), ['https://youtu.be/ram1'])

    def test_the_subject_wins_over_the_words(self):
        it = place('P1', who='Ravan', what='Ravan laughs while Sita watches')
        self.assertEqual(broll.reference_links(it, PROJECT), [])

    def test_the_actors_name_or_the_main_word_matches(self):
        self.assertEqual(broll.reference_links(place('P1', who='Hanuman'), PROJECT), ['https://youtu.be/hanu1'])
        self.assertEqual(broll.reference_links(place('P2', who='the monkey god (Dara Singh)'), PROJECT),
                         ['https://youtu.be/hanu1'])

    def test_effective_sources_keep_the_planners_links_and_add_no_double(self):
        it = place('P1', who='Sita', sources=['https://youtu.be/own', 'https://youtu.be/sita1'])
        self.assertEqual(broll.effective_sources(it, PROJECT), ['https://youtu.be/own', 'https://youtu.be/sita1'])
        self.assertIsNone(broll.effective_sources(place('P9', who='Ravan'), PROJECT))


class NewLinkSearchesAgain(unittest.TestCase):
    def test_only_the_places_of_that_person_are_marked(self):
        items = [place('P1', who='Sita', sources=['https://youtu.be/sita1']),
                 place('P2', who='Sita (Deepika)', sources=['https://youtu.be/sita1']),
                 place('P3', who='Ravan')]
        finds = {'P1': {'sources': None}, 'P2': {'sources': None}, 'P3': {'sources': None}}
        line = broll.links_news(items, finds)
        self.assertIn('2 places searched again', line)
        self.assertIn('Sita', line)
        self.assertNotIn('P3', line)

    def test_nothing_new_says_nothing(self):
        items = [place('P1', who='Sita', sources=['u'])]
        self.assertEqual(broll.links_news(items, {'P1': {'sources': ['u']}}), '')
        self.assertEqual(broll.links_news(items, {}), '')            # not searched yet: the normal search


if __name__ == '__main__':
    unittest.main()
