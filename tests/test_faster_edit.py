"""Vision 009: a faster full edit. Idea 2: `export` and `qa` before the final storyboard (the skills say it); idea 3:
during an edit only that video's files change, EditKaro's own fixes wait in later.md (the skills say it); idea 6:
3 downloads at a time with a back-off; idea 4: the researchers' links checked at once; idea 1: redo only what changed.
Made-up Ramayan examples only; no internet, never the owner's library (EDITKARO_LIBRARY is off in tests)."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro.common import ROOT  # noqa: E402

SKILLS = ROOT / '.claude' / 'skills'


def skill(name):
    return (SKILLS / name / 'SKILL.md').read_text(encoding='utf-8')


class ExportAndQaBeforeTheFinalStoryboard(unittest.TestCase):
    """Idea 2: a problem export or qa finds is fixed before his yes, not after it."""

    def test_the_full_edit_runs_export_and_qa_before_the_final_storyboard(self):
        text = skill('full-edit')
        part = text.split('## 4.')[1].split('## Never')[0]
        export_at = part.index('python run.py export <project>')
        qa_at = part.index('qa <project>`')
        board_at = part.index('**The final storyboard:**')
        resolve_at = part.index('**Resolve:**')
        self.assertLess(export_at, board_at)
        self.assertLess(qa_at, board_at)
        self.assertLess(board_at, resolve_at)
        self.assertIn('A FAIL is fixed before the storyboard', part)

    def test_after_his_yes_qa_runs_again_only_when_his_answers_changed_the_edit(self):
        part = skill('full-edit').split('**Resolve:**')[1]
        self.assertIn('again only when his answers changed the edit', part)
        self.assertIn('straight to `resolve`', part)

    def test_the_storyboard_and_edit_video_skills_say_the_same(self):
        board = skill('storyboard')
        self.assertIn('`export` and `qa` ran before the page', board)
        self.assertRegex(board, r'`export` and `qa` \(and the caption check\) run just before this page')
        self.assertIn('run before the final storyboard', skill('edit-video'))


if __name__ == '__main__':
    unittest.main()
