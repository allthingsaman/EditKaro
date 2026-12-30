"""EK-047, phase 1: your own voice (myvoice), written lines spoken (say), and the ready voice. Everything here is made up: words with times,
and sounds that are only tones (a low one is Sita, a high one is Ravan). No model is loaded, nothing is fetched, no real voice is used.

    python run.py test -k MyVoice
"""
import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import common, howtalk, myvoice, saidlines, say, voicemodel, voicesound as snd  # noqa: E402

SITA, RAVAN = 200, 520          # the "voices": the height of a tone
ROW = {ln['id']: ln for ln in saidlines.load()['lines']}
FREE = ('kal subah main paanch baje uthi matlab bahut jaldi yaar . phir Hanuman ka message aaya aur maine turant phone uthaya . '
        'matlab socho yaar poori sena taiyaar thi . toh humne video banaya aur sabko bhej diya . kya aapne kabhi aisa kiya hai ? '
        'matlab main toh hairaan thi yaar . phir dopahar mein sab log aaye aur khana khaya .')


def line(i, who=1, lang='hindi'):
    return saidlines.as_said(ROW[i][lang], who).replace('_', ' ') if lang != 'english' else ROW[i]['english']


def recording(folder, name, script, room=0.0005, gain=0.3):
    """A made-up recording: [(text, voice)] -> (its sound file, its words with times). A word is 0.24 s of a tone, a pause 0.7 s."""
    import soundfile as sf
    rng, words, parts, t = np.random.default_rng(3), [], [np.zeros(8000)], 0.5
    for text, voice in script:
        for w in text.split():
            if w in '.?!।':
                words[-1]['w'] += w
                continue
            long = 0.24
            n = np.arange(int(long * 16000)) / 16000
            words.append({'w': w, 's': round(t, 3), 'e': round(t + long, 3), 'p': 0.9})
            parts += [gain * np.sin(2 * np.pi * voice * n) * np.hanning(len(n)) ** 0.3, np.zeros(640)]
            t += long + 0.04
        parts.append(np.zeros(11200))
        t += 0.7
    x = np.concatenate(parts)
    f = Path(folder) / name
    sf.write(str(f), np.clip(x + room * rng.normal(0, 1, len(x)), -1, 1).astype(np.float32), 16000)
    return f, words


def print_of(x):
    """A made-up voice print: which tone it is."""
    if len(x) < 8000:
        return None
    f = np.abs(np.fft.rfft(x))
    top = np.argmax(f) * 16000 / len(x)
    return np.array([1.0, 0.0] if top < 350 else [0.1, 0.995], np.float32)


ALL = [(line(i), SITA) for i in ROW]


class Folder(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = Path(d.name)
        self.words = {}
        for p in (mock.patch.object(common, 'OUTPUT', self.tmp / 'output'), mock.patch('editkaro.transcribe.transcribe', self.transcribed),
                  mock.patch('editkaro.transcribe.mic_track', return_value=None)):
            p.start()
            self.addCleanup(p.stop)
        self.home = self.tmp / 'output' / 'my-voice'

    def transcribed(self, x, *a):
        return self.words[len(x)], 'hinglish', 'made-up', 'cpu'

    def record(self, name, script, **kw):
        f, words = recording(self.tmp, name, script, **kw)
        self.words[len(snd.decode(f))] = words
        return f

    def add(self, *files):
        with contextlib.redirect_stdout(io.StringIO()):
            return myvoice.add(files, print_of, self.once_more)

    def once_more(self, files):
        raise AssertionError('no clip here has other words than its line')

    def said(self, fn, *a):
        text = io.StringIO()
        with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            try:
                self.result = fn(*a)
            except SystemExit as e:
                self.result = e
        return text.getvalue()


class TheLines(unittest.TestCase):
    def test_one_page_one_list(self):
        page = (ROOT / 'docs' / 'your-voice.md').read_text(encoding='utf-8')
        d = saidlines.load()
        self.assertEqual([ln['n'] for ln in d['lines']], list(range(11)))
        self.assertEqual(d['lines'][0]['id'], 'permission')
        for ln in d['lines']:
            for who in (0, 1):
                a, b = saidlines.as_said(ln['hinglish'], who), saidlines.as_said(ln['hindi'], who)
                self.assertEqual(len(a.split()), len(b.split()), ln['id'])
                self.assertIn(a, page)
            self.assertIn(ln['english'], page)
            self.assertIn(ln['how'], page)
        for q in d['questions']:
            self.assertIn(q['hinglish'], page)
            self.assertIn(q['english'], page)

    def words(self, text):
        return [{'w': w, 's': round(0.3 * k, 2), 'e': round(0.3 * k + 0.25, 2)} for k, w in enumerate(text.split())]

    def test_found_with_tries_and_mistakes_in_between(self):
        w = self.words('check check ' + line('normal')[:40] + ' अरे नहीं फिर से ' + line('normal') + ' ठीक है ' + line('normal') + ' ' + line('proud'))
        got = saidlines.find(w, ROW['normal'])
        self.assertEqual([(t['said'] > 0.95, t['who']) for t in got], [(True, 1), (True, 1)])            # two whole tries, as a woman says it
        self.assertLess(got[0]['e'], got[1]['s'])
        self.assertEqual(len(saidlines.find(w, ROW['proud'])), 1)
        self.assertEqual(saidlines.find(w, ROW['annoyed']), [])                                          # never said

    def test_however_it_is_written(self):
        """English letters, English words, "EditKaro" as one word or two."""
        for text in (line('permission', 0, 'hinglish'), line('permission', 0), 'Ye meri apni aawaz hai main edit karo ko is computer par iski copy banane ki permission deta hun'):
            t, = saidlines.find(self.words(text), ROW['permission'])
            self.assertGreater(t['said'], 0.85, text)
            self.assertEqual(t['who'], 0)
        self.assertEqual(howtalk.readable('मतलब'), 'matlab')
        t, = saidlines.find(self.words(ROW['joking']['english']), ROW['joking'])
        self.assertEqual((t['lang'], t['said']), ('en', 1.0))

    def test_numbers_and_english_words_the_way_they_are_heard(self):
        """The speech model writes "5", "24", and the same English word in both alphabets."""
        t, = saidlines.find(self.words(line('annoyed').replace('पाँच', '5')), ROW['annoyed'])
        self.assertEqual((t['said'], [w for w, ks, _ in t['words'] if ks == [9]]), (1.0, ['पाँच']))
        self.assertEqual(saidlines.heard('सिर्फ़ चौबीस मिनट', ['सिर्फ', '24', 'मिनिट'])[0], 1.0)
        self.assertEqual(saidlines.heard('in twenty four minutes', 'in 24 minutes.'.split())[0], 1.0)
        self.assertEqual(saidlines.spelled('2026'), ['दो', 'हज़ार', 'छब्बीस'])
        self.assertEqual((len(saidlines.HINDI), len(set(saidlines.HINDI))), (100, 100))
        self.assertEqual([howtalk.english(w) for w in ('कम्प्यूटर', 'फ़ोन', 'video', 'बात')], ['computer', 'phone', 'video', None])
        for w in 'मैं कम पास बस तुम और फिर काम दिन बात कर जाम आप एक'.split():                    # a Hindi word is never taken for an English one
            self.assertIsNone(howtalk.english(w), w)

    def test_only_begun(self):
        t, = saidlines.find(self.words('रुको रुको रुको ये कब'), ROW['surprised'])
        self.assertLess(t['said'], saidlines.TRY_FROM)

    def test_how_much_is_heard(self):
        self.assertEqual(saidlines.heard('Ram ne video banaya [laughs]', 'राम ने वीडियो बनाया'.split())[0], 1.0)
        self.assertEqual(saidlines.heard('एक दो तीन चार', 'एक तीन चार'.split())[0], 0.75)
        self.assertLess(saidlines.heard('एक दो तीन चार', 'एक दो तीन चार और फिर एक बार'.split())[0], 0.6)      # it went on talking
        self.assertEqual(saidlines.heard('एक दो', [])[0], 0.0)


class TheRecording(Folder):
    def test_a_whole_recording(self):
        script = [(line('permission'), SITA), ('देखो बात सिंपल है सुबह अरे नहीं फिर से', SITA), *[(t, v) for t, v in ALL[1:] if t != line('surprised')],
                  (line('normal'), SITA), (FREE, SITA), (FREE, SITA)]
        d = self.add(self.record('sita.wav', script))
        self.assertEqual(set(d['clips']), set(ROW) - {'permission', 'surprised'})
        self.assertEqual([m['line'] for m in d['missing']], ['surprised'])
        self.assertEqual(d['who'], 'her')
        self.assertIn('permission', d['permission']['file'])
        for i, c in d['clips'].items():
            self.assertTrue((self.home / c['file']).is_file(), i)
            self.assertTrue(3 <= c['seconds'] <= 10, (i, c['seconds']))
            self.assertRegex(c['text'], '[ऀ-ॿ]')                          # the voice model reads Devanagari
            self.assertNotIn('_', c['text'])
        self.assertEqual(d['clips']['normal']['tries'], 2)
        self.assertGreater(d['clips']['normal']['at'], d['clips']['inviting']['at'])     # as good as the first one: the later one stays
        self.assertIsNone(d['yes'])
        page = (self.home / 'how-you-talk.md').read_text(encoding='utf-8')
        self.assertIn('words a second', page)
        said = self.said(myvoice.show, d)
        self.assertIn('line 5 (surprised): it is not in the recording', said)
        self.assertIn(ROW['surprised']['hinglish'], said)                                # the one line to record again, word for word

    def test_the_exact_words_of_a_clip(self):
        """A small word is missing in what was heard: left out by the reader, or by the speech model? The clip alone is heard once more."""
        short = line('inviting').replace('पसंद ना आए', 'पसंद आए')
        self.assertNotEqual(short, line('inviting'))
        for really in (line('inviting'), short):
            asked = []

            def once_more(files):
                asked.extend(files)
                return {f: {'words': really.split()} for f, _ in files}
            self.once_more = once_more
            d = self.add(self.record(f'{len(really)}.wav', [ALL[0], (short, SITA)]))
            self.assertEqual(d['clips']['inviting']['text'], really)
            self.assertNotIn('line', d['clips']['inviting'])
            self.assertEqual([Path(f).name for f, _ in asked], ['inviting.wav'])
            self.said(myvoice.forget, True)

    def test_no_permission_no_copy(self):
        d = self.add(self.record('a.wav', ALL[1:]))
        self.assertEqual((d['permission'], d['clips'], d['missing'][0]['line']), (None, {}, 'permission'))
        self.assertFalse((self.home / 'clips').exists())
        self.assertFalse((self.home / 'how-you-talk.md').exists())
        self.assertIsNone(myvoice.voice()[0])
        self.assertIsNone(myvoice.voice(for_sample=True)[0])
        self.assertIn('line 0', myvoice.next_step(d))
        # ... and the line alone, recorded later, is enough: the first recording is still there
        d = self.add(self.record('b.wav', [ALL[0]]))
        self.assertEqual(len(d['clips']), 10)

    def test_a_no_is_no_permission(self):
        no = line('permission').replace('देती', 'नहीं देती')
        half = ' '.join(line('permission').split()[:6])
        other = [line('permission').replace(a, b) for a, b in (('परमिशन', 'चीज़'), ('कॉपी', 'चाय'), ('आवाज़', 'गाड़ी'))]
        for k, text in enumerate((no, half, *other, line('permission') + ' नहीं')):
            d = self.add(self.record(f'{k}.wav', [(text, SITA), *ALL[1:]]))
            self.assertEqual(d['clips'], {}, text)

    def test_the_permission_of_another_voice_does_not_count(self):
        d = self.add(self.record('a.wav', [(line('permission'), RAVAN), *ALL[1:]]))
        self.assertEqual(d['clips'], {})
        self.assertEqual(len(d['others']), 10)
        self.assertIsNone(myvoice.voice(for_sample=True)[0])

    def test_another_speaker_is_left_out_and_named(self):
        d = self.add(self.record('a.wav', [(t, RAVAN if k in (3, 7) else SITA) for k, (t, _) in enumerate(ALL)]))
        self.assertEqual(sorted(o['line'] for o in d['others']), ['annoyed', 'explaining'])
        self.assertFalse({'annoyed', 'explaining'} & set(d['clips']))
        self.assertEqual(len(d['clips']), 8)
        text = self.said(myvoice.show, d)
        self.assertIn('another voice than the one that gave the permission', text)
        self.assertIn('! line 7 at', text)

    def test_an_angry_line_is_still_the_same_person(self):
        def p(a):
            return np.array([np.cos(np.radians(a)), np.sin(np.radians(a)), 0], np.float32)
        self.assertEqual(myvoice.same_voice(p(0), [p(40), p(35), p(60), p(80), None]), [True, True, True, False, False])     # 60: near the sure ones
        self.assertEqual(myvoice.same_voice(p(0), [p(60)]), [False])

    def test_one_line_again(self):
        self.add(self.record('a.wav', [x for x in ALL if x[0] != line('serious')]))
        old = myvoice.load()
        old['yes'] = {'key': old['key']}
        common.save_json(self.home / 'voice.json', old)
        d = self.add(self.record('b.wav', [(line('serious'), SITA)]))
        self.assertEqual((len(d['clips']), d['missing']), (10, []))
        self.assertIsNone(d['yes'])                                        # new clips: another sample, another yes
        with self.assertRaises(SystemExit):                                # Ravan can't slip in later
            with contextlib.redirect_stderr(io.StringIO()):
                self.add(self.record('c.wav', [(line('permission'), RAVAN), (line('proud'), RAVAN)]))
        d = self.add(self.record('d.wav', [(line('proud') + ' अरे', RAVAN)]))
        self.assertEqual(d['others'][0]['line'], 'proud')
        self.assertEqual(d['clips']['proud']['sha'], old['clips']['proud']['sha'])

    def test_a_recording_that_is_gone(self):
        """The file was deleted from the phone's folder: what was cut from it stays."""
        f = self.record('a.wav', [x for x in ALL if x[0] != line('serious')])
        self.add(f)
        f.unlink()
        d = self.add(self.record('b.wav', [(line('serious'), SITA)]))
        self.assertEqual((len(d['clips']), d['missing']), (10, []))
        self.assertTrue(d['permission'])

    def test_too_noisy_and_too_loud(self):
        d = self.add(self.record('a.wav', ALL, room=0.12))
        self.assertEqual(d['clips'], {})
        self.assertIn('too noisy', d['missing'][0]['why'])
        self.said(myvoice.forget, True)
        d = self.add(self.record('b.wav', ALL, gain=1.6))
        self.assertIn('too loud', d['missing'][0]['why'])

    def test_a_file_in_the_folder(self):
        self.home.mkdir(parents=True)
        f = self.record('a.wav', ALL)
        f.rename(self.home / 'a.wav')
        (self.home / 'notes.txt').write_text('x')
        self.assertEqual([p.name for p in myvoice.new_recordings({})], ['a.wav'])
        d = self.add(self.home / 'a.wav')
        self.assertEqual(myvoice.new_recordings(d), [])


class TheYes(Folder):
    def setUp(self):
        super().setUp()
        self.add(self.record('sita.wav', ALL))
        self.spoken = []

    def speak(self, lines, out, voice):
        import soundfile as sf
        self.spoken.append((lines, voice))
        out.mkdir(parents=True, exist_ok=True)
        for ln in lines:
            sf.write(str(out / f"{ln['name']}.wav"), np.zeros(4800, np.float32), 48000)
        return [{'file': str(out / f"{ln['name']}.wav")} for ln in lines]

    def test_the_sample_first_then_the_yes(self):
        self.assertIn('waits for your yes', myvoice.voice()[1])
        self.assertIn('sample', self.said(myvoice.thats_me))
        self.assertIsNone(myvoice.voice()[0])
        self.said(myvoice.sample, self.speak)
        lines, _ = self.spoken[0]
        self.assertEqual([ln['feeling'] for ln in lines], ['normal', 'excited', 'serious'])
        self.assertTrue((self.home / 'sample' / 'sample.wav').is_file())
        self.assertIsNone(myvoice.voice()[0])                              # heard is not yet a yes
        self.said(myvoice.thats_me)
        v, why = myvoice.voice()
        self.assertEqual((v['who'], len(v['clips']), why), ('mine', 10, ''))

    def test_the_recording_then_the_sample_in_a_program_of_its_own(self):
        """What heard the recording holds a part of the card, and the voice model needs all of it."""
        f, asked = self.record('new.wav', ALL), []

        def run(cmd, **kw):
            asked.append(cmd)
            return subprocess.CompletedProcess(cmd, 0)
        with mock.patch.object(sys, 'argv', ['myvoice', str(f)]), mock.patch.object(voicemodel, 'why_not', return_value=''), \
                mock.patch.object(myvoice, 'add', lambda paths: myvoice.load()), mock.patch.object(myvoice.subprocess, 'run', run):
            self.assertIn('10 of 10 feelings found', self.said(myvoice.main))
        self.assertEqual(asked[0][-2:], ['editkaro.myvoice', '--sample'])
        with mock.patch.object(sys, 'argv', ['myvoice', str(f)]), mock.patch.object(voicemodel, 'why_not', return_value='no card here'), \
                mock.patch.object(myvoice, 'add', lambda paths: myvoice.load()), mock.patch.object(myvoice.subprocess, 'run', run):
            self.assertIn('next: no card here', self.said(myvoice.main))
        self.assertEqual(len(asked), 1)

    def test_another_sound_in_the_place_of_a_clip(self):
        self.said(myvoice.sample, self.speak)
        self.said(myvoice.thats_me)
        (self.home / 'clips' / 'proud.wav').write_bytes((self.home / 'clips' / 'joking.wav').read_bytes())
        self.assertIsNone(myvoice.voice()[0])
        self.assertIn('proud.wav', myvoice.voice()[1])

    def test_forget_leaves_nothing(self):
        import soundfile as sf
        advert, kept = self.tmp / 'advert', self.tmp / 'kept'
        for d in (advert, kept):
            d.mkdir()
            for n in ('a.wav', 'b.wav'):
                sf.write(str(d / n), np.zeros(480, np.float32), 48000)
        (advert / 'said.json').write_text('{}')
        myvoice.made([advert / 'a.wav', advert / 'b.wav', kept / 'a.wav'])
        (kept / 'a.wav').write_bytes(b'something of his own')
        text = self.said(myvoice.forget)
        self.assertIs(self.result, False)
        self.assertTrue(self.home.is_dir() and (advert / 'a.wav').is_file())       # only told
        for name in (str(self.home), str(advert / 'a.wav'), 'sita.wav', '--yes'):
            self.assertIn(name, text)
        self.said(myvoice.forget, True)
        self.assertFalse(self.home.exists())
        self.assertFalse(advert.exists())
        self.assertTrue((kept / 'a.wav').is_file() and (kept / 'b.wav').is_file() and (self.tmp / 'sita.wav').is_file())
        self.assertEqual(myvoice.load(), {})
        self.assertIsNone(myvoice.voice()[0])
        self.assertIn('nothing to forget', self.said(myvoice.forget, True))


class HowYouTalk(unittest.TestCase):
    def part(self, text, long=0.25):
        words, t = [], 0.0
        for w in text.split():
            if w in '.?!':
                words[-1]['w'] += w
                t += 0.6
                continue
            words.append({'w': w, 's': t, 'e': t + long, 'p': 0.9})
            t += long
        n = np.arange(int(16000 * (t + 0.2))) / 16000
        x = 0.3 * np.sin(2 * np.pi * np.cumsum(200 + 30 * np.sin(2 * np.pi * n)) / 16000)
        for a, b in zip(words, words[1:]):
            x[int(a['e'] * 16000):int(b['s'] * 16000)] = 0
        return words, x.astype(np.float32)

    def test_too_little_is_said_so(self):
        f = howtalk.facts([self.part('main theek hoon . tum kaise ho ?')])
        self.assertNotIn('pace', f)
        self.assertIn('Too little to say anything', howtalk.text(f))

    def test_what_it_says(self):
        hindi = ('मतलब मैंने video बनाया यार . मतलब सेना तैयार थी और रावण हैरान था . फिर हनुमान आया और मैंने phone उठाया . क्या आपने कभी ऐसा किया है ? '
                 'मतलब सोचो यार क्या बात है . फिर हनुमान ने लंका देखी और हनुमान हँसा . ') * 3
        f = howtalk.facts([self.part(hindi)])
        self.assertAlmostEqual(f['pace'], 4.0, delta=0.4)
        self.assertAlmostEqual(f['height_hz'], 200, delta=15)
        self.assertGreater(f['moves'], 1)
        self.assertEqual(f['english_words'][:2], ['video', 'phone'])
        fav = [w for w, _ in f['favourites']]
        self.assertTrue({'matlab', 'yaar', 'hanuman'} <= {w.lower() for w in fav}, fav)
        self.assertEqual(f['starts'][0][0], 'matlab')
        page = howtalk.text(f, 'her')
        for word in ('first impression', 'words a second', 'half tones', 'matlab', 'main karti hoon'):
            self.assertIn(word, page)
        self.assertNotRegex(page, '[ऀ-ॿ]')                                 # in letters everybody who writes scripts can read

    def test_the_height_of_a_voice(self):
        n = np.arange(32000) / 16000
        for hz in (90, 150, 230):
            x = sum(np.sin(2 * np.pi * hz * k * n) / k for k in range(1, 9)).astype(np.float32)
            self.assertAlmostEqual(snd.melody(x)[0], hz, delta=4)
        self.assertEqual(snd.melody(np.random.default_rng(1).normal(0, 0.1, 32000).astype(np.float32)), (None, None))


class WrittenLines(Folder):
    LINES = [{'name': 'one', 'feeling': 'excited', 'text': 'राम ने धनुष उठाया!'}, {'name': 'two', 'text': 'Sita smiled at him.'}]

    def test_what_a_line_needs(self):
        got = say.checked(self.LINES)
        self.assertEqual([(g['name'], g['feeling'], g['lang']) for g in got], [('one', 'excited', 'hi'), ('two', 'normal', 'en')])
        for bad, word in (([{'text': ''}], 'no "text"'), ([{'text': 'राम', 'feeling': 'sleepy'}], 'sleepy'), ([{'text': 'Ram aaya', 'lang': 'hi'}], 'Devanagari'),
                          ([{'text': 'राम', 'name': 'a'}, {'text': 'सीता', 'name': 'A'}], 'two lines')):
            self.assertIn(word, self.said(say.checked, bad))
            self.assertIsInstance(self.result, SystemExit)

    def test_which_voice(self):
        self.assertEqual(say.pick_voice()[0]['who'], 'jahnavi')                     # no voice of your own: the ready one
        self.assertIn('no voice of your own', self.said(say.pick_voice, 'mine'))
        self.assertIsInstance(self.result, SystemExit)
        for other in ('Vaidehi', 'Siddhant', 'nakul'):                              # the model has more; EditKaro offers one
            self.assertIn('two voices', self.said(say.pick_voice, other))
        own = {'who': 'mine', 'clips': {}}
        with mock.patch.object(myvoice, 'voice', return_value=(own, '')):
            self.assertIs(say.pick_voice()[0], own)
            self.assertEqual(say.pick_voice('Jahnavi')[0]['who'], 'jahnavi')        # asked for: she speaks

    def test_the_clip_of_the_feeling(self):
        clips = {'normal': 1, 'proud': 2, 'serious': 3}
        self.assertEqual([say.clip_for(f, clips) for f in ('proud', 'excited', 'annoyed', 'curious')], ['proud', 'proud', 'serious', 'normal'])
        self.assertEqual(say.clip_for('joking', {'inviting': 1}), 'inviting')

    def test_the_try_that_stays(self):
        def t(right, near, ended=True, gap=0.1):
            return {'right': right, 'letters': right, 'near': near, 'ended': ended, 'gap': gap}
        a, b, c, d = t(1.0, 0.60), t(1.0, 0.72), t(0.6, 0.90), t(1.0, 0.80, ended=False)
        self.assertIs(say.choose([a, b, c, d]), b)                                  # all words, and the nearest voice of those
        self.assertTrue(say.good(b))
        for bad, word in ((c, '60 of 100'), (d, 'did not end'), (t(1.0, 0.7, gap=2.0), 'hole'), (t(1.0, 0.2), 'not sound like')):
            self.assertFalse(say.good(bad))
            self.assertIn(word, say.why_not_good(bad))
        self.assertTrue(say.good(t(1.0, None)))

    def speak(self, voice, heard):
        """say.speak with a made-up voice model and speech model. heard: {line: [what is heard in round 1, round 2]}."""
        import soundfile as sf
        self.asked = []

        def tries(lines, voice, out, seed, takes, quiet):
            r = len(self.asked)
            self.asked.append([ln['name'] for ln in lines])
            got = {}
            for ln in lines:
                files = []
                for k in range(takes):
                    f = out / f"{ln['name']}-{seed}{k}.wav"
                    n = np.arange(24000 * 2) / 24000
                    sf.write(str(f), 0.2 * np.sin(2 * np.pi * SITA * n).astype(np.float32), 24000)
                    files.append({'file': str(f), 'seconds': 2.0, 'ended': True})
                    self.hears[str(f)] = {'words': heard[ln['name']][r].split(), 'text': heard[ln['name']][r], 'gap': 0.0}
                got[ln['name']] = {'spoken': ln['text'], 'takes': files}
            return got, {'held_mb': 3500}
        self.hears = {}
        with mock.patch.object(say, 'tries', tries), mock.patch.object(say, 'listen', lambda files: self.hears), \
                mock.patch.object(voicemodel, 'why_not', return_value=''), mock.patch.object(voicemodel, 'busy', return_value=''), \
                mock.patch.object(snd, 'know_voices', return_value=object()), mock.patch.object(snd, 'voice_print', lambda x, s: print_of(x)):
            return self.said(say.speak, self.LINES, self.tmp / 'said', voice)

    def test_one_checked_sound_for_each_line(self):
        import soundfile as sf
        text = self.speak({'who': 'jahnavi', 'clips': {}, 'own_near': None}, {'one': ['राम ने धनुष उठाया'], 'two': ['Sita smiled at him']})
        rows = self.result
        self.assertEqual([(r['name'], r['ok'], r['right']) for r in rows], [('one', True, 1.0), ('two', True, 1.0)])
        self.assertEqual(self.asked, [['one', 'two']])
        for r in rows:
            i = sf.info(r['file'])
            self.assertEqual((i.samplerate, i.channels), (48000, 1))
        self.assertIn('listeners are told', text)
        self.assertEqual(sorted(p.name for p in (self.tmp / 'said').iterdir()), ['one.wav', 'said.json', 'two.wav'])
        self.assertFalse((self.home / 'made.json').exists())                        # nothing of yours is in Jahnavi's lines

    def test_a_line_that_is_never_right_is_named(self):
        self.speak({'who': 'jahnavi', 'clips': {}, 'own_near': None}, {'one': ['कुछ और ही', 'राम ने'], 'two': ['Sita smiled', 'Sita smiled at him']})
        self.assertEqual(self.asked, [['one', 'two'], ['one', 'two']])
        one, two = self.result
        self.assertEqual((one['ok'], two['ok'], one['tries']), (False, True, 8))
        self.assertIn('50 of 100 words', one['why'])

    def test_your_own_voice_is_noted_for_forget(self):
        self.add(self.record('sita.wav', ALL))
        voice, _ = myvoice.voice(for_sample=True)
        self.speak(voice, {'one': ['राम ने धनुष उठाया'], 'two': ['Sita smiled at him']})
        self.assertEqual({r['clip'] for r in self.result}, {'excited', 'normal'})
        self.said(myvoice.forget, True)
        self.assertFalse((self.tmp / 'said').exists())

    def test_the_model_stops(self):
        with mock.patch.object(say, 'tries', side_effect=RuntimeError('no room')), mock.patch.object(voicemodel, 'why_not', return_value=''), \
                mock.patch.object(voicemodel, 'busy', return_value=''), mock.patch.object(snd, 'know_voices', return_value=None):
            text = self.said(say.speak, self.LINES, self.tmp / 'said', {'who': 'jahnavi', 'clips': {}})
        self.assertEqual(self.result, [])
        self.assertIn('no room', text)

    def test_without_a_card_the_page_to_read(self):
        f = self.tmp / 'lines.json'
        f.write_text(json.dumps([{**self.LINES[0], 'show': 'Ram ne dhanush uthaya!'}]), encoding='utf-8')
        with mock.patch.object(sys, 'argv', ['say', str(f)]):                       # (EDITKARO_CARD is off in the tests: no card)
            text = self.said(say.main)
        self.assertIn('need an NVIDIA graphics card', text)
        page = (self.tmp / 'said' / 'read-it-yourself.md').read_text(encoding='utf-8')
        self.assertIn('Ram ne dhanush uthaya!', page)
        self.assertIn(ROW['excited']['how'], page)
        self.assertFalse(list((self.tmp / 'said').glob('*.wav')))

    def test_quicker_never_silly(self):
        self.assertEqual(snd.faster_by(10, 5.0, 3.9), snd.QUICKER)
        self.assertEqual(snd.faster_by(10, 2.5, 3.9), 1.0)
        self.assertEqual(snd.faster_by(10, 5.0, None), 1.0)


class TheVoiceModel(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = Path(d.name)
        for p in (mock.patch.object(voicemodel, 'HOME', self.tmp / 'cache'), mock.patch.dict('os.environ', {'EDITKARO_VOICE_MODEL': ''})):
            p.start()
            self.addCleanup(p.stop)

    def get(self, agree, card=''):
        self.asked, text = [], io.StringIO()

        def fetch(name):
            return lambda: self.asked.append(name) or ''
        with mock.patch.object(voicemodel, 'no_card', return_value=card), mock.patch.object(voicemodel, 'get_programs', fetch('programs')), \
                mock.patch.object(voicemodel, 'get_code', fetch('code')), mock.patch.object(voicemodel, 'get_weights', fetch('model')), \
                mock.patch.object(voicemodel.shutil, 'disk_usage', return_value=mock.Mock(free=50e9)), contextlib.redirect_stdout(text):
            voicemodel.get(agree)
        return text.getvalue()

    def test_nothing_comes_without_a_yes(self):
        text = self.get(False)
        for word in ('Apache-2.0', 'CC BY 4.0', '5.5 GB', '--agree'):
            self.assertIn(word, text)
        self.assertEqual(self.asked, [])
        self.assertFalse((self.tmp / 'cache').exists())
        self.get(True, card='no card here')
        self.assertEqual(self.asked, [])                                            # it would be of no use
        self.get(True)
        self.assertEqual(self.asked, ['programs', 'code', 'model'])

    def test_a_folder_that_is_there_already(self):
        """Pointed at by the setting or the variable: only read. What is missing there is said, never fetched into it."""
        where = self.tmp / 'where.json'
        where.write_text(json.dumps({'python': str(self.tmp / 'py.exe'), 'code': str(self.tmp / 'src'), 'weights': str(self.tmp / 'w')}))
        with mock.patch.dict('os.environ', {'EDITKARO_VOICE_MODEL': str(where)}):
            at = voicemodel.places()
            self.assertEqual((at['code'], at['yours']), (self.tmp / 'src', True))
            self.assertIn('correct the setting', self.get(True))
            self.assertEqual(self.asked, [])
        self.assertEqual(voicemodel.places({'voice_model': 'D:/voice'})['weights'], Path('D:/voice/weights'))
        self.assertEqual(voicemodel.places({})['weights'], self.tmp / 'cache' / 'weights')
        self.assertEqual(voicemodel.missing(voicemodel.places({})), ['programs', 'code', 'model'])

    def test_no_card_is_said_honestly(self):
        self.assertIn('Read the lines yourself', voicemodel.why_not())             # (the tests have no card)

    def test_only_the_right_files_count(self):
        import hashlib
        (self.tmp / 'a').write_bytes(b'right')
        files = {'a': (5, hashlib.sha256(b'right').hexdigest()), 'b': (3, None)}
        self.assertEqual(voicemodel.wrong_files(self.tmp, files), ['b'])
        (self.tmp / 'a').write_bytes(b'wrong')
        self.assertEqual(voicemodel.wrong_files(self.tmp, files), ['a', 'b'])

    def test_the_code_must_be_the_one(self):
        import zipfile
        pack = io.BytesIO()
        with zipfile.ZipFile(pack, 'w') as z:
            z.writestr('maya/maya3/prompt.py', 'print("something else")')
            z.writestr('maya/../../outside.py', 'x')
        (self.tmp / 'cache').mkdir()
        with mock.patch.object(voicemodel.urllib.request, 'urlopen', return_value=contextlib.closing(io.BytesIO(pack.getvalue()))), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertIn('not the one', voicemodel.get_code())
        self.assertEqual([p.name for p in self.tmp.rglob('*.py')], [])

    def test_the_model_runs_apart(self):
        """voiceworker.py runs in the model's own Python: it asks for nothing of EditKaro."""
        text = (ROOT / 'editkaro' / 'voiceworker.py').read_text(encoding='utf-8')
        self.assertNotRegex(text, r'(?m)^\s*(from \.|from editkaro|import editkaro)')


class NeverOnGitHub(unittest.TestCase):
    def test_no_voice_in_git(self):
        def git(*a):
            return subprocess.run(['git', '-C', str(ROOT), *a], capture_output=True, text=True, encoding='utf-8')
        if git('rev-parse').returncode:
            self.skipTest('a copy without git')
        sounds = [f for f in git('ls-files').stdout.split('\n') if re.search(r'\.(wav|mp3|m4a|aac|ogg|opus|flac|amr|wma|3gp|mp4|mov|mkv|webm)$', f, re.I)]
        self.assertEqual(sorted(sounds), ['docs/media/demo.mp4', 'sample/raw.mp4'])     # EditKaro's own two, nobody's recording
        for f in ('output/my-voice/me.m4a', 'output/my-voice/clips/normal.wav', 'output/my-voice/voice.json', 'output/my-voice/how-you-talk.md', 'my-voice.3gp'):
            self.assertEqual(git('check-ignore', '-q', f).returncode, 0, f'{f} could be committed')


if __name__ == '__main__':
    unittest.main()
