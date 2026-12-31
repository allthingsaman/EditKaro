"""2.0.0 (step 9): the docs keep up with the code, and the test video stays a fair test. Every setting is explained in
docs/usage.md, every command is in run.py's help and in docs/usage.md, every test file runs with `python run.py test`,
every skill and helper says what it is, and nothing a fresh window reads (skills, helpers, the playbook, the code)
names the test video."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro.common import DEFAULT_SETTINGS, ROOT  # noqa: E402

ALIASES = {'colors'}            # the other spelling of colours: one command


def commands():
    src = (ROOT / 'run.py').read_text(encoding='utf-8')
    return [c for c in re.findall(r"^    '([a-z-]+)': 'editkaro\.", src, re.M) if c not in ALIASES], src


class TheDocs(unittest.TestCase):
    def test_every_setting_is_explained(self):
        usage = (ROOT / 'docs' / 'usage.md').read_text(encoding='utf-8')
        rows = set()                                   # the first cell of each table row (a row may hold several keys)
        for line in usage.splitlines():
            if line.startswith('| `'):
                rows |= set(re.findall(r'`([a-z0-9_]+)`', line.split('|')[1]))
        missing = [k for k in DEFAULT_SETTINGS if k not in rows]
        self.assertEqual(missing, [], 'settings without a row in docs/usage.md, "settings.json"')

    def test_the_shared_settings_file_has_only_known_keys(self):
        import json
        shared = json.loads((ROOT / 'settings.json').read_text(encoding='utf-8'))
        self.assertEqual([k for k in shared if k not in DEFAULT_SETTINGS], [])

    def test_every_command_is_in_the_help_and_the_usage(self):
        cmds, src = commands()
        usage = (ROOT / 'docs' / 'usage.md').read_text(encoding='utf-8')
        helptext = src.split('COMMANDS')[0]
        self.assertEqual([c for c in cmds if f'python run.py {c}' not in helptext], [], "missing from run.py's help")
        self.assertEqual([c for c in cmds if f'run.py {c}' not in usage], [], 'missing from docs/usage.md')

    def pages(self):
        """Every page somebody reads: the guides, the skills, the helpers (what was once is told in the changelog and the research)."""
        some = [*ROOT.glob('docs/*.md'), *ROOT.glob('docs/knowledge/*.md'), *ROOT.glob('*.md'), *ROOT.glob('.claude/skills/*/*.md'), *ROOT.glob('.claude/skills/*/references/*.md'), *ROOT.glob('.claude/agents/*.md')]
        return [(p.relative_to(ROOT).as_posix(), p.parent, p.read_text(encoding='utf-8').splitlines()) for p in some if p.name not in ('CHANGELOG.md', 'CLAUDE.local.md', 'research.md')]

    def test_no_page_names_a_command_or_a_switch_that_is_not_there(self):
        """1 Jan 2027: a guide that says something the program doesn't know sends him into an error."""
        cmds = {*commands()[0], *ALIASES}
        code = '\n'.join(p.read_text(encoding='utf-8') for p in [*ROOT.glob('editkaro/*.py'), ROOT / 'run.py', ROOT / 'install.py'])
        there = set(re.findall(r"'(--[a-z][a-z0-9-]*)'", code)) | {'--' + r for r in ('background', 'accent', 'accent2', 'text')}      # (colours.py makes these from its roles)
        bad = []
        for name, _, lines in self.pages():
            for n, line in enumerate(lines, 1):
                for m in re.finditer(r'python3? run\.py ([a-z][a-z-]*)([^`|]*)', line):
                    if 'ClipKaro' in line or 'PostKaro' in line or m[1] == 'fetch':       # (their own commands)
                        continue
                    bad += [f'{name}:{n}: the command {m[1]}'] if m[1] not in cmds else []
                    bad += [f'{name}:{n}: {m[1]} {f}' for f in re.findall(r'(?<![\w-])(--[a-z][a-z0-9-]*)', m[2].split('  ')[0]) if f not in there]
        self.assertEqual(bad, [])

    def test_every_link_between_the_pages_leads_somewhere(self):
        bad = []
        for name, folder, lines in self.pages():
            for n, line in enumerate(lines, 1):
                for u in re.findall(r'\]\(([^)#\s]+)(?:#[^)]*)?\)', line):
                    if not re.match(r'[a-z]+:', u) and not (folder / u).exists():
                        bad.append(f'{name}:{n}: {u}')
        self.assertEqual(bad, [])

    def test_the_guide_gives_the_defaults_the_program_has(self):
        import json
        usage = (ROOT / 'docs' / 'usage.md').read_text(encoding='utf-8')
        bad = []
        for key, said in re.findall(r'^\| `([a-z0-9_]+)` \| `([^`]*)` \|', usage, re.M):
            if key in DEFAULT_SETTINGS:
                have = json.dumps(DEFAULT_SETTINGS[key], ensure_ascii=False)
                if said.strip() not in (have, have.strip('"')):
                    bad.append(f'{key}: the guide says {said}, the program has {have}')
        self.assertEqual(bad, [])

    def test_every_test_file_runs(self):
        selftest = (ROOT / 'editkaro' / 'selftest.py').read_text(encoding='utf-8')
        files = sorted(p.name for p in (ROOT / 'tests').glob('test_*.py'))
        self.assertEqual([f for f in files if f"pattern='{f}'" not in selftest], [],
                         'test files `python run.py test` never runs (add them to editkaro/selftest.py)')

    def test_every_skill_and_helper_says_what_it_is(self):
        files = list((ROOT / '.claude' / 'skills').glob('*/SKILL.md')) + list((ROOT / '.claude' / 'agents').glob('*.md'))
        self.assertTrue(files)
        for f in files:
            head = f.read_text(encoding='utf-8').split('---')
            self.assertGreaterEqual(len(head), 3, f'{f.name}: no front matter')
            self.assertRegex(head[1], r'(?m)^name: \S', f'{f}: no name')
            self.assertRegex(head[1], r'(?m)^description: \S', f'{f}: no description')

    def test_the_test_video_stays_a_fair_test(self):
        """A fresh window edits the test video again and is compared with the owner's own edit (docs/test.md): what it
        reads to do the edit must not hold that video's answers (1.6.1 made the examples neutral)."""
        places = [ROOT / '.claude', ROOT / 'data', ROOT / 'editkaro', ROOT / 'assets' / 'graphics', ROOT / 'vision']
        found = []
        for base in places:
            for f in base.rglob('*'):
                if 'worktrees' in f.parts:              # (.claude/worktrees: whole copies of this folder while helpers build)
                    continue
                if f.is_file() and f.suffix in ('.md', '.py', '.json', '.txt', '.lua', '.html', '.js'):
                    if re.search(r'doom', f.read_text(encoding='utf-8', errors='replace'), re.I):
                        found.append(str(f.relative_to(ROOT)))
        self.assertEqual(found, [])

    def test_tasks_live_in_vishwakarma_hq(self):
        """Since 2026-12-18 the tasks and specs live in Vishwakarma-HQ (its check.py checks them there). vision/ keeps
        only the page that points there, so no new task starts here by mistake."""
        vision = ROOT / 'vision'
        self.assertEqual(sorted(p.name for p in vision.iterdir()), ['README.md'], 'vision/ holds only its pointer page')
        page = (vision / 'README.md').read_text(encoding='utf-8')
        self.assertIn('Vishwakarma-HQ', page)
        self.assertIn('EK-001 to EK-014', page)
        rule = (ROOT / 'CLAUDE.md').read_text(encoding='utf-8')
        self.assertIn('../Vishwakarma-HQ/EditKaro/tasks/pending/', rule)


if __name__ == '__main__':
    unittest.main()
