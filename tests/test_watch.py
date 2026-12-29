"""EK-044 the watch page: the finished video, its places, what was decided, and his feedback on its way to Claude. Made-up Ramayan examples."""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import autopilot, final, watchpage as wp  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402

FULL = os.environ.get('EDITKARO_FULL')


def said(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        got = f(*a, **k)
    return got, out.getvalue()


def main_of(module, *args):
    with mock.patch.object(sys, 'argv', ['x', *args]):
        return said(module.main)[1]


class Videos(unittest.TestCase):
    """Two finished videos in a folder of their own; nothing of the real output or cache is touched."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='editkaro-watch-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out = self.tmp / 'output'
        for m, name, value in ((wp, 'OUTPUT', self.out), (autopilot, 'OUTPUT', self.out), (wp, 'CACHE', self.tmp / 'cache'),
                               (wp, 'project_dir', lambda n: self.out / n), (autopilot, 'project_dir', lambda n: self.out / n), (wp, 'settings', lambda: self.settings)):
            self.enterContext(mock.patch.object(m, name, value))
        self.enterContext(mock.patch.object(wp, 'poster', lambda p: None))
        self.pictures = wp.card_pictures
        self.enterContext(mock.patch.object(wp, 'card_pictures', lambda p: None))
        self.settings = {}
        self.setu, self.lanka = self.video('setu', 'Ram Setu <in> one day'), self.video('lanka-10min', 'Lanka & the tail')

    def video(self, name, title, film=b'0123456789' * 100):
        p = self.out / name
        (p / 'storyboard' / 'stills').mkdir(parents=True)
        save_json(p / 'project.json', {'name': name, 'title': title, 'sources': [], 'autopilot': True})
        tl = {'duration': 200.0, 'fps': '25/1', 'frames': 5000, 'width': 1920, 'height': 1080, 'media': {}, 'markers': [], 'zooms': [],
              'look_first': [{'t': 63.0, 'what': 'the meme Jatayu (U13)', 'why': 'a child is in this clip'}],
              'tracks': {'V1': [{'rec_f': 0, 'len_f': 5000, 'rec_range': [0.0, 200.0], 'rec_in': 0.0, 'media': 'm'}], 'V2': []}}
        save_json(p / 'timeline.json', tl)
        save_json(p / 'storyboard' / 'beats.json', {'beats': [{'n': 1, 't': 0.0, 'what': ['his face'], 'ids': [], 'line': 'L1', 'script': [['L1', 'Jai <Shri> Ram']]},
                                                              {'n': 2, 't': 60.0, 'what': ['Over the picture: Jatayu', 'Sound N22: fun'], 'ids': ['fun-U13', 'U13'], 'line': 'L9'}]})
        for n in (1, 2):
            (p / 'storyboard' / 'stills' / f'B{n:03d}.jpg').write_bytes(b'picture')
        (p / 'preview.mp4').write_bytes(film)
        return p

    def later_film(self, p):
        (p / 'preview.mp4').write_bytes(b'new' * 500)


class ThePage(Videos):
    def test_what_stands_on_it(self):
        autopilot.decided(self.setu, "The last card says 'Jai Shri Ram.'", 'you say it yourself', 'another last card', step='plan')
        wp.put_on([self.setu, self.lanka])
        got = wp.page(wp.listed())
        self.assertLess(got.index('id="setu"'), got.index('id="lanka-10min"'))                     # the order they were given in
        self.assertIn('Ram Setu &lt;in&gt; one day', got)
        self.assertNotIn('<in>', got)
        self.assertIn('data-t="63.00">1:03</button><span>A child is in this clip (the meme Jatayu)</span>', got)   # no plan number
        self.assertIn("The last card says &#x27;Jai Shri Ram.&#x27;</b> You say it yourself.", got)
        self.assertIn('data-add="another last card"', got)
        self.assertIn('src="setu/preview.mp4"', got)
        self.assertIn('href="#lanka-10min"', got)                                                  # a tab a video
        self.assertIn('Send all my feedback', got)
        self.assertIn('name="ek" content=""', got)                                                 # the file has no key

    def test_the_storyboard_stands_below_with_a_box_a_card(self):
        wp.put_on([self.setu])
        got = wp.page(wp.listed())
        self.assertEqual(got.count('<article class="card"'), 2)
        self.assertIn('src="setu/storyboard/stills/B002.jpg"', got)
        self.assertIn('Jai &lt;Shri&gt; Ram', got)
        self.assertIn('<textarea data-n="2"', got)
        self.assertNotIn('Sound N22', got)                                                         # (its joke has the line already)
        shutil.rmtree(self.setu / 'storyboard' / 'stills')
        self.assertNotIn('The storyboard</h2>', wp.page(wp.listed()))                              # no pictures: the page without it

    def test_after_a_clean_up_every_time_is_still_right(self):
        clip = self.setu / 'polish' / 'fun' / 'U13.mp4'
        clip.parent.mkdir(parents=True)
        clip.write_bytes(b'a meme')
        save_json(self.setu / 'timeline.json', {**load_json(self.setu / 'timeline.json'), 'stops': [{'id': 'U13', 'f': 1500, 'len_f': 100, 'path': str(clip)}]})      # (4 seconds at 1:00)

        def all_of_it():
            return wp.duration(self.setu), [(b['t'], b['pic']) for b in wp.beats(self.setu)], wp.moment(self.setu, 66.0), re.findall(r'data-t="[\d.]+"', wp.page([self.setu]))
        before = all_of_it()
        self.assertEqual((before[0], before[1][1][0]), (204.0, 60.0))
        clip.unlink()
        self.assertEqual(all_of_it(), before)

    def test_the_cards_show_the_finished_video(self):
        red, blue = 'color=c=red:s=320x180:r=25:d=61', 'color=c=blue:s=320x180:r=25:d=20'                     # (the meme that stops the video at 60 s is blue)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', red, '-f', 'lavfi', '-i', blue, '-filter_complex', '[0]trim=0:60[a];[1]trim=0:4[b];[a][b]concat=n=2:v=1',
                        '-pix_fmt', 'yuv420p', '-preset', 'ultrafast', str(self.setu / 'preview.mp4')], check=True)
        with mock.patch('editkaro.timeline.stops_of', lambda t, finished=False: [{'f': 1500, 'len_f': 100, 'id': 'U13'}]):
            self.pictures(self.setu)
            got = wp.beats(self.setu)
        self.assertEqual([b['img'] for b in got], ['watch/cards/C001.jpg', 'watch/cards/C002.jpg'])
        self.assertAlmostEqual(got[1]['pic'], 62.4, places=1)                                      # the middle of the stop
        import cv2
        a, b = (cv2.imread(str(self.setu / x['img']))[90, 320] for x in got)
        self.assertTrue(a[2] > 200 and b[0] > 200, (a, b))                                         # red, then the blue meme
        (self.setu / 'preview.mp4').write_bytes(b'new' * 500)
        self.assertEqual(wp.beats(self.setu)[0]['img'], 'storyboard/stills/B001.jpg')              # an older video's pictures are never shown

    def test_a_card_plays_from_its_place_in_the_finished_video(self):
        tl = load_json(self.setu / 'timeline.json')
        stop = lambda f, n: {'f': f, 'len_f': n, 'id': 'U1'}  # noqa: E731
        with mock.patch('editkaro.timeline.stops_of', lambda t, finished=False: [stop(500, 50), stop(1500, 100), stop(2000, 25)]):
            self.assertEqual([b['t'] for b in wp.beats(self.setu)], [0, 62])                       # the stop at its own frame starts with the card, not before it
        save_json(self.setu / 'timeline.json', {**tl, 'cold_open': {'len_f': 125, 'src_f': 2500, 'parts': [{'len_f': 75}, {'len_f': 50}]}})
        doc = load_json(self.setu / 'storyboard' / 'beats.json')
        doc['beats'] += [{'n': 3, 't': 100.0, 'what': ['Cold open'], 'ids': ['cold_open', 'hook_1']}, {'n': 4, 't': 130.0, 'what': ['Cold open'], 'ids': ['hook_2']}]
        save_json(self.setu / 'storyboard' / 'beats.json', doc)
        got = {b['n']: b['t'] for b in wp.beats(self.setu, pictures=False)}
        self.assertEqual((got[3], got[4]), (0, 3))                                                 # the opening's lines play first, one after the other
        self.assertEqual((got[1], got[2]), (5, 65))
        self.assertEqual([b['n'] for b in wp.beats(self.setu, pictures=False)], [3, 4, 1, 2])

    def test_a_project_without_a_finished_video_is_refused(self):
        (self.setu / 'preview.mp4').unlink()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            wp.put_on([self.setu])

    def test_a_good_one_goes_after_a_week_and_comes_back_when_saved_again(self):
        wp.put_on([self.setu])
        wp.keep(self.setu, '', good=True)
        self.assertEqual(wp.listed(), [self.setu])
        doc = load_json(wp.path_of(self.setu))
        save_json(wp.path_of(self.setu), {**doc, 'good': '2020-01-01T10:00:00'})
        self.assertEqual(wp.listed(), [])
        self.later_film(self.setu)
        wp.put_on([self.setu])
        self.assertEqual(wp.listed(), [self.setu])

    def test_the_page_notices_a_new_video_but_not_his_typing(self):
        wp.put_on([self.setu])
        before = wp.state(wp.listed())
        save_json(self.setu / 'watch' / 'draft.json', {'text': '1:03: '})
        self.assertEqual(wp.state(wp.listed()), before)
        self.later_film(self.setu)
        self.assertNotEqual(wp.state(wp.listed()), before)

    def test_times(self):
        self.assertEqual([wp.seconds_of(x) for x in ('3:12', '1:02:03', '3:12.5', 'soon', '3:1')], [192, 3723, 192.5, None, None])
        self.assertEqual([wp.short(x) for x in (0, 192.9, 3723)], ['0:00', '3:12', '1:02:03'])

    def test_where_claude_opens(self):
        self.assertTrue(wp.links()['vscode'].startswith('vscode://anthropic.claude-code/open?prompt='))
        self.assertTrue(wp.links()['desktop'].endswith('&q='))
        self.assertNotIn(' ', ''.join(wp.links().values()))
        for told, want in (('claude-vscode', 'vscode'), ('claude-desktop', 'desktop'), ('cli', 'terminal')):
            with mock.patch.dict(os.environ, {'CLAUDE_CODE_ENTRYPOINT': told}):
                self.assertEqual(wp.surface(), want)
        self.settings = {'claude_app': 'terminal'}
        self.assertEqual(wp.surface(), 'terminal')


class HisFeedback(Videos):
    def setUp(self):
        super().setUp()
        wp.put_on([self.setu])

    def test_claude_reads_it_with_the_moment_it_means(self):
        wp.keep(self.setu, '1:03: no meme there\nmore music at the end')
        self.assertIn('setu', wp.reminder()[0])
        out = main_of(wp, 'setu', '--feedback')
        self.assertIn('FEEDBACK on "Ram Setu <in> one day" (setu)', out)
        self.assertIn('1:03: no meme there\n      [beat 2, L9 (U13): Over the picture: Jatayu]', out)
        self.assertIn('more music at the end', out)
        self.assertIn('--done', out)
        self.assertEqual(len(wp.with_feedback()), 1)                                               # taken, not done: a crash loses nothing
        self.assertEqual(wp.with_feedback(untaken=True), [])

    def test_the_cards_go_with_the_main_box(self):
        wp.keep(self.setu, 'more music at the end', cards={'2': 'another text:\nKumbhakaran is hungry', '1': 'keep my face'})
        out = '\n'.join(wp.told(self.setu))
        self.assertLess(out.index('more music at the end'), out.index('storyboard card 1, 0:00: keep my face'))
        self.assertIn('storyboard card 2, 1:00: another text:\n    Kumbhakaran is hungry\n      [L9 (U13): Over the picture: Jatayu]', out)

    def test_done_shows_on_the_page_and_ends_it(self):
        wp.keep(self.setu, '1:03: no meme there')
        wp.told(self.setu)
        self.later_film(self.setu)
        main_of(wp, 'setu', '--done', '1:02', 'The meme is gone')
        main_of(wp, 'setu', '--done', '1:02', 'The meme is gone')
        self.assertEqual([(r['t'], r['what']) for r in wp.done_rows(self.setu)], [(62, 'The meme is gone')])
        self.assertEqual(wp.with_feedback(), [])
        page = (self.out / 'watch.html').read_text(encoding='utf-8')
        self.assertIn('Done from your feedback', page)
        self.assertIn('The meme is gone', page)

    def test_feedback_sent_meanwhile_stays_open(self):
        wp.keep(self.setu, 'first')
        wp.told(self.setu)
        wp.keep(self.setu, 'second')
        wp.done(self.setu, [('0:10', 'the first one')])
        self.assertEqual([r['text'] for r in wp.open_rows(self.setu)], ['second'])

    def test_a_wrong_time_is_refused(self):
        for t in ('soon', '9:00'):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                wp.done(self.setu, [(t, 'x')])

    def test_about_an_older_video(self):
        wp.keep(self.setu, '1:03: no meme there')
        self.later_film(self.setu)
        self.assertIn('older version', '\n'.join(wp.told(self.setu)))

    def test_looks_good(self):
        wp.keep(self.setu, '', good=True)
        self.assertIn('LOOKS GOOD', main_of(wp, '--feedback'))
        self.assertIn('No feedback waits', main_of(wp, '--feedback'))

    def test_a_waiting_claude_gets_it_at_once(self):
        got = []
        t = threading.Thread(target=lambda: got.extend(wp.wait(10)))
        t.start()
        for _ in range(50):
            if wp.listening():
                break
            time.sleep(0.05)
        self.assertTrue(wp.listening())
        wp.keep(self.setu, 'more music')
        t.join(5)
        self.assertIn('more music', '\n'.join(got))
        self.assertFalse(wp.listening())


class TheEndOfAutopilot(Videos):
    def test_the_message_ends_with_the_page(self):
        with mock.patch.object(wp, 'ensure', lambda: 'http://127.0.0.1:8700/?k=x'), mock.patch.object(autopilot, 'missing', lambda *a: []):
            out = main_of(autopilot, 'setu', '--report')
            self.assertIn('http://127.0.0.1:8700/?k=x#setu', out)
            self.assertIn('watch.html', out)
            self.assertNotIn('?k=', (self.setu / 'autopilot.md').read_text(encoding='utf-8'))
            self.assertEqual(wp.listed(), [self.setu])
            self.settings = {'watch_page': False}                                                  # the way back
            self.assertNotIn('watch.html', main_of(autopilot, 'setu', '--report'))

    def test_a_new_session_hears_of_feedback_nobody_took(self):
        wp.put_on([self.setu])
        wp.keep(self.setu, 'more music')
        with mock.patch.object(final, 'waiting', lambda: []), mock.patch.object(wp, 'ensure') as start:
            self.assertIn('watch setu --feedback', main_of(final, '--look'))
            self.assertEqual(start.call_count, 1)                                                  # after a restart the old link works again
            wp.told(self.setu)
            wp.keep(self.setu, '', good=True)
            main_of(final, '--look')
            self.settings = {'watch_page': False}
            main_of(final, '--look')
            self.assertEqual(start.call_count, 1)                                                  # nothing waits, or he switched it off: nothing starts


class TheProgramBehindTheLink(Videos):
    def setUp(self):
        super().setUp()
        wp.put_on([self.setu])
        self.site = wp.Site(0, 'geheim-key')
        self.httpd = wp.Server(('127.0.0.1', 0), wp.handler(self.site))
        self.site.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def ask(self, path, key=True, body=None, **headers):
        head = {'Cookie': f'{wp.COOKIE}=geheim-key'} if key else {}
        if body is not None:
            head |= {'Origin': f'http://127.0.0.1:{self.site.port}', 'x-editkaro': 'geheim-key'}
        head |= {k.replace('_', '-'): v for k, v in headers.items()}
        req = urllib.request.Request(f'http://127.0.0.1:{self.site.port}{path}', data=json.dumps(body).encode() if body is not None else None, headers=head)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as x:
            return x.code, x.read(), dict(x.headers)

    def test_only_with_the_key_and_only_its_files(self):
        self.assertEqual(self.ask('/', key=False)[0], 403)
        self.assertEqual(self.ask('/?k=wrong', key=False)[0], 403)
        self.assertEqual(self.ask('/setu/preview.mp4', key=False)[0], 403)
        self.assertEqual(self.ask('/', Host='evil.example')[0], 403)
        self.assertIn(b'content="geheim-key"', self.ask('/')[1])
        code, body, head = self.ask('/?k=geheim-key', key=False)                                   # the whole link: the page at once, the key stays in the address he copies
        self.assertEqual((code, b'<section' in body, head['Set-Cookie'].split(';')[0]), (200, True, f'{wp.COOKIE}=geheim-key'))
        self.assertIn(b'missing its key', self.ask('/', key=False)[1])
        self.assertEqual(self.ask('/setu/storyboard/stills/B001.jpg')[:2], (200, b'picture'))
        for path in ('/setu/project.json', '/setu/timeline.json', '/setu/storyboard/stills/../../project.json', '/setu/storyboard/stills/%2e%2e/%2e%2e/project.json', '/setu/storyboard/beats.json',
                     '/lanka-10min/preview.mp4', '/../run.py', '/setu/watch/watch.json'):          # (lanka is not on the page)
            self.assertEqual(self.ask(path)[0], 404, path)

    def test_the_video_comes_in_pieces(self):
        with mock.patch.object(wp, 'PIECE', 100):
            code, body, head = self.ask('/setu/preview.mp4', Range='bytes=10-')
        self.assertEqual((code, len(body), head['Content-Range']), (206, 100, 'bytes 10-109/1000'))
        self.assertEqual(self.ask('/setu/preview.mp4', Range='bytes=990-5000')[1], b'0123456789')
        self.assertEqual(self.ask('/setu/preview.mp4', Range='bytes=-5')[1], b'56789')
        self.assertEqual(self.ask('/setu/preview.mp4', Range='bytes=5000-')[0], 416)

    def test_sending(self):
        code, body, _ = self.ask('/send', body={'project': 'setu', 'text': '1:03: weg'})
        got = json.loads(body)
        self.assertEqual((code, got['listening']), (200, False))
        self.assertIn('watch setu --feedback', got['prompt'])
        self.assertEqual([r['text'] for r in wp.open_rows(self.setu)], ['1:03: weg'])
        self.assertIn('It is not done yet', (self.out / 'watch.html').read_text(encoding='utf-8'))
        for bad in ({'project': 'setu', 'text': ' '}, {'project': 'lanka-10min', 'text': 'x'}, {'project': 'setu', 'text': 'x' * (wp.MAX_TEXT + 1)}, ['x'], {'project': 'setu', 'text': 3},
                    {'project': 'setu', 'cards': {'99': 'x'}}, {'project': 'setu', 'cards': {'1': 3}}, {'project': 'setu', 'cards': ['1']}, {'project': 'setu', 'cards': {'1': ' '}}):
            self.assertEqual(self.ask('/send', body=bad)[0], 400, str(bad)[:40])
        self.assertEqual(self.ask('/send', body={'project': 'setu', 'cards': {'2': 'no meme'}})[0], 200)      # only a card is enough
        self.assertEqual([c['text'] for c in wp.open_rows(self.setu)[-1]['cards']], ['no meme'])

    def test_another_website_can_not_send(self):
        body = {'project': 'setu', 'text': 'x'}
        for head in ({'Origin': 'https://evil.example'}, {'x_editkaro': 'wrong'}, {'Sec_Fetch_Site': 'cross-site'}, {'Host': 'evil.example'}):
            self.assertEqual(self.ask('/send', body=body, **head)[0], 403, str(head))
        self.assertEqual(self.ask('/send', key=False, body=body)[0], 403)
        self.assertEqual(self.ask('/stop', body={})[0], 403)                                       # a browser can't end it
        self.assertEqual(wp.open_rows(self.setu), [])

    def test_what_he_types_is_kept(self):
        self.assertEqual(self.ask('/draft', body={'project': 'setu', 'text': '1:03: mor', 'cards': {'2': 'no me'}})[0], 200)
        self.assertIn(b'>no me</textarea>', self.ask('/')[1])
        self.assertIn(b'1:03: mor</textarea>', self.ask('/')[1])
        self.assertIn('1:03: mor</textarea>', (self.out / 'watch.html').read_text(encoding='utf-8'))    # also after a restart
        self.ask('/send', body={'project': 'setu', 'text': '1:03: more music'})
        self.assertNotIn(b'1:03: mor', self.ask('/')[1])


class ItLivesOnItsOwn(Videos):
    """The real program, started as `watch` starts it: it stays, keeps its address and key, and ends when told."""

    def test_the_same_link_again(self):
        wp.put_on([self.setu])
        with mock.patch.dict(os.environ, {'EDITKARO_OUTPUT': str(self.out), 'EDITKARO_CACHE': str(self.tmp / 'cache')}):
            self.addCleanup(wp.stop)
            first = wp.ensure()
            self.assertTrue(first)
            self.assertEqual(wp.ensure(), first)                                                   # one program, not two
            pid = load_json(wp.home() / 'server.json')['pid']
            self.assertTrue(wp.stop())
            for _ in range(40):
                if wp.ask(load_json(wp.home() / 'server.json'), '/alive') is None:
                    break
                time.sleep(0.1)
            self.assertFalse(wp.stop())                                                            # (as after a restart)
            again = wp.ensure()
            self.assertEqual(again.split('?')[1], first.split('?')[1])
            self.assertNotEqual(load_json(wp.home() / 'server.json')['pid'], pid)
            wp.stop()


@unittest.skipUnless(FULL, 'a real browser: python run.py test --full')
class InABrowser(TheProgramBehindTheLink):
    """His hands: a place, the keys, the main box, a card, one button for all. The link to Claude is caught, nothing opens."""
    HANDS = """import {pathToFileURL} from 'url'; const [,,pup,exe,url,file]=process.argv; const P=(await import(pathToFileURL(pup))).default;
const b=await P.launch({executablePath:exe,headless:true,args:['--mute-audio','--autoplay-policy=no-user-gesture-required'],defaultViewport:{width:1500,height:900}});
const W=ms=>new Promise(r=>setTimeout(r,ms)); const errors=[], out={};
const open=async u=>{const p=await b.newPage(); await p.bringToFront(); p.on('pageerror',e=>errors.push(e.message)); await p.goto(u,{waitUntil:'load'});
  await p.evaluate(()=>{for(const k in OPEN.links)OPEN.links[k][1]='#'+k+'?';}); return p};
let p=await open(url); const S='#setu ';
const q=await (await b.createBrowserContext()).newPage(); await q.goto(p.url()); await q.evaluate(()=>act.querySelector('.cards').scrollIntoView());
const seen=()=>[...act.querySelectorAll('.pic img')].filter(i=>i.naturalWidth).length; await q.waitForFunction('('+seen+')()==2',{timeout:5000}).catch(()=>{}); out.copied=await q.evaluate(seen); await q.close(); await p.bringToFront();
const v=()=>p.evaluate(()=>{const v=act.querySelector('video');return [Math.round(v.currentTime),v.paused]});
const far=(s,t)=>p.waitForFunction((t)=>{const v=act.querySelector('video');return Math.abs(v.currentTime-t)<1.5&&!v.seeking},{timeout:8000},t).then(v);
await p.click(S+'.side .t'); await far(0,60); out.place=await v(); await p.keyboard.press('Space'); await W(200); out.space=await v(); await p.keyboard.press('Space'); await W(200); out.again=(await v())[1];
await p.keyboard.press('Space'); await p.keyboard.press('ArrowRight'); await far(0,71); out.on=await v(); await p.keyboard.press('ArrowLeft'); await far(0,61); out.back=await v();
await p.click(S+'.side .edit'); await p.evaluate(()=>{document.querySelector('details').open=true; document.querySelector('ol .edit').click()}); await p.keyboard.type(', f m n'); out.typed=await v();
await p.click(S+'.card[data-n="2"] .pic'); await far(0,60); await p.type(S+'.card[data-n="2"] textarea','no meme here'); await W(900);
out.box=await p.$eval(S+'.say textarea',t=>t.value); out.n=await p.$eval(S+'.n',t=>t.textContent);
await p.reload({waitUntil:'load'}); await p.evaluate(()=>{for(const k in OPEN.links)OPEN.links[k][1]='#'+k+'?';}); out.kept=await p.$eval(S+'.card[data-n="2"] textarea',t=>t.value);
await p.click(S+'.send'); await W(700);
out.saved=[await p.evaluate(()=>location.hash), await p.$eval(S+'.msg',m=>m.textContent), await p.$eval(S+'.n',t=>t.textContent)];
await p.evaluate(()=>{location.hash='#lanka-10min'}); await W(200); out.tab=await p.evaluate(()=>[act.id,document.getElementById('setu').hidden]);
p=await open(file); await p.type(S+'.say textarea','0:05: weg'); await p.type(S+'.card[data-n="1"] textarea','keep my face'); await p.evaluate(()=>document.querySelector('.send').click()); await W(400);
out.file=[await p.evaluate(()=>decodeURIComponent(location.hash)), await p.$eval('textarea',t=>t.value)];
await p.evaluate(()=>{document.querySelector('textarea').value='x'.repeat(5000); document.querySelector('.send').click()}); await W(400);
out.long=(await p.evaluate(()=>location.hash)).length;
out.errors=errors; console.log(JSON.stringify(out)); await b.close();"""

    def test_from_his_hand_to_claude(self):
        from editkaro import capture
        eng, why = capture.engine()
        if not eng:
            self.skipTest(why)
        for p in (self.setu, self.lanka):                                                          # a film that really plays
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=orange:s=320x180:r=25:d=200', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '25', '-pix_fmt', 'yuv420p',
                            '-movflags', '+faststart', str(p / 'preview.mp4')], check=True)
            for n in (1, 2):
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=teal:s=320x180', '-frames:v', '1', str(p / 'storyboard' / 'stills' / f'B{n:03d}.jpg')], check=True)
        autopilot.decided(self.setu, 'No music', 'calm', 'add music', step='plan')
        wp.put_on([self.setu, self.lanka])
        file = wp.write_file()
        (self.tmp / 'hands.mjs').write_text(self.HANDS, encoding='utf-8')
        r = subprocess.run([eng['node'], str(self.tmp / 'hands.mjs'), eng['puppeteer'], eng['browser'], f'http://127.0.0.1:{self.site.port}/?k=geheim-key', file.as_uri()],
                           capture_output=True, text=True, encoding='utf-8', timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        got = json.loads(r.stdout)
        self.assertEqual(got['errors'], [])
        self.assertEqual(got['copied'], 2)                                                         # the address copied into another browser opens the page, with its pictures
        self.assertFalse(got['place'][1])                                                          # it plays, from 3 s before the place
        self.assertTrue(got['space'][1])                                                           # the space bar pauses, also right after a click
        self.assertFalse(got['again'])
        self.assertAlmostEqual(got['on'][0] - got['back'][0], 10, delta=1)
        self.assertTrue(got['typed'][1])                                                           # typing in a box plays nothing
        self.assertEqual(got['box'], '1:03 A child is in this clip (the meme Jatayu):\nadd music, f m n')
        self.assertEqual((got['n'], got['kept']), ('2 notes written', 'no meme here'))
        row = wp.open_rows(self.setu)
        self.assertEqual([(x['text'], [c['text'] for c in x['cards']]) for x in row], [(got['box'], ['no meme here'])])    # one button, both boxes
        self.assertTrue(got['saved'][0].startswith('#vscode?My%20feedback'), got['saved'][0][:60])
        self.assertIn('press Enter there', got['saved'][1])
        self.assertEqual(got['saved'][2], 'Nothing written yet')
        self.assertEqual(got['tab'], ['lanka-10min', True])
        self.assertIn('0:05: weg\nStoryboard card 1, 0:00: keep my face', got['file'][0])          # the file: his words are in the link
        self.assertEqual(got['file'][1], '0:05: weg')                                              # ... and stay in the box
        self.assertLess(got['long'], wp.LINK_MAX)


if __name__ == '__main__':
    unittest.main()
