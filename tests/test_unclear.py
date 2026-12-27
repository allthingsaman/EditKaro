"""EK-033: the words that were hard to hear. A made-up gaming video ("Lanka 2") with made-up words and made-up second hearings: which
places are doubted, what a second listen settles, the short list, what happens to an answer (the captions, the transcript, the plans, the
texts on screen, the posting texts), "Not me", nothing changed without an answer, never asked twice; and the names kept for the next video
of the same game. No speech model, no internet, a library of the test's own."""
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from editkaro import assets, broll, captions, fixword, heardnames, library, transcribe, unclear


def put(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False) if not isinstance(doc, str) else doc, encoding='utf-8')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def said(lines):
    """[(start, 'words with a number behind a doubtful one: Chatayo/0.2')] -> words, 0.3 s each."""
    out = []
    for t, text in lines:
        for k, tok in enumerate(text.split()):
            w, _, p = tok.partition('/')
            out.append({'w': w, 's': round(t + 0.3 * k, 3), 'e': round(t + 0.3 * k + 0.28, 3), 'p': float(p) if p else 0.95})
    return out


LINES = [(1.0, 'Aaj hum Lanka mein Chatayo/0.2 ko dhundhenge.'),
         (5.0, 'Yeh pul/0.3 kisne banaya tha bhai?'),
         (9.0, 'Phir Chatayo/0.3 ne humko pushpak/0.3 dikhaya.'),
         (13.0, 'Maine/0.1 usko nahin/0.2 dekha hai/0.1 yaar.'),
         (17.0, 'Who goes there/0.2 stranger/0.2 hello?'),
         (21.0, 'Sab log dwaar/0.3 kholo abhi.')]
# what the second model hears in each line: the bridge the same, the rest its own way
AGAIN = {2: 'Yeh pul kisne banaya tha bhai', 1: 'Aaj hum Lanka mein Jatayu ko dhundhenge', 3: 'Phir Jatayu ne humko pushpak dikhaya',
         4: 'Maine usko dekha hai yaar', 5: 'Who goes there stranger', 6: 'Sab log dvaar kholo abhi'}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.lib = self.root / 'lib'
        self.lib.mkdir()
        self.cfg = {'ask_unclear_words': 8, 'captions_script': 'as_heard', 'burn_captions': False, 'device': 'cpu'}
        for p in (mock.patch.object(assets, 'library', lambda: self.lib), mock.patch.object(assets, 'CACHE', self.root),
                  mock.patch.object(library, 'settings', lambda: {}), mock.patch.object(heardnames, 'settings', lambda: self.cfg),
                  mock.patch.object(unclear, 'settings', lambda: self.cfg), mock.patch.object(captions, 'settings', lambda: self.cfg)):
            p.start()
            self.addCleanup(p.stop)

    def video(self, name='lanka-day-1', lines=LINES, **project):
        p = self.root / 'out' / name
        words = said(lines)
        end = words[-1]['e'] + 1
        doc = {'name': name, 'title': 'Lanka 2 day 1', 'language': 'hinglish', 'duration': end, 'genre': 'gaming',
               'sources': [{'name': 'day1.mp4', 'path': 'day1.mp4', 'offset': 0.0, 'duration': end}], **project}
        put(p / 'project.json', doc)
        transcribe.write_transcript(p, words, doc)
        put(p / 'timeline.json', {'fps': '25/1', 'width': 1920, 'height': 1080, 'duration': end, 'media': {},
                                  'tracks': {'V1': [{'rec_range': [0.0, end], 'rec_in': 0.0, 'len_f': int(end * 25)}], 'V2': []}})
        put(p / 'clean.srt', '')
        return p

    def words(self, p):
        return read(p / 'transcript' / 'words.json')

    def text(self, p):
        return ' '.join(w['w'] for w in self.words(p))

    def hear(self, texts=AGAIN):
        """A second model that hears these texts: the words lie where the first one's do."""
        def listen(audio, clips, device):
            out = []
            for a, b in clips:
                got = []
                for n, (t, _) in enumerate(LINES, 1):
                    if a <= t <= b:
                        got += said([(t, texts.get(n, ''))])
                out.append(got)
            return out
        return listen

    def find(self, p, hear=None, **k):
        with mock.patch('soundfile.read', lambda *a, **k: ([[0.0]], 16000)), redirect_stdout(io.StringIO()):
            return unclear.find(p, device='cpu', hear=hear, **k)

    def take(self, p, replies, **k):
        with redirect_stdout(io.StringIO()):
            return unclear.take(p, replies, **k)

    def heard(self, doc):
        return [r['heard'] for r in doc['rows']]


class TheDoubtfulPlaces(Base):
    def test_only_words_that_carry_meaning_count_and_not_the_first_after_a_pause(self):
        p = self.video()
        words, lines = self.words(p), read(p / 'transcript' / 'sentences.json')
        got = [unclear.said(words, x['i0'], x['i1']) for x in unclear.places(words, lines, set(range(len(words))))]
        self.assertEqual(got, ['Chatayo', 'pul', 'Chatayo', 'pushpak', 'stranger', 'dwaar'])       # not "Maine", "nahin", "hai", "there"

    def test_what_was_cut_out_is_never_asked(self):
        p = self.video()
        words, lines = self.words(p), read(p / 'transcript' / 'sentences.json')
        shown = {k for k, w in enumerate(words) if w['s'] > 15}
        self.assertEqual(len(unclear.places(words, lines, shown)), 2)

    def test_a_no_is_seen_in_every_spelling(self):
        for t in ('nahin', 'Nahiii,', "don't", 'don’t', 'mat', 'नहीं', 'bina bridge'):
            self.assertEqual(unclear.negations(t), 1, t)
        self.assertEqual(unclear.negations('yahan nahaane'), 0)

    def test_two_that_sound_the_same_are_one_word(self):
        self.assertTrue(unclear.alike('Raavan', 'Ravan'))
        self.assertTrue(unclear.alike('bahar ko', 'baharko'))
        self.assertFalse(unclear.alike('kal', 'call me'))
        self.assertFalse(unclear.alike('Ram', 'Sita'))


class TheList(Base):
    def test_the_same_heard_twice_is_not_asked(self):
        doc, _ = self.find(self.video(), self.hear())
        self.assertNotIn('pul', self.heard(doc))
        self.assertNotIn('dwaar', self.heard(doc))                   # "dvaar" is the same sound
        self.assertNotIn('stranger', self.heard(doc))
        self.assertEqual(self.heard(doc)[0], 'Chatayo')

    def test_noise_and_half_a_sentence_are_no_guess(self):
        doc, _ = self.find(self.video(), self.hear({**AGAIN, 1: 'जाज जाज जाज', 3: 'Phir we have to go and see what is there', 6: 'Sab log kahan chale gaye'}))
        guesses = [g for r in doc['rows'] for g in r['guesses']]
        self.assertFalse(any('जाज' in g or 'we have' in g for g in guesses), guesses)
        self.assertIn('Chatayo', self.heard(doc))

    def test_one_question_for_every_place_of_the_same_sound(self):
        doc, _ = self.find(self.video(), self.hear())
        rows = [r for r in doc['rows'] if r['heard'] == 'Chatayo']
        self.assertEqual(len(rows), 1)
        self.assertEqual((len(rows[0]['places']), rows[0]['guesses']), (2, ['Jatayu']))

    def test_an_ordinary_word_heard_clearly_elsewhere_is_not_in_the_question_a_name_is(self):
        p = self.video(lines=[(1.0, 'Neeche pack/0.2 chhupa hai Chatayo/0.2 ka.'), (5.0, 'Pehle ek pack kholo aur Chatayo ko do.')])
        doc, _ = self.find(p)
        self.assertEqual({r['heard']: len(r['places']) for r in doc['rows']}, {'pack': 1, 'Chatayo': 2})

    def test_without_a_second_listen_the_most_seen_come_first(self):
        p = self.video(title='Yeh pul kisne banaya')
        doc, _ = self.find(p)                                        # the ranking alone
        self.assertFalse(doc['second'])
        self.assertEqual(self.heard(doc)[:2], ['pul', 'Chatayo'])    # in the title, then a name

    def test_at_most_so_many_and_none_when_it_is_off(self):
        self.cfg['ask_unclear_words'] = 2
        doc, _ = self.find(self.video())
        self.assertEqual([r['n'] for r in doc['rows']], [1, 2])
        self.assertGreater(len(doc['all']), 2)
        self.cfg['ask_unclear_words'] = 0
        doc, say = self.find(self.video('lanka-day-2'))
        self.assertEqual(doc, {})
        self.assertIn('as they were heard', say[0])

    def test_a_clear_voice_gives_no_list_and_is_not_heard_again(self):
        def never(*a):
            raise AssertionError('a clear recording was heard again')
        clear = [(1.0 + 4 * k, 'Ram ne Lanka ka raasta poocha aur Sita ko dhundha') for k in range(8)]
        p = self.video(lines=[*clear, (60.0, 'Phir Chatayo/0.2 mila.')])
        doc, say = self.find(p, never)
        self.assertEqual(doc['rows'], [])
        self.assertIn('clear recording', say[-1])

    def test_a_second_listen_that_fails_stops_nothing_and_none_is_made_unasked(self):
        def full(*a):
            raise RuntimeError('CUDA out of memory')
        doc, _ = self.find(self.video(), full)
        self.assertFalse(doc['second'])
        self.assertTrue(doc['rows'])
        with mock.patch.object(unclear, 'listen', side_effect=AssertionError('a second listen nobody asked for')), redirect_stdout(io.StringIO()):
            doc, _ = unclear.find(self.video('lanka-day-2'), device='cuda')
        self.assertFalse(doc['second'])

    def test_a_known_name_spelled_another_way_needs_no_second_listen(self):
        p = self.video(lines=[(1.0, 'Hum Raavann/0.2 ko dekhenge.'), (5.0, 'Phir call/0.2 aaya udhar.')], references=[{'for': 'Ravan'}])
        doc, say = self.find(p)
        self.assertEqual(self.text(p), 'Hum Ravan ko dekhenge. Phir call aaya udhar.')
        self.assertIn('Raavann -> Ravan', say[0])
        self.assertEqual(self.heard(doc), ['call'])

    def test_a_no_is_never_changed_by_itself(self):
        """The second model hears a known name where a "no" was heard: a question, never a change."""
        lines = [(1.0, 'Hum usko bilkul nahin Chatayo/0.2 bolenge.'), (5.0, 'Phir Chatayo/0.2 mila.')]
        p = self.video(lines=lines, references=[{'for': 'Jatayu'}])

        def listen(audio, clips, device):
            return [said([(1.0, 'Hum usko bilkul Jatayu bolenge'), (5.0, 'Phir Jatayu mila')]) for _ in clips]
        before = self.words(p)[3]
        doc, say = self.find(p, listen)
        self.assertEqual(self.words(p)[3], before)
        self.assertIn('nahin', self.text(p))
        self.assertIn('Phir Jatayu mila', self.text(p))              # the other place: a name the video knows, heard so twice
        self.assertIn('Put right by itself', ' '.join(say))
        self.assertTrue(any('nahin' in r['heard'] for r in doc['rows']))

    def test_a_word_without_a_length_beside_it_hides_nothing(self):
        """The speech model writes some words with no time at all ("hi" at 5.88-5.88): the place is still found."""
        p = self.video(game='Lanka 2')
        words = self.words(p)
        k = next(k for k, w in enumerate(words) if w['w'] == 'Chatayo')
        words.insert(k + 1, {'w': 'hi', 's': words[k]['e'], 'e': words[k]['e'], 'p': 0.01})
        transcribe.write_transcript(p, words, read(p / 'project.json'))
        doc, _ = self.find(p)
        self.assertTrue(all(unclear.heard_there(p, r) for r in doc['rows']))
        with library.connect(write=True) as con:
            con.execute(heardnames.TABLE)
            con.execute("INSERT INTO heard_names VALUES ('chatayo', 'Jatayu', 'ktyo', 'lanka2', 'Lanka 2', '', 'x', 1, '', '')")
        with redirect_stdout(io.StringIO()):
            heardnames.apply(p)
            self.assertNotIn('Chatayo', self.text(p))
            heardnames.undo(p)
        self.assertEqual(self.words(p), words)

    def test_a_known_name_is_written_as_the_video_knows_it_an_ordinary_word_is_asked(self):
        lines = [(1.0, 'Hum Raavann/0.2 ko dekhenge.'), (5.0, 'Phir call/0.2 aaya udhar.')]
        p = self.video(lines=lines, references=[{'for': 'Ravan'}, {'for': 'Kaal'}])

        def listen(audio, clips, device):                            # the same sound for the first, the name itself for the second
            return [said([(1.0, 'Hum Raavan ko dekhenge'), (5.0, 'Phir Kaal aaya udhar')]) for _ in clips]
        doc, _ = self.find(p, listen)
        self.assertEqual(self.text(p), 'Hum Ravan ko dekhenge. Phir call aaya udhar.')
        self.assertNotIn('Ravan', self.heard(doc))

    def test_what_the_game_writes_on_the_screen_is_not_asked(self):
        p = self.video()
        tl = {**read(p / 'timeline.json'), 'gaming': {'webcam': False}}
        put(p / 'timeline.json', tl)
        with mock.patch('editkaro.gaming.happened', return_value={'story': [(17.2, 'Who goes there, strangers? Halt!')]}):
            doc, _ = self.find(p)
        self.assertNotIn('stranger', self.heard(doc))
        self.assertEqual([g['line'] for g in doc['game']], [5])
        self.assertIn('Who goes there, strangers? Halt!', '\n'.join(unclear.listing(p, doc)))

    def test_right_in_its_sentence_goes_off_the_list_and_the_next_moves_up(self):
        self.cfg['ask_unclear_words'] = 2
        p = self.video()
        doc, _ = self.find(p)
        first, second = self.heard(doc)
        after = unclear.fine(p, {1})
        self.assertEqual(after['rows'][0]['heard'], second)
        self.assertEqual([r['n'] for r in after['rows']], [1, 2])
        self.assertNotIn(first, self.heard(after))

    def test_claudes_guesses_are_buttons_never_answers(self):
        p = self.video()
        before = self.text(p)
        doc, _ = self.find(p)
        doc = unclear.guess(p, {1: ['Jatayu', ' Jataayu ', 'Jatin'], 2: [doc['rows'][1]['heard']]})       # (what was heard is no guess)
        self.assertEqual([r['guesses'] for r in doc['rows'][:2]], [['Jatayu', 'Jataayu'], []])
        self.assertEqual(self.text(p), before)
        self.assertEqual(unclear.load(p)['rows'][0]['guesses'], ['Jatayu', 'Jataayu'])
        with self.assertRaises(SystemExit):
            unclear.guess(p, {55: ['x']})
        self.take(p, {}, everything=True)
        with self.assertRaises(SystemExit):
            unclear.guess(p, {1: ['Jatayu']})

    def test_a_quick_transcript_is_refused(self):
        p = self.video()
        put(p / 'transcript' / 'heard.json', {'quick': True})
        with mock.patch('editkaro.quickwords.refuse', side_effect=SystemExit('quick')), self.assertRaises(SystemExit):
            self.find(p)


class HisAnswer(Base):
    def full(self):
        """A video with everything that is made from its words."""
        p = self.video()
        put(p / 'polish.json', {'text': [{'id': 'T1', 'text': 'CHATAYO!', 'anchor': {'line': 'L1', 'say': 'Chatayo ko'}}],
                                'fun': [{'id': 'F1', 'kind': 'words', 'text': 'Chatayo', 'anchor': {'line': 'L3', 'say': 'Chatayo'}}],
                                'zooms': [{'id': 'Z1', 'anchor': {'line': 'L6', 'say': 'log dwaar'}}]})
        put(p / 'plan.json', {'items': [{'id': 'P1', 'anchor': {'line': 'L3', 'say': 'phir Chatayo ne'}, 'need': {'show': 'a bird'}}]})
        put(p / 'final' / 'post-texts.json', {'title': 'Chatayo mil gaya', 'tags': ['chatayo', 'lanka']})
        put(p / 'project.json', {**read(p / 'project.json'), 'video_name': 'Chatayo ki khoj'})
        self.find(p, self.hear())
        return p

    def test_our_own_joke_is_no_quote(self):
        """28 Dec 2026: his misheard "light" is "are" in line 3; our joke there, "Light him up?", became "Are him up?". A name is put right in both."""
        p = self.video()
        put(p / 'polish.json', {'fun': [{'id': 'U1', 'kind': 'joke', 'text': 'Light him up?', 'anchor': {'line': 'L3', 'say': 'light Chatayo'}},
                                        {'id': 'U2', 'kind': 'words', 'text': 'light', 'anchor': {'line': 'L3', 'say': 'light'}},
                                        {'id': 'U3', 'kind': 'freeze', 'text': 'Chatayo: chhutti par', 'anchor': {'line': 'L3', 'say': 'Chatayo'}}]})
        from editkaro import fixword
        fixword.reach(p, [{'old': 'light', 'new': 'are', 'lines': {3}, 'gone': True}, {'old': 'Chatayo', 'new': 'Jatayu', 'lines': {3}, 'gone': True}])
        a, b, c = read(p / 'polish.json')['fun']
        self.assertEqual((a['text'], a['anchor']['say']), ('Light him up?', 'are Jatayu'))        # (the quote of his words is put right)
        self.assertEqual((b['text'], c['text']), ('are', 'Jatayu: chhutti par'))

    def test_one_answer_is_right_everywhere(self):
        p = self.full()
        n = next(r['n'] for r in unclear.load(p)['rows'] if r['heard'] == 'Chatayo')
        out = self.take(p, {n: 'word:Jatayu'})
        self.assertIn('2 place(s)', out[0])
        self.assertNotIn('Chatayo', self.text(p))
        self.assertIn('Jatayu', (p / 'transcript' / 'transcript.txt').read_text(encoding='utf-8'))
        self.assertIn('Jatayu', (p / 'clean.srt').read_text(encoding='utf-8'))
        polish = read(p / 'polish.json')
        self.assertEqual(polish['text'][0]['text'], 'JATAYU!')           # (capital letters stay)
        self.assertEqual(polish['fun'][0]['text'], 'Jatayu')
        self.assertEqual(polish['text'][0]['anchor']['say'], 'Jatayu ko')
        self.assertEqual(polish['zooms'][0]['anchor']['say'], 'log dwaar')
        self.assertEqual(read(p / 'plan.json')['items'][0]['anchor']['say'], 'phir Jatayu ne')
        self.assertEqual(read(p / 'final' / 'post-texts.json'), {'title': 'Jatayu mil gaya', 'tags': ['Jatayu', 'lanka']})
        self.assertEqual(read(p / 'project.json')['video_name'], 'Jatayu ki khoj')
        w = next(w for w in self.words(p) if w['w'] == 'Jatayu')
        self.assertEqual((w['fixed'], w['p'], w['was'], w['s']), (True, 1.0, 'Chatayo', 2.2))

    def test_the_captions_write_it_exactly_as_he_did(self):
        p = self.full()
        n = next(r['n'] for r in unclear.load(p)['rows'] if r['heard'] == 'Chatayo')
        table = {'jatayu': 'Jataayu'}                                # (the house spelling never touches his word)
        self.take(p, {n: 'word:Jatayu'})
        cs = captions.cues(read(p / 'timeline.json'), self.words(p), table=table)
        self.assertIn('Jatayu', cs[0][2])

    def test_it_stays_when_the_words_are_heard_again(self):
        p = self.full()
        n = next(r['n'] for r in unclear.load(p)['rows'] if r['heard'] == 'Chatayo')
        self.take(p, {n: 'word:Jatayu'})
        again = fixword.keep_fixed(self.words(p), said(LINES))
        self.assertEqual([w['w'] for w in again if w['w'].startswith(('Jatay', 'Chatay'))], ['Jatayu', 'Jatayu'])
        self.assertEqual(len(again), len(said(LINES)))

    def test_a_plan_written_later_with_the_old_word_finds_its_place(self):
        p = self.full()
        n = next(r['n'] for r in unclear.load(p)['rows'] if r['heard'] == 'Chatayo')
        self.take(p, {n: 'word:Jatayu ji'})                          # one word heard, two said
        words, lines = self.words(p), read(p / 'transcript' / 'sentences.json')
        i, j = broll.find_words(words, lines[2], 'phir Chatayo ne humko')
        self.assertEqual(' '.join(w['w'] for w in words[i:j + 1]), 'Phir Jatayu ji ne humko')

    def test_a_text_planned_later_with_the_old_word_is_put_right_too(self):
        p = self.full()
        n = next(r['n'] for r in unclear.load(p)['rows'] if r['heard'] == 'Chatayo')
        self.take(p, {n: 'word:Jatayu Raj'})
        put(p / 'polish.json', {'text': [{'text': 'Chatayo kaun?', 'anchor': {'line': 'L6'}}, {'text': 'Jatayu Raj', 'anchor': {'line': 'L1'}}]})
        self.assertEqual(fixword.still(p), ['polish.json (1)'])
        self.assertEqual([t['text'] for t in read(p / 'polish.json')['text']], ['Jatayu Raj kaun?', 'Jatayu Raj'])
        self.assertEqual(fixword.still(p), [])                       # twice changes nothing

    def test_a_name_made_longer_is_not_made_longer_twice(self):
        self.assertEqual(fixword._swap('Raj aur Raj', 'Raj', 'Raj Kumar'), 'Raj Kumar aur Raj Kumar')
        self.assertEqual(fixword._swap('Raj Kumar aur Raj', 'Raj', 'Raj Kumar'), 'Raj Kumar aur Raj Kumar')
        self.assertEqual(fixword._swap('(Ram-Raj!) RAJ?', 'Raj', 'Raja'), '(Ram-Raj!) RAJA?')

    def test_a_row_without_an_answer_changes_nothing(self):
        p = self.full()
        before = {f: (p / f).read_bytes() for f in ('transcript/words.json', 'polish.json', 'plan.json', 'project.json')}
        out = self.take(p, {}, everything=True)
        self.assertEqual({f: (p / f).read_bytes() for f in before}, before)
        self.assertIn('stay as they were heard', out[-1])

    def test_asked_once_never_twice(self):
        p = self.full()
        self.take(p, {}, everything=True)
        doc, say = self.find(p, self.hear())
        self.assertIn('never asked twice', say[0])
        self.assertTrue(all(r['answer'] for r in doc['rows']))
        from editkaro import questions
        self.assertEqual(len(questions.load(p)), 1)
        self.assertTrue(questions.load(p)[0]['replied'])

    def test_the_same_moment_in_another_video_of_the_stream_is_not_asked_again(self):
        """Two videos from one stream share scenes: his answers there count here, at the stream's own second."""
        p = self.video()
        self.find(p)
        n = {r['heard']: r['n'] for r in unclear.load(p)['rows']}
        self.take(p, {n['Chatayo']: 'word:Jatayu', n['stranger']: 'not me'}, everything=True)
        other = [(a - 4.0, text) for a, text in LINES[1:]] + [(18.0, 'Ek aur gufa/0.2 mili.')]        # (begins 4 s later in the same file)
        q = self.video('lanka-day-1-short', lines=other)
        doc = read(q / 'project.json')
        doc['sources'][0].update({'in': 4.0})
        put(q / 'project.json', doc)
        got, say = self.find(q)
        self.assertEqual(self.heard(got), ['gufa'])
        self.assertIn('Phir Jatayu ne', self.text(q))
        self.assertIn('asked before, in lanka-day-1', say[-1])
        self.assertIs([w for w in self.words(q) if w['w'] == 'stranger'][0]['caption'], False)
        r = self.video('another-file', lines=other)                   # another recording: asked
        doc['sources'][0].update({'path': 'day2.mp4'})
        put(r / 'project.json', doc)
        self.assertIn('Chatayo', self.heard(self.find(r)[0]))

    def test_not_me_stays_out_of_the_captions_and_in_the_transcript(self):
        p = self.video()
        self.find(p)
        n = next(r['n'] for r in unclear.load(p)['rows'] if r['heard'] == 'stranger')
        self.take(p, {n: 'not me'})
        srt = (p / 'clean.srt').read_text(encoding='utf-8')
        self.assertNotIn('stranger', srt)
        self.assertNotIn('Who goes', srt)
        self.assertIn('Chatayo', srt)
        self.assertIn('Who goes there stranger', (p / 'transcript' / 'transcript.txt').read_text(encoding='utf-8'))
        self.assertIs([w for w in fixword.keep_fixed(self.words(p), said(LINES)) if w['w'] == 'stranger'][0]['caption'], False)

    def test_an_ordinary_word_is_changed_only_where_he_heard_it(self):
        """"kal" corrected to "Kaal" in one line: a text that quotes another "kal" stays."""
        p = self.video(lines=[(1.0, 'Yahan par kal/0.2 rehta hai.'), (5.0, 'Hum kal phir aayenge.')])
        put(p / 'polish.json', {'text': [{'text': 'kal phir', 'anchor': {'line': 'L2', 'say': 'kal phir'}},
                                         {'text': 'kal rehta', 'anchor': {'line': 'L1', 'say': 'kal rehta'}}]})
        self.find(p)
        self.take(p, {1: 'word:Kaal'})
        self.assertEqual(self.text(p), 'Yahan par Kaal rehta hai. Hum kal phir aayenge.')
        self.assertEqual([t['text'] for t in read(p / 'polish.json')['text']], ['kal phir', 'Kaal rehta'])

    def test_answers_in_the_chat(self):
        self.assertEqual(unclear.answers_of('W1=Jatayu ji'), (1, 'word:Jatayu ji'))
        self.assertEqual(unclear.answers_of('w03: Not me'), (3, 'not me'))
        self.assertEqual(unclear.answers_of('4 = leave it'), (4, 'leave'))
        with self.assertRaises(SystemExit):
            unclear.answers_of('Jatayu')
        with self.assertRaises(SystemExit):
            self.take(self.full(), {77: 'word:Jatayu'})


class ThePage(Base):
    def setUp(self):
        super().setUp()
        self.p = self.video()
        self.find(self.p, self.hear())
        self.cut = []

        def clip(pdir, a, b, out):
            self.cut.append((a, b))
            put(out, 'sound')
            return out
        with mock.patch.object(unclear, 'sound_clip', clip):
            unclear.write_page(self.p, unclear.load(self.p))
        self.html = (self.p / 'unclear' / 'page.html').read_text(encoding='utf-8')

    def test_a_row_has_a_play_button_guesses_a_box_and_the_two_ways_out(self):
        self.assertIn('<mark>Chatayo</mark>', self.html)
        self.assertIn('data-a="word:Jatayu"', self.html)
        self.assertIn('data-a="leave"', self.html)
        self.assertIn('data-a="not me"', self.html)
        self.assertIn('0:02', self.html)                             # the time in his own recording
        self.assertEqual(self.html.count('<article'), len(unclear.load(self.p)['rows']))
        self.assertTrue(all(2.9 <= b - a <= 6.1 for a, b in self.cut), self.cut)

    def test_a_short_line_shows_the_words_around_it_and_not_me_leaves_them(self):
        p = self.video('short-line', lines=[(1.0, 'Hum chalte hain.'), (3.0, 'Dwaar/0.2'), (4.2, 'Sita ruko.')])
        words = said([(1.0, 'Hum chalte hain.'), (3.0, 'Aur dwaar./0.2'), (4.2, 'Sita ruko.')])
        transcribe.write_transcript(p, words, read(p / 'project.json'))
        self.find(p)
        doc = unclear.load(p)
        got = unclear.heard_there(p, doc['rows'][0])
        text = unclear.sentence(self.words(p), *got)
        self.assertIn('Aur [dwaar.]', text)
        self.assertIn('(Sita', text)
        self.take(p, {1: 'not me'})
        self.assertEqual([w['w'] for w in self.words(p) if w.get('caption') is False], ['Aur', 'dwaar.'])

    def test_the_sound_never_goes_over_the_edge_of_a_part(self):
        p = self.video('two-parts', lines=[(10.2, 'Yahan Chatayo/0.2 mila.'), (14.0, 'Phir pul/0.2 toota.')])
        doc = read(p / 'project.json')
        doc['sources'] = [{'name': 'a.mp4', 'offset': 0.0, 'duration': 10.0}, {'name': 'b.mp4', 'offset': 10.0, 'duration': 6.0}]
        put(p / 'project.json', doc)
        self.find(p)
        (a, b), _, _ = unclear.heard_there(p, unclear.load(p)['rows'][0])
        self.assertGreaterEqual(a, 10.0)

    def test_the_server_gives_out_its_sounds_and_nothing_else(self):
        import http.client
        import threading
        from http.server import ThreadingHTTPServer
        from editkaro import boardserver
        httpd = ThreadingHTTPServer(('127.0.0.1', 0), None)
        board = unclear.board_of(self.p, port=httpd.server_address[1])
        httpd.RequestHandlerClass = boardserver.handler(board)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)

        def ask(method, path, body=None, key=True):
            c = http.client.HTTPConnection('127.0.0.1', board.port, timeout=10)
            h = {'Cookie': f'ekboard={board.key}'} if key else {}
            data = json.dumps(body).encode() if body is not None else None
            if data:
                h.update({'x-editkaro': board.key, 'Origin': f'http://127.0.0.1:{board.port}', 'Content-Length': str(len(data))})
            c.request(method, path, body=data, headers=h)
            r = c.getresponse()
            out = (r.status, r.getheader('Content-Type'), r.getheader('Content-Security-Policy'), r.read())
            c.close()
            return out
        self.assertEqual(ask('GET', '/W01.m4a')[:2], (200, 'audio/mp4'))
        self.assertEqual(ask('GET', '/W01.m4a', key=False)[0], 403)
        self.assertIn("media-src 'self'", ask('GET', '/')[2])
        for path in ('/unclear.json', '/heard.json', '/../audio16k.wav', '/W01.wav', '/W1.m4a', '/x/W01.m4a', '/W99.m4a'):
            self.assertEqual(ask('GET', path)[0], 404, path)
        n = next(r['n'] for r in unclear.load(self.p)['rows'] if r['heard'] == 'Chatayo')
        self.assertEqual(ask('POST', '/submit', {'approve': True, 'replies': [{'n': n, 'reply': 'word:Jatayu'}]})[0], 200)
        self.assertTrue(board.sent.wait(5))
        with redirect_stdout(io.StringIO()):
            self.assertIn('"Chatayo" -> "Jatayu"', unclear.sent_answers(self.p)[0])
        self.assertIsNone(unclear.sent_answers(self.p))              # written once
        self.assertNotIn('Chatayo', self.text(self.p))

    def test_a_storyboard_page_plays_no_sounds(self):
        from editkaro import boardserver
        self.assertFalse(boardserver.Board.sounds)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
    def test_the_sound_of_a_row_is_cut_from_the_recording(self):
        import wave
        with wave.open(str(self.p / 'audio16k.wav'), 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b'\x00\x10' * 16000 * 8)
        f = unclear.sound_clip(self.p, 1.0, 4.0, self.p / 'unclear' / 'W07.m4a')
        self.assertGreater(f.stat().st_size, 1000)


class TheNextVideo(Base):
    """Phase 2: a name he corrected is right in the next video of the same game."""

    def corrected(self, **project):
        p = self.video(**{'game': 'Lanka 2', **project})
        self.find(p, self.hear())
        n = next(r['n'] for r in unclear.load(p)['rows'] if r['heard'] == 'Chatayo')
        return p, self.take(p, {n: 'word:Jatayu'})

    def test_the_same_game_is_put_right_by_itself_and_told(self):
        _, out = self.corrected()
        self.assertIn('kept for the next Lanka 2 video: Jatayu', out)
        p = self.video('lanka-day-2', lines=[(1.0, 'Kal wala Chatayo phir aaya.'), (5.0, 'Chatayo ko bulao.')], game='Lanka II')
        with redirect_stdout(io.StringIO()):
            say = heardnames.apply(p)
        self.assertEqual(self.text(p), 'Kal wala Jatayu phir aaya. Jatayu ko bulao.')
        self.assertIn('Put right as you told me last time (Lanka II): Chatayo -> Jatayu (2 places)', say[0])
        self.assertEqual(heardnames.apply(p), [])                    # done once
        self.assertEqual(heardnames.rows()[0]['times'], 2)

    def test_a_game_named_only_in_the_title_is_known_by_now(self):
        self.corrected()
        self.assertEqual(heardnames.about_of(self.video('lanka-day-3', title='Lanka 2: pehla din')), ('lanka2', 'Lanka 2'))

    def test_another_game_or_no_game_uses_nothing(self):
        self.corrected()
        for name, project in (('kishkindha', {'game': 'Kishkindha', 'title': 'Kishkindha'}), ('nothing', {'title': 'Ek kahaani'})):
            p = self.video(name, **project)
            self.assertEqual(heardnames.apply(p), [])
            self.assertIn('Chatayo', self.text(p))

    def test_an_ordinary_word_is_never_replaced_by_itself(self):
        with library.connect(write=True) as con:
            con.execute(heardnames.TABLE)
            con.execute("INSERT INTO heard_names VALUES ('kaal', 'Kaal', 'kl', 'lanka2', 'Lanka 2', '', 'x', 1, '', '')")
            con.execute("INSERT INTO heard_names VALUES ('call raj', 'Kaalraj', 'kl rj', 'lanka2', 'Lanka 2', '', 'x', 1, '', '')")
        p = self.video('lanka-day-2', lines=[(1.0, 'Hum kal call karenge.'), (5.0, 'Call Raj ko dekho.')], game='Lanka 2')
        with redirect_stdout(io.StringIO()):
            heardnames.apply(p)
        self.assertEqual(self.text(p), 'Hum kal call karenge. Kaalraj ko dekho.')

    def test_a_word_heard_clearly_that_is_no_name_stays(self):
        """"paksa" was a misheard "Pakshi": said clearly in small letters it is another word, unsure or as a name it is the bird."""
        with library.connect(write=True) as con:
            con.execute(heardnames.TABLE)
            con.execute("INSERT INTO heard_names VALUES ('paksa', 'Pakshi', 'pksa', 'lanka2', 'Lanka 2', '', 'x', 1, '', '')")
        for text, after in (('Woh paksa udhar hai.', 'Woh paksa udhar hai.'), ('Woh paksa/0.2 udhar hai.', 'Woh Pakshi udhar hai.'),
                            ('Woh Paksa udhar hai.', 'Woh Pakshi udhar hai.'), ('Paksa udhar, ek paksa idhar.', 'Paksa udhar, ek paksa idhar.')):
            p = self.video(f'day-{len(text)}-{text[4:9]}'.replace(' ', '').replace('/', ''), lines=[(1.0, text)], game='Lanka 2')
            with redirect_stdout(io.StringIO()):
                heardnames.apply(p)
            self.assertEqual(self.text(p), after)

    def test_undo_takes_it_back_and_it_stays_back(self):
        self.corrected()
        p = self.video('lanka-day-2', game='Lanka 2')
        before = self.words(p)
        with redirect_stdout(io.StringIO()):
            heardnames.apply(p)
            self.assertIn('Jatayu', self.text(p))
            out = heardnames.undo(p)
        self.assertEqual(self.words(p), before)
        self.assertIn('back as heard: Chatayo', out[0])
        self.assertEqual(heardnames.apply(p), [])

    def test_a_name_is_forgotten(self):
        self.corrected()
        self.assertEqual(heardnames.forget('jatayu'), 1)
        self.assertEqual(heardnames.rows(), [])

    def test_no_game_known_it_says_so_and_keeps_it_once_told(self):
        p, out = self.corrected(game='')
        self.assertTrue(any('--game' in x for x in out))
        self.assertEqual(heardnames.rows(), [])
        self.assertIn('kept for the next Lanka 2 video: Jatayu', heardnames.is_about(p, 'Lanka 2'))

    def test_only_names_are_kept(self):
        p = self.video(game='Lanka 2')
        self.assertEqual(heardnames.learn(p, [('kal', 'kaam'), ('Chatayo nahin', 'Jatayu nahin')]), [])

    def test_off_keeps_and_uses_nothing(self):
        self.cfg['remember_names'] = False
        _, out = self.corrected()
        self.assertFalse(any('kept' in x for x in out))
        self.assertEqual(heardnames.rows(), [])

    def test_a_library_that_can_not_be_opened_stops_nothing(self):
        p = self.video(game='Lanka 2')
        with mock.patch.object(library, 'connect', side_effect=OSError('locked')):
            self.assertEqual(heardnames.apply(p), [])
            self.assertEqual(heardnames.rows(), [])
            self.assertIn('could not be kept', heardnames.learn(p, [('Chatayo', 'Jatayu')])[0])


if __name__ == '__main__':
    unittest.main()
