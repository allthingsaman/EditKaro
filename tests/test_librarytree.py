"""EK-023: the library sorted like a tree (type, franchise, title, character), and EK-031: the titles code could not sort, read by a
helper. All made up: two Ramayan series, an anime, a game and a crossover; TMDB and Wikidata are stand-ins; your own library is
never opened."""
import datetime
import hashlib
import json
import sqlite3
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import library, libraryfirst as lfirst, librarytree as lt, lowquality, research, sorttitles as st  # noqa: E402
from tests import test_library as tl  # noqa: E402

KEY = 'made-up'
# what the made-up TMDB knows: (kind, id, title, year, extra)
FILMS = [
    ('tv', 1, 'Ramayan', 1987, {'collection': None, 'keywords': ['Ramayan World'], 'last': 1988, 'cast': [('Arun Govil', 'Ram')]}),
    ('movie', 2, 'Ramayan', 2026, {'collection': 'Ramayan Collection', 'keywords': ['Ramayan World'], 'cast': [('Aarav Mehra', 'Ram')]}),
    ('movie', 3, 'Mahabharat', 2013, {'collection': 'The Mahabharat Collection', 'cast': []}),
    ('movie', 4, 'Lanka and Kurukshetra', 2025, {'collection': 'The Mahabharat Collection', 'keywords': ['Ramayan World']}),
    ('tv', 5, 'Vanara Saga', 2024, {'keywords': ['anime', 'monkey']}),
    ('movie', 6, 'Twin Name', 2001, {'cast': [('Dara Singh', 'Bhim')]}),
    ('movie', 7, 'Twin Name', 2001, {'cast': [('Somebody Else', 'Bhim')]}),
    ('movie', 8, 'Race to Lanka', 2021, {'collection': 'Race Collection', 'cast': []}),
]
ENTITIES = {'Q1': {'label': 'Lanka Fighters', 'description': '2023 video game', 'year': '2023', 'P179': ['Q9']},
            'Q9': {'label': 'Ramayan World', 'description': 'media franchise'},
            'Q5': {'label': 'Vanara Saga', 'description': 'anime television series', 'year': '2024', 'P8345': ['Q9']}}


class Services:
    """TMDB and Wikidata, made up; `down` = the ones that do not answer."""

    def __init__(self):
        self.asked, self.down = [], set()

    def __call__(self, url, params, timeout=8):
        who = 'wikidata' if 'wikidata' in url else 'tmdb'
        self.asked.append((who, params.get('query') or params.get('search') or url.rsplit('/', 2)[-1]))
        if who in self.down:
            raise urllib.error.URLError('no answer')
        return self.wikidata(params) if who == 'wikidata' else self.tmdb(url, params)

    def tmdb(self, url, p):
        if '/search/' in url:
            kind = url.rsplit('/', 1)[1]
            if kind == 'collection':
                names = sorted({x.get('collection') for *_a, x in FILMS if x.get('collection')})
                return {'results': [{'id': k, 'name': n} for k, n in enumerate(names) if p['query'].lower() in n.lower()]}
            date, name = ('release_date', 'title') if kind == 'movie' else ('first_air_date', 'name')
            return {'results': [{'id': i, name: t, date: f'{y}-01-01', 'vote_count': 500} for k, i, t, y, _x in FILMS
                                if k == kind and p['query'].lower() in t.lower()]}
        kind, i = url.rsplit('/', 2)[1:]
        _k, _i, title, year, x = next(f for f in FILMS if f[0] == kind and str(f[1]) == i)
        words = [{'name': w} for w in x.get('keywords') or []]
        return {'title' if kind == 'movie' else 'name': title, 'genres': [], 'original_language': 'hi',
                'keywords': {'keywords' if kind == 'movie' else 'results': words}, 'external_ids': {'wikidata_id': f'Q{i}'},
                'belongs_to_collection': {'name': x['collection']} if x.get('collection') else None,
                **({'last_air_date': f"{x['last']}-01-01"} if x.get('last') else {}),
                **({'release_date': f'{year}-01-01'} if kind == 'movie' else {}),
                'credits': {'cast': [{'name': n, 'character': c} for n, c in x.get('cast') or []]}}

    def wikidata(self, p):
        if p['action'] == 'wbsearchentities':
            return {'search': [{'id': q, 'label': e['label'], 'description': e['description']} for q, e in ENTITIES.items()
                               if p['search'].lower() in e['label'].lower()]}

        if p['action'] == 'query':                    # (by TMDB's number: haswbstatement:P4947=77)
            return {'query': {'search': [{'title': q} for q, e in ENTITIES.items() if p['srsearch'].endswith('=' + e.get('tmdb', '?'))]}}

        def claim(v):
            return {'mainsnak': {'datavalue': {'value': v}}}
        out = {}
        for q in p['ids'].split('|'):
            e = ENTITIES.get(q) or {}
            out[q] = {'labels': {'mul' if e.get('mul') else 'en': {'value': e.get('label', '')}} if e else {}, 'descriptions': {
                'en': {'value': e.get('description', '')}} if e else {}, 'claims': {
                **({'P577': [claim({'time': f"+{e['year']}-01-01T00:00:00Z"})]} if e.get('year') else {}),
                **{k: [claim({'id': x}) for x in e[k]] for k in ('P179', 'P8345') if e.get(k)}}}
        return {'entities': out}


class TreeBase(tl.LibraryFirstBase):
    """The made-up library of the library-first tests, and one source of each branch."""

    def setUp(self):
        super().setUp()
        self.web = Services()
        self.franchises = self.root / 'franchises.txt'
        self.franchises.write_text('# notes\nRamayan World = RWU = ramayan world\nStar Yug = Star Yug saga\n', encoding='utf-8')
        for p in (mock.patch.object(lt, 'settings', lambda: self.cfg), mock.patch.object(lt, '_ask', self.web),
                  mock.patch.object(lt.time, 'sleep', lambda s: None), mock.patch.object(lt, 'FRANCHISES_FILE', self.franchises),
                  mock.patch('editkaro.assets.key_of', lambda name: KEY)):
            p.start()
            self.addCleanup(p.stop)
        self.source('yt:ram87', 'Ramayan (1987): Ram breaks the bow', [(0.0, 5.0, 'Ram', 'Ram lifts and breaks the great bow', 'action', 'wide'),
                                                                      (5.0, 10.0, 'Ram', 'Ram smiling at Sita', 'charming', 'close')])
        self.source('yt:ram26', 'Ramayan (2026) | Official Trailer', [(0.0, 5.0, 'Ram', 'Ram lifts and breaks the great bow, sparks', 'action', 'wide'),
                                                                     (5.0, 10.0, 'Ram', 'Ram smiling, his bow on his back', 'charming', 'close')])
        self.source('yt:game', 'Lanka Fighters gameplay: Hanuman leaps over the ocean', [
            (0.0, 6.0, 'Hanuman', 'Hanuman leaps over the ocean', 'action', 'wide'), (6.0, 12.0, 'Hanuman', 'Hanuman smiling warmly at Ram', 'charming', 'close')])
        self.source('yt:anime', 'Vanara Saga (2024) Hanuman scene', [(0.0, 6.0, 'Hanuman', 'Hanuman leaps over the ocean', 'action', 'wide')])
        self.source('yt:arjun13', 'Mahabharat (2013) Arjun and the fish', [(0.0, 6.0, 'Arjun', 'Arjun smiling with his bow', 'charming', 'close')])
        self.source('yt:arjunrace', 'Race to Lanka (2021) Arjun drives', [(0.0, 6.0, 'Arjun', 'Arjun smiling with his helmet', 'charming', 'close')])
        self.source('yt:cross', 'Lanka and Kurukshetra (2025) | Official Clip', [(0.0, 6.0, 'Arjun, Hanuman', 'Arjun smiling at Hanuman', 'charming', 'close')])
        self.source('yt:nolabel', 'the best bow scene ever', [(0.0, 5.0, 'Ram', 'Ram lifts and breaks the great bow in front of the king', 'action', 'wide')])

    def plan(self, *items):
        (self.pdir / 'plan.json').write_text(json.dumps({'items': list(items)}), encoding='utf-8')
        return items[0]

    ALL = (tl._item('P1', 1, 'scene', who='Ram (Arun Govil)', what='Ram lifts and breaks the great bow'),
           tl._item('P2', 2, 'scene', who='Ram (Aarav Mehra)', what='Ram lifts and breaks the great bow', film=('Ramayan', 2026)),
           tl._item('P3', 3, 'vibe', who='Hanuman (Dara Singh)', what='Hanuman smiling warmly'),
           tl._item('P4', 4, 'vibe', who='Arjun', what='Arjun smiling', film=('Mahabharat', 2013)),
           tl._item('P5', 5, 'vibe', who='Arjun', what='Arjun smiling', film=('Race to Lanka', 2021)),
           {**tl._item('P6', 6, 'vibe', who='Hanuman', what='Hanuman leaps over the ocean', film=('Lanka Fighters', 2023)),
            'subject': {'type': 'referenced_film', 'title': 'Lanka Fighters', 'year': 2023, 'who': 'Hanuman', 'medium': 'game'}},
           tl._item('P7', 7, 'vibe', who='Hanuman', what='Hanuman leaps', film=('Vanara Saga', 2024)),
           tl._item('P8', 8, 'vibe', who='Arjun', what='Arjun smiling at Hanuman', film=('Lanka and Kurukshetra', 2025)))

    def sorted_(self):
        """The plan's people kept, and the library sorted (as his first `library --tree`)."""
        self.plan(*self.ALL)
        lfirst.record_subjects(self.pdir, ask=False)
        return self.say(lt.sort)

    def rows(self, sql, *a):
        with library.connect() as con:
            return con.execute(sql, a).fetchall()

    def branch(self, aid):
        with library.connect() as con:
            tree = lt.Tree(con)
            b = tree.branch(aid)
            return b and tuple(sorted(tree.names[x] for x in part) for part in b)

    def everything(self, *skip):
        with library.connect() as con:
            return {n: con.execute(f'SELECT * FROM "{n}"').fetchall() for n in lt.counts(con) if n not in skip}

    def rank(self, item, n=3, taken=None):
        snap = lfirst.Snapshot('new-video', self.pdir)
        g = {'names': [x for x in __import__('editkaro.broll', fromlist=['x']).who_of(item) if x],
             'films': [(item['subject'].get('title'), item['subject'].get('year'))]}
        names, films = snap.names_for(g)
        return snap, snap.rank(item, names, films, True, taken, n=n, rivals=snap.rivals(g))[0]


class WhereATitleBelongs(TreeBase):
    def test_a_shared_world_comes_first_and_the_collection_is_a_level_under_it(self):
        ans = lt.branch_of('Ramayan', 2026)
        self.assertEqual(ans['type'], 'type:movies')
        self.assertEqual([(f['name'], f['level']) for f in ans['franchises']], [('Ramayan World', 'universe'), ('Ramayan', 'collection')])

    def test_a_crossover_belongs_to_both_franchises(self):
        self.assertEqual({f['name'] for f in lt.branch_of('Lanka and Kurukshetra', 2025)['franchises']}, {'Ramayan World', 'The Mahabharat'})

    def test_an_anime_is_known_by_its_keyword_and_wikidata_names_its_franchise(self):
        ans = lt.branch_of('Vanara Saga', 2024)
        self.assertEqual((ans['type'], [f['name'] for f in ans['franchises']]), ('type:anime', ['Ramayan World']))

    def test_a_game_is_asked_of_wikidata_alone(self):
        ans = lt.branch_of('Lanka Fighters', 2023, 'type:games')
        self.assertEqual((ans['type'], [f['name'] for f in ans['franchises']]), ('type:games', ['Ramayan World']))
        self.assertEqual({who for who, _ in self.web.asked}, {'wikidata'})

    def test_two_films_of_one_name_are_never_guessed_but_his_actor_decides(self):
        self.assertIn('2 films', lt.branch_of('Twin Name', 2001)['why'])
        self.assertEqual(lt.branch_of('Twin Name', 2001, people=('Dara Singh',))['id'], 'movie/6')
        self.assertNotIn('type', lt.branch_of('Nobody Made This', 2020))

    def test_a_name_without_a_year_that_is_a_whole_franchise_is_the_franchise(self):
        ans = lt.branch_of('Race')
        self.assertEqual((ans['id'].split('/')[0], ans['franchises'][0]['name'], ans['year']), ('collection', 'Race', None))

    def test_a_year_inside_a_shows_run_counts(self):
        self.assertEqual(lt.branch_of('Ramayan', 1988)['id'], 'tv/1')

    def test_unreachable_is_never_kept_as_not_found(self):
        self.web.down = {'tmdb', 'wikidata'}
        with self.assertRaises(lt.Unreachable):
            lt.branch_of('Ramayan', 1987)
        self.web.down = {'wikidata'}
        self.assertTrue(lt.branch_of('Vanara Saga', 2024)['half'])             # its type is known, its franchise asked again
        self.web.down = set()
        with mock.patch('editkaro.assets.key_of', lambda name: ''):              # no TMDB key: Wikidata alone
            self.assertEqual(lt.branch_of('Vanara Saga', 2024)['from'], 'wikidata')

    def test_one_name_for_one_franchise(self):
        for name in ('RWU', 'Ramayan World', 'the Ramayan World franchise', 'Ramayan World (film series)'):
            self.assertEqual(lt.franchise_id(name), 'franchise:ramayan-world', name)
        self.assertEqual(lt.franchise_id('The Mahabharat Collection'), lt.franchise_id('Mahabharat'))
        self.assertEqual(lt.universe_of('parallel universe'), None)
        self.assertEqual(lt.universe_of('vanara cinematic universe (vcu)'), 'Vanara Cinematic Universe')
        self.assertEqual([f['name'] for f in lt.franchises_named('Bow One: A Star Yug Story')], ['Star Yug'])

    def test_a_tmdb_answer_older_than_its_terms_is_asked_again_and_not_used(self):
        self.sorted_()
        old = (datetime.date.today() - datetime.timedelta(days=lt._days_old('2000-01-01'))).isoformat()
        with library.connect(write=True) as con:
            for sid, note in con.execute("SELECT id, note FROM subjects WHERE note LIKE '%tmdb%'").fetchall():
                con.execute('UPDATE subjects SET note = ? WHERE id = ?', (json.dumps({**json.loads(note), 'asked': old}), sid))
        with library.connect() as con:
            tree = lt.Tree(con)
            self.assertFalse(tree.part_of['film:mahabharat-2013'])
            self.assertIn('film:mahabharat-2013', {a[0] for a in lt.to_ask(con, tree)})
        self.web.down = {'tmdb', 'wikidata'}                                    # nobody answers: the old answer is forgotten
        self.say(lt.sort)
        self.assertEqual(self.rows("SELECT id FROM subjects WHERE kind = 'film' AND note LIKE '%tmdb%'"), [])
        self.assertEqual(self.branch('yt:arjun13'), (['Mahabharat (2013)'], [], []))
        self.web.down = set()
        self.say(lt.sort)
        self.assertEqual(self.branch('yt:arjun13'), (['Mahabharat (2013)'], ['The Mahabharat'], ['Movies and shows']))


class TheSorting(TreeBase):
    def test_the_tree_and_what_has_no_branch(self):
        _s, text = self.sorted_()
        self.assertEqual(self.branch('yt:ram87')[0], ['Ramayan (1987)'])
        self.assertEqual(self.branch('yt:ram26'), (['Ramayan (2026)'], ['Ramayan', 'Ramayan World'], ['Movies and shows']))
        self.assertEqual(self.branch('yt:game'), (['Lanka Fighters (2023)'], ['Ramayan World'], ['Games']))
        self.assertEqual(self.branch('yt:anime')[2], ['Anime'])
        self.assertEqual(self.branch('yt:cross')[1], ['Ramayan World', 'The Mahabharat'])              # a crossover: in both
        self.assertIsNone(self.branch('yt:nolabel'))
        for words in ('Movies and shows', 'Anime', 'Games', 'Ramayan World', 'Not sorted yet', 'the best bow scene ever', 'Thin branches',
                      'also in', 'nothing lost', 'library-backups'):
            self.assertIn(words, text)

    def test_nothing_is_lost_and_there_is_a_copy_from_before(self):
        self.plan(*self.ALL)
        lfirst.record_subjects(self.pdir, ask=False)
        library.remember('yt:leap', {'used': [{'project': 'ramayan-review', 'item': 'P1', 'date': '2026-12-01'}]})
        labels = ('subjects', 'subject_links', 'source_subjects', 'meta')
        before, old_links = self.everything(*labels), self.rows('SELECT a, how, b FROM subject_links')
        self.say(lt.sort)
        self.assertEqual(self.everything(*labels), before)
        self.assertLessEqual(set(old_links), set(self.rows('SELECT a, how, b FROM subject_links')))
        copies = list((library.db_path().parent / 'library-backups').glob('before-tree-*.db'))
        self.assertEqual(len(copies), 1)
        con = sqlite3.connect(str(copies[0]))
        got = [con.execute(q).fetchone()[0] for q in ("SELECT COUNT(*) FROM source_subjects WHERE by = 'tree'", 'SELECT COUNT(*) FROM moments')]
        con.close()
        self.assertEqual(got, [0, len(before['moments'])])

    def test_sorting_twice_changes_nothing_and_asks_nothing(self):
        self.sorted_()
        was, asked = self.everything(), len(self.web.asked)
        _s, text = self.say(lt.sort)
        self.assertIn('nothing new to sort', text)
        self.assertEqual((self.everything(), len(self.web.asked)), (was, asked))

    def test_the_dry_run_writes_nothing(self):
        self.plan(*self.ALL)
        lfirst.record_subjects(self.pdir, ask=False)
        db = library.db_path()
        con = sqlite3.connect(str(db))
        con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        con.close()
        was = hashlib.sha256(db.read_bytes()).hexdigest()
        s, text = self.say(lt.sort, dry=True)
        self.assertGreaterEqual(len(s.add_labels), 7)
        self.assertIn('would sort', text)
        self.assertIn('nothing was written', text)
        self.assertEqual(hashlib.sha256(db.read_bytes()).hexdigest(), was)
        self.assertFalse(list((db.parent / 'library-backups').glob('before-tree-*')) if (db.parent / 'library-backups').is_dir() else [])

    def test_a_count_that_differs_puts_everything_back(self):
        self.plan(*self.ALL)
        lfirst.record_subjects(self.pdir, ask=False)
        write = lt.Sorting.write
        for harm in ("DELETE FROM moments WHERE source = 'yt:leap'", "UPDATE sources SET title = 'x' WHERE id = 'yt:leap'",
                     "DELETE FROM subject_links WHERE by = 'plan'"):
            was = self.everything('meta')

            def bad(s, con):
                write(s, con)
                con.execute(harm)
            with mock.patch.object(lt.Sorting, 'write', bad), self.assertRaises(lt.SortError):
                self.say(lt.sort)
            self.assertEqual(self.everything('meta'), was, harm)

    def test_no_whole_copy_no_change(self):
        self.plan(*self.ALL)
        was = self.everything('meta')
        with mock.patch.object(lt, 'backup_before', lambda tag='x': None), self.assertRaises(lt.SortError):
            self.say(lt.sort)
        self.assertEqual(self.everything('meta'), was)

    def test_undo_takes_the_labels_off_and_keeps_his_own(self):
        self.plan(*self.ALL)
        lfirst.record_subjects(self.pdir, ask=False)
        was = self.everything('meta')
        self.say(lt.sort)
        _x, text = self.say(lt.undo)
        self.assertIn('undone', text)
        self.assertEqual(self.everything('meta'), was)
        self.say(lt.sort)
        self.say(lt.put, 'yt:nolabel', 'Ramayan (1987)')
        self.say(lt.undo)
        self.assertEqual(self.rows("SELECT source, subject, by FROM source_subjects"), [('yt:nolabel', 'film:ramayan-1987', 'you')])

    def test_without_internet_what_is_known_is_sorted_and_the_rest_waits(self):
        self.web.down = {'tmdb', 'wikidata'}
        _s, text = self.sorted_()
        self.assertIn('could not be asked now', text)
        self.assertEqual(self.branch('yt:ram87'), (['Ramayan (1987)'], [], []))            # the plan's own title: its name and year
        self.web.down = set()
        self.say(lt.sort)
        self.assertEqual(self.branch('yt:ram87')[1], ['Ramayan World'])

    def test_his_correction_always_wins(self):
        self.sorted_()
        self.assertTrue(self.say(lt.put, 'yt:game', 'anime')[0])
        self.assertTrue(self.say(lt.put, 'Ramayan (2026)', 'My Own Yug franchise + movies')[0])
        self.assertTrue(self.say(lt.put, 'the best bow scene ever', 'Ramayan (1987) + Mahabharat (2013)')[0])
        self.say(lt.sort)
        self.say(lt.sort, again=True)
        lfirst.record_subjects(self.pdir)
        self.assertEqual(self.branch('yt:game'), ([], [], ['Anime']))
        self.assertEqual(self.branch('yt:ram26')[1], ['My Own Yug'])
        self.assertEqual(self.branch('yt:nolabel')[0], ['Mahabharat (2013)', 'Ramayan (1987)'])
        self.say(lt.put, 'yt:game', 'auto')
        self.say(lt.sort)
        self.assertEqual(self.branch('yt:game')[0], ['Lanka Fighters (2023)'])
        self.say(lt.put, 'yt:game', 'none')
        self.assertIsNone(self.branch('yt:game'))
        with library.connect(write=True) as con:
            con.execute("INSERT INTO subjects (id, kind, name, aliases, made) VALUES ('film:vanara-saga-2001', 'film', 'Vanara Saga (2001)', '[]', 'x')")
        for name, where in (('yt:nothing', 'games'), ('yt:game', 'Vanara Saga'), ('yt:game', 'A Name Nobody Knows'), ('Ramayan (2026)', 'Mahabharat (2013)')):
            done, text = self.say(lt.put, name, where)
            self.assertFalse(done, name)
            self.assertIn('->', text)

    def test_the_command(self):
        self.plan(*self.ALL)
        for argv, words in ((['--tree', '--dry'], 'nothing was written'), (['--tree'], 'nothing lost'), (['--put', 'yt:nolabel', 'Ramayan (1987)'], 'by hand'),
                            (['--tree', '--undo'], 'undone'), ([], 'sorted by franchise')):
            with mock.patch('sys.argv', ['library'] + argv):
                self.assertIn(words, self.say(library.main)[1], argv)


class WhatATitleSurelyNames(TreeBase):
    def names(self, title):
        with library.connect() as con:
            tree = lt.Tree(con)
            return {tree.names[x] for x in lt.Namer(tree).labels_of('yt:x', title)}

    def test_only_what_is_sure(self):
        self.sorted_()
        for title, want in {
                'Ramayan (1987) Hanuman scene': {'Ramayan (1987)'}, 'RAMAYAN 2026 teaser reaction': {'Ramayan (2026)'},
                'Ramayan full movie': set(),                                    # two of this name, no year
                'Mahabharat | Official Trailer': {'Mahabharat (2013)'}, 'Arjun in the Mahabharat war story': set(),        # a plain word
                'Mahabharat 2 | Official Trailer': set(), 'Mahabharat: The Return | Official Clip': set(),                  # a longer name
                'New Mahabharat | Official Clip': set(), 'Mahabharat (1988) Arjun scene': set(),                            # another one
                'Mahabharat (2013) LEGO parody': set(), 'Lanka and Kurukshetra best scenes': {'Lanka and Kurukshetra (2025)'},
                'GIF on GIPHY: Vanara Saga 2024 dance GIF (by Mahabharat 2013 fan)': {'Vanara Saga (2024)'},
                'GIF on GIPHY: Mahabharat GIF (by a fan)': set(),               # a GIF's words are tags: "Soldier GIF" is any soldier
                'Lanka Fighters gameplay part 3': {'Lanka Fighters (2023)'}, 'every RWU fight ranked': {'Ramayan World'},
                'the ramayan world we live in, a documentary film': {'Ramayan World'}, 'my trip to Lanka': set()}.items():
            self.assertEqual(self.names(title), want, title)

    def test_a_possessive_is_no_plural_and_the_belongs_to_the_name(self):
        with library.connect(write=True) as con:
            for sid, name in (('film:the-vanars-2023', 'The Vanars (2023)'),):
                con.execute("INSERT INTO subjects (id, kind, name, aliases, made) VALUES (?, 'film', ?, '[]', '2026-12-25')", (sid, name))
        self.assertEqual(self.names("Vanar's Army | Official Trailer"), set())
        self.assertEqual(self.names('Vanars | Official Trailer'), set())
        self.assertEqual(self.names('The Vanars | Official Trailer'), {'The Vanars (2023)'})
        self.assertEqual(self.names("The Vanar's | Official Trailer"), set())


class ThePlacesBranchFirst(TreeBase):
    def test_its_own_title_first_then_wider_when_it_has_nothing_good(self):
        self.sorted_()
        it = self.ALL[1]                                                       # Ram's bow in the film of 2026
        snap, top = self.rank(it)
        self.assertEqual(top[0]['asset'], 'yt:ram26')
        self.assertTrue(lfirst.good(it, top[0]))
        self.assertNotIn('yt:ram87', [c['asset'] for c in top])                 # the older Ram, played by somebody else: never here
        self.assertIn('yt:nolabel', [c['asset'] for c in top])                  # not sorted yet: always looked at
        sage = tl._item('P9', 9, 'vibe', who='Hanuman (Dara Singh)', what='Hanuman smiling warmly', film=('Mahabharat', 2013))
        self.plan(*self.ALL, sage)
        snap, top = self.rank(sage)                                            # no Hanuman in that film: everything, as before
        self.assertIn('yt:leap', [c['asset'] for c in top])
        self.assertIn('yt:cross', [c['asset'] for c in top])

    def test_the_wider_branches_only_fill_up_what_is_left(self):
        self.sorted_()
        it = self.ALL[3]                                                       # Arjun of the film of 2013
        snap = lfirst.Snapshot('new-video', self.pdir)
        far = {a: snap.branch_of(it, a)[0] for a in ('yt:arjun13', 'yt:cross', 'yt:arjunrace', 'yt:nolabel')}
        self.assertEqual(far, {'yt:arjun13': 0, 'yt:cross': 1, 'yt:arjunrace': 2, 'yt:nolabel': None})
        _snap, top = self.rank(it)
        self.assertEqual([c['asset'] for c in top], ['yt:arjun13', 'yt:cross', 'yt:arjunrace'])

    def test_the_same_first_name_in_two_franchises(self):
        self.sorted_()
        for it, own, other in ((self.ALL[3], 'yt:arjun13', 'yt:arjunrace'), (self.ALL[4], 'yt:arjunrace', 'yt:arjun13')):
            snap, top = self.rank(it)
            self.assertEqual(top[0]['asset'], own)
            far = next((c for c in top if c['asset'] == other), None)
            self.assertTrue(far and 'ANOTHER FRANCHISE' in far['note'])
            self.assertFalse(lfirst.good(it, far))                              # and it never covers the place

    def test_a_crossover_is_near_both(self):
        self.sorted_()
        snap = lfirst.Snapshot('new-video', self.pdir)
        self.assertEqual([snap.branch_of(self.ALL[k], 'yt:cross')[0] for k in (0, 3, 4)], [1, 1, 2])

    def test_a_film_never_gets_the_games_clip_but_a_place_without_a_title_gets_all(self):
        self.sorted_()
        film, game = self.ALL[2], self.ALL[5]
        for it, never in ((film, ('yt:game', 'yt:anime')), (game, ('yt:leap', 'yt:anime')), (self.ALL[6], ('yt:game', 'yt:leap'))):
            _snap, top = self.rank(it, n=20)
            self.assertFalse(set(never) & {c['asset'] for c in top} - ({'yt:leap'} if it is not game else set()), it['id'])
        free = {**tl._item('P9', 9, 'scene', who='Hanuman', what='Hanuman leaps over the ocean'),
                'subject': {'type': 'person', 'who': 'Hanuman'}}
        self.plan(*self.ALL, free)
        _snap, top = self.rank(free, n=20)
        self.assertLessEqual({'yt:game', 'yt:anime', 'yt:leap'}, {c['asset'] for c in top})

    def test_a_moment_that_names_his_own_actor_is_never_another_version(self):
        self.sorted_()
        snap = lfirst.Snapshot('new-video', self.pdir)
        it = self.ALL[1]
        self.assertIn('Arun Govil', snap.other_version(it, 'yt:ram87', 'Ram'))
        self.assertEqual(snap.other_version(it, 'yt:ram87', 'Ram (Aarav Mehra)'), '')

    def test_a_low_quality_one_does_not_stop_the_search(self):
        self.sorted_()
        it = self.ALL[1]
        snap = lfirst.Snapshot('new-video', self.pdir)
        snap.low['yt:ram26'] = 'filmed in a cinema hall'
        names, films = ['Ram', 'Aarav Mehra'], ['Ramayan']
        top, _gone = snap.rank(it, names, films, True, None)
        self.assertEqual(top[-1]['asset'], 'yt:ram26')
        self.assertTrue(top[-1]['low'])

    def test_a_missing_label_hides_nothing_and_off_is_as_before(self):
        self.plan(*self.ALL)
        lfirst.record_subjects(self.pdir, ask=False)

        def tops():
            return [[(c['asset'], c['a'], c['total']) for c in self.rank(it, n=20)[1]] for it in self.ALL]
        self.cfg['library_tree'] = False
        before = tops()
        self.cfg['library_tree'] = True
        self.assertEqual(tops(), before)                                        # (nothing sorted yet)
        self.say(lt.sort)
        self.assertNotEqual(tops(), before)
        self.cfg['library_tree'] = False
        self.assertEqual(tops(), before)

    def test_the_map_ranking_offers_another_franchise_last(self):
        self.sorted_()
        snap, it = lfirst.Snapshot('new-video', self.pdir), self.ALL[3]
        pool = [{'asset': a, 'title': snap.sources[a]['title'], 'video': 'v', 'library': True} for a in ('yt:arjunrace', 'yt:arjun13')]
        got = research.map_candidates({**it, 'look_for': ['helmet']}, pool, ['Arjun'], True, None, 5, lfirst.adjuster(snap, ['Arjun'], ['Mahabharat']))
        self.assertEqual([c['asset'] for c in got], ['yt:arjun13', 'yt:arjunrace'])
        self.assertIn('ANOTHER FRANCHISE', got[1]['mapped'])


class DuringAnEdit(TreeBase):
    def test_a_plan_says_the_franchise_the_game_and_the_version(self):
        self.plan({**self.ALL[0], 'subject': {**self.ALL[0]['subject'], 'franchise': 'RWU + Star Yug saga'}}, self.ALL[5])
        subs, links = lfirst.plan_subjects(self.pdir)
        self.assertLessEqual({('film:ramayan-1987', 'part_of', 'franchise:ramayan-world'), ('film:ramayan-1987', 'part_of', 'franchise:star-yug'),
                              ('film:lanka-fighters-2023', 'is_a', 'type:games'), ('version:ram--arun-govil', 'version_of', 'character:ram'),
                              ('version:ram--arun-govil', 'in', 'film:ramayan-1987')}, links)
        self.assertEqual(subs['version:ram--arun-govil'][1], 'Ram (Arun Govil)')

    def test_versions_of_one_character(self):
        self.sorted_()
        with library.connect() as con:
            versions = lt.Tree(con).versions
        self.assertEqual({k: v['titles'] for k, v in versions['character:ram'].items()},
                         {'version:ram--arun-govil': {'film:ramayan-1987'}, 'version:ram--aarav-mehra': {'film:ramayan-2026'}})
        snap = lfirst.Snapshot('new-video', self.pdir)
        self.assertFalse([x for x in snap.names_for({'names': ['Ram'], 'films': []})[0] if '(' in x])      # (a version is no name)

    def test_new_sources_are_sorted_by_themselves_after_the_first_tree(self):
        self.plan(*self.ALL)
        lfirst.record_subjects(self.pdir)
        self.assertIsNone(self.branch('yt:ram87'))                              # a library from before: only when he runs --tree
        self.say(lt.sort)
        self.source('yt:new', 'Ramayan (1987): Ram in the forest', [(0.0, 5.0, 'Ram', 'Ram walks in the forest', 'calm', 'wide')])
        self.assertEqual(lt.keep_up(), 1)
        self.assertEqual(self.branch('yt:new')[0], ['Ramayan (1987)'])
        self.say(lt.undo)
        self.assertEqual(lt.keep_up(), 0)

    def test_a_new_library_is_sorted_from_its_first_video(self):
        with library.connect(write=True) as con:
            for t in ('moments', 'uses', 'sources'):
                con.execute(f'DELETE FROM {t}')
        self.plan(*self.ALL)
        lfirst.record_subjects(self.pdir)
        self.source('yt:new', 'Mahabharat (2013) Arjun and the fish', [(0.0, 5.0, 'Arjun', 'Arjun aims', 'action', 'wide')])
        lt.keep_up()
        self.assertEqual(self.branch('yt:new')[1], ['The Mahabharat'])

    def test_no_internet_or_a_fault_never_stops_the_edit(self):
        self.sorted_()
        self.web.down = {'tmdb', 'wikidata'}
        self.plan(tl._item('P1', 1, 'vibe', who='Bhim', what='Bhim smiling', film=('Twin Name', 2001)))
        self.assertGreater(lfirst.record_subjects(self.pdir), 0)
        with mock.patch.object(lt, 'Sorting', side_effect=ValueError('made up')):
            _n, text = self.say(lt.keep_up)
        self.assertIn('the edit goes on', text)

    def test_offline_is_noticed_after_a_few_titles(self):
        self.web.down = {'tmdb', 'wikidata'}
        with mock.patch.object(lt, 'AT_ONCE', 1):
            got, missed = lt.look_up([(None, f'Title {k}', 2020, None, (), 0) for k in range(20)])
        self.assertEqual((got, len(missed)), ({}, 20))
        self.assertEqual(len({q for _w, q in self.web.asked}), lt.OFFLINE_AFTER)

    def test_off_sorts_nothing(self):
        self.sorted_()
        self.cfg['library_tree'] = False
        self.source('yt:new', 'Ramayan (1987): Ram in the forest', [(0.0, 5.0, 'Ram', 'Ram walks', 'calm', 'wide')])
        self.assertEqual(lt.keep_up(), 0)
        self.assertIsNone(lfirst.Snapshot('new-video', self.pdir).tree)


class TheThinBranches(TreeBase):
    def test_who_needs_more_or_better_clips(self):
        self.plan(*self.ALL, tl._item('P9', 9, 'vibe', who='Vibhishan', what='Vibhishan smiling'))
        lfirst.record_subjects(self.pdir, ask=False)
        with library.connect(write=True) as con:
            con.execute("UPDATE sources SET official = 1 WHERE id IN ('yt:ram26', 'yt:arjun13')")
            con.execute("INSERT INTO uses (source, project, item, date, data) VALUES ('yt:laugh', 'old-review', 'P1', '2026-12-01', '{}')")
            con.execute("UPDATE sources SET low = ? WHERE id = 'yt:laugh'", (json.dumps({'low': True, 'why': 'filmed in a cinema hall', 'by': 'you'}),))
        self.say(lt.sort)
        with library.connect() as con:
            weak = {x['name']: x['why'] for x in lt.thin(con)}
        self.assertEqual(weak['Vibhishan'], ['no clip yet'])
        self.assertEqual(weak['Ram (Arun Govil)'], ['no official clip'])        # each version of a character on its own
        self.assertNotIn('Ram (Aarav Mehra)', weak)
        self.assertNotIn('Dara Singh', weak)                                    # (an actor is looked at as his character)


class AnOlderLibrary(TreeBase):
    def test_it_is_copied_before_its_tables_change_and_keeps_every_row(self):
        with library.connect(write=True) as con:
            con.execute("INSERT INTO subjects (id, kind, name, aliases, made) VALUES ('person:x', 'person', 'X', '[]', '2026-12-01')")
            con.execute("INSERT INTO source_subjects (source, subject) VALUES ('yt:leap', 'person:x')")
            for table, cols in library.LABEL_COLUMNS:
                for c in cols:
                    con.execute(f'ALTER TABLE {table} DROP COLUMN {c}')
            con.execute('PRAGMA user_version = 9')
        with mock.patch.object(library, 'is_main', lambda: True), mock.patch.object(library, '_guard', lambda path: None):
            self.assertEqual(self.rows('SELECT source, subject, by, why FROM source_subjects'), [('yt:leap', 'person:x', None, None)])
            copy = library.db_path().parent / 'library-backups' / f'before-schema-{library.SCHEMA}.db'
            self.assertTrue(copy.exists())
        con = sqlite3.connect(str(copy))
        version, cols = con.execute('PRAGMA user_version').fetchone()[0], {r[1] for r in con.execute('PRAGMA table_info(source_subjects)')}
        con.close()
        self.assertEqual(version, 9)
        self.assertNotIn('by', cols)


class TitlesReadByAHelper(TreeBase):
    """EK-031: the clips code could not sort: packets, answers checked, shelves, the last choice, undone."""

    def setUp(self):
        super().setUp()
        self.d = self.root / 'library-sort'
        p = mock.patch.object(st, 'folder', lambda: self.d)
        p.start()
        self.addCleanup(p.stop)
        self.sorted_()
        self.source('yt:lastfight', 'the last fight, episode 78', [(0.0, 5.0, 'Ram, no one', 'Ram draws his bow at the ten-headed king', 'action', 'wide')])
        self.source('yt:dub', 'Hanuman but we did the voices', [])
        self.source('yt:react', 'Grandma sees the bow break for the first time', [])
        self.source('yt:interview', 'Dara Singh at the wrestling hall', [])
        self.source('yt:pack', 'Bhim scenes for edits', [])
        self.source('yt:reactsorted', 'Our reaction to Ramayan (1987)', [])
        library.remember('giphy:a1', {'source': 'giphy', 'title': 'GIF on GIPHY: bow GIF by Somebody (by Somebody)', 'author': 'Somebody'})
        library.remember('tmdb:8:poster:x.jpg', {'source': 'tmdb', 'title': 'Race to Lanka (poster)'})
        self.say(lt.sort)
        self.unsorted = {'yt:nolabel', 'yt:lastfight', 'yt:dub', 'yt:react', 'yt:interview', 'yt:pack', 'giphy:a1'}

    def numbers(self):
        """The packets made -> {source: its number}."""
        self.assertEqual(self.say(st.packets)[0], 1)
        return {v: int(k) for k, v in json.loads((self.d / 'packets.json').read_text(encoding='utf-8'))['items'].items()}

    def answer(self, shelves=(), none=(), not_sure=None, kinds=None, who=None):
        """An answer by source ids; what it does not name is not sure."""
        n = self.numbers()
        named = {a for *_x, ids in shelves for a in ids} | set(none)
        x = {'version': 1, 'none': [n[a] for a in none], 'kinds': {k: [n[a] for a in v] for k, v in (kinds or {}).items()},
             'not_sure': [i for a, i in n.items() if a not in named and a != 'yt:reactsorted'] if not_sure is None else not_sure,
             'shelves': [{'title': t, 'year': y, 'type': ty, 'franchise': f, 'clips': [n[a] for a in ids]} for t, y, ty, f, ids in shelves],
             'who': {str(n[a]): v for a, v in (who or {}).items()}}
        (self.d / 'packet-01.json').write_text(json.dumps(x), encoding='utf-8')
        return n

    GOOD = {'shelves': [('Ramayan', 1987, 'movies', 'Ramayan World', ['yt:lastfight', 'yt:dub', 'yt:react']), (None, None, 'movies', 'RWU', ['yt:nolabel'])],
            'none': ['yt:interview'], 'kinds': {'fan dub': ['yt:dub'], 'reaction': ['yt:react', 'yt:reactsorted'], 'scene pack': ['yt:pack']},
            'who': {'yt:lastfight': ['Ravan (Arvind Trivedi)']}}

    def test_a_packet_holds_what_nobody_could_sort_and_what_is_known_of_it(self):
        n = self.numbers()
        self.assertEqual(set(n), self.unsorted | {'yt:reactsorted'})                   # (a TMDB picture is sorted by its number)
        text = (self.d / 'packet-01.txt').read_text(encoding='utf-8')
        self.assertIn(f"{n['yt:lastfight']} | YouTube | the last fight, episode 78 | who: Ram | what: Ram draws his bow", text)
        self.assertIn(f"{n['giphy:a1']} | GIF | bow GIF by Somebody", text)
        for words in ('Ramayan (1987)', 'Ramayan World', 'Arjun', 'WRITE ', 'ON A SHELF ALREADY'):
            self.assertIn(words, text)
        self.assertLess(text.index('the last fight'), text.index('ON A SHELF ALREADY'))
        self.assertLess(text.index('ON A SHELF ALREADY'), text.index('Our reaction to Ramayan'))
        self.assertEqual(self.branch('tmdb:8:poster:x.jpg')[0], ['Race to Lanka (2021)'])

    def test_a_tmdb_picture_is_of_the_film_with_its_number_not_of_its_words(self):
        library.remember('tmdb:4:poster:y.jpg', {'source': 'tmdb', 'title': 'Mahabharat (poster)'})        # number 4 is another film
        library.remember('tmdb:6:poster:z.jpg', {'source': 'tmdb', 'title': 'Twin Name (poster)'})
        self.say(lt.sort)
        self.assertEqual(self.branch('tmdb:4:poster:y.jpg')[0], ['Lanka and Kurukshetra (2025)'])
        self.assertEqual(self.branch('tmdb:6:poster:z.jpg')[0], ['Twin Name (2001)'])
        self.web.down = {'tmdb'}                                                       # no key: Wikidata keeps the number too
        with mock.patch.dict(ENTITIES, {'Q77': {'label': 'Setu', 'mul': True, 'description': '1999 film', 'year': '1999', 'tmdb': '77'}}):
            library.remember('tmdb:77:poster:s.jpg', {'source': 'tmdb', 'title': 'Setu Bandhan (poster)'})
            self.say(lt.sort)
        self.assertEqual(self.branch('tmdb:77:poster:s.jpg')[0], ['Setu (1999)'])

    def test_a_title_that_came_in_this_way_never_moves_other_clips(self):
        """"Setu" is a plain word: another clip called so stays where it is, unless its year stands there or a plan names the film."""
        self.source('yt:bridge', 'Setu | Official Clip', [])
        self.source('yt:bridge99', 'Setu (1999) | Official Clip', [])
        with mock.patch('tests.test_librarytree.FILMS', FILMS + [('movie', 77, 'Setu', 1999, {'cast': []})]):
            library.remember('tmdb:77:poster:s.jpg', {'source': 'tmdb', 'title': 'Setu (poster)'})
            self.say(lt.sort)
            self.assertEqual(self.branch('tmdb:77:poster:s.jpg')[0], ['Setu (1999)'])
            self.assertIsNone(self.branch('yt:bridge'))
            self.assertEqual(self.branch('yt:bridge99')[0], ['Setu (1999)'])
            self.plan(*self.ALL, tl._item('P9', 9, 'vibe', who='Hanuman', what='Hanuman builds a bridge', film=('Setu', 1999)))
            lfirst.record_subjects(self.pdir)
        self.assertEqual(self.branch('yt:bridge')[0], ['Setu (1999)'])

    def test_a_plan_s_title_without_a_year_keeps_its_clips(self):
        """A plan says only "Race" (all of its films); then "Race (2008)" comes in by a reading: the clips of "Race" stay."""
        self.plan(*self.ALL, tl._item('P9', 9, 'vibe', who='Arjun', what='Arjun smiling', film=('Race', None)))
        lfirst.record_subjects(self.pdir)
        self.source('yt:chariot', 'The chariot | Race | Official Clip', [])
        self.say(lt.sort)
        self.assertEqual(self.branch('yt:chariot')[0], ['Race'])
        with mock.patch('tests.test_librarytree.FILMS', FILMS + [('movie', 9, 'Race', 2008, {'collection': 'Race Collection', 'cast': []})]):
            self.answer([('Race', 2008, 'movies', None, ['yt:lastfight'])])
            self.say(st.take)
        self.assertEqual(self.branch('yt:lastfight')[0], ['Race (2008)'])
        self.assertEqual(self.branch('yt:chariot')[0], ['Race'])

    def test_sure_answers_go_on_their_shelves_and_unsure_ones_stay(self):
        self.answer(**self.GOOD)
        skip = ('subjects', 'subject_links', 'source_subjects', 'meta', 'title_reads', 'sources')
        was, titles = self.everything(*skip), self.rows('SELECT id, title, official, data FROM sources')
        (r, whole), text = self.say(st.take)
        self.assertTrue(whole)
        self.assertIn('nothing lost', text)
        self.assertEqual(self.branch('yt:lastfight'), (['Ramayan (1987)'], ['Ramayan World'], ['Movies and shows']))
        self.assertEqual(self.branch('yt:nolabel')[:2], ([], ['Ramayan World']))
        self.assertIsNone(self.branch('yt:pack'))                                     # not sure: not sorted, and always looked at
        self.assertIsNone(self.branch('yt:interview'))
        self.assertEqual(self.rows("SELECT subject, by FROM source_subjects WHERE source = 'yt:interview'"), [(lt.NONE, 'read')])
        self.assertEqual((self.everything(*skip), self.rows('SELECT id, title, official, data FROM sources')), (was, titles))
        self.assertTrue(list((library.db_path().parent / 'library-backups').glob('before-titles-*.db')))
        self.assertTrue(list(self.d.glob('taken-*/packet-01.json')))
        _s, text = self.say(lt.sort)
        for words in ('Of no film, anime or game', 'the last choice', '1 fan dub(s)'):
            self.assertIn(words, text)

    def test_fan_dubs_and_reactions_are_the_last_choice_and_a_mark_by_hand_stays(self):
        self.say(lowquality.mark, 'yt:react', low=False)
        self.answer(**self.GOOD)
        self.say(st.take)
        with library.connect() as con:
            low = lowquality.grades(con)
        self.assertIn('yt:dub', low)
        self.assertIn('yt:reactsorted', low)                                          # (on its shelf already: only its kind was read)
        self.assertNotIn('yt:react', low)                                             # he said it is not low
        self.assertNotIn('yt:pack', low)
        self.assertTrue(self.snap().is_low('yt:dub'))

    def test_who_was_read_finds_the_video_by_that_name(self):
        self.answer(**self.GOOD)
        self.say(st.take)
        self.assertIn('Ravan (Arvind Trivedi)', next(v['title'] for v in self.snap().videos if v['id'] == 'yt:lastfight'))

    def test_a_second_time_changes_nothing_and_reads_nothing_again(self):
        self.answer(**self.GOOD)
        self.say(st.take)
        was, asked = self.everything(), len(self.web.asked)
        _r, text = self.say(st.take, next(self.d.glob('taken-*')))
        self.assertIn('nothing new', text)
        self.assertEqual((self.everything(), len(self.web.asked)), (was, asked))
        self.assertEqual(self.say(st.packets)[0], 0)                                  # each clip once, the unsure ones too
        self.say(lt.sort)
        self.assertEqual(self.branch('yt:lastfight')[0], ['Ramayan (1987)'])           # the tree's own sorting leaves them
        self.source('yt:new', 'the jump, once more', [])
        self.assertEqual({k for k in self.numbers()}, {'yt:new'})

    def test_a_title_nobody_knows_and_two_films_of_one_name_stay_unsorted(self):
        self.answer(shelves=[('The Film That Never Was', 1999, 'movies', None, ['yt:lastfight']), ('Twin Name', 2001, 'movies', None, ['yt:pack']),
                             (None, None, 'movies', 'A Series Nobody Knows', ['yt:react']), ('Lanka Fighters', 2023, 'movies', None, ['yt:dub'])])
        _r, text = self.say(st.take)
        for aid in ('yt:lastfight', 'yt:pack', 'yt:react', 'yt:dub'):                  # (the last: read as a film, known as a game)
            self.assertIsNone(self.branch(aid), aid)
        self.assertIn('The Film That Never Was', text)
        self.assertFalse(self.rows("SELECT 1 FROM subjects WHERE name LIKE '%Never Was%'"))
        self.assertEqual(self.say(st.packets)[0], 0)

    def test_the_actor_tells_two_films_of_one_name_apart(self):
        self.answer(shelves=[('Twin Name', 2001, 'movies', None, ['yt:pack'])], who={'yt:pack': ['Bhim (Dara Singh)']})
        self.say(st.take)
        self.assertEqual(self.branch('yt:pack')[0], ['Twin Name (2001)'])

    def test_a_new_title_and_a_game_get_their_shelf(self):
        self.answer(shelves=[('Vanara Saga', 2024, 'anime', None, ['yt:pack']), (None, None, 'games', None, ['yt:react'])])
        self.say(st.take)
        self.assertEqual(self.branch('yt:pack'), (['Vanara Saga (2024)'], ['Ramayan World'], ['Anime']))
        self.assertEqual(self.branch('yt:react'), ([], [], ['Games']))

    def test_without_an_answer_from_the_services_the_clip_waits_and_is_not_read_twice(self):
        self.answer(shelves=[('Setu', 1999, 'movies', 'Ramayan World', ['yt:pack'])])
        self.web.down = {'tmdb', 'wikidata'}
        _r, text = self.say(st.take)
        self.assertIn('wait', text)
        self.assertIsNone(self.branch('yt:pack'))
        self.assertEqual(self.say(st.packets)[0], 0)
        self.web.down = set()
        with mock.patch('tests.test_librarytree.FILMS', FILMS + [('movie', 77, 'Setu', 1999, {'cast': []})]):
            self.say(st.take)
        self.assertEqual(self.branch('yt:pack')[:2], (['Setu (1999)'], ['Ramayan World']))     # its franchise: from the reading

    def test_undo_brings_everything_back(self):
        was = self.everything('meta')
        self.answer(shelves=[*self.GOOD['shelves'], ('Vanara Saga', 2024, 'anime', None, ['yt:pack'])], kinds=self.GOOD['kinds'])
        self.say(st.take)
        self.assertNotEqual(self.everything('meta', 'title_reads'), was)
        n, text = self.say(st.undo)
        self.assertEqual(n, 8)
        self.assertEqual(self.everything('meta', 'title_reads'), {k: v for k, v in was.items() if k != 'title_reads'})
        self.assertIn('--from', text)
        self.say(st.take, next(self.d.glob('taken-*')))                                # the answers are still good
        self.assertEqual(self.branch('yt:lastfight')[0], ['Ramayan (1987)'])
        self.say(lt.undo)                                                              # the whole tree off: the reading too
        self.assertEqual(self.rows('SELECT * FROM source_subjects'), [])
        self.assertEqual(self.rows('SELECT id FROM sources WHERE low IS NOT NULL'), [])

    def test_what_he_put_by_hand_always_wins(self):
        self.answer(**self.GOOD)
        self.say(lt.put, 'yt:lastfight', 'games')
        self.say(st.take)
        self.assertEqual(self.branch('yt:lastfight'), ([], [], ['Games']))
        self.say(lt.put, 'yt:nolabel', 'Ramayan (2026)')                               # over what was read
        self.assertEqual(self.branch('yt:nolabel')[0], ['Ramayan (2026)'])
        self.say(st.undo)
        self.assertEqual(self.branch('yt:nolabel')[0], ['Ramayan (2026)'])
        self.say(lt.put, 'yt:interview', 'games')
        self.say(lt.put, 'yt:interview', 'auto')
        self.assertIn('yt:interview', self.numbers())                                  # (forgotten: it may be read again)

    def test_a_wrong_answer_file_is_not_taken_and_says_why(self):
        n = self.answer(not_sure=[99])
        (r, whole), text = self.say(st.take)
        self.assertEqual((r, whole), (None, False))
        for words in ('NOT TAKEN', '99 not in this packet', 'have no answer'):
            self.assertIn(words, text)
        for bad, words in (({'shelves': [{'title': 'Ramayan', 'type': 'movies', 'clips': [1]}]}, 'needs its year'),
                           ({'shelves': [{'title': 'Ramayan', 'year': 1987, 'clips': [1]}]}, '"type"'),
                           ({'none': ['1-x']}, 'no number'), ({'none': [1], 'not_sure': [1]}, 'under "none" and "not_sure"'),
                           ({'kinds': {'vlog': [1]}}, 'is no kind')):
            (self.d / 'packet-01.json').write_text(json.dumps(bad), encoding='utf-8')
            self.assertIn(words, self.say(st.take)[1])
        (self.d / 'packet-01.json').write_text('{"version": 1,', encoding='utf-8')
        self.assertIn('not readable', self.say(st.take)[1])
        self.assertEqual(self.rows("SELECT 1 FROM source_subjects WHERE by = 'read'"), [])
        self.assertTrue((self.d / 'packet-01.txt').exists())
        self.assertEqual(len(n), len(self.unsorted) + 1)

    def test_anything_else_that_changes_puts_everything_back(self):
        write = st.Reading.write
        for harm in ("DELETE FROM moments WHERE source = 'yt:leap'", "UPDATE sources SET title = 'x' WHERE id = 'yt:leap'",
                     "UPDATE sources SET low = '{\"low\": true, \"by\": \"you\"}' WHERE id = 'yt:leap'", "DELETE FROM subject_links WHERE by = 'plan'"):
            self.answer(**self.GOOD)
            was = self.everything('meta')

            def bad(r, con):
                write(r, con)
                con.execute(harm)
            with mock.patch.object(st.Reading, 'write', bad), self.assertRaises(lt.SortError):
                self.say(st.take)
            now = self.everything('meta')
            self.assertEqual({k: v for k, v in now.items() if v or k in was}, was, harm)
            (self.d / 'packet-01.json').unlink()

    def test_the_command_and_a_dry_run(self):
        def run(*argv):
            with mock.patch('sys.argv', ['library', '--sort-titles', *argv]):
                return self.say(library.main)[1]
        self.assertIn('nobody read their titles yet', run('--dry'))
        self.assertFalse(self.d.exists())
        self.answer(**self.GOOD)
        was = self.everything()
        self.assertIn('nothing was written', run('--take', '--dry'))
        self.assertEqual(self.everything(), was)
        self.assertIn('not taken yet', run())                                          # answers wait: no new packets over them
        self.assertIn('read and sorted', run('--take'))
        self.assertIn('is taken off again', run('--undo'))
        self.assertIn('nothing to take off', run('--undo'))
        (self.d / 'packets.json').unlink(missing_ok=True)
        with self.assertRaises(SystemExit), mock.patch('sys.argv', ['library', '--sort-titles', '--take']):
            self.say(library.main)


if __name__ == '__main__':
    unittest.main()
