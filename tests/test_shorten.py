"""EK-027 "Make it 10 minutes": a made-up Ramayan review with a side story, a joke, a question, a point said twice.

    python run.py test -k Shorten
"""
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import arrange, brief as br, cut as cutlib, edits, export, shorten, takes as takeslib  # noqa: E402
from editkaro.broll import word_kept  # noqa: E402
from editkaro.transcribe import write_transcript  # noqa: E402
from tests.test_arrange import fingerprints, load, quiet, save, say  # noqa: E402
from tests.test_learn import LUA_STAND_IN  # noqa: E402
from tests.test_polish import FUSCRIPT, LUA_BOTH, LUA_FAKE_RESOLVE, FakeResolve, ResolveFiles  # noqa: E402

SR = 16000
PARTS = [
    ['Namaste dosto aaj hum Ramayan ki nayi film ki baat karenge.',                     # L1   0:00
     'Subah ka show tha isliye hum log thoda jaldi nikal gaye.',                        # L2
     'Film mein Hanuman ki chhalaang wala scene bahut zabardast tha.',                  # L3
     'Samudra ke upar udta hua veer dekh ke rongte khade ho gaye.',                     # L4
     'Popcorn ki line itni lambi thi ki poochho hi mat bhai.',                          # L5   a side story
     'Parking wale ne bhi do sau rupaye maang liye us din.',                            # L6
     'Yudh ke drishya kaafi bade parde ke layak bane hain yaar.',                       # L7
     'Ravan ki sena ka design mujhe dil se pasand aaya hai.',                           # L8
     'Ab socho Kumbhakaran ko subah uthana kitna mushkil kaam hoga.',                   # L9   the setup ...
     'Alarm khud uske saamne haath jod ke so jaata hoga.',                              # L10  ... and its punchline
     'Gaane thode lambe lage mujhe is baar sach bolu to.'],                             # L11
    ['Woh udne wala hissa kya hi shaandaar tha phir se bolunga.',                       # L12  said before (L3-L4)
     'Kya bachchon ko le ja sakte hain yeh sawaal sab poochhte?',                       # L13  a question ...
     'Haan bilkul koi dikkat nahin hai aaram se jaaiye aap.',                           # L14  ... and its answer
     'Lanka ka mahal asli lagta hai har taraf sona hi sona.',                           # L15  said only here
     'To meri taraf se yeh kahaani theatre mein hi dekhna.',                            # L16
     'Milte hain agle video mein tab tak ke liye bye bye.'],                            # L17
]
READING = {
    'version': 1,
    'can_go': [
        {'lines': ['L5-L6'], 'what': 'The popcorn and the parking', 'reason': 'side_story', 'why': 'not about the film', 'weight': 1},
        {'lines': ['L12'], 'what': 'The leap, once more', 'reason': 'said_before', 'stays': ['L3-L4'], 'weight': 2},
        {'lines': ['L13'], 'what': 'Can children watch it', 'reason': 'detail', 'why': 'few ask', 'weight': 2},
        {'lines': ['L11'], 'what': 'The long songs', 'reason': 'detail', 'why': 'a small thing', 'weight': 3},
        {'lines': ['L9'], 'what': 'Waking Kumbhakaran', 'reason': 'side_story', 'why': 'a joke', 'loses': 'the alarm joke', 'weight': 2},
        {'lines': ['L15'], 'what': 'The palace of gold', 'reason': 'real_point', 'loses': 'that Lanka looks real', 'weight': 4}],
    'together': [['L13', 'L14']],
    'must_stay': [{'lines': ['L7'], 'why': 'he said the war must stay'}],
    'short_version': 'the leap, the war and his verdict'}
READER = {'version': 1, 'video': {'about': 'a review', 'mood': 'funny'}, 'hooks': [], 'subjects': [],
          'lines': [{'line': 'L9', 'mark': 'setup'}, {'line': 'L10', 'mark': 'punchline'}]}


def setUpModule():                                       # no video files here: nothing to look at in the pauses
    p = mock.patch.object(takeslib, 'find_actions', lambda *a: [])
    p.start()
    unittest.addModuleCleanup(p.stop)


MADE = {}


def make_project(d, reading=READING, target=None):
    """The clean cut of the made-up review (built once, then copied)."""
    if 'dir' not in MADE:
        MADE['dir'] = tempfile.TemporaryDirectory()
        unittest.addModuleCleanup(lambda: MADE.pop('dir').cleanup())
        build_project(MADE['dir'].name)
    pdir = Path(d) / 'ramayan'
    shutil.copytree(Path(MADE['dir'].name) / 'ramayan', pdir)
    if target:
        save(pdir, 'project.json', {**load(pdir, 'project.json'), 'target_minutes': target})
    if reading:
        save(pdir, 'read/shorten.json', reading)
    return pdir


def build_project(d):
    pdir = Path(d) / 'ramayan'
    (pdir / 'transcript').mkdir(parents=True)
    src = {'width': 1280, 'height': 720, 'fps': '25/1', 'vfr': False, 'audio_tracks': 1}
    words, sources, t = [], [], 0.0
    for k, lines in enumerate(PARTS):
        start = t
        t += 1.0
        for x in lines:
            ws, t = say(x, t, k)
            words += ws
            t += 1.2
        t = round(np.ceil(t) + 1.0, 3)
        sources.append({**src, 'path': str(Path(d) / f'{"AB"[k]}.mp4'), 'name': f'{"AB"[k]}.mp4', 'duration': t - start, 'offset': start})
    project = {'name': 'ramayan', 'title': 'ramayan', 'duration': t, 'fps': '25/1', 'width': 1280, 'height': 720, 'sources': sources}
    save(pdir, 'project.json', project)
    write_transcript(pdir, words, project)
    x = np.zeros(int(t * SR), np.int16)
    for w in words:
        x[int(w['s'] * SR):int(w['e'] * SR)] = 3000
    sf.write(str(pdir / 'audio16k.wav'), x, SR, subtype='PCM_16')
    save(pdir, 'sounds.json', {'v': 1, 'clap': [], 'cough': [], 'laughter': [], 'noise': [], 'music': []})
    takeslib.run(pdir, quiet=True)
    save(pdir, 'cut.json', {'decisions': [{'group': g['id'], 'keep': 'all', 'reason': 'both stay', 'sure': True}
                                          for g in load(pdir, 'takes.json')['groups']], 'extra_removals': [], 'keep_pauses': [], 'notes': ''})
    quiet(cutlib.run, pdir)
    save(pdir, 'read/reader.json', READER)


def kept_lines(pdir, name='timeline.json'):
    """The lines that play, by their words; a line half gone would show as a missing one."""
    words, t = load(pdir, 'transcript/words.json'), load(pdir, name)
    out = []
    for ln in load(pdir, 'transcript/sentences.json'):
        got = [word_kept(t, words[i]) for i in range(ln['i0'], ln['i1'] + 1)]
        assert all(got) or not any(got), f'half of L{ln["n"]}'
        if all(got):
            out.append(ln['n'])
    return out


def run(pdir, *args):
    with mock.patch('sys.argv', ['shorten', str(pdir), *args]):
        return quiet(shorten.main)


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)

    def rows(self, pdir):
        return {r['what']: r for r in load(pdir, 'shorten.json')['rows']}

    def stops(self, *args):
        """The command stops -> what it printed and why."""
        out, err = io.StringIO(), None
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), mock.patch('sys.argv', ['shorten', *map(str, args)]):
            try:
                shorten.main()
            except SystemExit as e:
                err = str(e)
        self.assertIsNotNone(err, out.getvalue())
        return out.getvalue()


def as_before(pdir):
    """What the edit is made of: cut.json and the list of removals byte for byte, project.json and the timeline."""
    files = fingerprints(pdir)
    return {**{f: files[f] for f in ('cut.json', 'removals.json', 'takes.json')}, 'project': load(pdir, 'project.json'),
            'timeline': {k: v for k, v in load(pdir, 'timeline.json').items() if k != 'built'}}


class ShortenOnlyWhenAsked(Base):
    def test_nothing_changes_without_a_length(self):
        pdir = make_project(self.d)
        before, files = as_before(pdir), sorted(p.name for p in pdir.rglob('*'))
        self.assertIn('he asked for no length', run(pdir))
        self.assertEqual(shorten.plan_lines(pdir), [])
        self.assertIsNone(shorten.waiting(pdir))
        self.assertIsNone(shorten.story_line(pdir))
        self.assertEqual(shorten.lines_out(pdir), set())
        self.assertNotIn('shorten', quiet(cutlib.run, pdir))
        self.assertEqual(as_before(pdir), before)
        self.assertEqual(sorted(p.name for p in pdir.rglob('*')), files)
        self.assertEqual(shorten.for_resolve(pdir, pdir, load(pdir, 'project.json'), 'x', False, {}), (None, 0))
        self.assertIn('no list he has seen', self.stops(pdir, '--approve'))
        self.assertEqual(as_before(pdir), before)

    def test_the_length_in_his_words(self):
        for x, s in ((10, 600), ('10', 600), ('9.5', 570), ('10:30', 630), ('12 minutes', 720), ('1:05:00', 3900), ('0:40', 40)):
            self.assertEqual(shorten.parse_minutes(x), s, x)
        for x in (None, True, '', 'short', 0, -3, '0:05'):
            self.assertIsNone(shorten.parse_minutes(x), x)

    def test_the_lines_for_one_reading(self):
        pdir = make_project(self.d, reading=None)
        out = run(pdir, '--to', '0:50')
        self.assertIn('Length only. Input: output/ramayan/read/shorten-input.txt', out)
        self.assertEqual(load(pdir, 'project.json')['target_minutes'], '0:50')
        text = (pdir / 'read' / 'shorten-input.txt').read_text(encoding='utf-8')
        self.assertIn('LENGTH ONLY', text)
        self.assertIn('he asked for 0:50', text)
        self.assertRegex(text, r'NEVER OFFER: L1-L3 \(the opening\); L16-L17 \(the goodbye\)')
        self.assertRegex(text, r'L10 \d:\d\d \d+ s \{punchline\} "Alarm khud')
        self.assertEqual(len(re.findall(r'^L\d+ ', text, re.M)), 17)
        self.assertFalse((pdir / 'shorten.json').exists())

    def test_short_enough_already(self):
        pdir = make_project(self.d, target=5)
        self.assertIn('nothing has to go', run(pdir))
        self.assertIsNone(shorten.waiting(pdir))
        self.assertIn('nothing has to go', shorten.plan_lines(pdir)[0])


class ShortenTheList(Base):
    def test_the_lightest_first_until_it_is_short_enough(self):
        pdir = make_project(self.d)
        v = shorten.whole(pdir)
        goal = v['now'] - 12.0                           # the side story and one more
        out = run(pdir, '--to', f'0:{goal:02.0f}' if goal < 60 else f'1:{goal - 60:02.0f}')
        take = [r['what'] for r in load(pdir, 'shorten.json')['rows'] if r['take']]
        self.assertEqual(take, ['The popcorn and the parking', 'The leap, once more'])     # (the smaller one of two as light)
        self.assertNotIn('honest limit', out)
        self.assertIn('Nothing is cut until you say yes', out)
        self.assertRegex(out, r'\| 1 \| The popcorn and the parking \| 0:2\d in your 1:03 video \(\d+ s\) \| not about the film \| \d:\d\d \|')
        self.assertEqual(kept_lines(pdir), list(range(1, 18)))         # nothing left before his yes
        self.assertIsNotNone(shorten.waiting(pdir))

    def test_what_is_not_needed_stays(self):
        """The big one alone is enough: the small one before it comes back."""
        reading = {**READING, 'can_go': [{**READING['can_go'][1], 'weight': 1}, {**READING['can_go'][0], 'lines': ['L5-L6'], 'weight': 2}]}
        pdir = make_project(self.d, reading)
        v = shorten.whole(pdir)
        goal = (v['now'] - 7.0) / 60
        run(pdir, '--to', f'{goal:.3f}')
        self.assertEqual([r['what'] for r in load(pdir, 'shorten.json')['rows'] if r['take']], ['The popcorn and the parking'])

    def test_every_length_is_the_real_cut(self):
        pdir = make_project(self.d)
        run(pdir, '--to', '0:50')
        v, doc = shorten.offer(pdir, quiet=True)
        length = shorten.length_with(v, doc)
        quiet(shorten.approve, pdir)
        self.assertAlmostEqual(load(pdir, 'timeline.json')['duration'], length, places=3)
        self.assertAlmostEqual(load(pdir, 'project.json')['shortened']['now'], length, places=2)

    def test_a_joke_and_a_question_go_whole_or_stay_whole(self):
        pdir = make_project(self.d)
        out = run(pdir, '--to', '0:50')
        rows = self.rows(pdir)
        self.assertEqual(rows['Can children watch it']['lines'], ['L13-L14'])
        self.assertEqual(rows['Waking Kumbhakaran']['lines'], ['L9-L10'])
        self.assertTrue(rows['Waking Kumbhakaran']['warn'])            # a punchline: never by itself
        self.assertFalse(rows['Waking Kumbhakaran']['take'])
        self.assertIn('they belong together', out)
        reading = {**READING, 'must_stay': [*READING['must_stay'], {'lines': ['L14'], 'why': 'he said so'}]}
        save(pdir, 'read/shorten.json', reading)
        self.assertRegex(self.stops(pdir), r'PROBLEM "Can children watch it": L14 belong\(s\) with it .* stays: both or none')

    def test_never_on_the_list(self):
        pdir = make_project(self.d)
        for lines, why in ((['L1-L2'], 'the opening'), (['L16-L17'], 'the goodbye'), (['L7-L8'], 'he said the war must stay')):
            save(pdir, 'read/shorten.json', {**READING, 'can_go': [{**READING['can_go'][0], 'lines': lines}]})
            self.assertRegex(self.stops(pdir, '--to', '0:50'), rf"PROBLEM .* can't go \({why}\)")
        save(pdir, 'read/shorten.json', READING)
        cut = load(pdir, 'cut.json')
        ws, info = br._info(pdir)
        from editkaro.storyboard import set_opening
        set_opening(pdir, {'kind': 'cold_open', 'from': 'L11', 'to': 'L11', 'what': 'the songs'}, ws, info)
        self.assertRegex(self.stops(pdir), r"The long songs.*L11 can't go \(the teaser plays it\)")
        save(pdir, 'cut.json', cut)

    def test_a_reading_that_is_wrong(self):
        pdir = make_project(self.d)
        one = READING['can_go'][0]
        for change, says in (({'reason': 'boring'}, 'reason must be one of'), ({'weight': 9}, 'weight is 1'), ({'what': ''}, '"what" is what he'),
                             ({'reason': 'said_before'}, '"stays" must name'), ({'reason': 'real_point'}, '"loses" must say'),
                             ({'lines': ['the popcorn']}, '"lines" must be lines')):
            save(pdir, 'read/shorten.json', {**READING, 'can_go': [{**one, **change}]})
            self.assertIn(says, self.stops(pdir, '--to', '0:50'))
        save(pdir, 'read/shorten.json', {**READING, 'can_go': [one, {**one, 'what': 'again'}]})
        self.assertIn('L5 is in two stretches (1 and 2)', self.stops(pdir))
        self.assertEqual(kept_lines(pdir), list(range(1, 18)))

    def test_half_a_sentence_never_goes(self):
        pdir = make_project(self.d)
        words = load(pdir, 'transcript/words.json')
        lines = load(pdir, 'transcript/sentences.json')
        words[lines[5]['i1']]['w'] = 'din,'                            # L6 goes on into L7 without a stop
        for i in range(lines[6]['i0'], len(words)):
            if words[i].get('part') == 0:
                words[i]['s'], words[i]['e'] = round(words[i]['s'] - 1.1, 3), round(words[i]['e'] - 1.1, 3)
        save(pdir, 'transcript/words.json', words)
        self.assertRegex(self.stops(pdir, '--to', '0:50'), r'ends in the middle of a sentence \(L6 goes straight on into L7\)')

    def test_the_honest_limit(self):
        pdir = make_project(self.d)
        out = run(pdir, '--to', '0:30')
        doc = load(pdir, 'shorten.json')
        self.assertTrue(doc['limit'])
        self.assertEqual({r['what'] for r in doc['rows'] if r['take']},
                         {'The popcorn and the parking', 'The leap, once more', 'Can children watch it', 'The long songs'})
        self.assertRegex(out, r'\*\*0:\d\d is the honest limit\.\*\* Shorter costs you real points \(say "take 5 too"')
        self.assertRegex(out, r'5\. Waking Kumbhakaran \(0:4\d, \d+ s\): the alarm joke')
        self.assertRegex(out, r'6\. The palace of gold \(.*\): that Lanka looks real')
        self.assertEqual(kept_lines(pdir), list(range(1, 18)))

    def test_both_places_of_one_point_are_never_ticked_together(self):
        reading = {**READING, 'can_go': [{**READING['can_go'][1], 'stays': ['L4']}, {'lines': ['L4'], 'what': 'The leap', 'reason': 'detail', 'why': 'x', 'weight': 2}]}
        pdir = make_project(self.d, reading)
        run(pdir, '--to', '0:30')
        self.assertEqual(sum(r['take'] for r in load(pdir, 'shorten.json')['rows']), 1)
        out = run(pdir, '--take', '1,2')                 # he may: it is said
        self.assertIn('1 and 2 say the same thing', out)

    def test_the_teaser_counts_and_a_plan_that_starts_later(self):
        pdir = make_project(self.d)
        plain = shorten.whole(pdir)['now']
        plan = {'understood': 'x', 'opening': {'kind': 'cold_open', 'from': 'L15', 'to': 'L15', 'what': 'the palace'}}
        save(pdir, 'brief.json', plan)
        v = shorten.whole(pdir)
        self.assertGreater(v['front'], 4.0)              # its line and the TV beep, before he said yes to the plan
        self.assertAlmostEqual(v['now'], plain + v['front'] + v['end'], places=2)
        save(pdir, 'brief.json', {**plan, 'opening': {'kind': 'start_at', 'line': 'L3', 'what': 'the leap'}})
        v = shorten.whole(pdir)
        self.assertEqual(v['ns'][0], 3)
        self.assertLess(v['now'], plain - 8)


class ShortenHisAnswer(Base):
    def test_his_yes_takes_out_these_lines_and_no_other_word(self):
        pdir = make_project(self.d, target='0:50')
        run(pdir)
        rows = {r['n']: r for r in load(pdir, 'shorten.json')['rows']}
        gone = {n for r in rows.values() if r['take'] for n in r['set']}
        out = run(pdir, '--approve', '--note', 'haan, theek hai')
        self.assertEqual(kept_lines(pdir), [n for n in range(1, 18) if n not in gone])
        self.assertEqual(kept_lines(pdir, 'timeline.full.json'), list(range(1, 18)))
        p = load(pdir, 'project.json')
        self.assertEqual((p['shortened']['target'], p['shortened']['note']), (50.0, 'haan, theek hai'))
        self.assertIsNone(shorten.waiting(pdir))
        self.assertEqual(shorten.plan_lines(pdir), [])
        self.assertRegex(shorten.story_line(pdir), r'^\d:\d\d → 0:\d\d, as you asked: \d parts taken out on your yes')
        self.assertIn('the full one stays next to it', out)
        review = (pdir / 'review.md').read_text(encoding='utf-8')
        self.assertIn('to make it shorter, on your yes', review)
        self.assertEqual({r['kind'] for r in load(pdir, 'removals.json') if 'made shorter' in r['reason']}, {'shorter'})

    def test_keep_two_and_the_rest_goes(self):
        pdir = make_project(self.d, target='0:30')
        run(pdir)
        rows = self.rows(pdir)
        n = rows['The popcorn and the parking']['n']
        out = run(pdir, '--keep', str(n))
        self.assertRegex(out, r'over 0:30, because 1 stays')
        run(pdir, '--approve')
        kept = kept_lines(pdir)
        self.assertTrue({5, 6} <= set(kept))
        self.assertNotIn(12, kept)
        run(pdir, '--keep', str(rows['The leap, once more']['n']), '--approve')         # later: "bring that one back too"
        self.assertIn(12, kept_lines(pdir))
        self.assertIn('there is no number 40', self.stops(pdir, '--keep', '40'))
        run(pdir, '--to', '0:35')                         # another length: what he kept is not offered again
        self.assertNotIn('The popcorn and the parking', self.rows(pdir))

    def test_the_way_back_gives_the_same_files(self):
        pdir = make_project(self.d)
        before = as_before(pdir)
        run(pdir, '--to', '0:40')
        run(pdir, '--approve')
        self.assertNotEqual(as_before(pdir), before)
        run(pdir, '--undo')
        self.assertEqual(as_before(pdir), before)
        self.assertFalse((pdir / 'cut.full.json').exists() or (pdir / 'timeline.full.json').exists())
        run(pdir, '--to', '0:40')
        run(pdir, '--no')
        self.assertEqual(as_before(pdir), before)

    def test_a_yes_counts_only_for_the_list_he_saw(self):
        pdir = make_project(self.d, target='0:50')
        run(pdir)
        reading = {**READING, 'can_go': READING['can_go'][3:]}
        save(pdir, 'read/shorten.json', reading)
        self.assertIn('the list changed since he saw it', self.stops(pdir, '--approve'))
        self.assertEqual(kept_lines(pdir), list(range(1, 18)))
        run(pdir, '--approve')                            # (now it is the one that was shown)
        self.assertLess(len(kept_lines(pdir)), 17)

    def test_the_jokes_and_the_opening_found_later_count(self):
        """The length is read beside the reader: its jokes, and the plan's opening, come after the first list."""
        pdir = make_project(self.d, target='0:30')
        save(pdir, 'read/reader.json', {**READER, 'lines': []})
        run(pdir)
        self.assertTrue(self.rows(pdir)['Waking Kumbhakaran']['take'])
        save(pdir, 'read/reader.json', READER)
        self.assertIn('the list changed since he saw it', self.stops(pdir, '--approve'))
        self.assertFalse(self.rows(pdir)['Waking Kumbhakaran']['take'])
        save(pdir, 'brief.json', {'understood': 'x', 'opening': {'kind': 'cold_open', 'from': 'L15', 'to': 'L15', 'what': 'the palace'}})
        self.assertRegex(self.stops(pdir), r"The palace of gold.*L15 can't go \(the teaser plays it\)")

    def test_a_later_change_reaches_the_full_version_too(self):
        pdir = make_project(self.d, target='0:50')
        run(pdir)
        run(pdir, '--approve')
        words, lines = load(pdir, 'transcript/words.json'), load(pdir, 'transcript/sentences.json')
        cut = load(pdir, 'cut.json')
        cut['extra_removals'].append({'range': [words[lines[7]['i0']]['s'], words[lines[7]['i1']]['e']], 'reason': 'he asked', 'sure': True,
                                      'edge_ok': 'he asked'})
        save(pdir, 'cut.json', cut)
        quiet(cutlib.run, pdir)
        self.assertNotIn(8, kept_lines(pdir, 'timeline.full.json'))
        self.assertIn(5, kept_lines(pdir, 'timeline.full.json'))
        n = next(r['num'] for r in load(pdir, 'removals.json') if 'popcorn' in r['reason'])
        with mock.patch('sys.argv', ['edits', 'keep', str(pdir), str(n)]):       # "keep #n" works on these too
            quiet(edits.main)
        quiet(cutlib.run, pdir)
        self.assertTrue({5, 6} <= set(kept_lines(pdir)))
        run(pdir, '--undo')
        self.assertEqual(kept_lines(pdir), [n for n in range(1, 18) if n != 8])
        self.assertNotIn('restored', load(pdir, 'cut.json'))

    def test_a_pause_kept_for_a_line_goes_with_it(self):
        words = [{'s': 0.0, 'e': 1.0}, {'s': 3.0, 'e': 4.0}, {'s': 6.0, 'e': 7.0}, {'s': 9.0, 'e': 10.0}]
        self.assertEqual(shorten.still_held(words, [[3.0, 4.0]], [(1.0, 3.0), (4.0, 6.0), (7.0, 9.0)]), [(7.0, 9.0)])

    def test_the_plan_may_name_a_line_that_left(self):
        pdir = make_project(self.d, target='0:50')
        run(pdir)
        run(pdir, '--approve')
        brief = {'understood': 'a review', 'mood': 'funny', 'direction': {'name': 'a', 'what': 'b'}, 'how': ['clips'],
                 'opening': {'kind': 'as_recorded', 'what': 'as you recorded it'}, 'effects': [{'line': 'L5', 'what': 'popcorn flying'}]}
        with contextlib.redirect_stdout(io.StringIO()):
            problems = br.check(pdir, brief)[1]
            self.assertEqual([p for p in problems if 'L5' in p], [])
            brief['effects'][0]['line'] = 'L40'
            self.assertTrue([p for p in br.check(pdir, brief)[1] if 'L40' in p])


class ShortenNextToTheOtherSteps(Base):
    def test_no_clip_is_searched_before_his_answer(self):
        from editkaro import broll
        pdir = make_project(self.d, target='0:50')
        run(pdir)
        said = io.StringIO()
        with mock.patch('sys.argv', ['broll', str(pdir), '--plan']), contextlib.redirect_stdout(said), contextlib.redirect_stderr(said), \
                self.assertRaises(SystemExit):
            broll.main()
        self.assertIn('first the list of what could go', said.getvalue())

    def test_a_picture_on_a_line_that_left_waits_for_it(self):
        """Asked after the B-roll: the clip on the popcorn line is skipped, and is back with the line."""
        from editkaro import broll
        pdir = make_project(self.d, target='0:50')
        run(pdir)
        save(pdir, 'plan.json', {'items': [{'id': f'P{n}', 'type': 'broll', 'anchor': {'line': f'L{n}', 'say': w}, 'what': w, 'subject': {'type': 'generic', 'name': w}}
                                           for n, w in ((5, 'Popcorn ki line'), (7, 'Yudh ke drishya'))]})

        def skipped():
            with contextlib.redirect_stdout(io.StringIO()):
                plan = broll.check_plan(pdir, quiet=True)[0]
            return [it['id'] for it in plan['items'] if it.get('dropped')]
        self.assertEqual(skipped(), [])
        out = run(pdir, '--approve')
        self.assertIn('places on lines that left are skipped', out)
        self.assertEqual(skipped(), ['P5'])
        run(pdir, '--undo')
        self.assertEqual(skipped(), [])

    def test_the_list_is_part_of_the_plan_message(self):
        pdir = make_project(self.d, target='0:50')
        run(pdir)
        self.assertIn('The popcorn and the parking', '\n'.join(shorten.plan_lines(pdir)))

    def test_story_order_and_the_length_together(self):
        """He asked for both: the length first, then the order: exactly the same words, the same list, and both ways back."""
        pdir = make_project(self.d, target='0:50')
        topics = [{'name': 'Hello', 'lines': ['L1-L2'], 'role': 'start'}, {'name': 'Hanuman', 'lines': ['L3-L4', 'L12']},
                  {'name': 'The evening', 'lines': ['L5-L6']}, {'name': 'The war', 'lines': ['L7-L10']}, {'name': 'The songs', 'lines': ['L11']},
                  {'name': 'Children', 'lines': ['L13-L14']}, {'name': 'Lanka', 'lines': ['L15']},
                  {'name': 'The end', 'lines': ['L16-L17'], 'role': 'end'}]
        save(pdir, 'read/reader.json', {**READER, 'topics': topics, 'story': ['Hello', 'Hanuman', 'Lanka', 'The evening', 'The war', 'The songs',
                                                                           'Children', 'The end']})
        project = load(pdir, 'project.json')
        save(pdir, 'project.json', {**project, 'arrange': True})
        run(pdir)
        quiet(arrange.offer, pdir)
        run(pdir, '--approve')
        rows, full = self.rows(pdir), kept_text(pdir, 'timeline.full.json')
        short = kept_text(pdir)
        quiet(arrange.approve, pdir)                     # (his order was not made again: only its lines left)
        self.assertEqual(sorted(kept_text(pdir)), sorted(short))
        self.assertEqual(sorted(kept_text(pdir, 'timeline.full.json')), sorted(full))
        out = run(pdir)                                   # the same list, with the new line numbers
        self.assertNotIn('a new list', out)
        self.assertEqual({k: (r['n'], r['take']) for k, r in self.rows(pdir).items()}, {k: (r['n'], r['take']) for k, r in rows.items()})
        words, lines = load(pdir, 'transcript/words.json'), {x['n']: x for x in load(pdir, 'transcript/sentences.json')}
        a = lines[self.rows(pdir)['The popcorn and the parking']['set'][0]]
        self.assertEqual(words[a['i0']]['w'], 'Popcorn')
        run(pdir, '--keep', str(rows['The popcorn and the parking']['n']), '--approve')
        self.assertIn('Popcorn', kept_text(pdir))
        run(pdir, '--undo')
        self.assertEqual(sorted(kept_text(pdir)), sorted(full))
        quiet(arrange.undo, pdir)
        self.assertEqual(kept_lines(pdir), list(range(1, 18)))

    def test_moved_lines_are_read_again(self):
        pdir = make_project(self.d, target='0:50')
        run(pdir)
        f = pdir / 'read' / 'shorten-input.txt'
        shorten.input_file(pdir, shorten.whole(pdir), 50.0)
        f.write_text(re.sub(r'^L5 (.*?)".*"$', r'L5 \1"kuchh aur hi baat thi yahaan par pehle"', f.read_text(encoding='utf-8'), flags=re.M), encoding='utf-8')
        out = run(pdir)
        self.assertIn('it is read again', out)
        self.assertFalse((pdir / 'read' / 'shorten.json').exists())

    def test_the_whole_edit_for_the_full_version(self):
        pdir = make_project(self.d, target='0:50')
        run(pdir)
        run(pdir, '--approve')
        (pdir / 'plan.json').write_text('{"items": []}', encoding='utf-8')
        (pdir / 'final').mkdir()
        (pdir / 'final' / 'x.mp4').write_bytes(b'x')
        out = run(pdir, '--full')
        full = pdir.with_name('ramayan-full')
        self.assertEqual(kept_lines(full), list(range(1, 18)))
        self.assertTrue((full / 'plan.json').exists())
        self.assertFalse((full / 'final').exists() or (full / 'cut.full.json').exists() or (full / 'shorten.json').exists())
        p = load(full, 'project.json')
        self.assertEqual((p['name'], p['title']), ('ramayan-full', 'ramayan'))
        self.assertNotIn('target_minutes', p)
        self.assertIn('What it costs', out)
        self.assertLess(len(kept_lines(pdir)), 17)        # the short one as it was

    def test_the_page_with_tick_boxes(self):
        import http.client
        import threading
        from http.server import ThreadingHTTPServer
        from editkaro import boardserver
        pdir = make_project(self.d, target='0:30')
        run(pdir)
        page = shorten.write_page(pdir, *shorten.offer(pdir, quiet=True)).read_text(encoding='utf-8')
        self.assertEqual(page.count('type="checkbox"'), 6)
        self.assertEqual(page.count(' checked>'), 4)
        self.assertIn('Popcorn ki line itni lambi thi', page)
        self.assertNotIn('http://', page)
        httpd = ThreadingHTTPServer(('127.0.0.1', 0), None)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        board = shorten.board_of(pdir, httpd.server_address[1])
        httpd.RequestHandlerClass = boardserver.handler(board)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        c = http.client.HTTPConnection('127.0.0.1', board.port, timeout=10)
        body = json.dumps({'approve': True, 'general': 'thanks', 'replies': [{'n': n, 'reply': 'take' if n in (1, 5) else 'keep'} for n in range(1, 7)]})
        c.request('POST', '/submit', body=body, headers={'Host': f'127.0.0.1:{board.port}', 'Cookie': f'ekboard={board.key}', 'x-editkaro': board.key,
                                                        'Origin': f'http://127.0.0.1:{board.port}', 'Content-Type': 'application/json'})
        self.assertEqual(c.getresponse().status, 200)
        c.close()
        self.assertTrue(board.sent.wait(5))
        self.assertEqual([r['n'] for r in load(pdir, 'shorten.json')['rows'] if r['take']], [1, 5])
        self.assertIn('--approve --note "yes (page)"', shorten.answers_text(pdir))
        self.assertIn('HIS WORDS: thanks', shorten.answers_text(pdir))
        run(pdir, '--approve')
        self.assertEqual(kept_lines(pdir), [n for n in range(1, 18) if n not in (5, 6, 9, 10)])


def kept_text(pdir, name='timeline.json'):
    words, t = load(pdir, 'transcript/words.json'), load(pdir, name)
    return [w['w'] for w in words if word_kept(t, w)]


class ShortenInResolve(Base):
    """The button builds the short edit as always, then the full version next to it; his short edit stays open."""

    def plan(self):
        with mock.patch.object(export, 'has_sound', return_value=True):
            plan, full = (export.resolve_plan(ResolveFiles().zoomed(), 'My video (EditKaro)', False) for _ in range(2))
        full['timelines'] = {'base': shorten.FULL_TIMELINE}
        return {**plan, 'project': 'my-video', 'deliver': None, 'more': [full]}

    def test_two_versions_in_one_project(self):
        from editkaro import resolve_build
        fake = FakeResolve(current='Something else')
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(resolve_build.build(fake, self.plan()))
        self.assertEqual(fake.tl['my-video'], ["v0 EditKaro - don't touch", 'v1 my edit', shorten.FULL_TIMELINE])
        self.assertEqual(fake.current_timeline, 'v1 my edit')
        self.assertEqual(len(fake.imported), 1)           # his recording once

    def test_the_lua_button_does_the_same(self):
        if not FUSCRIPT:
            self.skipTest('no fuscript (DaVinci Resolve not installed here)')
        with mock.patch('editkaro.common.CACHE', self.d):
            (self.d / 'EditKaro.lua').write_text(export.lua_script(self.plan()), encoding='utf-8')
        harness = (LUA_FAKE_RESOLVE.replace('{COUNTED}', 'true')
                   .replace('rawset(_G, "EDITKARO_PLAN", [==[{PLAN}]==])', 'rawset(_G, "bmd", nil)')
                   .replace('{SCRIPT}', str(self.d / 'EditKaro.lua')).replace('{RUNS}', '1').replace('{FORMATS}', LUA_BOTH))
        (self.d / 'harness.lua').write_text(harness)
        r = subprocess.run([FUSCRIPT, '-l', 'lua', str(self.d / 'harness.lua')], capture_output=True, text=True, timeout=60)
        lines = {ln.split('\t')[0]: ln.split('\t')[1:] for ln in r.stdout.splitlines() if '\t' in ln}
        self.assertEqual(lines['TIMELINES'], [f"v0 EditKaro - don't touch|{shorten.FULL_TIMELINE}", 'v1 my edit', 'v1 my edit'], r.stdout + r.stderr)
        self.assertEqual(lines['RESULT'], ['true'])
        self.assertEqual(lines['IMPORTED'], ['1'])

    def test_save_my_edit_never_takes_the_full_version(self):
        if not FUSCRIPT:
            self.skipTest('no fuscript (DaVinci Resolve not installed here)')
        from editkaro.handoff import BASE_TIMELINE, WORK_TIMELINE
        with mock.patch('editkaro.common.CACHE', self.d / 'cache'):
            export.snapshots_dir().mkdir(parents=True)
            (self.d / 'save.lua').write_text(export.save_script(), encoding='utf-8')
            harness = (LUA_STAND_IN.replace('timeline(base, {{talk(0, 0, 1.0), talk(50, 100, 1.2)}}, {{}}),',
                                            f'timeline("{shorten.FULL_TIMELINE}", {{{{talk(0, 0, 1.0)}}}}, {{{{}}}}),', 1)
                       .replace('{BASE}', BASE_TIMELINE).replace('{WORK}', WORK_TIMELINE).replace('{PATH}', str(self.d / 'a.mp4'))
                       .replace('{SCRIPT}', str(self.d / 'save.lua')).replace('{CURRENT}', '1'))
            (self.d / 'harness.lua').write_text(harness, encoding='utf-8')
            r = subprocess.run([FUSCRIPT, '-l', 'lua', str(self.d / 'harness.lua')], capture_output=True, text=True, encoding='utf-8',
                               errors='replace', timeout=60)
        self.assertIn('saved your edit "v1 my edit (2)"', r.stdout + r.stderr)

    def test_the_full_version_is_written_for_it(self):
        pdir = make_project(self.d, target='0:50')
        run(pdir)
        run(pdir, '--approve')
        (pdir / 'resolve').mkdir()
        project = load(pdir, 'project.json')
        with mock.patch.object(export, 'has_sound', return_value=True), mock.patch('editkaro.polish.routine_zooms', return_value=None):
            plan, sharp = shorten.for_resolve(pdir, pdir / 'resolve', project, 'ramayan (EditKaro)', False, {})
        self.assertEqual((plan['timelines'], sharp), ({'base': shorten.FULL_TIMELINE}, 0))
        self.assertAlmostEqual(plan['frames_total'] / 25, load(pdir, 'timeline.full.json')['duration'], delta=0.05)
        self.assertGreater(plan['frames_total'] / 25, load(pdir, 'timeline.json')['duration'] + 5)
        self.assertTrue((pdir / 'resolve' / 'timeline-full.otio').exists())
        run(pdir, '--undo')
        shorten.for_resolve(pdir, pdir / 'resolve', load(pdir, 'project.json'), 'x', False, {})
        self.assertFalse((pdir / 'resolve' / 'timeline-full.otio').exists())


if __name__ == '__main__':
    unittest.main()
