"""EK-046: more than one video from a stream, only when it is really there. A made-up stream (tests/data/lanka-stream.json: Ram plays a game about
Lanka; a bridge that falls twice, and an arrow in the night), with the helpers' answers written here. No model, no real video.

    python run.py test -k MoreVideos
"""
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import autopilot, morevideos, stream, streamscan as ss, watchpage  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from editkaro.transcribe import write_transcript  # noqa: E402

DATA = load_json(ROOT / 'tests' / 'data' / 'lanka-stream.json')
SR = 1000


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        got = fn(*a, **k)
    return got, out.getvalue()


def make_stream(pdir, first=True, **project):
    """The made-up stream as `stream` leaves one: its words, what the quick look measured, the helpers' scenes (and the choice of the first video)."""
    pdir, total = Path(pdir), float(DATA['total'])
    s = stream.seconds_of
    p = {'name': pdir.name, 'title': 'stream', 'duration': total, 'fps': '60/1', 'width': 1920, 'height': 1080, 'language': 'hinglish', 'genre': 'gaming', 'gaming': True,
         'webcam': {'x': 1580, 'y': 380, 'w': 326, 'h': 326, 'shape': 'circle'}, 'stream_whole': {'to': '10-15'},
         'sources': [{'path': str(pdir / 'whole.mp4'), 'name': 'whole.mp4', 'duration': total, 'offset': 0.0, 'fps': '60/1', 'width': 1920, 'height': 1080, 'stream_s': total}], **project}
    save_json(pdir / 'project.json', p)
    words, events, first_n, begin = [], [], 0, 0.0
    d = pdir / 'stream'
    parts, everything = [], [x for q in DATA['parts'] for x in q['scenes']]
    for k, part in enumerate(DATA['parts'], 1):
        out = []
        for i, (a, b, kind, strength, what, why, needs, at, lines, skip) in enumerate(part['scenes'], 1):
            t = s(at)
            for ln in lines:
                for w in ln.split():
                    words.append({'w': w, 's': round(t, 2), 'e': round(t + 0.3, 2), 'p': 0.9, 'part': 0})
                    t += 0.4
                t += 1.2
            if kind != 'nothing':
                events.append([s(a) + 1.0, s(b) - 1.5, 'explosion', 0.9])
            mine = [n - first_n for n in needs if n > first_n]
            out.append({'from': a, 'to': b, 'what': what, 'kind': kind, 'strength': strength, 'why': why, 'skip': skip,
                        'needs': mine + [everything[n - 1][4] for n in needs if n <= first_n],                      # (of another part: in words, as the helpers do)
                        **({'line': {'at': at, 'say': lines[0]}} if lines else {})})
        save_json(d / f'read-{k:02d}.json', {'game': DATA['game'], 'so_far': part['so_far'], 'open': part['open'], 'scenes': out})
        (d / f'read-{k:02d}.txt').write_text('JOB: SCENES\n', encoding='utf-8')
        parts.append({'name': f'read-{k:02d}', 'a': begin, 'b': float(part['to'])})
        begin, first_n = float(part['to']), first_n + len(part['scenes'])
    save_json(d / 'parts.json', parts)
    write_transcript(pdir, sorted(words, key=lambda w: w['s']), p)
    with sf.SoundFile(str(pdir / 'audio16k.wav'), 'w', samplerate=SR, channels=1, subtype='PCM_16') as f:
        f.write(np.zeros(int(total) * SR, np.int16))
    (pdir / 'whole.mp4').write_bytes(b'x')               # (never opened; a further video asks whether it is still there)
    save_json(pdir / 'sounds.json', {'v': 1, 'model': 'x'})
    flat = np.full(int(total * ss.FPS), np.nan, np.float32)
    np.savez_compressed(d / 'scan.npz', key=np.array(ss._key(p)), change=flat, cam=flat, bright=flat)
    save_json(d / 'looks.json', {'key': ss._key(p), 'text': [], 'face': [], 'loud': [-30.0] * int(total), 'sounds': events})
    if first:
        save_json(d / 'choice.json', DATA['choice'])
    return pdir


HERB = {'title': 'One Herb Before the Sun', 'story': 'Lakshman is hit, one herb can save him before sunrise, and because you can\'t find it you bring the whole mountain.',
        'question': 'does he get the herb there in time?', 'click': 'somebody carries a mountain because he can\'t tell herbs apart', 'stay': 'the clock runs, and every help costs him an hour',
        'scenes': [{'id': f'S{n}', 'why': f'why {n}'} for n in (20, 22, 23, 25, 28, 30, 32, 33, 36, 37, 38)],
        'spare': ['S26'], 'opening': [{'id': 'S28', 'at': '48:27', 'to': '48:33', 'say': 'Bhai ye to poora pahaad hi hara hai.'},
                                      {'id': 'S33', 'at': '56:41', 'to': '56:46', 'say': 'Pahaad le ke aaya hoon, dawai hai!'}],
        'shared': [{'id': 'S20', 'why': 'there it brings the bridge down, here the whole search begins with it'}], 'left_out': []}
BOOT = {'title': 'The Boot That Came Back', 'story': 'You only want to catch dinner, and the sea gives you the same boot three times.', 'question': 'will he catch a fish?',
        'click': 'a boot with a name', 'stay': 'the third time', 'scenes': [{'id': 'S15', 'why': 'the boot'}], 'spare': [], 'opening': [], 'shared': [], 'left_out': []}


def judge(pdir, further='yes yes', first='yes yes', still='yes', pairs=None):
    """The judge's answers, by its own letters. further: the answers on each further idea, the best first."""
    letters = load_json(Path(pdir) / 'stream' / 'judge-key.json')['letters']
    further = [further] if isinstance(further, str) else further
    ideas = {}
    for a, s in letters.items():
        click, stay = (first if s == 'first' else further[int(s.split(':')[1])]).split()
        ideas[a] = {'question': 'q', 'click': click, 'stay': stay, 'strongest': f'{a}2', 'weakest': f'{a}1', 'say': f'Words about {"the first" if s == "first" else s}.'}
    at = {s: a for a, s in letters.items()}
    rows = []
    for a, x in letters.items():
        for b, y in letters.items():
            if a < b:
                rows.append({'of': [b, a], 'still': (pairs or {}).get(frozenset((x, y)), still), 'why': 'the pair\'s reason'})
    save_json(Path(pdir) / 'stream' / 'judge.json', {'ideas': ideas, 'pairs': rows})
    return at


class Room(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for m in (mock.patch.object(morevideos, 'OUTPUT', self.tmp), mock.patch.object(autopilot, 'OUTPUT', self.tmp), mock.patch('editkaro.funfresh.tell', return_value=None)):
            m.start()
            self.addCleanup(m.stop)

    def stream(self, name='lanka', **project):
        p = make_stream(self.tmp / name, **project)
        quiet(stream.step, p)
        return p

    def more(self, p, *videos, no_more='Everything else is stones and hello.'):
        save_json(p / 'stream' / 'more.json', {'videos': list(videos), 'no_more': no_more})

    def text(self, p, name):
        return (p / 'stream' / name).read_text(encoding='utf-8')

    def taken(self, p, k=1):
        return [r['n'] for r in load_json(stream.path_of(p, k))['rows'] if r['take']]


class MoreVideosFirst(Room):
    """The first video is chosen as if there were no other."""

    def test_its_input_says_nothing_of_more(self):
        said = {}
        for v in ('auto', 'one'):
            with mock.patch.object(morevideos, 'settings', return_value={'stream_videos': v}):
                p = make_stream(self.tmp / v / 'lanka', first=False)
                quiet(stream.step, p)
                said[v] = self.text(p, 'choose-input.txt').replace(p.as_posix(), 'lanka')
        self.assertEqual(said['auto'], said['one'])
        job = (ROOT / '.claude' / 'agents' / 'editkaro-stream-reader.md').read_text(encoding='utf-8')
        for word in ('"other"', '`other`', 'second story', 'second video', 'another video', 'more videos', 'JOB: MORE', 'JOB: JUDGE'):
            self.assertNotIn(word, job)
        mine = said['auto'].split('YOUR PREFERENCES')[0] + said['auto'].split('LENGTH:')[1]
        for word in ('second video', 'second story', 'another video', 'other video', 'more video'):
            self.assertNotIn(word, mine)

    def test_a_list_that_became_a_video_stays(self):
        """The careful words of its scenes come after it and move an edge: that is no reason to make it again and lose his yes."""
        p = self.stream()
        doc = {**load_json(stream.path_of(p)), 'approved': '2026-12-20T10:00:00', 'video': 'lanka-10-15min'}
        doc.pop('key')                                       # (as a stream from before EK-046 has it)
        save_json(stream.path_of(p), doc)
        words = load_json(p / 'transcript' / 'words.json')
        write_transcript(p, [{**w, 'w': w['w'].replace('peeche', 'pichhe'), 's': w['s'] + 0.3, 'e': w['e'] + 0.3} for w in words], load_json(p / 'project.json'))
        (_, now), said = quiet(stream.step, p)
        self.assertEqual(now, doc)
        self.assertIn('a video was made from this list', said)
        self.assertNotIn('--approve', said)
        # after --undo it is a list again; the words of its opening were found once, so another spelling is no problem now
        quiet(stream.undo, p)
        save_json(stream.path_of(p), {**load_json(stream.path_of(p)), 'sig': 'x'})
        (_, now), _ = quiet(stream.step, p)
        self.assertEqual([r['n'] for r in now['rows'] if r['take']], [r['n'] for r in doc['rows'] if r['take']])
        self.assertNotIn('approved', now)
        # another choice is another list
        save_json(p / 'stream' / 'choice.json', {**DATA['choice'], 'title': 'The Bear and the Bridge', 'opening': []})
        self.assertEqual(quiet(stream.step, p)[0][1]['title'], 'The Bear and the Bridge')


class MoreVideosLook(Room):
    def test_one_story_is_one_video_without_a_question(self):
        p = self.stream()
        _, said = quiet(morevideos.look, p)
        self.assertIn('editkaro-more-videos helper', said)
        text = self.text(p, 'more-input.txt')
        self.assertTrue(text.startswith('JOB: MORE'))
        self.assertIn('Its scenes: S2, S4, ', text)
        for line in self.scene_rows(p):                     # (every scene as the first choice had it)
            self.assertIn(line, text)
        self.more(p)
        got, said = quiet(morevideos.look, p)
        self.assertEqual(got, {})
        self.assertIn('**This stream holds 1 video.** Everything else is stones and hello.', said)
        self.assertIn('no question', said)
        self.assertFalse((p / 'stream' / 'judge-input.txt').exists())
        self.assertFalse(stream.path_of(p, 2).exists())

    def scene_rows(self, p):
        w = stream.Whole(p, quiet=True)
        return stream.scene_lines(w, stream.scenes(w)[0])

    def test_two_strong_stories_that_share_a_scene_give_two(self):
        p = self.stream()
        before = stream.path_of(p).read_bytes()
        self.more(p, HERB)
        _, said = quiet(morevideos.look, p)
        self.assertIn('editkaro-video-judge helper', said)
        judge(p)
        got, said = quiet(morevideos.look, p)
        self.assertEqual(got, {2: 'make'})
        self.assertIn('This stream holds 2 videos.', said)
        self.assertIn('In both videos: 20. An arrow comes out of the dark', said)
        self.assertIn('here the whole search begins with it', said)
        quiet(stream.step, p, k=2)
        self.assertIn(20, self.taken(p))
        self.assertIn(20, self.taken(p, 2))
        self.assertEqual(stream.path_of(p).read_bytes(), before)               # (nothing about the first one changed)

    def test_the_judge_is_not_told_which_one_is_the_first(self):
        orders = set()
        for k in range(8):
            p = self.stream(f'lanka{k}')
            self.more(p, {**HERB, 'story': f'{HERB["story"]} ({k})', 'scenes': HERB['scenes'][:9 + k % 3]})
            quiet(morevideos.look, p)
            key = load_json(p / 'stream' / 'judge-key.json')['letters']
            orders.add(tuple(key.values()))
            text = self.text(p, 'judge-input.txt')
            for word in ('first video', 'FIRST', 'THE FIRST', 'more:', 'Lanka: One Bridge', 'One Herb Before', 'does he get the herb there', 'somebody carries a mountain', 'every help costs', 'why 20',
                         'the bear starts to count, which pays off', 'strength', '[4]', '[5]', 'spare', 'minutes long', 'judge-key', 'chosen'):
                self.assertNotIn(word, text)
            self.assertIn('the one everything hangs on is down', text)         # (the reader's words about a scene, the same in both)
            self.assertRegex(text, r'THE SAME SCENE: A\d+ = B\d+')
        self.assertEqual(len(orders), 2)                    # (sometimes A is the first, sometimes B)

    def test_unsure_is_offered_and_never_made(self):
        p = self.stream()
        self.more(p, HERB)
        quiet(morevideos.look, p)
        for further, still, verdict in (('yes yes', 'yes', 'make'), ('unsure yes', 'yes', 'offer'), ('yes unsure', 'yes', 'offer'), ('yes yes', 'unsure', 'offer'), ('no yes', 'yes', 'no'),
                                        ('yes no', 'unsure', 'no'), ('yes yes', 'no', 'no')):
            judge(p, further, still=still)
            v = morevideos.verdicts(p)['more:0']
            self.assertEqual(v['verdict'], verdict, (further, still))
            self.assertTrue(v['why'])
        judge(p, 'yes yes', first='no unsure')              # (what it says about the first one changes nothing)
        self.assertEqual(morevideos.verdicts(p)['more:0']['verdict'], 'make')

    def test_no_number_decides(self):
        """One scene of 60 seconds that the first video has too: when the judge wants it, it is made."""
        p = self.stream()
        self.more(p, {**HERB, 'scenes': [{'id': 'S20', 'why': 'all of it'}], 'opening': [], 'spare': []})
        quiet(morevideos.look, p)
        judge(p)
        self.assertEqual(quiet(morevideos.look, p)[0], {2: 'make'})
        (_, doc), said = quiet(stream.step, p, k=2)
        self.assertEqual([r['n'] for r in doc['rows'] if r['take']], [20])                     # (and nothing is added to reach ten minutes)
        self.assertIn('It is shorter than your 10:00 to 15:00: its story is complete', said)
        self.assertNotIn('good enough', said)

    def test_what_is_wrong_is_said(self):
        p = self.stream()
        w = stream.Whole(p, quiet=True)
        rows = stream.scenes(w)[0]
        wrong = lambda doc: '\n'.join(morevideos.check_more(doc, rows, w.words))
        self.assertIn('"videos"', wrong([]))
        self.assertIn('no_more', wrong({'videos': []}))
        self.assertEqual(wrong({'videos': [HERB], 'no_more': 'x'}), '')
        self.assertIn('video 1: "click" is missing', wrong({'videos': [{**HERB, 'click': ''}], 'no_more': 'x'}))
        self.assertIn('video 1: S23 needs S22', wrong({'videos': [{**HERB, 'scenes': [HERB['scenes'][2]], 'opening': []}], 'no_more': 'x'}))
        self.assertEqual(wrong({'videos': [BOOT], 'no_more': 'x'}), '')                                 # (a story of its own needn't say why the strong scenes of others are not in it)
        self.assertIn('video 2: "scenes"', wrong({'videos': [HERB, {**HERB, 'scenes': []}], 'no_more': 'x'}))
        self.more(p, HERB)
        quiet(morevideos.look, p)
        self.assertTrue(morevideos.check_judge({}, 'AB'))
        judge(p)
        doc = load_json(p / 'stream' / 'judge.json')
        self.assertEqual(morevideos.check_judge(doc, 'AB'), [])
        doc['ideas']['A']['click'] = 'maybe'
        doc['pairs'] = []
        self.assertEqual(len(morevideos.check_judge(doc, 'AB')), 2)
        save_json(p / 'stream' / 'judge.json', doc)
        with self.assertRaises(SystemExit):
            quiet(morevideos.look, p)
        self.assertEqual(morevideos.verdicts(p), {})        # (and until it is mended nothing is made of it)

    def test_spare_scenes_as_numbers_or_with_their_reason(self):
        p = self.stream()
        w = stream.Whole(p, quiet=True)
        rows = stream.scenes(w)[0]
        for first in (True, False):                         # (the first video's choice and a further one)
            plain, told = ({**(DATA['choice'] if first else HERB), 'spare': s} for s in (['S26', 17], [{'id': 'S26', 'why': 'he loses an hour'}, {'id': 'S17'}]))
            self.assertEqual(stream.check_choice(told, rows, w.words, first), [])
            a, b = (stream.make(w, rows, c, 600.0, (600.0, 900.0), not first) for c in (plain, told))
            of = lambda doc, k: {r['n']: r[k] for r in doc['rows']}
            self.assertEqual((of(a, 'spare'), of(a, 'take')), (of(b, 'spare'), of(b, 'take')))
            self.assertTrue(of(b, 'spare')[26] and of(b, 'spare')[17])
            self.assertEqual((of(b, 'why')[26], of(b, 'why')[17]), ('he loses an hour', of(a, 'why')[17]))
            self.assertIn('"spare": S99 is no scene of the list', stream.check_choice({**told, 'spare': [{'id': 'S99', 'why': 'x'}]}, rows, w.words, first))

    def test_the_first_video_changed_so_it_is_asked_again(self):
        p = self.stream()
        quiet(morevideos.look, p)
        self.more(p)
        doc = load_json(stream.path_of(p))
        doc['rows'][next(i for i, r in enumerate(doc['rows']) if r['n'] == 19)]['take'] = False
        save_json(stream.path_of(p), doc)
        _, said = quiet(morevideos.look, p)
        self.assertIn('looked at again', said)
        self.assertEqual(len(list((p / 'stream').glob('more-before-*.json'))), 1)

    def test_only_one_video(self):
        p = self.stream()
        with mock.patch.object(sys, 'argv', ['stream', 'lanka', '--videos', 'one']), mock.patch.object(stream, 'OUTPUT', self.tmp), mock.patch.object(stream, 'project_dir', return_value=p):
            quiet(stream.main)
        self.assertFalse(morevideos.wanted(p))
        self.assertIn('one video from this stream', quiet(morevideos.look, p)[1])
        self.assertFalse((p / 'stream' / 'more-input.txt').exists())
        self.assertEqual(morevideos.after_the_first(p), [])
        with mock.patch.object(morevideos, 'settings', return_value={'stream_videos': 'one'}):
            self.assertFalse(morevideos.wanted(self.stream('b')))
            self.assertTrue(morevideos.wanted(self.stream('c', stream_whole={'to': '10-15', 'videos': 'auto'})))      # (his word for this stream comes first)


class MoreVideosSideBySide(Room):
    def three(self):
        p = self.stream()
        self.more(p, BOOT, HERB)
        quiet(morevideos.look, p)
        judge(p, ['unsure yes', 'yes yes'])
        return p

    def test_three_lists_each_with_its_own_undo(self):
        p = self.three()
        self.assertEqual(morevideos.numbered(p), {2: 'more:1', 3: 'more:0'})                   # (what is worth making comes first)
        for k in (2, 3):
            quiet(stream.step, p, k=k)
        judge(p, ['yes yes', 'no no'])
        self.assertEqual(morevideos.numbered(p), {2: 'more:1', 3: 'more:0'})                   # (a number that has a list never moves)
        made = [quiet(stream.approve, p, 'haan', k)[0] for k in (1, 2, 3)]
        self.assertEqual([m.name for m in made], ['lanka-10-15min', 'lanka-10-15min-video2', 'lanka-10-15min-video3'])
        self.assertEqual([load_json(m / 'project.json')['stream'].get('number') for m in made], [None, 2, 3])
        self.assertEqual([load_json(m / 'project.json')['title'] for m in made], ['Lanka One Bridge Before Dark', HERB['title'], BOOT['title']])
        quiet(stream.undo, p, 2)
        self.assertEqual([m.exists() for m in made], [True, False, True])
        self.assertEqual(['approved' in load_json(stream.path_of(p, k)) for k in (1, 2, 3)], [True, False, True])
        self.assertEqual(sorted(morevideos.projects(p)), [1, 3])

    def test_a_change_to_one_list_leaves_the_others(self):
        p = self.three()
        run = lambda *a: quiet(lambda: self.command(p, *a))[1]
        first = stream.path_of(p).read_bytes()
        said = run('--video', '2', '--keep', '33')
        self.assertIn('--video 2 --approve', said)
        self.assertNotIn(33, self.taken(p, 2))
        run('--other', '--take', '26')
        self.assertIn(26, self.taken(p, 2))
        run('--video', '2', '--to', '14')                   # (another length for this one only)
        self.assertEqual(load_json(stream.path_of(p, 2))['target'], 840.0)
        self.assertEqual(stream.path_of(p).read_bytes(), first)
        self.assertEqual(load_json(p / 'project.json')['stream_whole']['to'], '10-15')
        with self.assertRaises(SystemExit):
            run('--video', '9')

    def command(self, p, *args):
        with mock.patch.object(sys, 'argv', ['stream', p.name, *args]), mock.patch.object(stream, 'OUTPUT', self.tmp), mock.patch.object(stream, 'project_dir', return_value=p):
            stream.main()

    def test_the_page_of_a_further_video(self):
        p = self.three()
        (w, doc), _ = quiet(stream.step, p, k=2)
        self.assertEqual(stream.write_page(p, doc, w.total).parent.name, 'list-2')
        board = stream.board_of(p, port=1, k=2)
        board.save({'approve': True, 'general': '', 'replies': [{'n': 30, 'reply': 'take'}]})
        self.assertEqual(self.taken(p, 2), [30])
        self.assertGreater(len(self.taken(p)), 5)
        self.assertIn('--video 2 --approve', stream.answers_text(p, 2))

    def test_an_old_second_story_still_opens(self):
        p = make_stream(self.tmp / 'lanka')
        old = {k: v for k, v in HERB.items() if k not in ('question', 'click', 'stay', 'shared')}
        save_json(p / 'stream' / 'choice.json', {**DATA['choice'], 'other': old})
        (_, doc), said = quiet(stream.step, p)
        self.assertIn('"make the other one too"', said)
        self.assertEqual(morevideos.numbered(p), {2: 'other'})
        self.command_quiet(p, '--other')
        dst = quiet(stream.approve, p, 'haan', 2)[0]
        self.assertEqual(dst.name, 'lanka-10-15min-other')  # (its old name)
        self.assertEqual(load_json(stream.path_of(p)), doc)

    def command_quiet(self, p, *args):
        return quiet(lambda: self.command(p, *args))

    def test_a_list_that_was_flipped_to_the_second_story(self):
        """Before EK-046 --other put the second story in the first one's place; both come back, with what was made of them."""
        p = make_stream(self.tmp / 'lanka')
        save_json(p / 'stream' / 'choice.json', {**DATA['choice'], 'other': HERB})
        quiet(stream.step, p)
        doc = load_json(stream.path_of(p))
        for r in doc['rows']:                               # his own change to the first one, and its video
            r['take'] = r['take'] and r['n'] != 19
        save_json(stream.path_of(p), doc)
        first = quiet(stream.approve, p, 'haan')[0]
        w = stream.Whole(p, quiet=True)
        rows = stream.scenes(w)[0]
        flipped = {**stream.make(w, rows, HERB, 600.0, (600.0, 900.0)), 'second': True, 'approved': '2026-12-20T10:00:00', 'video': 'lanka-10-15min-other'}
        save_json(stream.path_of(p), flipped)
        (_, now), _ = quiet(stream.step, p)
        self.assertEqual((now['title'], now['video'], bool(now['approved'])), (DATA['choice']['title'], first.name, True))
        self.assertNotIn(19, self.taken(p))
        (_, two), _ = quiet(stream.step, p, k=2)
        self.assertEqual((two['title'], two['video'], stream.video_name(p, two)), (HERB['title'], 'lanka-10-15min-other', 'lanka-10-15min-other'))
        self.assertNotIn('second', two)


class MoreVideosAutopilot(Room):
    def ready(self, further='yes yes', **project):
        p = self.stream(**project)
        first = quiet(stream.approve, p)[0]
        self.more(p, HERB)
        quiet(morevideos.look, p)
        judge(p, further)
        return p, first

    def finish(self, pdir, score=7.5, weakest='6:10-6:50'):
        save_json(pdir / 'timeline.json', {'duration': 700.0, 'tracks': {'V1': []}, 'fps': '60/1'})
        (pdir / 'preview.mp4').write_bytes(b'x')
        save_json(pdir / 'critic' / 'viewer-1.json', {'score': 5.0})
        save_json(pdir / 'critic' / 'viewer-2.json', {'score': score, 'weakest': {'at': weakest, 'what': 'he only walks'}})

    def test_the_next_one_begins_when_the_first_is_finished(self):
        p, first = self.ready()
        quiet(stream.step, p, k=2)
        with mock.patch.object(autopilot, 'missing', return_value=[]):
            with self.assertRaises(SystemExit):
                quiet(stream.approve, p, '', 2)
            self.finish(first)
            with mock.patch.object(autopilot, 'missing', return_value=['the critic has not finished']), self.assertRaises(SystemExit):
                quiet(stream.approve, p, '', 2)
            self.assertFalse((self.tmp / 'lanka-10-15min-video2').exists())
            dst, _ = quiet(stream.approve, p, '', 2)
        self.assertEqual(dst.name, 'lanka-10-15min-video2')
        self.assertEqual(load_json(stream.path_of(p, 2))['by'], 'autopilot')
        # each video's own decisions, the first one's are not written over
        self.assertIn(DATA['choice']['title'], str(autopilot.rows(first)))
        self.assertNotIn(HERB['title'], str(autopilot.rows(first)))
        self.assertIn(HERB['title'], str(autopilot.rows(dst)))

    def test_an_offer_waits_for_his_word(self):
        p, first = self.ready('unsure yes')
        quiet(stream.step, p, k=2)
        self.finish(first)
        with mock.patch.object(autopilot, 'missing', return_value=[]), self.assertRaises(SystemExit):
            quiet(stream.approve, p, '', 2)
        self.assertEqual(quiet(stream.approve, p, 'make it too', 2)[0].name, 'lanka-10-15min-video2')

    def test_what_the_message_says(self):
        for further, there in (('yes yes', 'I make it next'), ('unsure yes', '"Make it too" makes it'), ('no no', None)):
            p, first = self.ready(further) if not (self.tmp / 'lanka').exists() else (self.tmp / 'lanka', first)
            judge(p, further)
            said = '\n'.join(morevideos.message(first))
            self.assertIn(there, said) if there else self.assertEqual(said, '')
            self.assertEqual(bool(morevideos.to_do(first)), further == 'yes yes')
        self.finish(first)
        judge(p, 'unsure yes')
        with mock.patch.object(autopilot, 'missing', return_value=[]), mock.patch.object(autopilot, 'unsure', return_value=[]):
            self.assertIn('"Make it too" makes it', '\n'.join(autopilot.report(first)))
        save_json(p / 'project.json', {**load_json(p / 'project.json'), 'stream_whole': {'to': '10-15', 'videos': 'one'}})
        self.assertEqual((morevideos.message(first), morevideos.to_do(first)), ([], []))

    def test_a_further_video_needs_the_recording(self):
        p, _ = self.ready('yes yes')
        quiet(stream.step, p, k=2)
        (p / 'whole.mp4').unlink()                       # (cleaned up after the first video)
        out = io.StringIO()
        with self.assertRaises(SystemExit) as stopped, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            stream.approve(p, 'make it too', 2)
        said = out.getvalue() + str(stopped.exception)
        self.assertIn('is not there any more', said)
        self.assertIn('whole.mp4', said)
        self.assertFalse(load_json(stream.path_of(p, 2)).get('approved'))
        (p / 'whole.mp4').write_bytes(b'x')
        self.assertTrue(quiet(stream.approve, p, 'make it too', 2)[0].is_dir())

    def test_the_look_says_what_happens_next(self):
        for further, there, not_there in (('yes yes', '--video 2 --approve', 'offers it'), ('unsure yes', 'offers it in a line', '--approve'), ('yes no', 'no question to him', 'message')):
            p = self.ready(further)[0] if not (self.tmp / 'lanka').exists() else self.tmp / 'lanka'
            judge(p, further)
            last = quiet(morevideos.look, p)[1].strip().splitlines()[-1]
            self.assertIn(there, last)
            self.assertNotIn(not_there, last)

    def test_nobody_looked_yet(self):
        p = self.stream()
        first, said = quiet(stream.approve, p)
        self.assertIn('--more', said)
        self.assertEqual(morevideos.message(first), [])     # (he hears nothing of it, Claude does)
        self.assertIn('--more', morevideos.to_do(first)[0])

    def test_judged_again_after_the_edit(self):
        p, first = self.ready()
        quiet(stream.step, p, k=2)
        second = quiet(stream.approve, p, 'haan', 2)[0]
        self.finish(first, 7.8)
        self.assertEqual(morevideos.scores(first), [])      # (one score is no comparison)
        for score, weak in ((6.4, True), (7.5, False), (8.5, False)):
            self.finish(second, score)
            self.assertEqual([(r['k'], r['score'], r['this']) for r in morevideos.scores(second)], [(1, 7.8, False), (2, score, True)])
            self.assertEqual(bool(morevideos.weaker(second)), weak, score)
            self.assertEqual('I would not upload it' in '\n'.join(morevideos.message(second)), weak)
        self.finish(second, 6.4)
        self.assertIn('6:10-6:50: he only walks', morevideos.weaker(second))
        self.assertIsNone(morevideos.weaker(first))
        self.assertIn('leave a few days between', '\n'.join(morevideos.message(second)))
        page = watchpage.kin(second)
        self.assertIn('I would not upload it', page)
        self.assertIn('7.8', watchpage.kin(first))
        self.assertNotIn('I would not upload it', watchpage.kin(first))
        # one video from a stream: the page is what it was
        self.assertEqual(watchpage.kin(quiet(stream.approve, self.stream('alone'))[0]), '')

    def test_a_shorter_one_is_not_called_too_short(self):
        project = {'stream': {'from': 'lanka', 'number': 2, 'short_ok': True, 'to': 420.0, 'span': [600.0, 900.0], 'scenes': []}}
        self.assertNotIn('short.', stream.after_cut(project, {'duration': 400.0})[0])
        project['stream'].pop('short_ok')
        self.assertIn('short.', stream.after_cut(project, {'duration': 400.0})[0])


if __name__ == '__main__':
    unittest.main()
