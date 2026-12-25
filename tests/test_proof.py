"""EK-025 tests: a fact he states gets a proof card on the storyboard before B-roll, and the box that takes a link or the
path of a file at every beat. No internet, no speech model: a made-up project (Ramayan lines), small made-up files.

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

from editkaro import boardserver, broll, firstboard, proof, reader  # noqa: E402
from editkaro import storyboard as sb  # noqa: E402
from tests.test_first_storyboard import planned  # noqa: E402

FACTS = [{'line': 'L3', 'mark': 'fact', 'claim': 'the Ramayan has 24,000 verses', 'proof': 'an encyclopedia page about the Ramayan',
          'number': '24,000 verses', 'strength': 3},
         {'line': 'L9', 'mark': 'fact', 'claim': 'the serial had 78 episodes', 'proof': 'the broadcaster\'s own page',
          'number': '78 episodes', 'strength': 2}]


def with_facts(d, facts=FACTS, minutes=None):
    """The made-up project (12 lines, one every 5 s) with a B-roll plan and the reader's facts; minutes: its length is
    said to be this (more facts get a card in a longer video)."""
    pdir, words, tl = planned(d)
    (pdir / 'read').mkdir()
    (pdir / 'read' / 'reader.json').write_text(json.dumps({'version': 1, 'video': {'about': 'x', 'mood': 'calm'}, 'lines': [
        {'line': 'L5', 'mark': 'punchline', 'note': 'the best serial ever'}, *facts]}))
    if minutes:
        tl['duration'] = minutes * 60.0
        (pdir / 'timeline.json').write_text(json.dumps(tl))
    return pdir, words, tl


def check(pdir):
    with mock.patch('builtins.print'):
        return broll.check_plan(pdir)


def cards_on(value=True):
    from editkaro.common import settings
    return mock.patch('editkaro.proof.settings', return_value={**settings(), 'proof_cards': value})


class TheFacts(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)

    def test_two_facts_two_cards_and_an_opinion_gets_none(self):
        pdir, _, _ = with_facts(self.d.name, minutes=2)
        plan, problems = check(pdir)
        self.assertEqual(problems, [])
        cards = [it for it in plan['items'] if it['type'] == 'proof']
        self.assertEqual([(c['id'], c['anchor']['line'], c['claim']) for c in cards],
                         [('PR1', 'L3', FACTS[0]['claim']), ('PR2', 'L9', FACTS[1]['claim'])])
        self.assertTrue(all(proof.SHOW_S[0] <= c['dur'] <= proof.SHOW_S[1] for c in cards))
        self.assertEqual(cards[0]['at'], 10.0)                               # from the first word of the line
        again, _ = check(pdir)                                               # the same ids however often it is checked
        self.assertEqual([it['id'] for it in again['items'] if it['type'] == 'proof'], ['PR1', 'PR2'])
        self.assertEqual(json.loads(proof.path_of(pdir).read_text())['next'], 3)

    def test_about_one_a_minute_the_strongest_first(self):
        pdir, _, _ = with_facts(self.d.name)                                 # one minute: one card
        plan, _ = check(pdir)
        self.assertEqual([it['claim'] for it in plan['items'] if it['type'] == 'proof'], [FACTS[0]['claim']])
        self.assertEqual(proof.load(pdir)['left_out'][0]['line'], 'L9')
        facts = [{'strength': 2}, {'strength': 3}, {'strength': 3}, {'strength': 1}]
        took, left = proof.pick(facts, {0: 5.0, 1: 40.0, 2: 43.0, 3: 100.0}, 180)
        self.assertEqual((took, left), ([facts[0], facts[1], facts[3]], [facts[2]]))      # 43 s: right after another one

    def test_off_or_without_facts_nothing_changes(self):
        pdir, _, _ = with_facts(self.d.name, minutes=2)
        check(pdir)
        with cards_on(False):
            plan, _ = check(pdir)
            self.assertFalse([it for it in plan['items'] if it['type'] == 'proof'])
            self.assertIn('never use the mark', proof.reader_line())
            self.assertNotIn(3, reader.line_marks(pdir))
        with tempfile.TemporaryDirectory() as d:
            other, _, _ = planned(d)
            before = [it['id'] for it in json.loads((other / 'plan.json').read_text())['items']]
            plan, _ = check(other)
            self.assertEqual([it['id'] for it in plan['items']], before)
            self.assertFalse((other / 'proof').exists())

    def test_the_approved_plan_can_take_a_fact_out(self):
        pdir, _, _ = with_facts(self.d.name, minutes=2)
        (pdir / 'brief.json').write_text(json.dumps({'marks': [{'line': 'L9', 'mark': 'none'}]}))
        plan, _ = check(pdir)
        self.assertEqual([it['anchor']['line'] for it in plan['items'] if it['type'] == 'proof'], ['L3'])

    def test_the_readers_facts_are_checked_and_another_mark_of_the_line_stays(self):
        self.assertEqual(proof.problems_of({'lines': [{'line': 'L3', 'mark': 'fact', 'claim': 'x'}]}),
                         ['L3: a fact needs "proof" (what would prove it)'])
        pdir, _, _ = with_facts(self.d.name, [*FACTS, {**FACTS[0], 'line': 'L5'}], minutes=3)
        marks = reader.line_marks(pdir)
        self.assertEqual(marks[5][0], 'punchline')
        self.assertEqual(marks[3], ('fact', FACTS[0]['claim']))
        parts = pdir / 'read' / 'parts'
        parts.mkdir()
        (parts / 'read-part-01.json').write_text((pdir / 'read' / 'reader.json').read_text())
        self.assertEqual(sum(x['line'] == 'L5' for x in reader.merge_parts(pdir)['lines']), 2)

    def test_the_search_leaves_the_proof_cards_alone(self):
        pdir, _, _ = with_facts(self.d.name, minutes=2)
        check(pdir)
        looked = []
        with mock.patch('editkaro.broll.search_item', side_effect=lambda it, *a, **k: looked.append(it['id']) or
                        {'status': 'none', 'tried': [], 'candidates': []}), \
                mock.patch('editkaro.broll.search_gif', side_effect=lambda it: looked.append(it['id']) or
                           {'status': 'none', 'tried': [], 'candidates': []}), \
                mock.patch('editkaro.broll.backup_library'), mock.patch('editkaro.broll.library_size_note'), \
                mock.patch('editkaro.broll.sheets'), mock.patch('editkaro.queries.record_place'), mock.patch('builtins.print'):
            broll.search_all(pdir, quiet=True)
        self.assertIn('P1', looked)
        self.assertFalse([i for i in looked if i.startswith('PR')])


class WhatHePastes(unittest.TestCase):
    def test_links_and_files_are_checked_and_said_in_simple_words(self):
        with tempfile.TemporaryDirectory() as d:
            pdf, txt = Path(d) / 'form 16.pdf', Path(d) / 'notes.txt'
            pdf.write_bytes(b'%PDF-1.4')
            txt.write_text('x')
            ok = {'https://example.org/story?id=1': 'https://example.org/story?id=1', ' http://example.org ': 'http://example.org',
                  'www.example.org/story': 'https://www.example.org/story', f'"{pdf}"': str(pdf), str(pdf): str(pdf)}
            for text, want in ok.items():
                self.assertEqual(proof.check_source(text), (want, None), text)
            for text, why in {'javascript:alert(1)': 'https://', 'file:///C:/x.pdf': 'https://', 'data:text/html,x': 'https://',
                              'https://': 'not complete', 'https://user:pw@example.org/': 'name and password',
                              'http://localhost:8000/x': 'own network', 'http://192.168.1.1/': 'own network',
                              'http://127.0.0.1/': 'own network', 'http://[::1]/': 'own network', 'http://router/': 'own network',
                              str(Path(d) / 'gone.pdf'): 'there is no file', str(txt): 'a PDF, a picture or a video',
                              'form.pdf': 'whole path', '\\\\server\\share\\a.pdf': 'on this computer', '': 'nothing',
                              'https://a.example\nhttps://b.example': 'one link'}.items():
                got, wrong = proof.check_source(text)
                self.assertIsNone(got, text)
                self.assertIn(why, wrong, text)

    def test_the_answers_take_a_source_and_refuse_a_bad_one_by_its_beat(self):
        beats = [{'n': 1}, {'n': 2}]
        got = boardserver.clean_answers({'replies': [{'n': 2, 'reply': '', 'source': 'https://example.org/a'}]}, beats)
        self.assertEqual(got['replies'], [{'n': 2, 'reply': '', 'source': 'https://example.org/a'}])
        with self.assertRaises(boardserver.BadSource) as e:
            boardserver.clean_answers({'replies': [{'n': 2, 'reply': 'x', 'source': 'javascript:alert(1)'}]}, beats)
        self.assertEqual(e.exception.n, 2)
        draft = boardserver.clean_answers({'replies': [{'n': 2, 'reply': '', 'source': 'C:/half/typ'}]}, beats, draft=True)
        self.assertEqual(draft['replies'][0]['source'], 'C:/half/typ')       # kept as he types, checked when he sends it
        with self.assertRaises(ValueError):
            boardserver.clean_answers({'replies': [{'n': 1, 'reply': '', 'source': ['x']}]}, beats)


class OnTheStoryboard(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.pdir, _, _ = with_facts(self.d.name, minutes=1)
        reader_file = self.pdir / 'read' / 'reader.json'                     # both facts strong enough for a card here
        doc = json.loads(reader_file.read_text())
        reader_file.write_text(json.dumps(doc))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x2060c0:s=640x360:r=25:d=60',
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(Path(self.d.name) / 'raw.mp4')], check=True)
        with mock.patch('builtins.print'), mock.patch('editkaro.bgblur.attach', return_value=None), \
                mock.patch('editkaro.proof.PER_MIN', 2.0):
            firstboard.sketch(self.pdir)
            self.bs = sb.build(self.pdir, first=True)
        self.page = (self.pdir / 'storyboard' / 'pre-broll-storyboard.html').read_text(encoding='utf-8')

    def beat(self, iid):
        return next(b for b in self.bs if iid in b['ids'])

    def answer(self, *replies):
        rec = {'replies': [{'n': b['n'], 'ids': b['ids'], 'reply': '', 'source': s} for b, s in replies]}
        with mock.patch('builtins.print'):
            return proof.take_answers(self.pdir, rec)

    def test_the_proof_cards_have_their_own_colour_words_and_box(self):
        from PIL import Image
        b = self.beat('PR1')
        self.assertIn('Proof card PR1: you say "the Ramayan has 24,000 verses". I will show an encyclopedia page', b['what'][0])
        self.assertIn('PR2', [i for x in self.bs for i in x['ids']])
        px = Image.open(self.pdir / 'storyboard' / 'first' / f"B{b['n']:03d}.jpg").convert('RGB').getpixel((320, 30))
        self.assertTrue(all(abs(p - g) < 25 for p, g in zip(px, proof.GREEN)), px)
        self.assertEqual(self.page.count('<input class="src'), len(self.bs))        # a box at every beat ...
        self.assertEqual(self.page.count('<input class="src proof"'), 2)            # ... the facts' own
        self.assertIn('Green cards', self.page)
        self.assertIn('never shown: I tell you', self.page)

    def test_every_beat_has_a_feedback_box_and_a_proof_card_a_no_proof_button(self):
        self.assertEqual(self.page.count('<textarea data-n='), len(self.bs))         # his feedback, at the proof cards too ...
        self.assertEqual(self.page.count('>Your feedback</label>'), len(self.bs))    # ... and by its name (he had missed it)
        card = self.page.split(f'<article id="b{self.beat("PR1")["n"]}">')[1].split('</article>')[0]
        for words in ('>Your feedback</label>', '<textarea', '>No proof here</button>', '>The page that proves it</label>', '<input'):
            self.assertIn(words, card)
        self.assertLess(card.index('<textarea'), card.index('<input'))
        self.assertEqual(self.page.count('>No proof here</button>'), 2)              # only where a proof is planned
        self.assertEqual(self.page.count('>Your link or file</label>'), len(self.bs) - 2)

    def test_no_proof_here_takes_the_card_out(self):
        def say(iid, reply, source=None):
            b = self.beat(iid)
            with mock.patch('builtins.print'):
                return proof.take_answers(self.pdir, {'replies': [{'n': b['n'], 'ids': b['ids'], 'reply': reply, **({'source': source} if source else {})}]})
        self.assertEqual(say('PR1', 'show another page'), [])                        # any other words: Claude's to do
        self.assertEqual(say('P1', proof.NO_PROOF), [])                              # no proof card at that beat
        self.assertEqual(len(say('PR1', proof.NO_PROOF)), 1)
        self.assertTrue(proof.entry(proof.load(self.pdir), 'PR1')['skip'])
        say('PR2', 'no proof card, please', 'https://example.org/x')                 # words and a link: the link is kept, he is asked
        self.assertNotIn('skip', proof.entry(proof.load(self.pdir), 'PR2'))
        self.assertNotIn('PR1', [it['id'] for it in check(self.pdir)[0]['items']])

    def test_a_link_for_a_fact_a_link_for_a_place_and_a_file(self):
        photo = Path(self.d.name) / 'hanuman.png'
        photo.write_bytes(b'\x89PNG....')
        said = self.answer((self.beat('PR1'), 'https://example.org/ramayan'), (self.beat('P1'), 'https://example.org/leap'),
                           (self.beat('G1'), str(photo)))
        self.assertEqual(len(said), 3)
        e = proof.entry(proof.load(self.pdir), 'PR1')
        self.assertEqual((e['source'], e['by']), ('https://example.org/ramayan', 'you'))
        project = json.loads((self.pdir / 'project.json').read_text())
        plan = {it['id']: it for it in json.loads((self.pdir / 'plan.json').read_text())['items']}
        self.assertEqual(broll.reference_links(plan['P1'], project), ['https://example.org/leap'])
        self.assertEqual(broll.reference_links(plan['P2'], project), [])             # that place only
        self.assertEqual(broll.references_line(project), '')
        self.assertEqual(broll.your_files(self.pdir)['by_id'], {'G1': self.pdir / 'mine' / 'G1.png'})
        said = self.answer((self.beat('G1'), str(photo)))                            # sent twice: nothing doubled
        self.assertIn('there already', said[0])
        plan2, _ = check(self.pdir)                                                  # the link stays with its fact
        self.assertEqual(proof.entry(proof.load(self.pdir), 'PR1')['source'], 'https://example.org/ramayan')

    def test_a_document_on_an_ordinary_beat_becomes_a_moving_page_there(self):
        pdf = Path(self.d.name) / 'form.pdf'
        pdf.write_bytes(b'%PDF-1.4')
        self.answer((self.beat('P1'), str(pdf)))
        plan, problems = check(self.pdir)
        p1 = next(it for it in plan['items'] if it['id'] == 'P1')
        self.assertEqual((problems, p1['type'], p1['was']), ([], 'proof', 'broll'))
        with cards_on(False):                                                        # the way back
            p1 = next(it for it in check(self.pdir)[0]['items'] if it['id'] == 'P1')
        self.assertEqual(p1['type'], 'broll')

    def test_his_answers_say_the_link_and_a_skipped_card_goes(self):
        (self.pdir / 'storyboard' / 'first-replies.json').write_text(json.dumps({'approve': False, 'replies': [
            {'n': 3, 't': 10.0, 'line': 'L3', 'ids': ['PR1'], 'reply': '', 'source': 'https://example.org/ramayan'}]}))
        self.assertIn('his link: https://example.org/ramayan', firstboard.replies_text(self.pdir))
        proof.change(self.pdir, 'PR1', skip=True)
        plan, _ = check(self.pdir)
        self.assertNotIn('PR1', [it['id'] for it in plan['items']])
        self.assertEqual(proof._beat_ids(self.pdir, f"Beat {self.beat('P1')['n']}"), self.beat('P1')['ids'])


class SentFromThePage(unittest.TestCase):
    """The page's own way in: a bad link comes back to its beat and nothing is sent; a good one is saved with his words."""

    def test_the_server_names_the_beat_and_waits(self):
        import http.client
        import threading
        from http.server import ThreadingHTTPServer
        with tempfile.TemporaryDirectory() as d:
            pdir, _, _ = planned(d)
            (pdir / 'storyboard').mkdir()
            (pdir / 'storyboard' / 'first.json').write_text(json.dumps({'sig': 's', 'beats': [
                {'n': 1, 't': 0.0, 'line': 'L1', 'ids': ['PR1'], 'what': ['x']}]}))
            httpd = ThreadingHTTPServer(('127.0.0.1', 0), None)
            board = boardserver.Board(pdir, True, port=httpd.server_address[1])
            httpd.RequestHandlerClass = boardserver.handler(board)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            self.addCleanup(httpd.server_close)
            self.addCleanup(httpd.shutdown)

            def post(source, path='/submit'):
                c = http.client.HTTPConnection('127.0.0.1', board.port, timeout=10)
                c.request('POST', path, json.dumps({'replies': [{'n': 1, 'reply': '', 'source': source}]}), {
                    'Cookie': f'ekboard={board.key}', 'x-editkaro': board.key, 'Origin': f'http://127.0.0.1:{board.port}'})
                r = c.getresponse()
                out = r.status, r.read().decode('utf-8')
                c.close()
                return out
            code, body = post('file:///C:/secret.pdf')
            self.assertEqual((code, json.loads(body)['n']), (422, 1))
            self.assertIn('https://', json.loads(body)['wrong'])
            self.assertFalse(board.sent.is_set() or board.out.exists())
            self.assertEqual(post('C:/half', '/draft')[0], 200)
            self.assertEqual(post('https://example.org/a')[0], 200)
            self.assertEqual(json.loads(board.out.read_text(encoding='utf-8'))['replies'][0]['source'], 'https://example.org/a')


if __name__ == '__main__':
    unittest.main()
