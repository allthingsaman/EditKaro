"""EditKaro's single entry point. Always runs inside the project's .venv (made by install.py).
(Copied from ClipKaro's run.py and adapted: same launcher, EditKaro's commands.)

    python run.py ingest "<file>" ["<file 2>" ...] [--name NAME]   start a project: files in recording order
    python run.py ingest "<voice.wav>" --name NAME   only a voice, no camera: every second gets a picture (a documentary; EK-032)
    python run.py ingest "<link>" --from 1:02:00 --to 1:07:00       only that piece of a long stream or video (EK-028)
    python run.py stream "<link or file>" --to 10-15   the best parts of a whole live stream as one video: a list first (EK-030;
                                               --open, --approve, --undo; a channel's link --list: all its streams, EK-034)
    python run.py pair "<camera>" "<screen>"   two recordings at once: a tutorial or a podcast, lined up by their sound (EK-029; --same)
    python run.py pair "<camera 1>" "<camera 2>" --with "<screen 1>" "<screen 2>"   ... when one comes in several files (EK-036)
    python run.py views <project>              two recordings: which one is seen when, what is blurred (--beat 4 guest, --leave E2; EK-029)
    python run.py fun [project]                a gaming video's memes, jokes and sounds, and the shelf they come from (EK-040)
    python run.py gamecam <project>            a gaming video: is it a game, where your webcam is (--box, --normal; EK-028)
    python run.py autopilot <project>          no questions: what EditKaro decided for you, and why (EK-042; --on, --off, --check, --report)
    python run.py mode [project] [basic|standard|advanced]   how much work goes into a video (EK-048; alone: the three modes, switch by switch)
    python run.py watch <project>              the finished video on a page, a button for every place to look at, and your feedback box (EK-044; --open)
    python run.py sample                       no recording ready? the sample that comes with EditKaro (EK-026; --check, --pictures)
    python run.py transcribe <project>         words with times + sound events (ingest runs it)
    python run.py takes <project>              find the retakes, restarts, fumbles, cues and dead air
    python run.py takes <project> --by-meaning the thoughts said again in other words, after the reading (EK-019)
       (Claude reads takes.txt and writes cut.json, as the edit-video skill says)
    python run.py cut <project> --check        check cut.json: prints problems, cuts nothing
    python run.py cut <project>                build timeline.json and review.md
    python run.py read <project>               a full edit: pictures of you line by line, for the reader (1.3.0; --check)
    python run.py gestures <project>           your face and hands: what code saw you do (1.6.0; read runs it)
    python run.py brief <project> --check      the plan you approve before a full edit (1.3.0; --approve)
    python run.py questions <project>          the questions asked about this video, each once, with your answers (EK-019)
    python run.py refclip <project> <link> --from 0:45 --to 1:20 --notes "..."   a moment to copy from (2.0.0)
    python run.py style <niche> --add <channel>   the style card: how your favourite channels edit (Phase 2)
    python run.py broll <project> --plan       B-roll: the films and people you talk about (Phase 3; the broll skill)
    python run.py proof <project>              the facts you state and the pages that prove them (EK-025; --link "Beat 7" "<link>")
    python run.py map <project>                maps for a documentary: old borders by year, places, routes, each with its source
                                               (EK-032; --find "Ottoman", --get: its files, once)
    python run.py capture "<link or path>" --quote "<words>"   a real page as a moving clip, the line highlighted (EK-025)
    python run.py library                      the B-roll library: what it holds, the space, what is missing (010; --to-json)
    python run.py login ["<file>"]             your YouTube login file: is a login in it, put a new one in its place (EK-017)
    python run.py access                       may Claude's helpers save their answers without a permission question (EK-020)
    python run.py polish <project>             zooms, text, sounds, music, moving graphics (Phase 4; the polish skill)
    python run.py critic <project>             a full edit: a fresh critic checks pictures of the edit before you (1.4.0)
    python run.py storyboard <project> --check   a still of every beat, to approve before Resolve (0.7.0)
    python run.py studio <project>             the review studio: approve, swap, remove (Phase 5)
    python run.py look <project>               contact sheets of the footage (0.9.0)
    python run.py voice <project>              a noisy recording's voice cleaned (export and qa do it by themselves)
    python run.py gamevoice <project>          a gaming video: the game's own voices loud enough to be understood (--check, --undo; EK-053)
    python run.py myvoice "<recording>"        your own voice, once: 11 lines you read (docs/your-voice.md; --sample, --forget; EK-047)
    python run.py say <lines.json>             written lines spoken in your voice, or by the ready voice Jahnavi (EK-047)
    python run.py blur <project>               the background behind you blurred, you sharp (only after your yes: --offer first;
                                               --model today|better: which outline model does this video)
    python run.py export <project>             the DaVinci Resolve files (+ edit copies on Linux)
    python run.py resolve <project>            open DaVinci Resolve with the edit in the EditKaro button (0.11.0)
    python run.py render <project>             save the video: clean.mp4 (+ preview.mp4), only when you ask
    python run.py final <project>              your export from Resolve -> the video you upload (0.12.0; --look)
    python run.py learn <project>              what you changed in Resolve, as rules to offer (2.0.0; --test, --add)
    python run.py viewers <project>            what your viewers did: where they went back, where they left (SH-004; needs PostKaro)
    python run.py cleanup <project>            what a clean-up would delete and keep (--keep-edit / --all --yes)
    python run.py post <project>               the texts and the hand-off to PostKaro (0.13.0; --check, --teaser)
    python run.py keep <project> 4,12          bring back removals #4 and #12 (then cut, render, export)
    python run.py remove <project> 31.2-33.0   remove a stretch by hand (recording seconds)
    python run.py move <project> L104-L118 --after L25   play lines somewhere else (a part recorded again later; 1.1.0)
    python run.py arrange <project>            "Story order": the video by topic, only when you ask (EK-021; --approve, --undo)
    python run.py shorten <project> --to 10    "Make it 10 minutes", only when you ask: what could go, for your yes (EK-027; --undo)
    python run.py qa <project>                 automatic checks of the result
    python run.py together <project>           the checks before the final storyboard, side by side (EK-016)
    python run.py find <project> "exact phrase"    word-accurate time of a phrase
    python run.py fixword <project> "wrong" "right"   fix a misheard word everywhere
    python run.py unclear <project>            the words that were hard to hear: a short list for you, on a page with play buttons (EK-033; --open)
    python run.py captions <project>           the caption check: every caption line as viewers read it (1.0.0)
    python run.py captions <project> --names   the names and numbers with their times, right after takes (2.1.0)
    python run.py brand [<project> [<name>]]   your brands; the brand (logo, outro, fonts) of a video (1.0.0)
    python run.py colours [<project>]          your brand colours; --suggest from your logo or room, --pick (2.0.0)
    python run.py graphics --setup|--check     the moving graphics' engine; --list, --sample <kind> (2.0.0)
    python run.py sounds [starter]             the sound effects by mood; the free starter set (1.0.0)
    python run.py gpu [model]                  what runs on the graphics card, what doesn't and why (+ a speech test on it;
                                               --try: the small models tried on it now)
    python run.py timing <project>             where the time of an edit went, step by step (--all: every run)
    python run.py test [--full]                EditKaro's own tests (fast; --full: a tiny video start to end)

Run `python run.py <command> -h` for the options of each step. Defaults live in settings.json (yours, private: settings.local.json).
On macOS and Linux, type python3 if python isn't found.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = ROOT / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')

COMMANDS = {
    'ingest': 'editkaro.ingest',
    'gamecam': 'editkaro.gamecam',  # EK-028
    'fun': 'editkaro.fun',  # EK-040: memes, stickers, jokes and stops of a gaming video, and their shelf
    'stream': 'editkaro.stream',  # EK-030
    'autopilot': 'editkaro.autopilot',  # EK-042
    'mode': 'editkaro.modes',           # EK-048
    'watch': 'editkaro.watchpage',  # EK-044
    'viewers': 'editkaro.viewers',  # SH-004
    'pair': 'editkaro.alongside',  # EK-029
    'views': 'editkaro.twoviews',
    'transcribe': 'editkaro.transcribe',
    'takes': 'editkaro.takes',
    'cut': 'editkaro.cut',
    'render': 'editkaro.render',
    'export': 'editkaro.export',
    'resolve': 'editkaro.handoff',
    'final': 'editkaro.final',
    'cleanup': 'editkaro.cleanup',
    'learn': 'editkaro.learn',  # 2.0.0
    'post': 'editkaro.post',
    'keep': 'editkaro.edits',
    'remove': 'editkaro.edits',
    'qa': 'editkaro.qa',
    'find': 'editkaro.find',
    'fixword': 'editkaro.fixword',
    'move': 'editkaro.move',
    'arrange': 'editkaro.arrange',  # EK-021
    'shorten': 'editkaro.shorten',  # EK-027
    'sample': 'editkaro.sample',  # EK-026
    'gpu': 'editkaro.gpu',
    'together': 'editkaro.together',  # EK-016
    'timing': 'editkaro.timing',
    'style': 'editkaro.style',
    'broll': 'editkaro.broll',
    'proof': 'editkaro.proof',  # EK-025
    'map': 'editkaro.maps',  # EK-032
    'capture': 'editkaro.capture',  # EK-025
    'library': 'editkaro.library',  # 010
    'login': 'editkaro.youtube',  # EK-017
    'access': 'editkaro.access',  # EK-020
    'polish': 'editkaro.polish',
    'studio': 'editkaro.studio',
    'storyboard': 'editkaro.storyboard',
    'read': 'editkaro.reader',
    'gestures': 'editkaro.gestures',
    'brief': 'editkaro.brief',
    'questions': 'editkaro.questions',  # EK-019
    'refclip': 'editkaro.refclip',  # 2.0.0
    'critic': 'editkaro.critic',
    'look': 'editkaro.look',
    'voice': 'editkaro.voice',
    'gamevoice': 'editkaro.gamevoice',  # EK-053
    'myvoice': 'editkaro.myvoice',  # EK-047
    'say': 'editkaro.say',  # EK-047
    'blur': 'editkaro.bgblur',
    'brand': 'editkaro.brand',
    'colours': 'editkaro.colours',  # 2.0.0
    'colors': 'editkaro.colours',
    'graphics': 'editkaro.graphics',  # 2.0.0
    'sounds': 'editkaro.sounds',
    'captions': 'editkaro.captions',
    'unclear': 'editkaro.unclear',  # EK-033
    'test': 'editkaro.selftest',
}
# commands that share one module get their own name as the first argument
SUBCOMMAND = {'keep', 'remove'}
NOT_TIMED = {'timing', 'gpu', 'test', 'questions', 'autopilot', 'mode', 'watch', 'viewers', 'together'}       # they are no step of an edit (together's have their own)


def with_nvidia_libs(env):
    """Linux: the CUDA libraries from `install.py` live inside .venv; the loader only reads
    LD_LIBRARY_PATH when a process starts, so set it for the child process."""
    if sys.platform.startswith('linux'):
        import glob
        dirs = sorted(glob.glob(str(ROOT / '.venv' / 'lib' / 'python3*' / 'site-packages' / 'nvidia' / '*' / 'lib')))
        if dirs:
            env['LD_LIBRARY_PATH'] = os.pathsep.join(dirs + ([env['LD_LIBRARY_PATH']] if env.get('LD_LIBRARY_PATH') else []))
    return env


def find_ffmpeg():
    """Windows: winget puts ffmpeg on the PATH of NEW terminals only, so find it for this one too.
    macOS: Homebrew's plain "ffmpeg" has no libass, so EditKaro uses "ffmpeg-full", which Homebrew
    keeps off the PATH: put it first. A background app on a Mac may not see Homebrew's folder at all:
    add it when ffmpeg isn't found otherwise."""
    import glob
    import shutil
    if sys.platform == 'darwin':
        for d in ('/opt/homebrew/opt/ffmpeg-full/bin', '/usr/local/opt/ffmpeg-full/bin'):
            if os.path.isfile(os.path.join(d, 'ffmpeg')):
                os.environ['PATH'] = d + os.pathsep + os.environ.get('PATH', '')
                return
        if not shutil.which('ffmpeg'):
            for d in ('/opt/homebrew/bin', '/usr/local/bin'):
                if os.path.isfile(os.path.join(d, 'ffmpeg')):
                    os.environ['PATH'] = os.environ.get('PATH', '') + os.pathsep + d
                    return
        return
    if os.name != 'nt' or shutil.which('ffmpeg'):
        return
    local = os.environ.get('LOCALAPPDATA', '')
    places = [os.path.join(local, 'Microsoft', 'WinGet', 'Links'),
              os.path.join(os.environ.get('ProgramFiles', ''), 'WinGet', 'Links')]
    places += glob.glob(os.path.join(local, 'Microsoft', 'WinGet', 'Packages', 'Gyan.FFmpeg*', '*', 'bin'))
    for d in places:
        if os.path.isfile(os.path.join(d, 'ffmpeg.exe')):
            os.environ['PATH'] = d + os.pathsep + os.environ.get('PATH', '')
            return


def write_time(facts_file, name, args, started, seconds, ok):
    """The stopwatch (EK-016): one line for this command in its project's timing.jsonl. The command itself noted its
    project and what ran on the card or the processor in facts_file (`common.clock`). A command without a project (style,
    library ...) leaves none. Only the names of the options are kept, never what was typed after them. A line that can't be
    written is left out: the stopwatch never stops a command."""
    try:
        facts = [json.loads(ln) for ln in Path(facts_file).read_text(encoding='utf-8').splitlines()]
        project = next((f['project'] for f in facts if f.get('project')), None)
        if project is None or not Path(project).is_dir():
            return
        line = {'command': name, 'options': [a.split('=')[0] for a in args if a.startswith('--')],
                'start': time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(started)), 'seconds': round(seconds, 1), 'ok': ok}
        for side in ('card', 'processor'):
            line[side] = list(dict.fromkeys(f[side] for f in facts if f.get(side)))
        if any(f.get('waits') for f in facts):
            line['waits'] = True
        counts = next((f['counts'] for f in facts if f.get('counts')), None)     # EK-017: a B-roll search's videos,
        if counts:                                                               # pictures and seconds
            line['counts'] = counts
        with open(Path(project) / 'timing.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps(line, ensure_ascii=False) + '\n')
    except (OSError, ValueError, TypeError, AttributeError):
        pass


def timed(cmd, env, name, args):
    """Run the command and note how long it took. -> its exit code."""
    try:
        handle, facts_file = tempfile.mkstemp(prefix='editkaro-clock-')
        os.close(handle)
    except OSError:
        return subprocess.run(cmd, cwd=ROOT, env=env).returncode
    started, t0, code = time.time(), time.perf_counter(), None
    try:
        code = subprocess.run(cmd, cwd=ROOT, env=dict(env, EDITKARO_CLOCK=facts_file)).returncode
        return code
    finally:                                        # (stopped with Ctrl+C: noted too)
        write_time(facts_file, name, args, started, time.perf_counter() - t0, code == 0)
        try:
            os.unlink(facts_file)
        except OSError:
            pass


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(1)
    if not PY.exists():
        print('First run setup:  python install.py   (python3 on macOS / Linux)')
        sys.exit(1)
    find_ffmpeg()
    # UTF-8 everywhere: Hindi titles and words appear in file names, transcripts and reports
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1', PYTHONUNBUFFERED='1', HF_HUB_DISABLE_XET='1',
               HF_HUB_DISABLE_SYMLINKS_WARNING='1', HF_HUB_VERBOSITY='error')
    name = sys.argv[1]
    extra = [name] if name in SUBCOMMAND else []
    cmd = [str(PY), '-m', COMMANDS[name], *extra, *sys.argv[2:]]
    env = with_nvidia_libs(env)
    env.pop('EDITKARO_CLOCK', None)                 # (a command inside another one has its own)
    if name in NOT_TIMED:
        sys.exit(subprocess.run(cmd, cwd=ROOT, env=env).returncode)
    sys.exit(timed(cmd, env, name, sys.argv[2:]))


if __name__ == '__main__':
    main()
