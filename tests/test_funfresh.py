"""EK-041: new memes and sounds: the lists read, only what is new is fetched, once a day, what nobody plays any more goes to the end, and what
may come onto the shelf. Made-up lists and files; no internet, no model, never his own library.

    python run.py test
"""
import datetime
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun, funfetch, funfresh, funlib  # noqa: E402
from editkaro.common import save_json  # noqa: E402
from tests.test_fun import Work, ff  # noqa: E402

PAGE = """<div onclick="play('/media/setu.mp3', 'x')"></div><a class="n">Setu <b>banao</b></a><div onclick="play('/media/dhol.mp3')"></div><a class="n">Dhol</a>"""
MAP = ''.join(f"""<url><loc>https://memes.example/{k}/x</loc><video:video><video:title>{t} Meme Download</video:title><video:content_loc>https://memes.example/{k}.mp4</video:content_loc>
<video:duration>{s}</video:duration><video:view_count>{v}</video:view_count><video:publication_date>{d}T01:00:00Z</video:publication_date></video:video></url>"""
              for k, (t, s, v, d) in enumerate((('Lanka jal gayi', 5, 900, '2026-12-20'), ('Purana', 5, 90, '2026-01-01'), ('Poori film', 5000, 9, '2026-12-21'))))
SRC = {'popular': [{'url': 'https://sounds.example/in/?page={n}', 'pages': 1, 'each': r"play\('(?P<url>[^']+)'.*?class=\"n\">(?P<name>.*?)</a>"}], 'catalogues': [{'url': 'https://memes.example/map.xml'}],
       'strict': ['Mayasur Films']}


def day(n):
    return (datetime.date.today() - datetime.timedelta(days=n)).isoformat()


class Fresh(Work):
    def setUp(self):
        super().setUp()
        (self.dir / 'fun').mkdir()
        save_json(self.dir / 'fun' / 'sources.json', SRC)
        p = mock.patch.object(funfresh, 'settings', lambda: {})
        p.start()
        self.addCleanup(p.stop)

    @staticmethod
    def read(url, **_):
        return (MAP if url.endswith('.xml') else PAGE).encode()

    def go(self, **more):
        """The look, with Gemini and the fetching played by the test. -> (line, the addresses asked for)"""
        asked = []

        def get(items, say=None):
            asked.extend(x['url'] for x in items)
            for x in items:
                (funfetch.home()).mkdir(exist_ok=True)
                f = funfetch.home() / f"{x['id']}{Path(x['url']).suffix}"
                if f.suffix == '.mp3':
                    ff('-f', 'lavfi', '-i', 'sine=440:d=0.5', f)
                else:
                    ff('-f', 'lavfi', '-i', 'testsrc=s=160x90:r=25:d=1', '-f', 'lavfi', '-i', 'sine=440:d=1', '-c:a', 'aac', f)
                funfetch.keep(**{x['id']: {**x, 'file': f.name}})

        def look(say=None, **_):
            funfetch.keep(**{k: {'look': {'name': v['title'], 'feeling': 'funny', 'moments': ['fail', 'other'], 'sure': 0.9, 'start': 0, 'end': 9, 'words': v['title'], 'out': ''}}
                             for k, v in funfetch.state().items() if v.get('file') and not v.get('look')})
        with mock.patch.object(funfetch, 'get', get), mock.patch.object(funfetch, 'look', look):
            return funfresh.fresh(say=lambda s: None, read=self.read, **more), asked

    def test_new_things_come_in_once(self):
        save_json(self.dir / 'fun' / 'fresh.json', {'last': '2026-12-19'})
        self.assertTrue(funfresh.due())
        for name in ('anjali', 'yagya', 'zanjeer'):              # (put in by hand the same day: not counted as new)
            (self.dir / f'{name}.mp4').write_bytes(b'x')
            fun.save({'path': str(self.dir / f'{name}.mp4'), 'id': name, 'kind': 'full', 'name': name, 'feeling': 'sad', 'what': name, 'added': day(0), 'checked': True})
        line, asked = self.go()
        self.assertEqual(line, '1 new meme, 2 new sounds in the library')
        self.assertEqual(asked, ['https://sounds.example/media/setu.mp3', 'https://sounds.example/media/dhol.mp3', 'https://memes.example/0.mp4'])
        got = {r['name']: r for r in funlib.rows()}
        self.assertEqual(got['Setu banao']['source'], 'https://sounds.example/in/')
        self.assertEqual((got['Lanka jal gayi']['kind'], got['Lanka jal gayi']['moments']), ('full', ['fail']))
        self.assertTrue(Path(got['Lanka jal gayi']['path']).exists())
        line, asked = self.go()
        self.assertIn('today already', line)
        self.assertEqual(asked, [])
        line, asked = self.go(again=True)                      # (all of it is known now)
        self.assertEqual((line, asked), ('no new memes or sounds this week', []))
        self.assertFalse(funfresh.due())
        self.assertEqual({r['seen'] for r in funlib.rows() if r['kind'] == 'sound'}, {day(0)})
        self.assertEqual(funfresh.tell(), 'no new memes or sounds this week')
        self.assertIsNone(funfresh.tell())

    def test_gemini_without_free_time(self):
        """A key whose free questions of the day are used up is not asked again today; with none left the look ends at once and says what waits."""
        from editkaro import assets, funlearn, gemini
        asked = []

        def ask(up, prompt, schema, k=None, m=None, **_):
            asked.append((k, m))
            raise gemini.GeminiError('429 limit: 20 requests per day. Please retry in 23h13m', kind='day')
        with mock.patch.object(assets, 'keys_now', lambda name: ['k1', 'k2']), mock.patch.object(gemini, 'ask', ask), mock.patch.object(gemini, 'upload', lambda *a, **k: {}), \
                mock.patch.object(funfetch, 'read', side_effect=lambda url, **_: b'ID3' + bytes(60) if url.endswith('.mp3') else self.read(url)), \
                mock.patch.object(funfetch, 'is_media', lambda *a: True), mock.patch.object(funfetch, 'reel', lambda files, video: video.parent.mkdir(exist_ok=True) or video.write_bytes(b'x')), \
                mock.patch.object(funfetch, 'PACE_S', 0), mock.patch.object(funfetch.time, 'sleep', lambda s: None):
            line = funfresh.fresh(say=lambda s: None, read=self.read)
            self.assertIn('wait until Gemini has time', line)
            funfetch.look(say=lambda s: None)                            # (the other keys and models are asked too)
            ways = len(asked)
            self.assertEqual(len(set(asked)), ways)                      # (none of them twice)
            self.assertEqual(funlearn.ways(['k1', 'k2'], 10), [])
            self.assertEqual(funfetch.look(say=lambda s: None), 0)
            self.assertEqual(len(asked), ways)                           # (nobody is asked now)
            self.assertIsNone(funfresh.wanted_now({'watch': ['https://x.example/@narad']}, print))
            later = funlearn.time.time() + 24 * 3600
            with mock.patch.object(funlearn.time, 'time', lambda: later):
                self.assertEqual(len(funlearn.ways(['k1', 'k2'], 10)), ways)     # (tomorrow again)

    def test_a_site_that_is_down_stops_nothing(self):
        with mock.patch.object(funfresh.funfetch, 'read', side_effect=OSError('no internet')):
            self.assertIn('could not be read', funfresh.fresh(say=lambda s: None))
        self.assertNotIn('last', funfresh.state())             # (asked again next time)

    def test_out_of_fashion_and_back(self):
        self.row('purana', added=day(200), popular=60)
        self.row('naya', added=day(10), popular=60)
        self.row('boom', added=day(400))                       # (a plain effect has no fashion)
        self.row('yaad', added=day(200), popular=60)
        funlib.used('lanka', [{'id': 'U1', 'item': 'yaad'}])
        self.assertEqual(funfresh.fade(), (1, 0))
        self.assertEqual([r['id'] for r in funlib.rows() if r.get('state') == 'fading'], ['purana'])
        self.assertEqual(funlib.in_order(funlib.rows())[-1]['id'], 'purana')
        funlib.mark(['purana'], seen=day(0))
        self.assertEqual(funfresh.fade(), (0, 1))

    def test_when(self):
        with mock.patch.object(funfresh, 'settings', lambda: {'fun_fresh': False}):
            self.assertFalse(funfresh.due())
        save_json(self.dir / 'fun' / 'fresh.json', {'last': day(6), 'got': day(31)})
        self.assertFalse(funfresh.due())
        self.assertIn('31 days', funfresh.quiet_note())
        save_json(self.dir / 'fun' / 'fresh.json', {'last': day(7), 'got': day(2)})
        self.assertTrue(funfresh.due())
        self.assertIsNone(funfresh.quiet_note())
        save_json(self.dir / 'fun' / 'sources.json', {})
        self.assertFalse(funfresh.due())

    def test_a_wanted_meme_is_found_by_its_words(self):
        clips = [{'title': 'Lanka jal gayi bhai', 'views': 5}, {'title': 'Setu ban gaya', 'views': 9}]
        self.assertEqual(funfresh.like('lanka jal gayi', clips)['views'], 5)
        self.assertIsNone(funfresh.like('jatayu aa gaya', clips))


class OntoTheShelf(Work):
    """funfetch.take: what may come in."""

    def put(self, kid, **look):
        funfetch.home().mkdir(parents=True, exist_ok=True)
        f = funfetch.home() / f'{kid}.mp3'
        ff('-f', 'lavfi', '-i', 'sine=440:d=0.6', f)
        funfetch.keep(**{kid: {'url': f'https://x.example/{kid}', 'title': kid, 'file': f.name, 'look': {
            'name': kid, 'feeling': 'fail', 'moments': ['fail'], 'sure': 0.9, 'words': '', 'out': '', **look}}})

    def test_only_what_is_allowed(self):
        self.put('a', words='setu kab banega', rough=True)
        self.put('b', words='Setu kab banega!')
        self.put('c', out='attacks_faith')
        self.put('d', out='child_harmed')
        self.put('g', child=True, sign=True)            # (27 Dec 2026: kept with a mark, he looks at the video himself)
        self.put('e', sure=0.2)
        self.put('f', **{'from': 'Mayasur Films'})
        save_json(self.dir / 'fun' / 'sources.json', SRC)
        n, why = funfetch.take(say=lambda s: None)
        rows = {r['id']: r for r in funlib.rows()}
        self.assertEqual((n, set(rows)), (3, {'a', 'f', 'g'}))
        self.assertEqual((rows['a']['tags'], rows['f']['strict']), (['rough'], 'mayasur films'))
        self.assertEqual(rows['g']['tags'], ['child', 'sign'])
        self.assertEqual(why, {'same': 1, 'attacks_faith': 1, 'child_harmed': 1, 'not sure what it is': 1})
        self.assertEqual(funfetch.take(say=lambda s: None), (0, {}))      # (each is decided once)

    def test_music_with_its_credit(self):
        funfetch.home().mkdir(parents=True, exist_ok=True)
        ff('-f', 'lavfi', '-i', 'aevalsrc=if(lt(t\\,1)\\,0\\,0.4*sin(2*PI*330*t)):s=48000:d=6', funfetch.home() / 'm.wav')
        funfetch.keep(m={'url': 'https://x.example/m', 'title': 'Veena', 'file': 'm.wav', 'mood': 'sad', 'credit': 'Veena, by Narad', 'licence': 'CC BY 4.0'})
        self.assertEqual(funfetch.take_music(say=lambda s: None), 1)
        r = funlib.rows()[0]
        self.assertEqual((r['kind'], r['feeling'], r['credit'], r['id']), ('music', 'sad', 'Veena, by Narad', 'veena'))
        self.assertAlmostEqual(r['in'], 0.95, delta=0.12)
        self.assertIn('1 pieces of music', funlib.count(funlib.rows()))

    def test_helpers_look_when_gemini_has_no_time(self):
        """--sheets and --read: pictures, title and the words heard for a helper; only its good answers come in, each to its own file."""
        funfetch.home().mkdir(parents=True, exist_ok=True)
        ff('-f', 'lavfi', '-i', 'color=red:s=320x180:r=10:d=2', funfetch.home() / 'a.mp4')
        ff('-f', 'lavfi', '-i', 'sine=f=300:d=1', funfetch.home() / 'b.mp3')
        funfetch.keep(a={'url': 'https://x.example/a', 'title': 'Lanka jal gayi', 'file': 'a.mp4'}, b={'url': 'https://x.example/b', 'title': 'Dhol', 'file': 'b.mp3'},
                      done={'url': 'https://x.example/c', 'title': 'Purana', 'file': 'a.mp4', 'look': {'name': 'Purana'}})
        with mock.patch.object(funfetch, 'said', lambda files: ['are lanka to jal gayi' if f.suffix == '.mp4' else '' for f in files]):
            packs = funfetch.sheets(say=lambda s: None)
        self.assertEqual([p.name for p in packs], ['packet-01.txt', 'packet-02.txt'])       # (clips and sounds never in one packet)
        first = packs[0].read_text(encoding='utf-8')
        self.assertIn('1. Lanka jal gayi | 2.0 s | words: are lanka to jal gayi', first)
        self.assertNotIn('Purana', first)
        self.assertTrue(packs[0].with_suffix('.jpg').exists())
        self.assertFalse(packs[1].with_suffix('.jpg').exists())
        save_json(packs[0].with_suffix('.json'), {'items': [{'n': 1, 'name': 'Lanka jal gayi', 'feeling': 'shock', 'moments': ['fail'], 'sure': 0.9}, {'n': 7, 'name': 'x', 'feeling': 'shock'}]})
        save_json(packs[1].with_suffix('.json'), {'items': [{'n': 1, 'name': 'Dhol', 'feeling': 'no such feeling'}]})
        self.assertEqual(funfetch.read_answers(say=lambda s: None), 1)
        self.assertEqual(funfetch.state()['a']['look']['by'], 'a helper')
        self.assertNotIn('look', funfetch.state()['b'])
        self.assertEqual(funfetch.read_answers(say=lambda s: None), 0)                      # (each answer is read once)

    def test_a_page_is_no_file(self):
        self.assertTrue(funfetch.is_media(b'ID3\x04....', '.mp3'))
        self.assertFalse(funfetch.is_media(b'<!DOCTYPE html>', '.mp4'))
        self.assertFalse(funfetch.is_media(b'MZ......', '.exe'))
        self.assertEqual(funfetch.known({'views': 150000}), 54)


if __name__ == '__main__':
    unittest.main()
