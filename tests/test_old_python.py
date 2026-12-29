"""EditKaro runs on Python 3.10 to 3.14 (install.py). Python 3.10 and 3.11 can't read everything the newer ones can: inside the {...} of an f-string they
allow neither the f-string's own quotes, nor a backslash, nor a comment, nor (between single quotes) a new line. One such line and the whole file
doesn't start there. This looks through every .py file, on any Python.

    python run.py test -k OldPython
"""
import io
import subprocess
import sys
import tokenize
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEFT_OUT = {'.venv', 'output', '.git', 'node_modules', '__pycache__'}


def files():
    """Every .py file git knows (a copy without git: every .py file that is there)."""
    try:
        r = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-z', '*.py'], capture_output=True, text=True, encoding='utf-8')
        found = [ROOT / f for f in r.stdout.split('\0') if f] if r.returncode == 0 else []
    except OSError:
        found = []
    return [f for f in found if f.is_file()] or [f for f in ROOT.rglob('*.py') if not LEFT_OUT & {*f.relative_to(ROOT).parts}]


def new_only(text):
    """[(line, why)] of what Python 3.10 and 3.11 can't read in the f-strings of a file."""
    if sys.version_info < (3, 12):                          # (this Python says it itself)
        try:
            compile(text, 'x.py', 'exec')
            return []
        except SyntaxError as e:
            return [(e.lineno, e.msg)]
    out, around = [], []                                    # around: the quotes of the f-strings we are inside of, the outer one first
    for t in tokenize.generate_tokens(io.StringIO(text).readline):
        kind = tokenize.tok_name[t.type]
        if kind == 'FSTRING_END':
            around.pop()
        fields = around[:-1] if kind == 'FSTRING_MIDDLE' else around        # whose {...} this stands in (an f-string's own text is in none of its own)
        for q in fields:
            if q in t.string:
                out.append((t.start[0], f'the quotes {q} inside an f-string between {q}: {t.string[:50]}'))
            elif len(q) == 1 and kind in ('NL', 'NEWLINE'):
                out.append((t.start[0], 'a new line inside the {...} of an f-string'))
        if fields and '\\' in t.string:
            out.append((t.start[0], f'a backslash inside the {{...}} of an f-string: {t.string[:50]}'))
        if fields and kind == 'COMMENT':
            out.append((t.start[0], 'a comment inside the {...} of an f-string'))
        if kind == 'FSTRING_START':
            around.append(t.string.lstrip('rRfFbBuU'))
    return out


class OldPython(unittest.TestCase):
    def test_every_file_can_be_read_by_3_10_and_3_11(self):
        some = files()
        self.assertGreater(len(some), 50)
        bad = [f'{f.relative_to(ROOT).as_posix()}:{line}: {why}' for f in some for line, why in new_only(f.read_text(encoding='utf-8'))]
        self.assertEqual(bad, [], 'put it into a variable before the f-string:\n' + '\n'.join(bad))

    def test_it_finds_each_kind(self):
        for line in ("""f'go to {gate('Lanka')} now'""",                                 # the same quotes
                     '''f"{name}{' (he says: "' + said + '")' if said else ''}."''',     # ... inside a string with other quotes
                     """f"a {q(f'''\\"{s}\\"''' for s in a)} b\"""",                     # a backslash in an f-string inside an f-string
                     """f'way:{slug(f"{title} {year or ""}")}'""",                       # the same quotes, one f-string deeper
                     """f'<b title="{'Or' if x else 'And'} go">'""",
                     """f'{chr(10).join("a\\n" for _ in b)}'""",
                     """f'{a +\n b}'"""):
            self.assertTrue(new_only('x = ' + line + '\n'), line)

    def test_what_they_can_read_is_fine(self):
        for line in ("""f'go to {gate("Lanka")} now'""", '''f"{x['a']}\\n{y!r:>8}"''', """f'''{a["b"]} it's\n{c['d']}'''""", """f'{{no field}} {a:{w}}'""", "'a' f'{b}' 'c'",
                     """f'{x["a"]}' + 'b\\n'"""):
            self.assertEqual(new_only('x = ' + line + '\n'), [], line)


if __name__ == '__main__':
    unittest.main()
