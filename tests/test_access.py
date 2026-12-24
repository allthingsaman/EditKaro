"""EK-020: a helper that may not save its answer stops at a permission question nobody sees. `python run.py access`."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from editkaro import access, common


def link(at, to):
    """A folder link: a Windows junction (what the move to another drive leaves), else a symbolic link."""
    if os.name == 'nt':
        import _winapi
        _winapi.CreateJunction(str(to), str(at))
    else:
        os.symlink(to, at)


class MayTheHelpersWrite(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = Path(d.name).resolve()
        self.root, self.other, self.home = self.base / 'EditKaro', self.base / 'drive-d', self.base / 'home'
        for p in (self.root / '.claude', self.root / 'styles', self.other / 'output', self.home / '.cache' / 'editkaro'):
            p.mkdir(parents=True)
        self.file = self.root / access.LOCAL
        p = mock.patch.multiple(common, ROOT=self.root, OUTPUT=self.root / 'output', CACHE=self.home / '.cache' / 'editkaro')
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch('editkaro.assets.library', lambda: common.CACHE / 'assets')
        p.start()
        self.addCleanup(p.stop)

    def missing(self):
        return access.missing(root=self.root, home=self.home)

    def test_a_rule_as_claude_code_writes_it(self):
        self.assertEqual(access.pattern(self.root / 'output'), '/output/**')
        with mock.patch.object(access, 'Path', side_effect=lambda p: p):
            from pathlib import PureWindowsPath as W, PurePosixPath as P
            with mock.patch.object(common, 'ROOT', W('C:/EditKaro')):
                self.assertEqual(access.pattern(W('D:/EditKaro/output')), '//d/EditKaro/output/**')
            with mock.patch.object(common, 'ROOT', P('/home/sita/EditKaro')):
                self.assertEqual(access.pattern(P('/mnt/big/output')), '//mnt/big/output/**')

    def test_the_move_to_another_drive_needs_both_places(self):
        """What stopped the helpers: output/ is a link; the link was allowed, the place behind it was not."""
        link(self.root / 'output', self.other / 'output')
        self.file.write_text(json.dumps({'permissions': {'allow': ['Read(/output/**)', 'Edit(/output/**)', 'Bash(git log:*)'],
                                                         'deny': ['Read(./secret/**)']}, 'model': 'opus'}), encoding='utf-8')
        need, dirs = self.missing()
        there = access.pattern(self.other / 'output')
        self.assertIn(f'Edit({there})', need)
        self.assertIn(f'Read({there})', need)
        self.assertNotIn('Edit(/output/**)', need)
        self.assertEqual(dirs, [str(self.other / 'output'), str(self.home / '.cache' / 'editkaro')])
        self.assertFalse([r for r in need if r.startswith('Edit') and '.cache' in r])          # the library is only read
        self.assertEqual(access.allow(need, dirs, self.root), self.file)
        cfg = json.loads(self.file.read_text(encoding='utf-8'))
        self.assertEqual((cfg['model'], cfg['permissions']['deny']), ('opus', ['Read(./secret/**)']))       # all else kept
        self.assertEqual(cfg['permissions']['allow'][:3], ['Read(/output/**)', 'Edit(/output/**)', 'Bash(git log:*)'])
        self.assertEqual(self.missing(), ([], []))                                              # and never twice

    def test_a_wider_rule_is_enough(self):
        link(self.root / 'output', self.other / 'output')
        wide = access.pattern(self.other)
        self.file.write_text(json.dumps({'permissions': {
            'allow': ['Read', 'Edit(/output/**)', 'Edit(/styles/**)', f'Edit({wide})'],
            'additionalDirectories': [str(self.base)]}}), encoding='utf-8')
        self.assertEqual(self.missing(), ([], []))

    def test_your_own_settings_count_but_not_their_folders_next_to_them(self):
        (self.root / 'output').mkdir()
        (self.home / '.claude').mkdir()
        (self.home / '.claude' / 'settings.json').write_text(json.dumps({'permissions': {
            'allow': ['Read', 'Edit(/output/**)', 'Edit(//nowhere/**)']}}), encoding='utf-8')
        self.assertEqual(self.missing()[0], ['Edit(/output/**)', 'Edit(/styles/**)'])           # (~/output is another folder)

    def test_a_file_with_a_mistake_in_it_is_left_alone(self):
        (self.root / 'output').mkdir()
        self.file.write_text('{"permissions": {"allow": ["Read(x)",]}}', encoding='utf-8')
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(access.Path, 'home', return_value=self.home):
            access.setup()
        self.assertIn('could not be read', out.getvalue())
        self.assertEqual(self.file.read_text(encoding='utf-8'), '{"permissions": {"allow": ["Read(x)",]}}')

    def test_the_command_says_which_folder_and_changes_nothing_without_allow(self):
        link(self.root / 'output', self.other / 'output')

        def run(*args):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), mock.patch('sys.argv', ['access', *args]), \
                    mock.patch.object(access.Path, 'home', return_value=self.home):
                return access.main(), out.getvalue()
        code, text = run()
        self.assertEqual(code, 1)
        self.assertIn(f'really {self.other / "output"}', text)
        self.assertFalse(self.file.exists())
        self.assertEqual(run('--allow')[0], 0)
        code, text = run()
        self.assertEqual((code, 'no permission question' in text), (0, True))


if __name__ == '__main__':
    unittest.main()
