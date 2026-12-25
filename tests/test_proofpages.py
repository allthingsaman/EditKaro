"""EK-025 phase 2 tests: from a fact's link to its page on V2. The numbers (his against the page's), one search for all the facts
without a link, the pages made and placed, what is said when one can't be shown, the credits, the storyboard, the critic. No
internet, no browser: the made-up project of test_proof.py and small PDFs made by the test.

    python run.py test
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import broll, critic, polish, proof, proofpages, triedpages  # noqa: E402
from editkaro import storyboard as sb  # noqa: E402
from tests.test_capture import make_pdf  # noqa: E402
from tests.test_proof import check, with_facts  # noqa: E402


class HisNumberAndThePages(unittest.TestCase):
    def test_the_numbers_of_a_text(self):
        def of(text):
            return [(round(a['value'], 2), a['kind'], a['money']) for a in proofpages.amounts(text)]
        self.assertEqual(of('Rs. 2,500 only'), [(2500, 'money', '₹')])
        self.assertEqual(of('₹1.5 lakh crore'), [(1.5e12, 'money', '₹')])
        self.assertEqual(of('500 crore rupees'), [(5e9, 'money', '₹')])
        self.assertEqual(of('US$ 5 billion'), [(5e9, 'money', '$')])
        self.assertEqual(of('24,000 verses'), [(24000, 'count', None)])
        self.assertEqual(of('२४,००० श्लोक'), [(24000, 'count', None)])
        self.assertEqual(of('seventy-eight episodes in 1987'), [(78, 'count', None), (1987, 'year', None)])
        self.assertEqual(of('45 per cent, 4.5% and one more'), [(45, 'percent', None), (4.5, 'percent', None)])
        self.assertEqual(of('5 Arab kings, the 3 crows'), [(5, 'count', None), (3, 'count', None)], 'no unit in the middle of a word')

    def test_his_against_the_pages(self):
        same = [('the Ramayan has 24,000 verses', 'It consists of nearly 24,000 shlokas'), ('500 crore', 'earned ₹5 billion worldwide'),
                ('it crossed 500 crore', 'collected ₹512.3 crore'), ('it began in 1987', 'aired from 25 January 1987'),
                ('78 episodes', 'ran for seventy-eight episodes'), ('45 percent', 'about 45.3 per cent of them')]
        for his, page in same:
            self.assertEqual(proofpages.compare(his, '', page)[0], 'same', (his, page))
        self.assertEqual(proofpages.compare('78 episodes', '', 'The serial had 80 episodes, from 1987'), ('differs', '78', '80'))
        self.assertEqual(proofpages.compare('it had 78 episodes', '78 episodes', 'The serial had 80 episodes')[1], '78 episodes')
        self.assertEqual(proofpages.compare('it began in 1987', '', 'aired from January 1988')[0], 'differs')
        self.assertEqual(proofpages.compare('500 crore', '', '₹450 crore')[0], 'differs')
        self.assertEqual(proofpages.compare('it crossed 500 crore', '', 'collected ₹700 crore')[0], 'differs')
        self.assertEqual(proofpages.compare('₹500 crore', '', 'made $500 crore')[0], 'differs', 'another money is another number')
        self.assertEqual(proofpages.compare('78 episodes', '', 'It is a famous serial')[0], 'missing')
        moon = 'an average of 238,855 miles (384,400 kilometers) from Earth'
        self.assertEqual(proofpages.compare('the Moon is 3.5 lakh km away', '3.5 lakh km', moon), ('differs', '3.5 lakh km', '384,400 kilometers'))
        self.assertEqual(proofpages.compare('the Moon is 3.84 lakh km away', '', moon)[0], 'same')
        self.assertEqual(proofpages.compare('it is 3.5 lakh km away', '', 'about 350,000 miles')[0], 'differs', 'kilometres are not miles')
        self.assertEqual(proofpages.compare('a 100 mile bridge', '', 'the bridge is 161 km long')[0], 'same')
        self.assertEqual(proofpages.compare('wo 14 saal ka vanvas', '', 'an exile of fourteen years')[0], 'same')
        self.assertEqual(proofpages.compare('it ran 2000 days', '', 'on air for 2000 days')[0], 'same')
        self.assertEqual(proofpages.compare('he wrote it himself', '', 'He wrote it in 1987')[0], 'none')


class OnePageAfterTheOther(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.pdir, _, _ = with_facts(self.d.name, minutes=1)
        for f, was in (('editkaro.proof.PER_MIN', 2.0), ('editkaro.proof.SHOW_S', (3.5, 5.0))):
            p = mock.patch(f, was)
            p.start()
            self.addCleanup(p.stop)
        check(self.pdir)
        self.pdf = make_pdf(Path(self.d.name) / 'book.pdf', [['About the Ramayan', 'The Ramayan has 24,000 verses in all.', 'The serial had 80 episodes.']])

    def fact(self, pid):
        return proof.entry(proof.load(self.pdir), pid)

    def make(self, **k):
        proofpages.make_all(self.pdir, quiet=True, **k)

    def place(self):
        plan = json.loads((self.pdir / 'plan.json').read_text())
        plan['items'] = [it for it in plan['items'] if it['type'] in ('proof', 'keep_face')]
        (self.pdir / 'plan.json').write_text(json.dumps(plan))
        with mock.patch('editkaro.broll.backup_library'), mock.patch('editkaro.assets.index', return_value={'assets': {}}), \
                mock.patch('editkaro.assets.save_index'), mock.patch('editkaro.queries.settle_safe'), \
                mock.patch('editkaro.usestory.record_safe'), mock.patch('editkaro.libraryfirst.replaced'), \
                mock.patch('editkaro.lowquality.better_found', return_value=[]), mock.patch('builtins.print') as said:
            tl = broll.place(self.pdir)
        return tl, '\n'.join(str(c.args[0]) for c in said.call_args_list if c.args)

    def test_one_search_for_all_and_his_link_stays(self):
        proof.change(self.pdir, 'PR1', source='https://example.org/mine', by='you')
        path, n = proofpages.search_input(self.pdir)
        text = path.read_text(encoding='utf-8')
        self.assertEqual(n, 1)
        self.assertIn('PR2: the serial had 78 episodes', text)
        self.assertNotIn('PR1:', text)
        self.assertNotIn(self.pdir.name + ':', text.replace(str(self.pdir), ''))
        found = {'version': 1, 'found': [
            {'id': 'PR1', 'url': 'https://example.org/other', 'quote': 'x'},
            {'id': 'PR2', 'url': 'https://broadcaster.example/ramayan', 'quote': 'It ran for 78 episodes.', 'official': True,
             'second': {'url': 'https://paper.example/ramayan', 'quote': 'The 80 episodes were a hit.'}}]}
        (self.pdir / 'proof' / 'found.json').write_text(json.dumps(found))
        said, bad = proofpages.take_found(self.pdir)
        self.assertEqual(bad, [])
        self.assertEqual(self.fact('PR1')['source'], 'https://example.org/mine')
        self.assertEqual((self.fact('PR2')['source'], self.fact('PR2')['by'], self.fact('PR2')['official']), ('https://broadcaster.example/ramayan', 'search', True))
        self.assertIn('do not say the same number', said[1])
        for wrong in ({'id': 'PR2', 'url': 'https://x.example/a'}, {'id': 'PR2', 'url': 'http://192.168.0.1/a', 'quote': 'x'}, {'id': 'PR9', 'none': 'x'}):
            (self.pdir / 'proof' / 'found.json').write_text(json.dumps({'version': 1, 'found': [wrong]}))
            self.assertTrue(proofpages.take_found(self.pdir)[1], wrong)

    def test_a_page_on_v2_with_its_credit_and_the_numbers_shown_first(self):
        proof.change(self.pdir, 'PR1', source=str(self.pdf), by='you', quote='The Ramayan has 24,000 verses', label='The big book')
        proof.change(self.pdir, 'PR2', source=str(self.pdf), by='you', quote='The serial had 80 episodes')
        self.make()
        self.assertEqual((self.fact('PR1')['state'], self.fact('PR2')['state']), ('ready', 'differs'))
        told = '\n'.join(proofpages.told('p', self.fact('PR2')))
        self.assertIn('you say 78 episodes, the source says 80', told)
        self.assertFalse(list((self.pdir / 'proof' / 'PR2').glob('page-*.mp4')), 'nothing is made before he decides')
        tl, said = self.place()
        v2 = {v['plan']: v for v in tl['tracks']['V2']}
        self.assertEqual(list(v2), ['PR1'])
        media = tl['media'][v2['PR1']['media']]
        self.assertTrue(Path(media['path']).is_file())
        self.assertEqual((media['asset'], v2['PR1']['layout'], v2['PR1']['page']['id']), ('page:p/PR1', 'full', 'PR1'))
        self.assertGreater(v2['PR1']['page']['marked_at'], 1.0)
        self.assertFalse([m for m in tl['markers'] if m.get('id') == 'PR2'], 'no purple card: his face stays')
        self.assertIn('PR2: his face stays, no page shown: you say 78', said)
        self.assertIn('PR2 at 0:40', (self.pdir / 'todo.md').read_text(encoding='utf-8'))
        credits = (self.pdir / 'credits.md').read_text(encoding='utf-8')
        self.assertIn('The big book', credits.split('For the video description')[1])
        self.assertNotIn('WARNING', credits)
        # the final storyboard and the critic
        words = proof.beat_words(self.pdir, v2['PR1'], next(it for it in json.loads((self.pdir / 'plan.json').read_text())['items'] if it['id'] == 'PR1'))
        self.assertIn('It says, marked: "The Ramayan has 24,000 verses"', words)
        self.assertIn('you say 78 episodes, the source says 80', proofpages.final_note(self.pdir, tl))
        self.assertIn('marked "The Ramayan has 24,000 verses"', '\n'.join(proofpages.critic_lines(self.pdir, tl)))
        self.assertEqual(proofpages.critic_facts(self.pdir, tl), [])
        self.assertIn('proof_mismatch', critic.KINDS)
        self.assertEqual(critic.AREA_OF['proof_mismatch'], 'broll')
        a = v2['PR1']['rec_in']
        self.assertEqual(len(proofpages.over_a_page(tl, {'text': [{'id': 'T1', 'at': a + 1}, {'id': 'T2', 'at': a + 20}]})), 1)
        t = sb.still_times(tl, [{'n': 1, 't': a, 'end': a + 5, 'ids': ['PR1']}])[0]
        self.assertGreater(t, a + 1.0, "the beat's picture shows the marked line")
        # he says: show it
        proof.change(self.pdir, 'PR2', anyway=True)
        self.make(only='PR2')
        self.assertEqual(self.fact('PR2')['state'], 'ready')
        tl, said = self.place()
        self.assertEqual([v['plan'] for v in tl['tracks']['V2']], ['PR1', 'PR2'])
        self.assertIn('you decided to show it', proofpages.final_words(self.pdir, {'id': 'PR2'}))
        self.assertEqual(proofpages.critic_facts(self.pdir, tl), [], 'decided: no fault')
        e = proof.load(self.pdir)
        proof.entry(e, 'PR2').pop('anyway')
        proof.save(self.pdir, e)
        self.assertEqual([x[2] for x in proofpages.critic_facts(self.pdir, tl)], ['PR2'])

    def test_words_that_are_not_there_a_refused_page_and_the_second_source(self):
        proof.change(self.pdir, 'PR1', source=str(self.pdf), by='you', quote='The Ramayan has 25,000 verses')
        web = {'problem': 'paid', 'why': 'it is behind a paywall, or for its own members only', 'kind': 'web', 'sig': 'x'}
        proof.change(self.pdir, 'PR2', source='https://paper.example/a', quote='The serial had 80 episodes.', by='search', anyway=True,
                     second={'url': 'https://broadcaster.example/b.pdf', 'quote': 'The serial had 80 episodes.', 'official': True})
        from editkaro import capture
        real = capture.take

        def take(source, *a, **k):
            return web if 'paper' in source else real(str(self.pdf) if source.startswith('https') else source, *a, **k)
        with mock.patch('editkaro.capture.take', side_effect=take):
            self.make()
        self.assertEqual(self.fact('PR1')['state'], 'choose', self.fact('PR1'))
        self.assertIn('24,000', self.fact('PR1')['near'][0])
        e = self.fact('PR2')
        tried = triedpages.of(self.pdir, 'PR2')
        self.assertEqual((e['state'], e['source'], [x['url'] for x in tried]), ('ready', 'https://broadcaster.example/b.pdf', ['https://paper.example/a']))
        proof.change(self.pdir, 'PR1', source='https://paper.example/a')
        with mock.patch('editkaro.capture.take', side_effect=take):
            self.make(only='PR1')
        told = '\n'.join(proofpages.told('p', self.fact('PR1')))
        self.assertEqual(self.fact('PR1')['state'], 'refused')
        for x in ('behind a paywall', 'your face stays', 'save it as a PDF', '--card PR1'):
            self.assertIn(x, told)
        self.assertIsNone(proofpages.candidate(self.pdir, {'id': 'PR1', 'type': 'proof', 'dur': 5.0}))

    def found(self, *more, **first):
        page = {'url': 'https://paper.example/a?utm_source=x', 'quote': 'The serial had 78 episodes.', **first}
        (self.pdir / 'proof' / 'found.json').write_text(json.dumps({'version': 1, 'found': [{'id': 'PR2', **page, 'more': list(more)}]}))
        return proofpages.take_found(self.pdir)

    def opens(self, answers):
        """The browser's answers by a word of the address ('ok': the book of this test, with the right line)."""
        from editkaro import capture
        real, opened = capture.take, []
        book = make_pdf(Path(self.d.name) / 'right.pdf', [['About the serial', 'The serial had 78 episodes.']])

        def take(source, *a, **k):
            opened.append(source)
            if not source.startswith('http'):
                return real(source, *a, **k)
            got = next(v for w, v in answers.items() if w in source)
            if got == 'ok':
                return {**real(str(book), *a, **k), 'url': source}
            return {'kind': 'web', 'sig': 'x', **got, 'why': capture.why(got)} if got.get('problem') else got
        return mock.patch('editkaro.capture.take', side_effect=take), opened

    def test_the_next_good_page_when_the_first_is_blocked(self):
        said, bad = self.found({'url': 'https://b.example/', 'quote': 'It had 78 episodes.'}, {'url': 'https://paper.example/a', 'quote': 'x'},
                               {'url': 'https://office.example/c', 'quote': 'The serial had 78 episodes', 'official': True})
        self.assertEqual(bad, [])
        self.assertIn("and 2 more if it can't be shown", said[0])                   # (the same page twice counts once)
        patch, opened = self.opens({'paper': {'problem': 'status', 'status': 403}, 'b.example': {'found': False, 'kind': 'web', 'near': []}, 'office': 'ok'})
        with patch:
            self.make(only='PR2')
        e = self.fact('PR2')
        self.assertEqual((e['state'], e['source'], e['official'], len(opened)), ('ready', 'https://office.example/c', True, 3))
        self.assertEqual([x['problem'] for x in triedpages.of(self.pdir, 'PR2')], ['status', 'words'])
        told = '\n'.join(proofpages.told(self.pdir, e))
        self.assertIn('tried first: https://b.example/: it opens, but the sentence is not on it', told)

    def test_all_blocked_all_are_listed_and_a_tried_link_is_known(self):
        self.found({'url': 'https://b.example/x', 'quote': 'It had 78 episodes.'}, {'url': 'https://c.example/x', 'quote': 'It had 78 episodes.'})
        patch, opened = self.opens({'paper': {'problem': 'login'}, 'b.example': {'problem': 'paid'}, 'c.example': {'problem': 'robot'}})
        with patch:
            self.make()
            self.make()                                                             # the second time none is opened again ...
            self.assertEqual(len(opened), 3)
            self.make(fresh=True)                                                   # ... only when asked to
        self.assertEqual(self.fact('PR2')['source'], 'https://paper.example/a?utm_source=x', 'the best one stays its source')
        told = '\n'.join(proofpages.told(self.pdir, self.fact('PR2')))
        tl, said = self.place()
        for text in (told, said, (self.pdir / 'todo.md').read_text(encoding='utf-8'), proofpages.final_note(self.pdir, tl)):
            for x in ('these 3 pages', 'paper.example/a', 'it asks for a login first', 'b.example/x', 'behind a paywall', 'c.example/x', 'not a robot'):
                self.assertIn(x, text)
        # he pastes one of them, in another dress
        out = proof.give(self.pdir, ['PR2'], 'http://www.paper.example/a/?fbclid=1#top')
        self.assertIn('I already tried this page on', out)
        self.assertIn('it asks for a login first', out)
        self.assertEqual(self.fact('PR2')['by'], 'search', 'nothing is changed')
        from editkaro import boardserver
        beats = [{'n': 4, 'ids': ['PR2']}]
        ask = {'replies': [{'n': 4, 'reply': '', 'source': 'https://b.example/x'}]}
        tried = boardserver.Board(self.pdir, True, port=1).tried
        with self.assertRaises(boardserver.BadSource) as err:
            boardserver.clean_answers(ask, beats, tried=tried)
        self.assertEqual((err.exception.n, err.exception.tried), (4, True))
        ask['replies'][0]['again'] = True                                           # he says so: once more
        got = boardserver.clean_answers(ask, beats, tried=tried)['replies'][0]
        self.assertEqual(got, {'n': 4, 'reply': '', 'source': 'https://b.example/x', 'again': True})
        with mock.patch('builtins.print'):
            proof.take_answers(self.pdir, {'replies': [{**got, 'ids': ['PR2']}]})
        self.assertEqual((self.fact('PR2')['by'], self.fact('PR2')['source']), ('you', 'https://b.example/x'))
        patch, opened = self.opens({'b.example': 'ok'})
        with mock.patch.object(proofpages, 'capture_one', side_effect=proofpages.capture_one) as tries, patch:
            triedpages.note(self.pdir, {'id': 'PR2', 'source': 'https://b.example/x', 'quote': 'The serial had 78 episodes', 'by': 'search'},
                            {'problem': 'paid'}, 'it is behind a paywall', 'paid')
            self.make()
        self.assertEqual((self.fact('PR2')['state'], tries.call_count), ('ready', 1), "the search's sentence for that page is known")
        self.assertIsNone(triedpages.known(self.pdir, 'https://b.example/x', ['PR2']), 'it works now: off the list')
        self.assertIsNotNone(triedpages.known(self.pdir, 'https://c.example/x'))
        # the next search is told, and what it brings all the same is left out
        proof.change(self.pdir, 'PR1', source=None)
        self.assertIn('https://c.example/x: it asks to prove', proofpages.search_input(self.pdir)[0].read_text(encoding='utf-8'))
        (self.pdir / 'proof' / 'found.json').write_text(json.dumps({'version': 1, 'found': [
            {'id': 'PR1', 'url': 'https://c.example/x', 'quote': 'x', 'more': [{'url': 'https://d.example/', 'quote': 'y'}]}]}))
        self.assertIn('is left out: tried already', proofpages.take_found(self.pdir)[0][0])
        self.assertEqual(self.fact('PR1')['source'], 'https://d.example/')

    def test_the_page_saved_as_a_pdf_by_him_is_welcome_and_its_sentence_known(self):
        self.found()
        patch, _ = self.opens({'paper': {'problem': 'paid'}})
        with patch:
            self.make(only='PR2')
            saved = make_pdf(Path(self.d.name) / 'saved.pdf', [['The paper', 'The serial had 78 episodes.']])
            self.assertIn('your file is kept', proof.give(self.pdir, ['PR2'], str(saved)))
            self.make()
        self.assertEqual((self.fact('PR2')['state'], self.fact('PR2')['said'][:26]), ('ready', 'The serial had 78 episodes'))

    def test_no_internet_or_no_browser_is_not_the_pages_fault(self):
        with mock.patch('editkaro.capture.web', return_value={'problem': 'login'}):         # (a link of his without words)
            proof.give(self.pdir, ['PR1'], 'https://his.example/x')
            self.make(only='PR1')
        self.assertEqual([x['by'] for x in triedpages.of(self.pdir, 'PR1')], ['you'])
        triedpages.path_of(self.pdir).unlink()
        for got in ({'problem': 'unreachable', 'detail': 'net::ERR_INTERNET_DISCONNECTED'}, {'problem': 'no-engine', 'detail': 'python run.py graphics --setup'}):
            self.found({'url': 'https://b.example/x', 'quote': 'It had 78 episodes.'})
            patch, opened = self.opens({'example': got})
            with patch:
                self.make(only='PR2')
            self.assertEqual((len(opened), triedpages.load(self.pdir), len(self.fact('PR2')['more'])), (1, [], 1))
        self.assertTrue(triedpages.later({'problem': 'status', 'status': 503}))
        self.assertFalse(triedpages.later({'problem': 'status', 'status': 403}))

    def test_a_plain_card_only_when_he_wants_it(self):
        from PIL import Image
        proof.change(self.pdir, 'PR1', source='https://paper.example/a', by='you', state='card')
        out = proofpages.card(self.pdir, self.fact('PR1'))
        with Image.open(out) as img:
            self.assertEqual(img.size, (640, 360))
        tl, _ = self.place()
        v = tl['tracks']['V2'][0]
        self.assertEqual((v['plan'], v['still']), ('PR1', True))
        self.assertIn('a plain card', proof.beat_words(self.pdir, v, {'id': 'PR1', 'type': 'proof'}))

    def test_his_own_file_wins_and_a_document_needs_no_words(self):
        mine = self.pdir / 'mine'
        mine.mkdir()
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=640x360:r=25:d=6', str(mine / 'PR1.mp4')], check=True)
        proof.change(self.pdir, 'PR1', source=str(self.pdf), by='you', quote='The Ramayan has 24,000 verses')
        self.make()
        tl, _ = self.place()
        self.assertEqual(tl['media'][tl['tracks']['V2'][0]['media']]['asset'], 'yours:p/PR1.mp4')
        doc = proof.load(self.pdir)
        doc['facts'].append({'id': 'PR3', 'place': 'P1', 'source': str(self.pdf), 'by': 'you', 'claim': 'the form', 'line': 'L2'})
        proof.save(self.pdir, doc)
        self.make(only='PR3')
        self.assertEqual(self.fact('PR3')['state'], 'ready', self.fact('PR3'))

    def test_a_card_he_took_out_in_the_studio_stays_out(self):
        plan = json.loads((self.pdir / 'plan.json').read_text())
        next(it for it in plan['items'] if it['id'] == 'PR1')['removed_by_you'] = True
        (self.pdir / 'plan.json').write_text(json.dumps(plan))
        got, _ = check(self.pdir)
        self.assertTrue(next(it for it in got['items'] if it['id'] == 'PR1')['removed_by_you'])


if __name__ == '__main__':
    unittest.main()
