"""Steps side by side (EK-016 phase 4): the checks before the final storyboard, started together.

    python run.py together <project>                          qa --listen, captions and storyboard, at the same time
    python run.py together <project> --steps "qa, captions"   only these

Each of them only reads the edit and writes its own files, so none has to wait for another. `qa --listen` works on the
graphics card, the storyboard's pictures and the caption check on the processor. What they say is printed one after the
other, never mixed. A small planner starts a step only when it fits next to the running ones: two steps that need the
graphics card's memory, or more memory than the computer has free, wait for each other (one always runs, however little
is free). settings "steps_together": false = one after the other, as before.
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import card
from .common import ROOT, die, project_dir, settings
from .timing import say

# the steps that may run side by side: what each needs of the card's memory (MB) and of the computer's (GB), measured on
# the owner's computer (docs/research.md). A step that changes what another one reads is not here: cut, broll --place,
# polish --build, export, fixword.
STEPS = {
    'qa --listen': {'card_mb': 2600, 'ram_gb': 2.0, 'instead_of': 'qa'},       # (it does all of qa too)
    'qa': {'card_mb': 0, 'ram_gb': 0.6},
    'storyboard': {'card_mb': 0, 'ram_gb': 1.0},
    'captions': {'card_mb': 0, 'ram_gb': 0.3},
}
USUAL = ('qa --listen', 'storyboard', 'captions')


def chosen(text):
    """The steps of --steps "a, b", checked. Stops on one that can't run beside others."""
    names = list(dict.fromkeys(' '.join(s.split()) for s in text.split(',') if s.strip()))
    bad = [n for n in names if n not in STEPS]
    if bad:
        die(f'"{bad[0]}" can\'t run beside other steps: it changes what they read, or nobody checked it. '
            f'These can: {", ".join(STEPS)}')
    return [n for n in names if not any(STEPS[m].get('instead_of') == n for m in names)]


def fits(name, running, now, ram):
    """May this step start beside the running ones? now: card.state() from before any of them started; ram: the GB free
    then (None: can't be asked)."""
    if not running:
        return True
    need = [STEPS[n] for n in (*running, name)]
    if STEPS[name]['card_mb'] and any(STEPS[n]['card_mb'] for n in running):
        if not card.room(sum(n['card_mb'] for n in need), now):
            return False
    return ram is None or sum(n['ram_gb'] for n in need) <= ram


def run(pdir, names, cfg=None, start=None, wait_s=0.2):
    """Run the steps, as many at once as fit -> {name: exit code}. start(name, file) -> a process (the tests)."""
    from .style import free_memory_gb
    cfg = settings() if cfg is None else cfg
    alone = cfg.get('steps_together', True) is False
    now, ram = card.state(), free_memory_gb()

    def begin(name, out):
        # beside a step that needs the card's memory the others keep off it (a few 4K pictures could fill it up)
        alone_on_it = any(STEPS[n]['card_mb'] for n in names) and not STEPS[name]['card_mb'] and not alone
        env = {**os.environ, 'EDITKARO_CARD': 'off'} if alone_on_it else None
        return subprocess.Popen([sys.executable, str(ROOT / 'run.py'), name.split()[0], str(pdir), *name.split()[1:]],
                                cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    start = start or begin
    left, running, codes, t0 = list(names), {}, {}, time.time()
    print(f"-> {', '.join(names)}: " + ('one after the other (settings "steps_together" is false)' if alone
                                        else 'side by side') + ' ...', flush=True)
    try:
        while left or running:
            for name in list(left):
                if (alone and running) or not fits(name, list(running), now, ram):
                    continue
                f = tempfile.TemporaryFile()
                running[name] = (start(name, f), f, time.time())
                left.remove(name)
            done = [n for n, (p, _, _) in running.items() if p.poll() is not None]
            for name in done:
                p, f, began = running.pop(name)
                codes[name] = p.returncode
                f.seek(0)
                print(f'\n===== {name} ({say(time.time() - began)}) =====\n'
                      + f.read().decode('utf-8', 'replace').rstrip(), flush=True)
                f.close()
            if not done:
                time.sleep(wait_s)
    finally:                                            # stopped with Ctrl+C (which reaches the steps too): tidy up
        for p, f, _ in running.values():
            p.terminate()
            p.wait()
            f.close()
    bad = [n for n in names if codes.get(n)]
    print(f'\n-> all done in {say(time.time() - t0)}' + (f"; look at: {', '.join(bad)} (above)" if bad else ''), flush=True)
    return codes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--steps', default=', '.join(USUAL), help='the steps, with commas between (default: %(default)s)')
    a = ap.parse_args()
    names = chosen(a.steps)
    if not names:
        die('no steps named')
    sys.exit(1 if any(run(project_dir(a.project), names).values()) else 0)


if __name__ == '__main__':
    main()
