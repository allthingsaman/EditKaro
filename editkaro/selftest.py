"""EditKaro's own tests.

    python run.py test           the fast tests (seconds: no speech model, no internet)
    python run.py test --full    also a tiny made-up video from start to end: ingest (without speech),
                                 takes, cut, render, export and qa (about a minute; needs ffmpeg)

Run them after changing the code. (The runner is copied from ClipKaro's clipper/selftest.py.)
"""
import argparse
import os
import sys
import unittest

from .common import ROOT


def switch_off():
    """What the tests never touch, however they are started (tests/__init__.py calls this too: a test run by hand, without
    `run.py test`, put its made-up video into the owner's findings; EK-020)."""
    os.environ.setdefault('EDITKARO_LOCAL_SETTINGS', 'off')     # 1.0.0: the tests never read your settings.local.json
    os.environ.setdefault('EDITKARO_PREFERENCES', 'off')        # 2.1.0: nor your CLAUDE.local.md (no such file = no block)
    os.environ.setdefault('EDITKARO_KEYS', 'off')               # 1.5.0: ... nor your keys (no free searches used up)
    os.environ.setdefault('EDITKARO_LIBRARY', 'off')            # 010: ... nor your B-roll library (a test opening it fails)
    os.environ.setdefault('EDITKARO_DOWNLOADS', 'one')          # 009: downloads one at a time (a test stubs the loop's call)
    os.environ.setdefault('EDITKARO_PACE', 'off')               # EK-017: no seconds between two (made-up) videos
    os.environ.setdefault('EDITKARO_MEANING', 'off')            # 010 phase 5: the meaning model never loaded unless asked
    os.environ.setdefault('EDITKARO_CARD', 'off')               # 2.1.2: the models on the processor (no card needed)
    os.environ.setdefault('EDITKARO_CHIPS', 'nvidia')           # EK-038: a made-up computer with one NVIDIA card, whatever is in this one
    os.environ.setdefault('EDITKARO_FRESH', 'off')              # EK-024: no search for newer footage (it goes online)
    os.environ.setdefault('EDITKARO_GAMECAM', 'off')            # EK-028: ingest never asks the picture model "is it a game?"
    os.environ.setdefault('EDITKARO_STYLE_KINDS', 'off')        # EK-037: ... nor your gaming card (a yes of yours changed a test's numbers)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--full', action='store_true', help='also run the tiny video from start to end')
    ap.add_argument('-k', default=None, help='only tests whose name contains this')
    a = ap.parse_args()
    switch_off()
    if a.full:
        os.environ['EDITKARO_FULL'] = '1'                       # 2.0.0: the slower checks too (a real graphic)
    loader = unittest.defaultTestLoader
    if a.k:
        loader.testNamePatterns = [f'*{a.k}*']
    suite = loader.discover(str(ROOT / 'tests'), pattern='test_editkaro.py', top_level_dir=str(ROOT))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_polish.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_studio.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_storyboard.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_finalcheck.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_footage.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_voice.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_handoff.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_windows.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_brand.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_textdraw.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_sounds.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_spelling.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_youtube.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_move.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_lessons.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_review.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_effects.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_researcher.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_reader.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_fumbles.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_critic.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_critic_hears.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_research.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_library.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_learning.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_lessons_to_helpers.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_search_steps.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_search_memory.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_uses_story.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_gestures.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_colours.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_graphics.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_sound_design.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_score.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_learn.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_viewlearn.py', top_level_dir=str(ROOT)))   # EK-035
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_refclip.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_first_storyboard.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_clipedges.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_links_first.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_actions.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_names_early.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_hook_graphics.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_hook_lines.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_card.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_card_photo.py', top_level_dir=str(ROOT)))   # EK-038
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_every_card.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_timing.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_teaser.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_preferences.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_more_sources.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_faster_edit.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_proof.py', top_level_dir=str(ROOT)))   # EK-025
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_capture.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_proofpages.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_downloads.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_fewer_downloads.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_refused.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_meaning.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_lowquality.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_librarytree.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_fresh.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_broll_check.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_takes.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_questions.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_access.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_arrange.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_shorten.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_stream.py', top_level_dir=str(ROOT)))   # EK-030
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_quicklook.py', top_level_dir=str(ROOT)))   # EK-034
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_morevideos.py', top_level_dir=str(ROOT)))   # EK-046
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_modes.py', top_level_dir=str(ROOT)))   # EK-048
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_old_python.py', top_level_dir=str(ROOT)))   # Python 3.10 and 3.11 can read every file
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_gameplay.py', top_level_dir=str(ROOT)))   # EK-051
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_opening.py', top_level_dir=str(ROOT)))   # EK-052
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_graphicscard.py', top_level_dir=str(ROOT)))   # EK-050
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_myvoice.py', top_level_dir=str(ROOT)))   # EK-047
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_quickwords.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_fun.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funlib.py', top_level_dir=str(ROOT)))   # EK-041
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funscene.py', top_level_dir=str(ROOT)))   # EK-041
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funfresh.py', top_level_dir=str(ROOT)))   # EK-041
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funstart.py', top_level_dir=str(ROOT)))   # EK-049
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funnow.py', top_level_dir=str(ROOT)))   # EK-045
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funjokes.py', top_level_dir=str(ROOT)))   # EK-045
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funscore.py', top_level_dir=str(ROOT)))   # EK-053
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funseen.py', top_level_dir=str(ROOT)))   # EK-052
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funtone.py', top_level_dir=str(ROOT)))   # EK-053
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funshelves.py', top_level_dir=str(ROOT)))   # EK-054
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funsame.py', top_level_dir=str(ROOT)))   # EK-054, second part
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funcare.py', top_level_dir=str(ROOT)))   # ... and the care of the shelves
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_gameheard.py', top_level_dir=str(ROOT)))   # EK-053
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_gamevoice.py', top_level_dir=str(ROOT)))   # EK-053
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_small_faults.py', top_level_dir=str(ROOT)))   # the faults of 31 Dec 2026
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_faults_jan.py', top_level_dir=str(ROOT)))   # the faults of 1 Jan 2027
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_way_back.py', top_level_dir=str(ROOT)))   # EK-052
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funmusic.py', top_level_dir=str(ROOT)))   # EK-045
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_funreplay.py', top_level_dir=str(ROOT)))   # EK-045
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_viewers.py', top_level_dir=str(ROOT)))   # SH-004
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_jokeproof.py', top_level_dir=str(ROOT)))   # EK-045
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_lookfirst.py', top_level_dir=str(ROOT)))   # EK-041
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_autopilot.py', top_level_dir=str(ROOT)))   # EK-042
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_watch.py', top_level_dir=str(ROOT)))   # EK-044
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_small_preview.py', top_level_dir=str(ROOT)))   # EK-041
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_style_kinds.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_face_moves.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_blur.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_outline.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_together.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_sample.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_gamecam.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_gaming_cut.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_gaming_views.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_alongside.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_in_parts.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_views.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_voice_only.py', top_level_dir=str(ROOT)))   # EK-032
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_oldsources.py', top_level_dir=str(ROOT)))   # EK-032
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_whenwhere.py', top_level_dir=str(ROOT)))   # EK-032
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_maps.py', top_level_dir=str(ROOT)))   # EK-032
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_unclear.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_docs.py', top_level_dir=str(ROOT)))
    if a.full:
        suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_end_to_end.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_textmotion.py', top_level_dir=str(ROOT)))
    suite.addTests(loader.discover(str(ROOT / 'tests'), pattern='test_jokes.py', top_level_dir=str(ROOT)))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == '__main__':
    main()
