"""EK-047: where the voice model is, what it asks for, and whether this computer can use it. (`myvoice` and `say` ask here.)

    python run.py myvoice --get-model            what it is, how big, whose licence: shows it and stops
    python run.py myvoice --get-model --agree    your yes: it is fetched, once

The model is Maya 2 Native (Maya Research, 25 Oct 2026, Apache-2.0): it speaks Hindi, Hinglish and English, copies a voice from a few
seconds of it, and has ready voices of its own (EditKaro offers one, "Jahnavi"). It needs large packages of its own (PyTorch), so it
lives apart from EditKaro's: three folders in the cache, voice-model/env (its own Python), voice-model/code and voice-model/weights.
Nothing of it is ever fetched by itself.

Is it on this computer already? settings "voice_model" (or the EDITKARO_VOICE_MODEL environment variable) points at it: one folder with
env, code and weights in it, or the three places by name: {"python": ..., "code": ..., "weights": ...} (the variable: a .json file with
the same). EditKaro only reads there, it never writes into such a folder.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

from . import card as hw, chips, gpu
from .common import CACHE, load_json, settings

NAME = 'Maya 2 Native'
HOME = CACHE / 'voice-model'
ROOM_MB = 3700              # free memory it needs on the card (measured on a 4 GB card: see docs/research.md)
SPACE_GB = 14               # free space on the drive before the download starts (what stays: about 11 GB)
PYTHONS = ((3, 10), (3, 13))    # PyTorch 2.8.0 exists for these

# The versions EditKaro was made with (checked on 31 Dec 2026). The code: the makers' own, one fixed state of it.
CODE_AT = 'c6b376868e268551d065c4206193e96257bef4a1'
CODE_URL = f'https://github.com/MayaResearch/maya2-native/archive/{CODE_AT}.zip'
CODE_PRINT = '74888ff958d3580a10ed0e760f239ef9'      # code_print() of it
WEIGHTS = {                 # their page on huggingface.co, the fixed state of it, where it goes, and its files (bytes, sha256 of the large ones)
    '': ('maya-research/maya2-native', '87a83efdd6551e038246b6b37836a6264713eec3', {
        'model-00001-of-00002.safetensors': (5000017272, 'a6f3488abb925ec758a3e6908ffa105f4b2db93662e1471be6819111196c7f8c'),
        'model-00002-of-00002.safetensors': (4862496, '5e3bfab00767a3035a93f527c6021e7ab01988d63ddf137ccbf1edb13e4d75d2'),
        'model.safetensors.index.json': (56957, None), 'maya3_config.json': (1333, None), 'config.json': (331, None),
        'backbone/config.json': (1418, None), 'backbone/generation_config.json': (165, None),
        'backbone/tokenizer.json': (16103051, '26c51f9b772f9084ed6bdeabc44b7c15397c12966bfa3e1c09b025e82f4fdbaf'),
        'backbone/tokenizer_config.json': (159, None), 'voices/voices.json': (6013, None)}),
    'mimi': ('kyutai/mimi', '89091b3e466eb6a9d11e537bf26b144f194978f7', {
        'model.safetensors': (384649828, 'bac7e85083dcded655d24eaadde7e6eea34c0da1b35fa2d284e641bd2b942a5e'),
        'config.json': (1117, None), 'preprocessor_config.json': (234, None)}),
    'ecapa': ('speechbrain/spkrec-ecapa-voxceleb', '0f99f2d0ebe89ac095bcc5903c4dd8f72b367286', {
        'embedding_model.ckpt': (83316686, '0575cb64845e6b9a10db9bcb74d5ac32b326b8dc90352671d345e2ee3d0126a2'),
        'hyperparams.yaml': (1919, None)}),
}
TORCH = ('torch==2.8.0', 'torchaudio==2.8.0', '--index-url', 'https://download.pytorch.org/whl/cu128')
PACKAGES = ('transformers==5.6.2', 'tokenizers>=0.22,<0.23', 'numpy>=2.0', 'scipy>=1.13', 'soundfile>=0.12', 'speechbrain==1.1.2',
            'huggingface_hub>=1.0', 'safetensors>=0.6', 'pyyaml>=6.0')

CREDIT = ('The voice: Maya 2 Native by Maya Research (Apache-2.0), with Mimi by Kyutai (CC BY 4.0, kyutai/mimi) and ECAPA-TDNN by '
          'SpeechBrain (Apache-2.0)')
ASK = f"""   The voice model: {NAME}, by Maya Research. It reads lines aloud in a copy of your own voice, or in the ready voice "Jahnavi".
   Size: about 5.5 GB for the model and about 5 GB for the programs it runs on. Once, and apart from EditKaro's own.
   It needs an NVIDIA graphics card with 4 GB. Everything happens on this computer; nothing you say is sent anywhere.
   Licence: Apache-2.0, free for every use, videos that earn money too. One part, Mimi by Kyutai, is CC BY 4.0 (it wants its name said).
   Its makers ask for two things: copy only your own voice (EditKaro makes sure: you say your permission yourself), and tell your
   listeners when a voice was made by a computer. One line in the description is enough.
   https://huggingface.co/maya-research/maya2-native"""
NO_CARD = ("the made voices (a copy of yours, or Jahnavi) don't work on this computer: they need an NVIDIA graphics card with 4 GB. "
           'Read the lines yourself: that is the best voice for your video anyway')


# ---------------------------------------------------------------- where it is

def _python_in(env):
    return Path(env) / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def places(cfg=None):
    """{'python', 'code', 'weights': their paths, 'yours': pointed at by you}: where the model is, or would be."""
    want = os.environ.get('EDITKARO_VOICE_MODEL') or (settings() if cfg is None else cfg).get('voice_model') or ''
    if isinstance(want, str) and want.lower().endswith('.json'):
        want = load_json(want, {}) or {}
    if isinstance(want, dict) and want:
        got = {k: Path(want[k]) if want.get(k) else HOME / d for k, d in (('code', 'code'), ('weights', 'weights'))}
        return {**got, 'python': Path(want['python']) if want.get('python') else _python_in(HOME / 'env'), 'yours': True}
    base = Path(want) if want else HOME
    return {'python': _python_in(base / 'env'), 'code': base / 'code', 'weights': base / 'weights', 'yours': bool(want)}


def missing(at=None):
    """Which parts are not there: some of 'programs', 'code', 'model'."""
    at = at or places()
    out = [] if at['python'].is_file() else ['programs']
    if not (at['code'] / 'maya3' / 'prompt.py').is_file():
        out.append('code')
    if any(not (at['weights'] / sub / f).is_file() for sub, (_, _, files) in WEIGHTS.items() for f in files):
        out.append('model')
    return out


# ---------------------------------------------------------------- can this computer use it

def no_card():
    """'' when there is an NVIDIA card a made voice can use; else the honest sentence."""
    if os.environ.get('EDITKARO_CARD') == 'off' or chips.make() != 'nvidia' or not gpu.cuda_device_count():
        return NO_CARD
    now = hw.state()
    if now and now['total_mb'] < 3900:
        return f"{NO_CARD} (this card has {now['total_mb'] / 1024:.0f} GB)"
    return ''


def why_not():
    """'' when a made voice can be used here now or once the card is free; else why not, in plain words."""
    why = no_card()
    if why:
        return why
    gone = missing()
    if gone:
        at = places()
        if at['yours']:
            return (f"the voice model is not where settings \"voice_model\" points ({', '.join(gone)} missing; code: {at['code']}, "
                    f"model: {at['weights']}, its Python: {at['python']})")
        return 'the voice model is not on this computer yet: python run.py myvoice --get-model says what it is and how big'
    return ''


def busy():
    """'' when the card has room for it now; else who has to go first."""
    now = hw.settled()
    if now and now['total_mb'] - now['used_mb'] < ROOM_MB:
        return (f"the graphics card is in use ({now['used_mb']} of {now['total_mb']} MB), and a made voice needs nearly all of a 4 GB card: "
                'close DaVinci Resolve, games and other windows that use it, then run it again')
    return ''


# ---------------------------------------------------------------- fetching it (only after a yes)

def get(agree=False):
    """`myvoice --get-model`: shows size and licence and stops; with agree (the user's own yes) it fetches what is missing, each part checked.
    Stopped in the middle: the same command goes on. -> True when it is here."""
    at = places()
    gone = missing(at)
    if not gone:
        print(f"-> the voice model is here already: {at['weights']}")
        return True
    print(ASK)
    if at['yours']:
        print(f"-> settings \"voice_model\" points at a folder of yours, and {', '.join(gone)} is missing there. EditKaro never writes into "
              'it: correct the setting, or take it out and ask again')
        return False
    why = no_card()
    if why:
        print(f'-> not fetched: {why}')
        return False
    if not agree:
        print('-> yes: python run.py myvoice --get-model --agree      (nothing is fetched without it)')
        return False
    HOME.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(HOME).free / 1e9
    if free < SPACE_GB and 'model' in gone:
        print(f'-> not fetched: it needs {SPACE_GB} GB of free space while it comes, and this drive has {free:.0f} GB ({HOME})')
        return False
    for part, fetch in (('programs', get_programs), ('code', get_code), ('model', get_weights)):
        if part in gone:
            why = fetch()
            if why:
                print(f'   ! {why}\n-> stopped. The same command goes on from here: python run.py myvoice --get-model --agree')
                return False
    print(f'-> the voice model is here: {HOME}')
    return True


def python_for_it():
    """A Python on this computer that PyTorch 2.8.0 exists for ([command]), or None. EditKaro's own first."""
    lo, hi = PYTHONS
    if lo <= sys.version_info[:2] <= hi:
        return [sys.executable]
    for v in range(hi[1], lo[1] - 1, -1):
        for cmd in ([f'python3.{v}'], ['py', f'-3.{v}']):
            if shutil.which(cmd[0]):
                try:
                    if subprocess.run([*cmd, '-c', 'pass'], capture_output=True, timeout=30).returncode == 0:
                        return cmd
                except (OSError, subprocess.TimeoutExpired):
                    pass
    return None


def get_programs():
    """Its own Python with its own packages, in the cache. -> '' or what went wrong."""
    cmd = python_for_it()
    if cmd is None:
        return 'the model needs Python 3.10 to 3.13 beside yours (python.org): install one, then run this again'
    env, new = HOME / 'env', HOME / 'env.part'
    shutil.rmtree(new, ignore_errors=True)
    print('   its programs (PyTorch and a few more, about 3 GB to download) ...', flush=True)
    if subprocess.run([*cmd, '-m', 'venv', str(new)]).returncode:
        return 'its own Python could not be made'
    for what in (TORCH, PACKAGES):
        if subprocess.run([str(_python_in(new)), '-m', 'pip', 'install', '--disable-pip-version-check', '-q', *what]).returncode:
            return 'the packages did not come (the lines above say why; mostly the internet connection)'
    shutil.rmtree(env, ignore_errors=True)
    new.rename(env)                             # (pip's small .exe files keep the old name inside; the model only needs python itself)
    return ''


def code_print(folder):
    """One short fingerprint of a folder of code: every file's name and content (whatever its line ends)."""
    folder, h = Path(folder), hashlib.sha256()
    names = {f.relative_to(folder).as_posix(): f for f in folder.rglob('*') if f.is_file() and not {'__pycache__', '.git'} & {*f.parts}}
    for name in sorted(names):
        text = names[name].read_bytes().replace(b'\r\n', b'\n')
        h.update(f'{name} {hashlib.sha256(text).hexdigest()}\n'.encode())
    return h.hexdigest()[:32]


def get_code():
    """The makers' code, the one state of it EditKaro was made with; checked before it gets its name. -> '' or what went wrong."""
    new, pack = HOME / 'code.part', HOME / 'code.zip'
    shutil.rmtree(new, ignore_errors=True)
    print('   its code (1 MB) ...', flush=True)
    try:
        with urllib.request.urlopen(CODE_URL, timeout=60) as r:
            pack.write_bytes(r.read(20 << 20))
        with zipfile.ZipFile(pack) as z:        # (one folder named after the version is around everything)
            for f in z.infolist():
                inside = f.filename.split('/', 1)[-1]
                to = (new / inside).resolve()
                if f.is_dir() or not inside or new.resolve() not in to.parents:
                    continue
                to.parent.mkdir(parents=True, exist_ok=True)
                to.write_bytes(z.read(f))
    except (OSError, zipfile.BadZipFile) as e:
        return f'the code did not come ({type(e).__name__})'
    finally:
        pack.unlink(missing_ok=True)
    if code_print(new) != CODE_PRINT:
        shutil.rmtree(new, ignore_errors=True)
        return 'the code that came is not the one it should be (it was thrown away)'
    shutil.rmtree(HOME / 'code', ignore_errors=True)
    new.rename(HOME / 'code')
    return ''


def wrong_files(folder, files, deep=True):
    """The files of a list that are not there, or not as they should be."""
    bad = []
    for name, (size, sha) in files.items():
        f = Path(folder) / name
        if not f.is_file() or f.stat().st_size != size:
            bad.append(name)
        elif deep and sha:
            h = hashlib.sha256()
            with open(f, 'rb') as r:
                while chunk := r.read(1 << 22):
                    h.update(chunk)
            if h.hexdigest() != sha:
                bad.append(name)
    return bad


def get_weights(tries=4):
    """The model's files, each one checked. A broken download goes on where it stopped. -> '' or what went wrong."""
    import huggingface_hub

    from .models import is_network_error
    for sub, (page, state, files) in WEIGHTS.items():
        to = HOME / 'weights' / sub if sub else HOME / 'weights'
        if not wrong_files(to, files):
            continue
        print(f'   {page} ({sum(s for s, _ in files.values()) / 1e9:.1f} GB) ...', flush=True)
        for k in range(1, tries + 1):
            try:
                huggingface_hub.snapshot_download(page, revision=state, allow_patterns=list(files), local_dir=str(to))
                break
            except Exception as e:                              # noqa: BLE001 (the library has many kinds of its own)
                if k == tries or not is_network_error(e):
                    return f'the model did not come ({type(e).__name__}: {str(e)[:160]})'
                time.sleep(5 * k)
        bad = wrong_files(to, files)
        if bad:
            for name in bad:
                (to / name).unlink(missing_ok=True)
            return f"{', '.join(bad)} came wrong (thrown away)"
        shutil.rmtree(to / '.cache', ignore_errors=True)
    return ''


def fingerprint():
    """What the voices were made with, for the notes next to them."""
    return {'model': NAME, 'state': WEIGHTS[''][1][:12], 'credit': CREDIT}


def as_json():
    """The places, for the program that runs in the model's own Python."""
    return json.loads(json.dumps({k: str(v) for k, v in places().items() if k in ('code', 'weights')}))
