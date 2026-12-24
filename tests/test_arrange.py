"""EK-021 "Story order": a made-up Ramayan review recorded in three parts, with two later thoughts about earlier topics.

    python run.py test -k Arrange
"""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import arrange, brief as br, cut as cutlib, move, takes as takeslib  # noqa: E402
from editkaro.broll import word_kept  # noqa: E402
from editkaro.transcribe import write_transcript  # noqa: E402

SR = 16000
PARTS = [
    ['Namaste dosto aaj hum Ramayan ki nayi film ki baat karenge.',                     # L1
     'Hanuman ki chhalaang wala scene bahut zabardast tha.',                            # L2
     'Samudra ke upar udta hua Hanuman dekh ke rongte khade.',                          # L3  (the first take: goes)
     'Samudra ke upar udta hua Hanuman dekh ke rongte khade ho gaye.',                  # L4
     'Yudh ke drishya bhi kaafi bade parde ke layak the.',                              # L5
     'Ravan ki sena ka design mujhe pasand aaya.',                                      # L6
     'Gaane thode lambe lage mujhe is baar.',                                           # L7
     'Interval ke baad do gaane kam ho sakte the.'],                                    # L8
    ['Ek aur baat uski awaaz bhi kamaal ki thi bhai.',                                  # L9  Hanuman, said later
     'Jaise maine bola Lanka ki ladaai dobara dekhne layak hai.'],                      # L10 the war, said later
    ['To meri taraf se film dekhni chahiye theatre mein.',                              # L11
     'Milte hain agle video mein tab tak ke liye bye bye.'],                            # L12
]
TOPICS = [
    {'name': 'The film', 'lines': ['L1'], 'role': 'start'},
    {'name': 'Hanuman', 'lines': ['L2-L4', 'L9'], 'strength': 3, 'best': {'line': 'L2'},
     'late': [{'lines': 'L9', 'after': 'L4', 'why': 'his voice'}]},
    {'name': 'The war', 'lines': ['L5-L6', 'L10'], 'strength': 2, 'best': 'L10'},
    {'name': 'The songs', 'lines': ['L7-L8'], 'best': {'line': 'L8', 'say': 'do gaane kam ho sakte the'}},
    {'name': 'My verdict', 'lines': ['L11-L12'], 'role': 'end', 'best': 'L11'},
]
NEW = [1, 2, 4, 9, 5, 6, 10, 7, 8, 11, 12]


def setUpModule():                                       # no video files here: nothing to look at in the pauses
    p = mock.patch.object(takeslib, 'find_actions', lambda *a: [])
    p.start()
    unittest.addModuleCleanup(p.stop)


def say(text, start, part, dur=0.32, gap=0.08):
    out, t = [], start
    for w in text.split():
        out.append({'w': w, 's': round(t, 3), 'e': round(t + dur, 3), 'p': 0.95, 'part': part})
        t += dur + gap
    return out, t


def load(pdir, name):
    return json.loads((pdir / name).read_text(encoding='utf-8'))


def save(pdir, name, doc):
    (pdir / name).parent.mkdir(exist_ok=True)
    (pdir / name).write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        fn(*a, **k)
    return out.getvalue()


def make_project(d, topics=TOPICS):
    """The clean cut of the made-up review, its decisions made (the last take stays), the topics named by the reader."""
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
        sources.append({**src, 'path': str(Path(d) / f'{"ABC"[k]}.mp4'), 'name': f'{"ABC"[k]}.mp4', 'duration': t - start,
                        'offset': start})
    project = {'name': 'ramayan', 'title': 'ramayan', 'duration': t, 'fps': '25/1', 'width': 1280, 'height': 720, 'sources': sources}
    save(pdir, 'project.json', project)
    write_transcript(pdir, words, project)
    x = np.zeros(int(t * SR), np.int16)                  # the sound tells which second of the recording it was
    for w in words:
        a, b = int(w['s'] * SR), int(w['e'] * SR)
        x[a:b] = int(1000 + w['s'] * 100)
    sf.write(str(pdir / 'audio16k.wav'), x, SR, subtype='PCM_16')
    save(pdir, 'sounds.json', {'v': 1, 'clap': [], 'cough': [], 'laughter': [], 'noise': [], 'music': []})
    takeslib.run(pdir, quiet=True)
    decide(pdir)
    quiet(cutlib.run, pdir)
    if topics:
        save(pdir, 'read/reader.json', {'version': 1, 'video': {'about': 'a review', 'mood': 'informative'}, 'topics': topics, 'hooks': [],
                                        'lines': [{'line': 'L10', 'mark': 'scene', 'note': 'the battle'}],
                                        'subjects': [{'name': 'Hanuman', 'kind': 'character',
                                                      'moments': [{'line': 'L9', 'need': 'mood', 'what': 'his voice'}]}]})
    return pdir


def decide(pdir):
    ds = []
    for g in load(pdir, 'takes.json')['groups']:
        first = g['kind'] == 'RETAKE' and len(g['takes']) == 2
        ds.append({'group': g['id'], 'keep': ['B'] if first else 'all', 'reason': 'the whole sentence' if first else 'fine', 'sure': True,
                   **({'said_once_ok': 'said again'} if first else {})})
    save(pdir, 'cut.json', {'decisions': ds, 'extra_removals': [], 'keep_pauses': [], 'notes': ''})


def playing(pdir):
    """The lines of the clean cut in the order they play, by their words."""
    words, rows = arrange.rows_of(pdir)
    full = {x: n for n, x in enumerate([x for p in PARTS for x in p], 1)}
    return [full[' '.join(words[k]['w'] for k in r['ws'])] for r in rows]


def fingerprints(pdir):
    return {str(f.relative_to(pdir)): hashlib.md5(f.read_bytes()).hexdigest() for f in sorted(pdir.rglob('*')) if f.is_file()}


class Offer(unittest.TestCase):
    def test_nothing_happens_without_the_ask(self):
        """A full edit of this recording keeps its order, topics or not: no command but `arrange --approve` moves a line."""
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            self.assertFalse(arrange.asked(pdir))
            before = load(pdir, 'project.json')['sources']
            quiet(takeslib.run, pdir)
            quiet(cutlib.run, pdir)
            self.assertEqual(playing(pdir), [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12])
            self.assertEqual(load(pdir, 'project.json')['sources'], before)
            self.assertEqual(arrange.plan_lines(pdir), [])            # the plan he reads says nothing of it
            self.assertIsNone(arrange.story_line(pdir))

    def test_the_offer_changes_nothing_but_arrange_json(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            before = fingerprints(pdir)
            said = quiet(arrange.offer, pdir)
            after = fingerprints(pdir)
            self.assertEqual({k for k in after if after[k] != before.get(k)}, {'arrange.json'})
            doc = load(pdir, 'arrange.json')
            words, rows = arrange.rows_of(pdir)
            self.assertEqual(arrange.order_in(doc, [r['n'] for r in rows]), NEW)
            self.assertEqual([x['topic'] for x in doc['order']],
                             ['The film', 'Hanuman', 'Hanuman', 'The war', 'The war', 'The songs', 'My verdict'])
            self.assertIn('nothing changes until you say yes', said)
            self.assertIn('2. Hanuman (0:06), with what', said)
            self.assertIn('what you said about it elsewhere: "Ek aur baat uski awaaz bhi ..."', said)
            self.assertIn('CHECK L10 "Jaise maine bola"', said)
            self.assertIn('CHECK L9 "Ek aur baat": says it comes late', said)

    def test_the_opening_is_short_lines_from_different_topics_the_strongest_first(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            quiet(arrange.offer, pdir)
            parts = load(pdir, 'arrange.json')['opening']['parts'] if load(pdir, 'arrange.json')['opening'] else []
            # L2 plays in the first 15 s of the video and the verdict is never given away: too few lines are left
            self.assertEqual(parts, [])
            words, rows = arrange.rows_of(pdir)
            ns = [r['n'] for r in rows]
            late = [dict(t) for t in TOPICS]
            late[1]['best'] = 'L9'
            order, owner, _ = arrange.order_of(late, rows, words)
            info = {n: (*v[:2], v[2] + 20, v[3] + 20, v[4]) for n, v in arrange.played(rows, order).items()}
            op = arrange.opening_of(late, [], info, words, order, owner)
            self.assertEqual([p['from'] for p in op['parts']], ['L9', 'L10', 'L8'])
            self.assertEqual(op['parts'][2]['say'], 'do gaane kam ho sakte the')
            self.assertEqual(len(ns), 11)

    def test_a_sentence_is_never_split(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            words, rows = arrange.rows_of(pdir)
            by = {r['n']: r for r in rows}
            words[by[6]['ws'][-1]]['w'] = 'aaya'                     # L6 has no full stop, and he goes straight on to L7
            shift = words[by[7]['ws'][0]]['s'] - words[by[6]['ws'][-1]]['e'] - 0.1
            for w in words[by[7]['ws'][0]:]:
                w['s'], w['e'] = w['s'] - shift, w['e'] - shift
            order, owner, notes = arrange.order_of(TOPICS, rows, words)
            self.assertEqual(order[order.index(6) + 1], 7)
            self.assertIn('L7 goes with L6', ' '.join(notes))
            doc = {'order': [{'topic': 'a', 'lines': 'L1-L6'}, {'topic': 'b', 'lines': 'L8-L12'}, {'topic': 'c', 'lines': 'L7'}]}
            self.assertIn('L6 and L7 are one sentence: keep them together', arrange.check(doc, rows, words))

    def test_a_changed_offer_is_checked(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            words, rows = arrange.rows_of(pdir)
            bad = arrange.check({'order': [{'topic': 'a', 'lines': 'L1-L6'}, {'topic': 'b', 'lines': 'L6-L11'}]}, rows, words)
            self.assertTrue(any('played twice: L6' in p for p in bad) and any('left out: L12' in p for p in bad), bad)
            self.assertEqual(arrange.check({'order': [{'topic': 'a', 'lines': 'L5-L12'}, {'topic': 'b', 'lines': 'L1-L4'}]}, rows, words), [])
            self.assertTrue(arrange.check_topics([{'name': 'a', 'lines': ['L1-L6']}, {'name': 'b', 'lines': ['L6']}], set(range(1, 13))))

    def test_his_list_is_twelve_lines_at_most(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d, [{'name': f'Topic {n}', 'lines': [f'L{n}']} for n in (1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12)])
            quiet(arrange.offer, pdir)
            doc = load(pdir, 'arrange.json')
            doc['opening'] = {'kind': 'cold_open', 'what': 'x', 'parts': [{'from': 'L9', 'to': 'L9'}]}
            words, rows = arrange.rows_of(pdir)
            lines = arrange.owner_lines(pdir, doc, words, rows)
            self.assertLessEqual(len(lines), 12)
            self.assertIn('nothing has to move', lines[0])
            self.assertEqual([ln.split('.')[0] for ln in lines[1:9]], ['1-4', '5', '6', '7', '8', '9', '10', '11'])
            self.assertIn('Topic 1 (0:01); Topic 2 (', lines[1])

    def test_the_readers_story_puts_the_topics_in_their_playing_order(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            story = ['The film', 'The war', 'My verdict', 'The songs', 'Hanuman']
            doc = {**load(pdir, 'read/reader.json'), 'story': story}
            save(pdir, 'read/reader.json', doc)
            quiet(arrange.offer, pdir)
            order = list(dict.fromkeys(x['topic'] for x in load(pdir, 'arrange.json')['order']))
            self.assertEqual(order, ['The film', 'The war', 'The songs', 'Hanuman', 'My verdict'])      # the end stays the end
            left_out = arrange.check_topics(arrange.with_story(TOPICS, story[:4]), set(range(1, 13)))
            self.assertEqual(len(left_out), 1)
            self.assertIn('"Hanuman" is not in "story"', left_out[0])

    def test_no_topics_yet_one_text_without_pictures_is_read(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d, None)
            said = quiet(arrange.offer, pdir)
            text = (pdir / 'read' / 'topics-input.txt').read_text(encoding='utf-8')
            self.assertIn('topics-input.txt', said)
            self.assertIn('L10 ', text)
            self.assertNotIn('L3 ', text)                            # the take that goes is not read
            self.assertIn('/read/topics.json', text)
            self.assertFalse((pdir / 'arrange.json').exists())
            save(pdir, 'read/topics.json', {'topics': TOPICS})
            self.assertIn('Story order', quiet(arrange.offer, pdir))


class Approve(unittest.TestCase):
    def test_his_yes_plays_it_by_topic_with_every_decision(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            words, _ = arrange.rows_of(pdir)
            kept = sorted(w['w'] for w in words if word_kept(load(pdir, 'timeline.json'), w))
            quiet(arrange.offer, pdir)
            self.assertIn('Story order', '\n'.join(arrange.plan_lines(pdir)))
            said = quiet(arrange.approve, pdir, 'haan, aise hi')
            self.assertEqual(playing(pdir), NEW)
            self.assertIn(f'all {len(kept)} words you kept', said)
            words, _ = arrange.rows_of(pdir)
            self.assertEqual(sorted(w['w'] for w in words if word_kept(load(pdir, 'timeline.json'), w)), kept)
            # the retake is still one group with his choice; the sound moved with the words
            groups = {g['id']: g for g in load(pdir, 'takes.json')['groups']}
            one = [x for x in load(pdir, 'cut.json')['decisions'] if x['reason'] == 'the whole sentence']
            self.assertEqual([(groups[x['group']]['kind'], x['keep']) for x in one], [('RETAKE', ['B'])])
            w = next(w for w in words if w['w'] == 'awaaz')
            x, _ = sf.read(str(pdir / 'audio16k.wav'), dtype='int16')
            here = (int(x[int((w['s'] + 0.1) * SR)]) - 1000) / 100     # the second it was recorded at: in the second file
            files = load(pdir, 'project.json')['recorded_order']
            self.assertTrue(files[1]['offset'] < here < files[2]['offset'], here)
            # the reader's marks and the storyboard follow
            doc = load(pdir, 'read/reader.json')
            line = lambda n: load(pdir, 'transcript/sentences.json')[int(n[1:]) - 1]['text']  # noqa: E731
            self.assertIn('Jaise maine bola', line(doc['lines'][0]['line']))
            self.assertIn('Ek aur baat', line(doc['subjects'][0]['moments'][0]['line']))
            self.assertIn('The film → Hanuman → The war → The songs → My verdict', arrange.story_line(pdir))
            self.assertIn('2 part(s) play in another place', arrange.story_line(pdir))
            self.assertEqual(arrange.plan_lines(pdir), [])
            self.assertFalse((pdir / 'arrange-before').exists())
            with self.assertRaises(SystemExit):                      # once is enough
                quiet(arrange.approve, pdir)

    def test_undo_gives_the_recorded_order_back(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            was = {f: load(pdir, f) for f in ('project.json', 'transcript/words.json', 'timeline.json', 'read/reader.json')}
            sound = (pdir / 'audio16k.wav').read_bytes()
            cut = load(pdir, 'cut.json')
            quiet(arrange.offer, pdir)
            quiet(arrange.approve, pdir)
            quiet(arrange.undo, pdir)
            now = load(pdir, 'project.json')
            strip = lambda ss: [{k: v for k, v in s.items() if k != 'file_duration'} for s in ss]  # noqa: E731
            self.assertEqual(strip(now['sources']), strip(was['project.json']['sources']))
            self.assertTrue({'arranged', 'moves', 'recorded_order'}.isdisjoint(now))
            self.assertEqual(load(pdir, 'transcript/words.json'), was['transcript/words.json'])
            self.assertEqual(load(pdir, 'read/reader.json'), was['read/reader.json'])
            self.assertEqual((pdir / 'audio16k.wav').read_bytes(), sound)
            keep = lambda c: [(x['group'], x['keep']) for x in c['decisions']]  # noqa: E731
            self.assertEqual(keep(load(pdir, 'cut.json')), keep(cut))
            clips = lambda t: [(x['media'], x['src_in'], x['src_out']) for x in t['tracks']['V1']]  # noqa: E731
            self.assertEqual(clips(load(pdir, 'timeline.json')), clips(was['timeline.json']))
            self.assertIn('Story order', quiet(arrange.offer, pdir))  # the offer is there again
            with self.assertRaises(SystemExit):
                quiet(arrange.undo, pdir)

    def test_the_plan_he_said_yes_to_stays_approved(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            op = {'kind': 'cold_open', 'what': 'the war', 'from': 'L10', 'to': 'L10'}
            plan = {'version': 1, 'understood': 'a review', 'mood': 'informative', 'direction': {'name': 'n', 'what': 'w'},
                    'opening': op, 'how': ['x'], 'effects': [{'line': 'L9', 'what': 'hearts'}]}
            words, info = br._info(pdir)
            br.apply(pdir, plan, words, info, 'yes')
            quiet(arrange.offer, pdir)
            quiet(arrange.approve, pdir)
            self.assertIsNotNone(br.approved(pdir))
            sents = load(pdir, 'transcript/sentences.json')
            b, c = load(pdir, 'brief.json'), load(pdir, 'cut.json')['opening']
            self.assertIn('Ek aur baat', sents[int(b['effects'][0]['line'][1:]) - 1]['text'])
            self.assertEqual(b['opening']['from'], c['from'])
            self.assertIn('Jaise maine bola', sents[int(c['from'][1:]) - 1]['text'])
            self.assertAlmostEqual(c['range'][0], sents[int(c['from'][1:]) - 1]['s'], places=2)
            self.assertIn('Jaise maine bola', load(pdir, 'timeline.json')['cold_open']['say'])

    def test_the_offers_opening_is_used_when_there_is_none(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            quiet(arrange.offer, pdir)
            doc = load(pdir, 'arrange.json')
            doc['opening'] = {'kind': 'cold_open', 'what': 'a trailer', 'parts': [{'from': 'L10', 'to': 'L10'}, {'from': 'L8', 'to': 'L8',
                                                                                 'say': 'do gaane kam ho sakte the'}]}
            save(pdir, 'arrange.json', doc)
            quiet(arrange.approve, pdir)
            co = load(pdir, 'timeline.json')['cold_open']
            self.assertIn('Lanka ki ladaai', co['say'])
            self.assertIn('do gaane kam ho sakte the', co['say'])
            self.assertNotIn('Interval', co['say'])
            quiet(arrange.undo, pdir)
            self.assertNotIn('opening', load(pdir, 'cut.json'))

    def test_a_stretch_he_took_out_by_hand_stays_out(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            cut, words = load(pdir, 'cut.json'), load(pdir, 'transcript/words.json')
            a = next(w for w in words if w['w'] == 'dobara')
            b = words[words.index(a) + 1]
            cut['extra_removals'] = [{'range': [a['s'], b['e']], 'reason': 'he asked', 'said_once_ok': 'he asked', 'edge_ok': 'he asked'}]
            i = next(w for w in words if w['w'] == 'Interval')
            cut['keep_pauses'] = [{'range': [round(i['s'] - 1.2, 2), i['s']], 'reason': 'a beat'}]
            save(pdir, 'cut.json', cut)
            quiet(cutlib.run, pdir)
            quiet(arrange.offer, pdir)
            quiet(arrange.approve, pdir)
            t, words = load(pdir, 'timeline.json'), load(pdir, 'transcript/words.json')
            self.assertFalse(any(word_kept(t, w) for w in words if w['w'] in ('dobara', 'dekhne') and w['part'] == next(
                x['part'] for x in words if x['w'] == 'Lanka')))
            i = next(w for w in words if w['w'] == 'Interval')
            self.assertAlmostEqual(load(pdir, 'cut.json')['keep_pauses'][0]['range'][1], i['s'], places=2)

    def test_an_action_with_no_words_goes_with_its_line(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            takes, words = load(pdir, 'takes.json'), load(pdir, 'transcript/words.json')
            end = next(w for w in words if w['w'] == 'hai.')     # L10, the last words of the second recording
            takes['actions'] = [{'id': 'A1', 'range': [round(end['e'] + 0.2, 2), round(end['e'] + 1.8, 2)], 'score': 0.6, 'where': 'end',
                                 'keep': True, 'before': 'hai.', 'after': 'To', 'stretch': [end['e'], end['e'] + 2], 'picture': 'x.jpg'}]
            save(pdir, 'takes.json', takes)
            quiet(cutlib.run, pdir)
            was = load(pdir, 'timeline.json')['duration']
            quiet(arrange.offer, pdir)
            quiet(arrange.approve, pdir)
            f, words = load(pdir, 'takes.json')['actions'][0], load(pdir, 'transcript/words.json')
            end = next(w for w in words if w['w'] == 'hai.')
            self.assertAlmostEqual(f['range'][0], end['e'] + 0.2, places=1)
            self.assertAlmostEqual(load(pdir, 'timeline.json')['duration'], was, delta=0.5)

    def test_made_for_the_old_order_is_never_kept_silently(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            quiet(arrange.offer, pdir)
            save(pdir, 'plan.json', {'items': []})
            with self.assertRaises(SystemExit):
                quiet(arrange.approve, pdir)
            self.assertEqual(playing(pdir), [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12])
            quiet(arrange.approve, pdir, force=True)
            self.assertFalse((pdir / 'plan.json').exists())
            self.assertEqual(len(list(pdir.glob('plan.before-arrange-*.json'))), 1)

    def test_when_it_goes_wrong_everything_is_as_before(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            quiet(arrange.offer, pdir)
            before = fingerprints(pdir)
            real = move.move_words
            with mock.patch.object(move, 'move_words', lambda *a: real(*a)[:-1]):     # a word lost on the way
                with self.assertRaises(SystemExit):
                    quiet(arrange.approve, pdir)
            after = fingerprints(pdir)
            self.assertEqual({k for k in before if after.get(k) != before[k]}, set())
            self.assertFalse((pdir / 'arrange-before').exists())

    def test_the_cut_changed_since_the_offer(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            quiet(arrange.offer, pdir)
            cut, words = load(pdir, 'cut.json'), load(pdir, 'transcript/words.json')
            w = next(w for w in words if w['w'] == 'thode')
            cut['manual_removals'] = [{'range': [w['s'], w['e']], 'reason': 'he asked'}]
            save(pdir, 'cut.json', cut)
            quiet(cutlib.run, pdir)
            with self.assertRaises(SystemExit):
                quiet(arrange.approve, pdir)
            self.assertIn('a new offer', quiet(arrange.offer, pdir))
            quiet(arrange.approve, pdir)
            t, words = load(pdir, 'timeline.json'), load(pdir, 'transcript/words.json')
            self.assertFalse(word_kept(t, next(w for w in words if w['w'] == 'thode')))


if __name__ == '__main__':
    unittest.main()
