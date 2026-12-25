"""1.1.5: the background behind you blurred, you sharp (the owner, seventh look: "the background distracts the attention
from my face to the background ... adjust the opacity intelligently so it shouldn't blur my body edges"; only "my
videos in which I speak in front of the camera", never the B-roll or other clips).

    python run.py blur <project> --offer    one hard moment before and after (blur/BEFORE.jpg, AFTER.jpg, EDGE.jpg) and
                                            the minutes the blur would take: for your yes or no (EK-022)
    python run.py blur <project>            your yes: the blurred copies of the clips where you talk (long: in the
                                            background)
    python run.py blur <project> --yes      your yes said early ("blur it" in the first message): kept, nothing made yet
    python run.py blur <project> --off      your no, or back to your original picture (the copies stay until the clean-up)
    python run.py blur <project> --keep-sharp "L12-L18"     blur, but not this scene (lines, or times of the recording)
    python run.py blur <project> --test     stills of a few moments, before and after (blur/test-*.jpg); nothing else

EK-022 (25 Dec 2026, the owner): never by itself. When the edit is approved he sees one moment before and after with the
minutes, and says yes or no (settings "background_blur": "ask"; "auto": a busy room by itself, as before). And only where
you are seen: what a full-screen clip hides, a shot without you and the scenes you name are packed into the copy as they
were recorded, without the model, so your clips stay in one piece ("background_blur_visible_only": false, or "auto": all of it).

Only your talking clips (V1) where you are in front of the camera: never B-roll, pictures, effects, or a stretch
without you in front of the camera (a laptop shot: the model would find the faces on its screen; such a stretch stays
as it is). An AI model, Robust Video Matting (ResNet-50, ONNX, 107 MB, downloaded once; docs/research.md), finds you
in every frame: one outline that follows you from frame to frame, hair and ears included. Your camera doesn't move,
so the empty wall behind you is learned from the frames where you moved aside ("the plate"): near your outline,
whatever matches the wall exactly is cut away (an ornament touching your neck, a dark thing behind your hair). Then
the outline is grown a little and softened, so your edges are never blurred, and the background is blurred around it
(your colours don't bleed into it). Only the stretches the edit uses (with half a second of room each side) are made,
one copy per recording (resolve/media/<name>.blur.mov; H.265 on the NVIDIA encoder, or the edit copies' format where
Resolve needs edit copies), and V1 points at them in Resolve; your voice (A1) stays as it was.
The model looks at every other frame (the ones between are blended). On Windows it runs on the graphics card through
DirectML (an add-on of 25 MB, installed the first time into EditKaro's own cache folder; any make of card): about
0.1 s a frame with the outline and the blur, so 6 minutes of 4K 60 fps take about 40 minutes. Elsewhere, or with
settings "background_blur_gpu": false, on the processor: about 0.2 s a frame, 80 minutes. Run it in the background,
alone (one heavy job at a time). Stopped halfway, it goes on where it stopped the next time.
"""
import argparse
import hashlib
import os
import re
import subprocess
import time
import urllib.request
from fractions import Fraction
from pathlib import Path

import numpy as np

from . import card as hw
from .common import CACHE, die, fmt_size, fmt_ts, load_json, project_dir, rate, replace_file, save_json, settings, update_project
from .seen import (HANDLE_S, common_to, join, named_scenes, seen_spans, shown_pieces, talking_spans, tile, to_the_cuts,
                   visible_only, without)

MODEL = 'rvm_resnet50_fp32'
MODEL_URL = 'https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_resnet50_fp32.onnx'
MODEL_SHA256 = '25db300fcb6ee27f941a1b52c97856e8d1f13c7f35817f81a612f89af0e8a85c'
MODEL_SIZE = '107 MB'
VERSION = 3                 # of the way a copy (and the plate) is made: one made another way is made again
WORK_W = 1920               # the model sees the picture this wide (and the outline is drawn at this size)
RATIO = 0.25                # ... and looks for you at a quarter of that (480 x 270; the owner's choice of four, 1.1.5)
STEP = 2                    # the model looks at every STEP-th frame; the ones between get the outline of both sides
WARM = 6                    # the first frame of a stretch is shown this often first (the model follows you over time)
EDGE_LO, EDGE_HI = 0.08, 0.58   # the model's outline: under LO background, over HI all you (the edge pushed out a little)
GROW_PX = 2                 # then grown by this (at WORK_W): your edges never in the blur
FEATHER_PX = 1.5            # and softened by this
MIN_BLOB = 0.003            # parts of the outline smaller than this (of the picture) not touching you are dropped
PERSON_MIN = 0.04           # you are in front of the camera: a shape at least this big touching the bottom edge
BAND_PX = 31                # the plate trims only this close to your outline (never deeper inside you)
PLATE_SAMPLES = 120         # moments sampled per recording for the plate (a spot you usually stand in front of
                            # is seen rarely: an ornament by your neck in about 1 of 15)
PLATE_MIN_N, PLATE_MAX_SPREAD = 3, 24.0  # a plate pixel counts when seen this often, this steady (0-255); its own
                                         # spread widens its match (sequins sparkle: a plain wall is held strictly)
PLATE_FEW, PLATE_FEW_SPREAD = 6, 8.0     # seen fewer times than this: only when those moments agree this closely
PLATE_SIGMA = 1.5           # the plate and each picture compared at half size, smoothed this much
KEY_T0, KEY_T1 = 10.0, 26.0     # near your outline: this close to the plate = wall (cut away); this far = you
BLUR_W = 640                # the background is blurred at this width (then scaled up: it is a blur anyway)
STRENGTH = 0.5              # settings "background_blur_strength", 0-1
WORKERS = 3                 # frames shaped and blurred at once beside the model (the processor's threads)
ROOM_BUSY = 0.003           # 1.2.0: the room behind counts as busy (not plain) from this share of edges: a plain wall,
                            # its grain or a door frame ~0; one poster and a cabinet 0.45 %; his room 4 %
ROOM_MOMENTS = 8            # ... measured at this many moments of your talking clips
SPEED = {True: 0.104, False: 0.21}      # seconds a frame, on the graphics card / the processor (measured, 1.1.5)
# EK-022: only where you are seen
AWAY_S = 2.0                # you out of the picture at least this long: a shot without you, left as it was recorded
OFFER_LOOKS = 12            # moments looked at to find a hard one for the pictures of --offer
OFFER_S = 3.0               # ... and this much around it is really blurred: the AFTER picture, and the speed here
SHARP_SPEED = 0.017         # seconds a frame packed without the model (4K 60 fps, measured 25 Dec 2026)
PART_S = 1.5                # seconds a new part takes besides its frames (is someone there, ffmpeg's start)
START_S = 25.0              # seconds before the first part: the model onto the card, the shots without you looked for
PLATE_S = 75.0              # seconds the wall takes, once a recording


def model_file(quiet=False):
    path = CACHE / 'models' / f'{MODEL}.onnx'
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.onnx.part')
    for attempt in range(1, 4):
        try:
            if not quiet:
                print(f'   downloading the background model ({MODEL_SIZE}, first time only) ...', flush=True)
            h = hashlib.sha256()
            with urllib.request.urlopen(MODEL_URL, timeout=60) as r, open(tmp, 'wb') as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
                    h.update(chunk)
            if h.hexdigest() != MODEL_SHA256:
                tmp.unlink(missing_ok=True)
                die('the background model downloaded wrong (its checksum differs); run it again')
            tmp.replace(path)
            return path
        except OSError as e:
            if not quiet:
                print(f'   ! download failed ({type(e).__name__}); retry {attempt}/3', flush=True)
            time.sleep(3 * attempt)
    die('could not download the background model; check the internet connection and run it again')


GPU_PKG = 'onnxruntime-directml==1.24.4'    # Windows' own way to the graphics card (DirectML; any make of card)
GPU_DIR = CACHE / 'ort-directml'            # kept apart: the blur and (2.1.2) the picture model, vision.card()


def gpu_wanted(cfg=None):
    """The graphics card for the blur: on Windows, unless settings "background_blur_gpu" is false (the way back)."""
    cfg = settings() if cfg is None else cfg
    return os.name == 'nt' and cfg.get('background_blur_gpu', True) is not False


def gpu_ready(quiet=False):
    """The graphics card add-on in its own folder (installed the first time, 25 MB), first on the import path, so
    this run's onnxruntime is that one. False when it can't be had (then the processor does it)."""
    import sys
    if 'onnxruntime' in sys.modules:                 # already loaded (the other one): this run stays on it
        return 'DmlExecutionProvider' in sys.modules['onnxruntime'].get_available_providers()
    if not (GPU_DIR / 'onnxruntime' / 'capi' / 'DirectML.dll').exists():
        if not quiet:
            print('   installing the graphics card add-on (25 MB, first time only) ...', flush=True)
        tmp = GPU_DIR.with_name(GPU_DIR.name + '.part')
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
        r = subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', '--no-deps', '--disable-pip-version-check',
                            '--target', str(tmp), GPU_PKG], capture_output=True, text=True, encoding='utf-8',
                           errors='replace')
        if r.returncode != 0 or not (tmp / 'onnxruntime' / 'capi' / 'DirectML.dll').exists():
            if not quiet:
                print('   ! the graphics card add-on could not be installed: the processor does it (slower)\n     '
                      + (r.stderr.strip().splitlines() or [''])[-1][:200], flush=True)
            shutil.rmtree(tmp, ignore_errors=True)
            return False
        shutil.rmtree(GPU_DIR, ignore_errors=True)
        tmp.rename(GPU_DIR)
    sys.path.insert(0, str(GPU_DIR))
    return True


def session(gpu=None):
    """The model, on the graphics card when it can (else the processor). gpu None = as settings say."""
    if gpu is None:
        gpu = gpu_wanted() and gpu_ready()
    return hw.session(model_file(), 'outline', gpu, if_free=False)


def outline(sess):
    """A new outline finder for one stretch: rgb picture -> how much of each pixel is you (0-1, the same size).
    EK-022: the one place that knows which model it is. A second model (phase 2) is another class like Matte, opened in
    session(), chosen here and named in sig() (another model = the copies made again)."""
    return Matte(sess)


class Matte:
    """The model with its memory of the frames before (one per stretch)."""

    def __init__(self, sess):
        self.sess = sess
        self.rec = [np.zeros([1, 1, 1, 1], np.float32)] * 4
        self.ratio = np.array([RATIO], np.float32)

    def __call__(self, rgb):
        x = rgb.astype(np.float32).transpose(2, 0, 1)[None] / 255.0
        _, pha, *self.rec = self.sess.run(None, {'src': x, 'r1i': self.rec[0], 'r2i': self.rec[1], 'r3i': self.rec[2],
                                                 'r4i': self.rec[3], 'downsample_ratio': self.ratio})
        return pha[0, 0]


# ---------------------------------------------------------------- the outline

def strength_sigma(strength):
    """The blur of the background (Gaussian sigma at BLUR_W) for a strength 0-1."""
    return 1.5 + 7.0 * min(1.0, max(0.0, float(strength)))


def has_person(alpha):
    """Someone in front of the camera: a shape of at least PERSON_MIN of the picture touching its bottom edge (not
    the faces on a laptop screen)."""
    import cv2
    H, W = alpha.shape
    n, lab, stats, _ = cv2.connectedComponentsWithStats((alpha > 0.5).astype(np.uint8))
    return any(stats[k, cv2.CC_STAT_AREA] >= PERSON_MIN * W * H and stats[k, cv2.CC_STAT_TOP] + stats[k, cv2.CC_STAT_HEIGHT] >= H - 2
               for k in range(1, n))


def plate_small(rgb):
    """A picture as the plate compares it: half size, smoothed (the phone's stabiliser moves the picture a pixel or
    two, and its grain changes every frame: neither is a difference)."""
    import cv2
    h, w = rgb.shape[:2]
    return cv2.GaussianBlur(cv2.resize(rgb, (w // 2, h // 2), interpolation=cv2.INTER_AREA), (0, 0), PLATE_SIGMA)


def plate_ready(plate):
    """The plate's comparison values, made once (before the threads share it)."""
    if plate is None or 'width' in plate:
        return plate
    ref = plate['ref'].astype(np.float32)
    sp = plate.get('spread')
    sp = np.zeros(ref.shape[:2], np.float32) if sp is None else sp.astype(np.float32)
    plate['ref_f'] = ref
    plate['lit'] = (plate['ok'] & (ref.min(axis=2) > 20) & (sp <= 8))[::4, ::4]
    plate['lo'] = np.where(plate['ok'], KEY_T0 + sp, -999).astype(np.float32)   # (untrusted: always you)
    plate['width'] = (KEY_T1 - KEY_T0 + 0.5 * sp).astype(np.float32)          # (set last: the sign it is ready)
    return plate


def plate_key(rgb, a, plate):
    """1 where the picture is not the wall, 0 where it matches the plate (near your outline only); None without a
    plate. plate: {'ref' (half size, uint8), 'ok'} from make_plate."""
    import cv2
    if plate is None:
        return None
    plate_ready(plate)
    ref = plate['ref_f']
    img = plate_small(rgb)
    h, w = ref.shape[:2]
    bg = plate['lit'] & (cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)[::4, ::4] < 0.02)
    gain = np.ones(3, np.float32)
    if bg.sum() > 300:                                  # the phone's exposure moves a little: the plate follows it
        gain = np.clip(np.median(img[::4, ::4][bg].astype(np.float32) / np.maximum(ref[::4, ::4][bg], 1), axis=0), 0.7, 1.4)
    d = cv2.split(cv2.absdiff(img, cv2.convertScaleAbs(cv2.multiply(ref, np.array([*gain, 0], np.float64)))))
    diff = cv2.max(cv2.max(d[0], d[1]), d[2]).astype(np.float32)
    key = np.clip((diff - plate['lo']) / plate['width'], 0.0, 1.0)
    return cv2.resize(key, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_LINEAR)


def shape(alpha, rgb=None, plate=None):
    """The model's outline -> the one used: pushed out (an unsure edge counts as you), grown GROW_PX, near the edge
    cut where it matches the plate, small loose bits dropped, softened."""
    import cv2
    H, W = alpha.shape
    a = np.clip((alpha - EDGE_LO) / (EDGE_HI - EDGE_LO), 0.0, 1.0).astype(np.float32)
    a = cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * GROW_PX + 1,) * 2))
    key = plate_key(rgb, alpha, plate) if rgb is not None else None
    if key is not None:
        inner = cv2.distanceTransform((a > 0.5).astype(np.uint8), cv2.DIST_L2, 3) > BAND_PX
        key = cv2.morphologyEx(key, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))   # (no single-pixel holes in you)
        a = np.where(inner, a, a * key)
    n, lab, stats, _ = cv2.connectedComponentsWithStats((a > 0.5).astype(np.uint8))
    keep = [k for k in range(1, n) if stats[k, cv2.CC_STAT_AREA] >= MIN_BLOB * W * H]
    if n > 1 and len(keep) < n - 1:
        mask = cv2.dilate(np.isin(lab, keep).astype(np.uint8), np.ones((7, 7), np.uint8))
        a = a * mask
    return cv2.GaussianBlur(a, (0, 0), FEATHER_PX)


def background(rgb, a, sigma):
    """The picture blurred where it is wall, with your colours kept out of it (each pixel of the blur is the wall's
    own average around it; where only you are around, a plain blur, which you cover anyway)."""
    import cv2
    H, W = a.shape
    bw, bh = BLUR_W, int(round(BLUR_W * H / W))
    small = cv2.resize(rgb, (bw, bh), interpolation=cv2.INTER_AREA).astype(np.float32)
    w = cv2.resize(1.0 - a, (bw, bh), interpolation=cv2.INTER_AREA)
    w = w * w
    num = cv2.GaussianBlur(small * w[..., None], (0, 0), sigma)
    den = cv2.GaussianBlur(w, (0, 0), sigma)
    plain = cv2.GaussianBlur(small, (0, 0), sigma)
    t = np.clip(den / 0.05, 0.0, 1.0)[..., None]
    out = t * (num / np.maximum(den, 1e-4)[..., None]) + (1 - t) * plain
    return cv2.resize(np.clip(out, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)


# ---------------------------------------------------------------- reading and writing pictures

def work_size(src_w, src_h):
    return WORK_W, int(round(WORK_W * src_h / src_w / 2)) * 2


def encoder(codec_args=None):
    """The copy's picture format: the edit copies' (where Resolve needs edit copies), else H.265 on the NVIDIA encoder
    (else H.264 on the processor)."""
    if codec_args:
        return list(codec_args)
    if hw.ffmpeg_args('blur-video')['write']:
        return ['-c:v', 'hevc_nvenc', '-preset', 'p5', '-tune', 'hq', '-rc', 'vbr', '-cq', '18', '-b:v', '0',
                '-maxrate', '150M', '-bufsize', '300M', '-pix_fmt', 'yuv420p', '-tag:v', 'hvc1']
    return ['-c:v', 'libx264', '-preset', 'fast', '-crf', '16', '-pix_fmt', 'yuv420p']


def by_the_clock(t0, fps):
    """(the second to seek to, the ffmpeg filter) that give the recording's pictures from t0 at a steady rate: picture k
    is the one nearest to t0 + k/fps, wherever a stretch starts. EK-022: seeking to t0 itself skipped a picture stamped a
    hair before it (a phone's clock drifts against 60 a second), and that whole stretch ran one frame ahead of the voice;
    two parts of one stretch would not have met frame on frame."""
    half = 0.5 / float(fps)
    seek = max(0.0, t0 - half)
    late = seek - (t0 - half)                           # (only at the very start of a file: nothing before it to seek to)
    return seek, ((f'setpts=PTS+{late:.6f}/TB,' if late > 1e-9 else '')
                  + f'fps={fps.numerator}/{fps.denominator}:round=down:start_time=0')


def reader(src, t0, n, W, H, fps=None):
    """ffmpeg -> n RGB frames at W x H from t0 (BT.709, as the camera wrote them). fps: at that steady rate, frames
    picked by their time (a phone's frames come a little unevenly: as the edit copies do, 0.10.0)."""
    seek, steady = by_the_clock(t0, fps) if fps else (t0, '')
    steady += ',' if steady else ''
    return subprocess.Popen(['ffmpeg', '-v', 'error', *hw.ffmpeg_args('recording', src)['read'], '-ss', f'{seek:.6f}',
                             '-i', str(src),
                             '-vf', f'{steady}scale={W}:{H}:flags=area:in_color_matrix=bt709,format=rgb24', '-frames:v', str(n),
                             '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def frames_of(proc, W, H):
    size = W * H * 3
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            proc.stdout.close()
            return
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)


# ---------------------------------------------------------------- the plate

def make_plate(sess, src, spans, W, H, quiet=False):
    """The wall behind you, learned from PLATE_SAMPLES moments of the used stretches (as plate_small sees them): per
    pixel the middle value of the moments where the model saw no one there, each moment's brightness evened out first
    (the phone's exposure drifts), and whether it is steady enough to trust. -> {'ref', 'ok'} or None."""
    import cv2
    total = sum(b - a for a, b in spans)
    if total <= 0:
        return None
    pics, masks, moments = [], [], []
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    for k in range(PLATE_SAMPLES):
        at = (k + 0.5) * total / PLATE_SAMPLES
        for a, b in spans:
            if at <= b - a:
                moments.append(a + at)
                break
            at -= b - a

    def grab(t):
        proc = reader(src, max(0.0, t - 0.1), 4, W, H)
        got = list(frames_of(proc, W, H))
        proc.wait()
        return got
    for got in hw.together(grab, moments, min(3, hw.at_once())):    # (EK-022: opening the file took most of the time)
        m = outline(sess)
        last = alpha = None
        for rgb in got:
            alpha, last = m(rgb), rgb
        if alpha is None or not has_person(alpha):
            continue
        small = plate_small(last)
        h, w = small.shape[:2]
        bg = cv2.erode((cv2.resize(alpha, (w, h), interpolation=cv2.INTER_AREA) < 0.02).astype(np.uint8), k_er) > 0
        pics.append(small)
        masks.append(bg)
    if len(pics) < PLATE_MIN_N:
        return None
    x = np.stack(pics).astype(np.float32)
    mk = np.stack(masks)
    x[~mk] = np.nan

    def middle(v):
        import warnings
        with warnings.catch_warnings():                 # (a pixel never seen: NaN, untrusted)
            warnings.simplefilter('ignore', RuntimeWarning)
            return np.nanmedian(v, axis=0)
    ref = middle(x)
    lit = np.isfinite(ref).all(axis=2) & (np.nan_to_num(ref).min(axis=2) > 20)
    for i in range(len(x)):                             # each moment's brightness evened out to the middle one
        both = lit & mk[i]
        if both.sum() > 500:
            g = np.median(x[i][both] / ref[both], axis=0)
            x[i] /= np.clip(g, 0.7, 1.4)
    ref = middle(x)
    spread = middle(np.abs(x - ref[None])).max(axis=2)
    cnt = mk.sum(axis=0)
    sp = np.nan_to_num(spread, nan=999)
    ok = (cnt >= PLATE_MIN_N) & (sp <= PLATE_MAX_SPREAD) & ((cnt >= PLATE_FEW) | (sp <= PLATE_FEW_SPREAD))
    if not quiet:
        print(f'   the wall behind you learned from {len(pics)} moments: {ok.mean() * 100:.0f} % of the picture',
              flush=True)
    return {'ref': np.clip(np.nan_to_num(ref) + 0.5, 0, 255).astype(np.uint8), 'ok': ok,
            'spread': np.clip(sp, 0, 255).astype(np.uint8), 'count': np.minimum(cnt, 255).astype(np.uint8)}


def plate_for(pdir, sess, src, spans, W, H, quiet=False):
    """make_plate, kept in blur/plate-<name>.npz for the next run (the same recording, the same way of learning it)."""
    f = Path(pdir) / 'blur' / f'plate-{Path(src).stem}.npz'
    st = os.stat(src)
    key = np.array([st.st_size, int(st.st_mtime), PLATE_SAMPLES, W, H, VERSION], np.int64)
    if f.exists():
        try:
            z = np.load(f)
            if np.array_equal(z['key'], key):
                return {'ref': z['ref'], 'ok': z['ok'], 'spread': z['spread']}
        except (OSError, ValueError, KeyError):
            pass
    plate = make_plate(sess, src, spans, W, H, quiet)
    if plate is not None:
        f.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(f, key=key, ref=plate['ref'], ok=plate['ok'], spread=plate['spread'], count=plate['count'])
    return plate


# ---------------------------------------------------------------- one stretch

def stretch_has_person(sess, src, a, b, W, H):
    """A quick look at three moments of a stretch (the model warmed on each): is someone in front of the camera?"""
    seen = 0
    for f in (0.2, 0.5, 0.8):
        m = outline(sess)
        proc = reader(src, a + f * (b - a), 1, W, H)
        alpha = None
        for rgb in frames_of(proc, W, H):
            for _ in range(WARM):
                alpha = m(rgb)
        proc.wait()
        seen += alpha is not None and has_person(alpha)
    return seen >= 2


def faces_seen(pdir):
    """{a recording's file name: the seconds of it (10 a second) with your face in them}, as `gestures` measured them for
    the reader (a full edit); {} without it."""
    out = {}
    for piece in (load_json(Path(pdir) / 'read' / 'face-hands.json', {}) or {}).get('pieces') or []:
        name = str(piece.get('key', '')).split('|')[0]
        out.setdefault(name, []).extend(float(x['f']) for x in piece.get('samples') or [] if x.get('face'))
    return {k: np.array(sorted(v)) for k, v in out.items()}


def away(sess, src, a, b, W, H, faces=None, only=True):
    """The shots without you in a-b seconds of a recording: [[t0, t1], ...], each at least AWAY_S long (EK-022: "a shot
    without you stays as it was recorded"). Three moments are looked at first; where your face was not seen for a while
    (faces: faces_seen's seconds; None: not known), one picture a second. only=False: all of a-b or nothing, by the three
    moments, as before EK-022 (visible_only)."""
    there = stretch_has_person(sess, src, a, b, W, H)
    if b - a < 2 * AWAY_S or not only:
        return [] if there else [[a, b]]
    doubt = [[a, b]]
    if there and faces is not None:
        at = [a, *faces[(faces >= a) & (faces <= b)], b]
        doubt = [[x, y] for x, y in zip(at, at[1:]) if y - x >= AWAY_S]
    def looks(x, y, per_s):
        """[is he there?] at per_s pictures a second from x to y."""
        read, vf = hw.sampled('recording', src, per_s, W, H)
        proc = subprocess.Popen(['ffmpeg', '-v', 'error', *read, '-ss', f'{x:.3f}', '-t', f'{y - x:.3f}', '-i', str(src), '-an',
                                 '-vf', f'{vf},format=rgb24', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        m, got = outline(sess), []
        for rgb in frames_of(proc, W, H):
            for _ in range(1 if got else WARM - 1):     # (each picture twice: it doesn't lean on the one before)
                m(rgb)
            got.append(has_person(m(rgb)))
        proc.stdout.close()
        proc.wait()
        return got

    out, read_any = [], False
    for x, y in doubt:
        got = looks(x, y, 1)
        read_any = read_any or bool(got)
        for g0, g1 in join([k, k + 1] for k, here in enumerate(got) if not here):
            t0, t1 = x + g0, y if g1 >= len(got) else x + g1
            if g0:                                      # he left in the second before: when, to a tenth
                near = looks(t0 - 1, t0, 10)
                t0 -= 0.1 * next((n for n, here in enumerate(reversed(near)) if here), len(near))
            back = x + g1 - 1                           # ... and may have come back since the last look without him
            near = looks(back, t1, 10)
            t1 = min([t1] + [back + 0.1 * n for n, here in enumerate(near) if here])
            if t1 - t0 >= AWAY_S:
                out.append([t0, t1])
    return out if out or there or read_any else [[a, b]]


def part_args(src, sound, t0, n, fps, enc):
    """What ffmpeg gets for n frames of a recording from t0, blurred or not, so that the parts are alike and can be joined
    without packing them again: (its inputs, the number of the input after them, the filter of the recording's own picture,
    the sound, how it is written)."""
    dur = n / float(fps)
    seek, steady = by_the_clock(t0, fps)
    other = sound and str(sound) != str(src)
    ins = ['-ss', f'{seek:.6f}', '-i', str(src)]
    if other:
        ins += ['-ss', f'{t0:.6f}', '-t', f'{dur:.6f}', '-i', str(sound)]
    amap = (['-map', '1:a:0', '-ac', '2', '-af', 'alimiter=limit=0.97:level=false:latency=1'] if other else
            ['-map', '0:a?', '-af', f'atrim=start={t0 - seek:.6f},asetpts=PTS-STARTPTS'])
    # (both pictures counted frame by frame from 0: the recording's at a steady rate, as the reader gives them)
    own = f'[0:v]{steady},setpts=N*{fps.denominator}/{fps.numerator}/TB,format=yuv420p'
    end = ['-frames:v', str(n), '-fps_mode', 'cfr', '-r', f'{fps.numerator}/{fps.denominator}', *(enc or []),
           '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
           '-c:a', 'pcm_s16le', '-ar', '48000', '-t', f'{dur:.6f}']
    return ins, 2 if other else 1, own, amap, end


def sharp_stretch(src, sound, t0, n, fps, dst, enc):
    """EK-022: a part of the copy as it was recorded (n frames from t0): no model, no blur, packed as the blurred ones."""
    ins, _, own, amap, end = part_args(src, sound, t0, n, fps, enc)
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', *hw.ffmpeg_args('blur-video', src)['read'], *ins,
                        '-filter_complex', f'{own}[v]', '-map', '[v]', *amap, *end, str(dst)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        die(f'the part at {fmt_ts(t0)} failed:\n' + '\n'.join(r.stderr.strip().splitlines()[-6:]))


def blur_stretch(sess, src, sound, t0, n, fps, dst, src_size, enc, sigma, plate=None, progress=None):
    """One stretch of a recording (n frames from t0) with the background blurred -> dst (a .mov with the sound)."""
    SW, SH = src_size
    W, H = work_size(SW, SH)
    ins, pipe_in, own, amap, end = part_args(src, sound, t0, n, fps, enc)
    pts = f'setpts=N*{fps.denominator}/{fps.numerator}/TB'
    graph = (f'[{pipe_in}:v]{pts},scale={SW}:{SH}:flags=bicubic:out_color_matrix=bt709:out_range=tv,format=yuva420p,'
             f'split[bgl][ml];[ml]alphaextract[m];{own}[o];'
             f'[o][m]alphamerge[fg];[bgl]format=yuv420p[bg];[bg][fg]overlay=format=yuv420,format=yuv420p[v]')
    err = open(Path(dst).with_suffix('.log'), 'w', encoding='utf-8')
    out = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', *hw.ffmpeg_args('blur-video', src)['read'], *ins,
                            '-f', 'rawvideo', '-pix_fmt', 'rgba',
                            '-s', f'{W}x{H}', '-framerate', f'{fps.numerator}/{fps.denominator}', '-i', '-',
                            '-filter_complex', graph, '-map', '[v]', *amap, *end, str(dst)],
                           stdin=subprocess.PIPE, stderr=err)
    import cv2
    import queue
    import threading
    from concurrent.futures import ThreadPoolExecutor
    m = outline(sess)
    inp = reader(src, t0, n, W, H, fps)
    plate_ready(plate)
    jobs, failed = queue.Queue(maxsize=2 * WORKERS + 2), []
    pool = ThreadPoolExecutor(WORKERS)

    def one(rgb, alpha):                                 # (beside the model, several frames at once: the outline, the blur)
        a = shape(alpha, rgb, plate)
        bg = background(rgb, a, sigma)
        return cv2.merge([*cv2.split(bg), (a * 255 + 0.5).astype(np.uint8)]).tobytes()

    def write():                                         # (in order)
        while (job := jobs.get()) is not None:
            if failed:
                continue
            try:
                out.stdin.write(job.result())
            except Exception as e:                       # (ffmpeg stopped: reported below)
                failed.append(e)

    worker = threading.Thread(target=write, daemon=True)
    worker.start()

    def emit(rgb, alpha):
        if failed:
            raise OSError(str(failed[0]))
        jobs.put(pool.submit(one, rgb, alpha))

    prev, pending, k = None, None, -1
    try:
        for k, rgb in enumerate(frames_of(inp, W, H)):
            if k == 0:
                for _ in range(WARM - 1):
                    m(rgb)
            if k % STEP == 0 or k == n - 1:
                alpha = m(rgb)
                if pending is not None:
                    emit(pending, (prev + alpha) / 2 if prev is not None else alpha)
                    pending = None
                emit(rgb, alpha)
                prev = alpha
            else:
                pending = rgb
            if progress and k % 60 == 59:
                progress(60)
        if pending is not None:
            emit(pending, prev if prev is not None else np.ones((H, W), np.float32))
    except (BrokenPipeError, OSError):
        pass
    jobs.put(None)
    worker.join()
    pool.shutdown()
    try:
        out.stdin.close()
    except OSError:
        pass
    inp.wait()
    code = out.wait()
    err.close()
    if code != 0 or k + 1 < n:
        log = Path(dst).with_suffix('.log').read_text(encoding='utf-8', errors='replace').strip().splitlines()[-6:]
        die(f'the blurred stretch at {fmt_ts(t0)} failed ({k + 1} of {n} frames):\n' + '\n'.join(log))
    Path(dst).with_suffix('.log').unlink(missing_ok=True)


# ---------------------------------------------------------------- which stretches

def parts_made(work):
    """The parts already in the work folder: p<first>-<after the last>.mov blurred, s... as recorded."""
    have = {'blur': [], 'sharp': []}
    for f in Path(work).glob('[ps]*-*.mov'):
        hit = re.fullmatch(r'([ps])(\d+)-(\d+)\.mov', f.name)
        if hit:
            have['blur' if hit.group(1) == 'p' else 'sharp'].append([int(hit.group(2)), int(hit.group(3))])
    return have


def part_file(work, a, b, kind):
    return Path(work) / f"{'p' if kind == 'blur' else 's'}{a}-{b}.mov"


def work_dir(pdir, src):
    return Path(pdir) / 'resolve' / 'media' / f'.{Path(src).stem}.blur-parts'


def work_left(pdir, timeline, cfg=None):
    """What a run of `blur` would have to do now: {'blur': frames through the model, 'sharp': frames only packed, 'parts':
    new blurred parts, 'plates': recordings whose wall is not learned, 'hidden': frames under full-screen clips, 'named',
    'talking': all}."""
    named, _ = named_scenes(pdir, timeline)
    spans_by = talking_spans(timeline)
    gone = {src: [x[:2] for x in (load_json(work_dir(pdir, src) / 'made-with.json', {}) or {}).get('skipped') or []]
            for src in spans_by}
    leave = {src: join((named.get(src) or []) + gone[src]) for src in spans_by}
    see = seen_spans(timeline, spans_by, leave, cfg)
    every = seen_spans(timeline, spans_by, leave, {**(settings() if cfg is None else cfg), 'background_blur_visible_only': False})
    n = {'blur': 0, 'sharp': 0, 'parts': 0, 'plates': 0, 'hidden': 0, 'named': 0, 'talking': 0}
    size = lambda spans: sum(b - a for a, b in spans)       # noqa: E731
    for src, spans in spans_by.items():
        must, soft = see[src]
        have = parts_made(work_dir(pdir, src))
        new = 0
        for span in spans:
            for a, b, kind in tile(span, soft, must, leave[src], have) or []:
                if [a, b] not in have[kind]:
                    n[kind] += b - a
                    new += kind == 'blur'
        n['parts'] += new
        n['plates'] += bool(new) and not (Path(pdir) / 'blur' / f'plate-{Path(src).stem}.npz').exists()
        n['talking'] += size(spans)
        n['named'] += size(common_to(spans, named.get(src) or []))
        n['hidden'] += size(without(every[src][1], soft))
    return n


def seconds_for(left, speed=None, gpu=None):
    """About how long that takes, in seconds. speed: seconds a blurred frame, when measured here."""
    gpu = gpu_wanted() if gpu is None else gpu
    s = SPEED[bool(gpu)] if speed is None else speed
    slow = 1.0 if gpu else SPEED[False] / SPEED[True]
    if not left['blur'] and not left['sharp']:
        return 0.0
    return START_S + left['blur'] * s + left['sharp'] * SHARP_SPEED + slow * (left['parts'] * PART_S + left['plates'] * PLATE_S)


def state_file(pdir):
    return pdir / 'blur' / 'blur.json'


def sig(strength):
    return {'version': VERSION, 'model': MODEL, 'ratio': RATIO, 'step': STEP, 'strength': round(float(strength), 3),
            'edge': [EDGE_LO, EDGE_HI, GROW_PX, FEATHER_PX], 'key': [KEY_T0, KEY_T1, BAND_PX]}


def copy_file(pdir, src):
    return pdir / 'resolve' / 'media' / f'{Path(src).stem}.blur.mov'


def stat_of(path):
    """[size, modified time] of a file, to see later whether it changed (None when it is not there)."""
    try:
        st = Path(path).stat()
    except OSError:
        return None
    return [st.st_size, int(st.st_mtime)]


def unchanged(pdir, state, spans_by, want, strength, timeline, sound_for):
    """2.1.0: True when the blurred copies are already made for exactly these stretches: same strength and settings,
    the same recordings (size and date), the same stretches, the same sound, the copies still there. EK-022: and
    everything of you the video shows is blurred in them, the scenes he named are not."""
    if not state.get('on') or abs(float(state.get('strength') or 0) - float(strength)) > 1e-9:
        return False
    files = state.get('files') or {}
    if set(files) != set(spans_by):
        return False
    for src, spans in spans_by.items():
        f = files[src]
        m = next((x for x in timeline['media'].values() if x.get('path') == src), None)
        if m is None or f.get('sig') != want or f.get('sound') != str(sound_for(m)):
            return False
        if f.get('src') != stat_of(src) or f.get('spans') != [list(s) for s in spans]:
            return False
        if f.get('copy') and not Path(f['copy']).exists():
            return False
    named, _ = named_scenes(pdir, timeline)
    leave = {src: join((named.get(src) or []) + [x[:2] for x in files[src].get('skipped') or []]) for src in spans_by}
    see = seen_spans(timeline, spans_by, leave)
    for src in spans_by:
        blurred = blurred_in(files[src], float(rate(timeline['fps'])))
        if without(see[src][0], blurred) or common_to(blurred, named.get(src) or []):
            return False
    return True


def blurred_in(f, fps):
    """The frames of a recording that its copy (a row of blur.json's "files") shows blurred. A copy made before EK-022
    has no "sharp" list: all of it is."""
    if not f.get('copy'):
        return []
    return without([[int(round(a * fps)), int(round(b * fps))] for a, b, _ in f.get('map') or []],
                   [x[:2] for x in f.get('sharp') or []])


def made_before(work, want, sound):
    """The stretches already made in work/ (an interrupted run goes on where it stopped): kept when they were made
    the same way (made-with.json), else deleted. -> the stretches found with no one in front of the camera."""
    made = work / 'made-with.json'
    old = load_json(made, {}) or {}
    if old.get('sig') == want and old.get('sound') == str(sound):
        skipped = [list(x) for x in old.get('skipped') or []]
        looked = [list(x) for x in old.get('looked') or []]
    else:
        for p in [*work.glob('p*.mov'), *work.glob('s*.mov')]:
            p.unlink()
        skipped, looked = [], []
    save_json(made, {'sig': want, 'sound': str(sound), 'skipped': skipped, 'looked': looked})
    return skipped


def make(pdir, strength=None, quiet=False):
    """The blurred copies of every recording the edit's talking clips use; turns the blur on. EK-022: only where you are
    seen goes through the model; the rest of a stretch is packed as it was recorded, and a stretch with nothing to blur
    stays out of the copy (its clips show the recording)."""
    from .estimate import about
    from .export import CODECS, copies_wanted
    from .voice import sound_of
    cfg = settings()
    strength = float(cfg.get('background_blur_strength', STRENGTH) if strength is None else strength)
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json in {pdir.name}: run `python run.py cut {pdir.name}` first')
    project = load_json(pdir / 'project.json', {}) or {}
    fps = rate(timeline['fps'])
    need, _ = copies_wanted(project, cfg)
    state = load_json(state_file(pdir), {}) or {}
    want = sig(strength)
    files = {}
    spans_by = talking_spans(timeline)
    total_fr = sum(fb - fa for spans in spans_by.values() for fa, fb in spans)
    named, lost = named_scenes(pdir, timeline)
    for x in lost:
        print(f'   ! blur_keep_sharp: "{x}" is not in this edit (a line like L12-L18, or times of the recording like 2:10-2:25)')
    if unchanged(pdir, state, spans_by, want, strength, timeline, lambda m: sound_of(pdir, m)):
        if project.get('background_blur') is not True:  # (turned off since: on again, nothing to make)
            update_project(pdir, {'background_blur': True})
        if not quiet:
            print('-> nothing changed: the blurred copies are already made for this edit (the same recordings, '
                  'stretches and strength)', flush=True)
        return state
    if not quiet:
        print(f'-> background blur: {len(spans_by)} recording(s), {fmt_ts(total_fr / float(fps))} of your talking clips '
              f'(strength {strength:.2f})', flush=True)
    enc = encoder(CODECS[cfg.get('edit_copy_codec', 'dnxhr_lb')][0] if need else None)   # (it asks ffmpeg: after the check)
    sess = session()
    if not quiet:
        print('   the model runs on the ' + ('graphics card' if getattr(sess, 'on_gpu', False) else 'processor'), flush=True)
    sigma = strength_sigma(strength)
    t_start = time.time()
    faces = faces_seen(pdir)

    # first what every stretch is made of (the shots without him are found here, before the long part)
    jobs = []
    for src, spans in spans_by.items():
        m = next(x for x in timeline['media'].values() if x.get('path') == src)
        W0, H0 = int(m.get('width') or timeline['width']), int(m.get('height') or timeline['height'])
        W, H = work_size(W0, H0)
        sound = sound_of(pdir, m)
        work = work_dir(pdir, src)
        work.mkdir(parents=True, exist_ok=True)
        skipped = made_before(work, want, sound)
        looked = [list(x) for x in (load_json(work / 'made-with.json', {}) or {}).get('looked') or []]
        have = parts_made(work)
        seen_at = faces.get(Path(src).name)

        def plan():
            leave = join((named.get(src) or []) + [x[:2] for x in skipped])
            must, soft = seen_spans(timeline, {src: spans}, {src: leave}, cfg)[src]
            return [(span, tile(span, soft, must, leave, have)) for span in spans]
        tiles = plan()
        while True:
            new = [x for _, parts in tiles for x in parts or [] if x[2] == 'blur' and x[:2] not in have['blur']
                   and without([x[:2]], looked)]
            for a, b, _ in new:
                for t0, t1 in away(sess, src, a / float(fps), b / float(fps), W, H, seen_at, visible_only(cfg)):
                    g = [max(a, int(round(t0 * float(fps)))), min(b, int(round(t1 * float(fps))))]
                    if g != [a, b]:
                        g = common_to(to_the_cuts(timeline, src, [g]), [[a, b]])[0]
                    skipped.append([*g, 'no one in front of the camera'])
                    if not quiet:
                        print(f'   {fmt_ts(g[0] / float(fps))}-{fmt_ts(g[1] / float(fps))}: no one in front of the camera: '
                              'left as it is', flush=True)
                looked = join(looked + [[a, b]])
                save_json(work / 'made-with.json', {'sig': want, 'sound': str(sound), 'skipped': skipped, 'looked': looked})
            if not new:
                break
            tiles = plan()
        jobs.append((src, spans, sound, work, skipped, have, tiles, (W0, H0), (W, H)))

    # how much there is, and the time (a part only packed counts for less)
    light = SHARP_SPEED / SPEED[bool(getattr(sess, 'on_gpu', False))]
    every = [(x, x[:2] in j[5][x[2]]) for j in jobs for _, parts in j[6] for x in parts or []]
    size = {k: sum(x[1] - x[0] for x, _ in every if x[2] == k) for k in ('blur', 'sharp')}
    left = {k: sum(x[1] - x[0] for x, made in every if x[2] == k and not made) for k in ('blur', 'sharp')}
    left['parts'] = sum(x[2] == 'blur' and not made for x, made in every)
    left['plates'] = sum(any(x[2] == 'blur' and x[:2] not in j[5]['blur'] for _, parts in j[6] for x in parts or [])
                         and not (pdir / 'blur' / f'plate-{Path(j[0]).stem}.npz').exists() for j in jobs)
    speed = (state.get('offer') or {}).get('speed')     # (measured on this recording by --offer)
    total, to_make = (x['blur'] + light * x['sharp'] for x in (size, left))
    if not quiet:
        out_fr = total_fr - size['blur'] - size['sharp']
        print(f"   blurred: {fmt_ts(size['blur'] / float(fps))} where you are seen; as recorded: "
              f"{fmt_ts((size['sharp'] + out_fr) / float(fps))} (under full-screen clips, without you, or a scene you named)\n"
              f"   to make now: about {about(seconds_for(left, speed, getattr(sess, 'on_gpu', False)))}", flush=True)
    done_fr, said, t_run, before = [0.0], [0], time.time(), [0.0]

    def progress(nf, made=True):
        done_fr[0] += nf
        if not made:                                    # (made in an earlier run: no time spent now)
            before[0] += nf
        pct = int(done_fr[0] * 100 // max(1, total))
        if quiet or pct < said[0] + 5 or done_fr[0] <= before[0]:   # a line every 5 %
            return
        said[0] = pct
        el = time.time() - t_run
        rest = el / (done_fr[0] - before[0]) * max(0, to_make - (done_fr[0] - before[0]))
        print(f'   {pct} % ({fmt_ts(el)} so far, about {fmt_ts(rest)} left)', flush=True)

    for src, spans, sound, work, skipped, have, tiles, src_size, (W, H) in jobs:
        kept = [(span, parts) for span, parts in tiles if parts]
        if not quiet:
            print(f'-> {Path(src).name}: {len(spans)} stretch(es)'
                  + (f', {len(spans) - len(kept)} with nothing to blur (not copied)' if len(kept) < len(spans) else ''), flush=True)
        plate = None
        if any(x[2] == 'blur' and x[:2] not in have['blur'] for _, parts in kept for x in parts):
            plate = plate_for(pdir, sess, src, [[fa / float(fps), fb / float(fps)] for fa, fb in spans], W, H, quiet)
        for _, parts in kept:
            for fa, fb, kind in parts:
                part = part_file(work, fa, fb, kind)
                if part.exists():
                    progress((fb - fa) * (1 if kind == 'blur' else light), made=False)
                    continue
                tmp = part.with_name(part.stem + '.tmp.mov')
                if kind == 'blur':
                    blur_stretch(sess, src, sound, fa / float(fps), fb - fa, fps, tmp, src_size, enc, sigma, plate, progress)
                else:
                    sharp_stretch(src, sound, fa / float(fps), fb - fa, fps, tmp, enc)
                    progress((fb - fa) * light)
                tmp.replace(part)
        dst = copy_file(pdir, src)
        if kept:
            listing = ''.join(f"file '{part_file(work, *x).name}'\nduration {(x[1] - x[0]) / float(fps):.6f}\n"
                              for _, parts in kept for x in parts)
            (work / 'list.txt').write_text(listing, encoding='utf-8')
            tmp = dst.with_name(dst.stem + '.tmp.mov')
            r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(work / 'list.txt'),
                                '-c', 'copy', str(tmp)], capture_output=True, text=True, encoding='utf-8', errors='replace')
            if r.returncode != 0:
                tmp.unlink(missing_ok=True)
                die('joining the blurred stretches failed:\n' + r.stderr.strip()[-600:])
            try:
                replace_file(tmp, dst)
            except SystemExit:                  # 2.1.0: the copy is open in Resolve: leave nothing half-made behind
                tmp.unlink(missing_ok=True)
                die(f'Resolve is using the blur copy ({dst.name}): close Resolve, then run blur again '
                    f'(the blurred stretches are kept, so it goes fast)')
        cmap, at = [], 0
        for (fa, fb), _ in kept:                        # one row a stretch, whatever it is made of: a clip stays in one piece
            cmap.append([round(fa / float(fps), 6), round(fb / float(fps), 6), round(at / float(fps), 6)])
            at += fb - fa
        files[src] = {'copy': str(dst) if kept else None, 'map': cmap, 'skipped': skipped, 'sig': want,
                      'sound': str(sound), 'made': time.strftime('%Y-%m-%d %H:%M'), 'src': stat_of(src),
                      'spans': [list(s) for s in spans], 'named': named.get(src) or [],
                      'sharp': [x[:2] for _, parts in kept for x in parts if x[2] == 'sharp']}
        if not quiet and kept:
            print(f'   {dst.name}: {fmt_size(dst.stat().st_size)}', flush=True)
    took = time.time() - t_start
    told = state.get('offer') or {}                     # (the minutes he was told, when this run was all of it)
    offered = told.get('seconds') if (told.get('left') or {}).get('blur') == left['blur'] else None
    state = {'on': True, 'strength': strength, 'files': files, 'room': state.get('room'), 'offer': state.get('offer'),
             'took': {'seconds': round(took, 1), 'frames': left['blur'], 'packed': left['sharp'], 'parts': left['parts']}}
    save_json(state_file(pdir), state)
    update_project(pdir, {'background_blur': True})     # 2.1.0: fresh, so what changed meanwhile (the name) stays
    if not quiet:
        print(f'-> done in {fmt_ts(took)}' + (f' (said before: about {about(offered)})' if offered else '')
              + ': the talking clips (V1) point at the blurred copies in the '
              f'next export (python run.py export {pdir.name}); `blur {pdir.name} --off` turns it off', flush=True)
    return state


# ---------------------------------------------------------------- on by default (1.2.0)

def detail(rgb, alpha):
    """How busy the room around you is: the share of it that is edges (posters, shelves, things on a wall); a plain
    wall has almost none. rgb at the work size, alpha the model's outline of you."""
    import cv2
    g = cv2.cvtColor(plate_small(rgb), cv2.COLOR_RGB2GRAY)
    h, w = g.shape
    edges = cv2.Canny(g, 40, 120) > 0
    you = cv2.resize((alpha > 0.1).astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)
    room = cv2.dilate(you, np.ones((15, 15), np.uint8)) == 0
    if room.sum() < 0.1 * h * w:
        return None
    return float(edges[room].mean())


def room_check(pdir, timeline=None, sess=None, quiet=False):
    """Measures the room behind you at ROOM_MOMENTS moments of your talking clips and keeps it in blur/blur.json:
    {'detail', 'busy', 'moments'}; None when no talking clip shows you."""
    timeline = timeline or load_json(pdir / 'timeline.json')
    fps = rate(timeline['fps'])
    spans = [(src, fa / float(fps), fb / float(fps)) for src, sp in talking_spans(timeline).items() for fa, fb in sp]
    total = sum(b - a for _, a, b in spans)
    if total <= 0:
        return None
    moments = []
    for k in range(ROOM_MOMENTS):
        t = (k + 0.5) * total / ROOM_MOMENTS
        for src, a, b in spans:
            if t <= b - a:
                moments.append((src, a + t))
                break
            t -= b - a
    sess = sess or session()
    vals = []
    for src, t in moments:
        m = next(x for x in timeline['media'].values() if x.get('path') == src)
        W, H = work_size(int(m.get('width') or timeline['width']), int(m.get('height') or timeline['height']))
        proc = reader(src, max(0.0, t - 9 / float(fps)), 10, W, H)
        mt, rgb, alpha = outline(sess), None, None
        for j, rgb in enumerate(frames_of(proc, W, H)):
            for _ in range(WARM - 1 if j == 0 else 0):
                mt(rgb)
            alpha = mt(rgb)
        proc.wait()
        if alpha is not None and has_person(alpha):
            d = detail(rgb, alpha)
            if d is not None:
                vals.append(d)
    if not vals:
        return None
    room = {'detail': round(float(np.median(vals)), 4), 'busy': bool(np.median(vals) >= ROOM_BUSY),
            'moments': len(vals), 'checked': time.strftime('%Y-%m-%d %H:%M')}
    state = load_json(state_file(pdir), {}) or {}
    state['room'] = room
    save_json(state_file(pdir), state)
    return room


def mode(cfg=None):
    """settings "background_blur": "ask" (the default since EK-022), "auto", "always" or "off"."""
    cfg = settings() if cfg is None else cfg
    m = cfg.get('background_blur', 'ask')
    if m in (False, 'off', 'never'):
        return 'off'
    if m in (True, 'always', 'on'):
        return 'always'
    return 'auto' if m == 'auto' else 'ask'


def answer(pdir):
    """His answer for this video (project.json "background_blur"): True (blur it), False (no blur) or None (not asked)."""
    got = (load_json(Path(pdir) / 'project.json', {}) or {}).get('background_blur')
    return got if got in (True, False) else None


def wanted(pdir, cfg=None):
    """Is the blur wanted for this video? True / False / None (the room not measured yet). settings "background_blur":
    "ask" (EK-022, the owner, 2026-12-25: never by itself): only after his yes. "auto" (the default from 1.2.0 to 2.2.0:
    "if the background is not purely plain, then we should apply the blur filter by default"): when the room is busy;
    "always"; "off": never by itself. `blur --off` on a video wins."""
    m = mode(cfg)
    if answer(pdir) is False or m == 'off':
        return False
    if m == 'ask':
        return answer(pdir) is True
    if m == 'always':
        return True
    room = (load_json(state_file(pdir), {}) or {}).get('room')
    return None if not room else bool(room.get('busy'))


def minutes_for(timeline, gpu=None, pdir=None):
    """About how long `blur` takes for this edit, in minutes. pdir: without what is made already, and without what stays
    sharp there."""
    gpu = gpu_wanted() if gpu is None else gpu
    if pdir is not None:
        offer = (load_json(state_file(pdir), {}) or {}).get('offer') or {}
        sec = seconds_for(work_left(pdir, timeline), offer.get('speed'), gpu)
    else:
        sec = sum(b - a for _, soft in seen_spans(timeline).values() for a, b in soft) * SPEED[bool(gpu)]
    return max(1, int(round(sec / 60)))


def export_note(pdir, timeline, n_blur, cfg=None):
    """One line for export when the blur is wanted but not made, or not checked yet; '' otherwise. With "ask" nothing: he
    was asked when he approved the edit."""
    if n_blur or mode(cfg) == 'ask' or not talking_spans(timeline):
        return ''
    w = wanted(pdir, cfg)
    if w:
        return (f'   the room behind you is busy: blurred by default (your rule). Make it: python run.py blur {pdir.name} '
                f'(about {minutes_for(timeline, pdir=pdir)} minutes, alone, in the background), then export again; '
                f'`blur {pdir.name} --off` keeps the room as it is')
    if w is None:
        return (f'   is the room behind you plain? python run.py blur {pdir.name} --check (a few seconds): busy rooms are '
                'blurred by default (your rule)')
    return ''


BY_HAND = ('want it in one place only, by hand? In DaVinci Resolve (the free version too), on the Color page: draw a Power Window '
           '(the circle) around yourself, track it forward, and put the effect "Defocus Background" on the same node. The edge is '
           'soft and there is no automatic outline: Magic Mask is only in the paid Studio version')


# ---------------------------------------------------------------- using it

def source_of(m, t0, t1=None):
    """(file, second) to read a stretch t0-t1 of a recording from: its blurred copy when the copy holds the stretch
    (after attach), else the recording itself. For the saved video, the preview's cold open and the storyboard."""
    bt = blur_time(m, t0, t0 if t1 is None else t1)
    return (m['blur_copy'], bt[0]) if bt else (m['path'], t0)


def stretch_of(m, t0, t1):
    """Which stretch of the blurred copy holds t0-t1 (its index), or None."""
    for k, (a, b, _) in enumerate(m.get('blur_copy_map') or []):
        if a - 1e-6 <= t0 and t1 <= b + 1e-6:
            return k
    return None


def attach(pdir, timeline):
    """The blurred copies onto the timeline's media (m['blur_copy'], m['blur_copy_map']) when the blur is on and its
    copies exist; -> how many recordings got one."""
    project = load_json(pdir / 'project.json', {}) or {}
    state = load_json(state_file(pdir), {}) or {}
    n = 0
    for m in timeline['media'].values():
        for k in ('blur_copy', 'blur_copy_map', 'blur_sharp', 'blur_left'):
            m.pop(k, None)
        f = (state.get('files') or {}).get(m.get('path')) if project.get('background_blur') else None
        if f and f.get('copy') and os.path.exists(f['copy']) and m.get('kind') in (None, 'raw'):
            m['blur_copy'], m['blur_copy_map'] = f['copy'], f['map']
            left = join([x[:2] for x in [*(f.get('skipped') or []), *(f.get('named') or [])]])
            if f.get('sharp'):                          # EK-022: frames in the copy that are not blurred: hidden then ...
                m['blur_sharp'] = without([x[:2] for x in f['sharp']], left)
            if left:                                    # ... or left as recorded on purpose (without him, named)
                m['blur_left'] = left
            n += 1
    return n


def blur_time(m, t0, t1):
    """(start, end) in the blurred copy of a stretch t0-t1 of the recording, or None when it isn't in it."""
    for a, b, c in m.get('blur_copy_map') or []:
        if a - 1e-6 <= t0 and t1 <= b + 1e-6:
            return c + (t0 - a), c + (t1 - a)
    return None


def missing(timeline):
    """V1 clips of recordings with a blurred copy that show you unblurred: outside the copy (brought back with `keep`
    since), or in a part of it packed as recorded because a full-screen clip hid it then (EK-022: that clip was removed or
    made shorter since). Their count. A shot without you and a scene you named are meant to be sharp."""
    fps = float(rate(timeline['fps']))
    counted, n = set(), 0
    for it, m, see in shown_pieces(timeline, visible_only()):
        see = without(see, m.get('blur_left') or [])
        if not m.get('blur_copy') or not see:
            continue
        if blur_time(m, it['src_in'], it['src_out']) is not None:       # (one frame of rounding is no miss)
            see = without(see, [[a - 1, b + 1] for a, b in without(
                [[int(round(a * fps)), int(round(b * fps))] for a, b, _ in m['blur_copy_map']], m.get('blur_sharp') or [])])
        if see and str(see) not in counted:             # (the cold open shows a clip a second time: counted once)
            counted.add(str(see))
            n += 1
    return n


def changed_since(pdir, edit):
    """Do the Resolve files (edit: resolve/edit.json) show another picture than the blur as it is now? Blurred copies made
    after them, or copies still in them after a no: `resolve` makes the files again."""
    copies = list((Path(pdir) / 'resolve' / 'media').glob('*.blur.mov'))
    if answer(pdir) is True:
        return any(p.stat().st_mtime > Path(edit).stat().st_mtime for p in copies)
    return '.blur.mov' in Path(edit).read_text(encoding='utf-8', errors='replace')


def question_due(pdir, timeline):
    """EK-022: is the question about the blur still to be asked for this video? (the room not known to be plain)"""
    room = (load_json(state_file(pdir), {}) or {}).get('room')
    return mode() == 'ask' and answer(pdir) is None and not (room and not room.get('busy')) and bool(talking_spans(timeline))


def turn_off(pdir):
    update_project(pdir, {'background_blur': False})


# ---------------------------------------------------------------- his yes or no (EK-022)

def hard_moment(pdir, sess, timeline):
    """The moment of the edit whose edges are hardest to cut out (hair against the room, a raised hand, a movement): of
    OFFER_LOOKS moments spread over what the video shows of him, and his gestures, the one where the model is least sure
    along his outline. -> (the recording, frame, his outline there) or None when he is nowhere."""
    fps = float(rate(timeline['fps']))
    named, _ = named_scenes(pdir, timeline)
    see = [(path, a, b) for path, (must, _) in seen_spans(timeline, leave=named, cfg={'background_blur_visible_only': True}).items()
           for a, b in must]
    total = sum(b - a for _, a, b in see)
    looks = []
    for k in range(OFFER_LOOKS if total else 0):
        at = (k + 0.5) * total / OFFER_LOOKS
        for path, a, b in see:
            if at < b - a:
                looks.append((path, int(a + at)))
                break
            at -= b - a
    by_name = {Path(path).name: path for path, _, _ in see}
    media = {Path(m['path']).name: m for m in timeline['media'].values() if m.get('path')}
    hands = [g for g in (load_json(Path(pdir) / 'read' / 'marks.json', {}) or {}).get('moments') or []
             if 'hand' in str(g.get('kind')) or 'heart' in str(g.get('kind')) or 'thumbs' in str(g.get('kind'))]
    for g in hands[:40]:                                # (a gesture's clean second -> the clip on V1 -> the recording)
        f = int(round(float(g.get('peak') or 0) * fps))
        it = next((x for x in timeline['tracks']['V1'] if 'rec_f' in x and x['rec_f'] <= f < x['rec_f'] + x['len_f']), None)
        path = (timeline['media'].get((it or {}).get('media')) or {}).get('path')
        if it and by_name.get(Path(path).name) == path:
            at = int(round(Fraction(it["src_in"]).limit_denominator(100000) * rate(timeline["fps"]))) + f - it['rec_f']
            if any(p == path and a <= at < b for p, a, b in see):
                looks.append((path, at))
    if len(looks) > 2 * OFFER_LOOKS:                    # (many gestures: some of them)
        extra = looks[OFFER_LOOKS:]
        looks = looks[:OFFER_LOOKS] + extra[::max(1, len(extra) // OFFER_LOOKS)][:OFFER_LOOKS]

    def grab(x):
        path, f = x
        m = media[Path(path).name]
        W, H = work_size(int(m.get('width') or timeline['width']), int(m.get('height') or timeline['height']))
        proc = reader(path, max(0.0, (f - 5) / fps), 6, W, H, rate(timeline['fps']))
        got = list(frames_of(proc, W, H))
        proc.wait()
        return got
    best = None
    for (path, f), got in zip(looks, hw.together(grab, looks, min(3, hw.at_once()))):
        mt, alpha = outline(sess), None
        for j, rgb in enumerate(got):
            for _ in range(WARM - 1 if j == 0 else 0):
                mt(rgb)
            alpha = mt(rgb)
        if alpha is None or not has_person(alpha):
            continue
        unsure = float(((alpha > 0.05) & (alpha < 0.95)).mean())
        if best is None or unsure > best[0]:
            best = (unsure, path, f, alpha)
    return best[1:] if best else None


def one_frame(src, f, fps, W, H):
    """Frame f of a recording (or of a copy) at W x H, as the copy counts them."""
    proc = reader(src, f / float(fps), 1, W, H, fps)
    got = next(frames_of(proc, W, H), None)
    proc.stdout.close()
    proc.wait()
    return got


def edge_box(alpha, W, H):
    """Where to look closest: the box (x, y, w, h, on a W x H picture, a quarter of it wide) with the most unsure edge."""
    import cv2
    h, w = alpha.shape
    soft = ((alpha > 0.05) & (alpha < 0.95)).astype(np.float32)
    bw, bh = w // 4, h // 3
    near = cv2.boxFilter(soft, -1, (bw, bh), normalize=False, borderType=cv2.BORDER_CONSTANT)
    inner = near[bh // 2:h - bh // 2, bw // 2:w - bw // 2]
    y, x = np.unravel_index(int(inner.argmax()), inner.shape)
    kx, ky = W / w, H / h
    return int(x * kx), int(y * ky), int(bw * kx) // 2 * 2, int(bh * ky) // 2 * 2


def offer(pdir, strength=None):
    """EK-022: what he sees before his yes or no: one hard moment, really blurred, and the minutes. Writes blur/BEFORE.jpg,
    AFTER.jpg and EDGE.jpg (his edge there close up, before | after); changes nothing of the edit. -> what it found:
    {'ask': True/False, ...}."""
    import cv2
    from .estimate import about
    from .export import CODECS, copies_wanted
    from .voice import sound_of
    name = pdir.name
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json in {name}: run `python run.py cut {name}` first')
    cfg = settings()
    said = answer(pdir)
    if mode(cfg) == 'off':
        print('-> settings "background_blur" is "off": he is never asked (nothing to show)')
        return {'ask': False}
    if said is False:
        print(f'-> he said no blur for this video: nothing to ask (changed his mind: python run.py blur {name})')
        return {'ask': False}
    if attach(pdir, timeline) and not missing(timeline):
        print('-> the blurred copies of this edit are made already: nothing to ask')
        return {'ask': False}
    named, lost = named_scenes(pdir, timeline)
    for x in lost:
        print(f'   ! blur_keep_sharp: "{x}" is not in this edit')
    sess = session()
    state = load_json(state_file(pdir), {}) or {}
    room = state.get('room') or room_check(pdir, timeline, sess)
    if room is None:
        print('-> no clip shows him in front of the camera: nothing to blur, nothing to ask')
        return {'ask': False}
    if not room.get('busy') and said is None and mode(cfg) != 'always':
        print(f"-> the room behind him is plain ({room['detail']:.1%} of it edges; busy from {ROOM_BUSY:.1%}): no blur needed, "
              f'nothing to ask (he wants it anyway: python run.py blur {name})')
        return {'ask': False}
    hard = hard_moment(pdir, sess, timeline)
    if hard is None:
        print('-> he is nowhere to be seen in this edit (full-screen clips over all of it): nothing to blur, nothing to ask')
        return {'ask': False}
    src, f, alpha = hard
    fps = rate(timeline['fps'])
    m = next(x for x in timeline['media'].values() if x.get('path') == src)
    SW, SH = int(m.get('width') or timeline['width']), int(m.get('height') or timeline['height'])
    W, H = work_size(SW, SH)
    strength = float(cfg.get('background_blur_strength', STRENGTH) if strength is None else strength)
    out = pdir / 'blur'
    out.mkdir(parents=True, exist_ok=True)
    spans = [[a / float(fps), b / float(fps)] for a, b in talking_spans(timeline)[src]]
    plate = plate_for(pdir, sess, src, spans, W, H, quiet=True)
    need, _ = copies_wanted(load_json(pdir / 'project.json', {}) or {}, cfg)
    enc = encoder(CODECS[cfg.get('edit_copy_codec', 'dnxhr_lb')][0] if need else None)
    last = int(float(m.get('duration') or 1e9) * float(fps)) - 2
    n = min(int(round(OFFER_S * float(fps))), last)
    a = max(0, min(f - n // 2, last - n))
    tmp = out / 'offer.tmp.mov'
    ticks = [time.time()]
    try:
        # really made, as the copy would be: what he sees is what he gets, and the speed is this computer's now
        blur_stretch(sess, src, sound_of(pdir, m), a / float(fps), n, fps, tmp, (SW, SH), enc, strength_sigma(strength), plate,
                     lambda k: ticks.append(time.time()))
        took, size = time.time() - ticks[0], tmp.stat().st_size
        before, after = one_frame(src, f, fps, SW, SH), one_frame(tmp, f - a, fps, SW, SH)
    finally:
        tmp.unlink(missing_ok=True)
    if before is None or after is None:
        die('the pictures could not be read back from the recording')
    # the frames' own speed: from the first 60 made to the last (the start is counted per part)
    speed = (ticks[-1] - ticks[1]) / (60 * (len(ticks) - 2)) if len(ticks) > 2 else max(0.0, took - PART_S) / n
    left = work_left(pdir, timeline, cfg)
    sec = seconds_for(left, speed, getattr(sess, 'on_gpu', False))
    small = (min(1920, SW), int(round(min(1920, SW) * SH / SW / 2)) * 2)

    def save(pic, to):
        cv2.imwrite(str(to), cv2.cvtColor(pic, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
    save(cv2.resize(before, small, interpolation=cv2.INTER_AREA), out / 'BEFORE.jpg')
    save(cv2.resize(after, small, interpolation=cv2.INTER_AREA), out / 'AFTER.jpg')
    x, y, w, h = edge_box(alpha, SW, SH)
    save(np.hstack([before[y:y + h, x:x + w], np.full((h, 8, 3), 255, np.uint8), after[y:y + h, x:x + w]]), out / 'EDGE.jpg')
    seconds = float(fps)
    gb = (left['blur'] + left['sharp']) * size / n
    state = load_json(state_file(pdir), {}) or {}
    state['offer'] = {'at': time.strftime('%Y-%m-%d %H:%M'), 'src': src, 'frame': f, 'speed': round(speed, 4),
                      'seconds': round(sec, 1), 'left': left}
    save_json(state_file(pdir), state)
    print(f'-> {out / "BEFORE.jpg"}\n-> {out / "AFTER.jpg"}\n-> {out / "EDGE.jpg"}   (his edge close up, before | after)')
    print(f'   the hardest of the moments looked at: {Path(src).name} at {fmt_ts(f / seconds)}; strength {strength:.2f}')
    print(f"   the blur takes about {about(sec)} for this video, once: {fmt_ts(left['blur'] / seconds)} where he is seen"
          + (f"; {fmt_ts(left['hidden'] / seconds)} under full-screen clips stay as recorded" if left['hidden'] else '')
          + (f"; {fmt_ts(left['named'] / seconds)} he named stay sharp" if left['named'] else ''))
    import shutil
    free = shutil.disk_usage(pdir).free
    if 2.1 * gb > free:                                 # (the parts, kept for a second run, and the copy)
        print(f'   ! it needs about {fmt_size(2 * gb)} on this disk, free: {fmt_size(free)}')
    if said is True:
        print(f'-> he said yes already: python run.py blur {name}  (alone, in the background)')
        return {'ask': False, 'seconds': sec}
    print(f'-> ASK HIM: show the pictures and ask "Blur the room behind you? About {about(sec)}." '
          f'yes: python run.py blur {name}   no: python run.py blur {name} --off   '
          f'"yes, but not the scene where ...": blur {name} --keep-sharp "L12-L18", then blur {name}')
    return {'ask': True, 'seconds': sec}


def keep_sharp(pdir, text):
    """--keep-sharp: the scenes that stay as recorded, into project.json ("none" clears them)."""
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json in {pdir.name}: run `python run.py cut {pdir.name}` first')
    wishes = [] if text.strip().lower() in ('none', 'nothing', '') else [x.strip() for x in text.split(',') if x.strip()]
    found, lost = named_scenes(pdir, timeline, wishes)
    if lost:
        die(f'not in this edit: {", ".join(lost)} (a line like L12-L18, times of the recording like 2:10-2:25, or "part 2 '
            '0:30-0:50" for the second recording); nothing changed')
    update_project(pdir, {'blur_keep_sharp': wishes or None})
    fps = float(rate(timeline['fps']))
    if not wishes:
        print('-> no scene is kept sharp any more')
    for path, spans in found.items():
        for a, b in spans:
            print(f'-> stays as recorded: {Path(path).name} {fmt_ts(a / fps)}-{fmt_ts(b / fps)}')


# ---------------------------------------------------------------- the test stills

def test(pdir, strength=None, n=4):
    """Stills of n moments: before | after, and your outline close up (blur/test-*.jpg). Makes nothing else."""
    import cv2
    cfg = settings()
    strength = float(cfg.get('background_blur_strength', STRENGTH) if strength is None else strength)
    timeline = load_json(pdir / 'timeline.json')
    fps = rate(timeline['fps'])
    pieces = []
    for it in timeline['tracks']['V1']:
        m = timeline['media'].get(it['media']) or {}
        if m.get('kind') in (None, 'raw') and m.get('fps') and not m.get('polish'):
            pieces.append((it['src_out'] - it['src_in'], it, m))
    pieces.sort(key=lambda x: -x[0])
    pick = sorted(pieces[:max(n * 2, n)], key=lambda x: x[1]['rec_f'])[::2][:n] if len(pieces) > n else pieces
    out = pdir / 'blur'
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob('test-*.jpg'):
        old.unlink()
    sess = session()
    sigma = strength_sigma(strength)
    plates = {}
    for k, (_, it, m) in enumerate(pick, 1):
        SW, SH = int(m.get('width') or timeline['width']), int(m.get('height') or timeline['height'])
        W, H = work_size(SW, SH)
        if m['path'] not in plates:
            spans = [[fa / float(fps), fb / float(fps)] for fa, fb in talking_spans(timeline).get(m['path'], [])]
            plates[m['path']] = plate_for(pdir, sess, m['path'], spans, W, H, quiet=True)
        t = (it['src_in'] + it['src_out']) / 2
        mt = outline(sess)
        proc = reader(m['path'], t - 30 / float(fps), 30, W, H)
        rgb = alpha = None
        for j, rgb in enumerate(frames_of(proc, W, H)):
            if j == 0:
                for _ in range(WARM - 1):
                    mt(rgb)
            alpha = mt(rgb)
        proc.wait()
        if alpha is None:
            continue
        a = shape(alpha, rgb, plates[m['path']])
        bg = background(rgb, a, sigma)
        big = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t - 1 / float(fps):.6f}', '-i', m['path'], '-frames:v', '1',
                              '-vf', 'scale=in_color_matrix=bt709,format=rgb24', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                             capture_output=True).stdout
        orig = np.frombuffer(big, np.uint8)[:SW * SH * 3].reshape(SH, SW, 3)
        A = cv2.resize(a, (SW, SH), interpolation=cv2.INTER_CUBIC).clip(0, 1)[..., None]
        BG = cv2.resize(bg, (SW, SH), interpolation=cv2.INTER_CUBIC).astype(np.float32)
        after = (orig.astype(np.float32) * A + BG * (1 - A)).astype(np.uint8)
        half = (SW // 2, SH // 2)
        pair = np.hstack([cv2.resize(orig, half, interpolation=cv2.INTER_AREA), cv2.resize(after, half, interpolation=cv2.INTER_AREA)])
        cv2.imwrite(str(out / f'test-{k}-{fmt_ts(t).replace(":", "m")}.jpg'), cv2.cvtColor(pair, cv2.COLOR_RGB2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
        ys, xs = np.where(a > 0.5)                       # close up: your head and shoulders' edge, at full size
        if len(xs):
            cx = int(np.median(xs) * SW / W)
            top = int(ys.min() * SH / H)
            x0 = min(max(0, cx - SW // 4), SW - SW // 2)
            y0 = min(max(0, top - SH // 20), SH - SH // 2)
            close = np.hstack([orig[y0:y0 + SH // 2, x0:x0 + SW // 2], after[y0:y0 + SH // 2, x0:x0 + SW // 2]])
            close = cv2.resize(close, (close.shape[1] // 2, close.shape[0] // 2), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(out / f'test-{k}-close.jpg'), cv2.cvtColor(close, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
        print(f'   test {k}: {Path(m["path"]).name} at {fmt_ts(t)}' + ('' if has_person(alpha) else ' (no one in front of the camera: '
                                                                         'this stretch stays as it is)'), flush=True)
    print(f'-> {out}: before | after (and test-N-close.jpg: your edges at full size); strength {strength:.2f} '
          f'(settings "background_blur_strength", or --strength)')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--offer', action='store_true', help='one hard moment before and after, and the minutes: for your yes or '
                                                         'no; makes nothing else')
    ap.add_argument('--yes', action='store_true', help='your yes, kept for later; makes nothing now')
    ap.add_argument('--off', action='store_true', help='your no, or back to your original picture in the next export')
    ap.add_argument('--keep-sharp', default=None, metavar='SCENES', help='scenes that are not blurred: "L12-L18, 2:10-2:25" (lines, '
                                                                        'or times of the recording); "none" clears them')
    ap.add_argument('--test', action='store_true', help='stills of a few moments, before and after; nothing else')
    ap.add_argument('--check', action='store_true', help='is the room behind you busy or plain? a few seconds; makes nothing')
    ap.add_argument('--strength', type=float, default=None, help='0 (light) - 1 (strong); default settings '
                                                                  '"background_blur_strength" (0.5)')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.keep_sharp is not None:
        keep_sharp(pdir, a.keep_sharp)
        if not a.yes and not a.off:                     # (with --yes, his answer is kept too)
            return
    if a.off:
        turn_off(pdir)
        print(f'-> the background blur is off: the next export points at your original picture '
              f'(python run.py export {pdir.name}); the blurred copies stay until the clean-up')
        if mode() == 'ask':
            print('   ' + BY_HAND)
        return
    if a.yes:
        update_project(pdir, {'background_blur': True})
        print(f'-> kept: blur it, when the edit is approved (python run.py blur {pdir.name}); he is not asked again')
        return
    if a.offer:
        offer(pdir, a.strength)
        return
    if a.test:
        test(pdir, a.strength)
        return
    if a.check:
        check(pdir)
        return
    make(pdir, a.strength)


def check(pdir):
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json in {pdir.name}: run `python run.py cut {pdir.name}` first')
    room = room_check(pdir, timeline)
    if room is None:
        print('-> no talking clip shows you in front of the camera: nothing to blur')
        return
    w = wanted(pdir)
    say = f"{'busy' if room['busy'] else 'plain'} ({room['detail']:.1%} of it edges; busy from {ROOM_BUSY:.1%})"
    made = attach(pdir, timeline)
    if w and made:
        out = missing(timeline)
        print(f'-> the room behind you: {say}: blurred (the copies are made)'
              + (f'; {out} clip(s) brought back since: python run.py blur {pdir.name} makes only those' if out else ''))
    elif w:
        why = 'you said yes to the blur' if mode() == 'ask' else 'blurred by default (your rule)'
        print(f'-> the room behind you: {say}: {why}. Next: python run.py blur {pdir.name} '
              f'(about {minutes_for(timeline, pdir=pdir)} minutes; --test first for stills), alone, in the background')
    elif room['busy'] and mode() == 'ask' and answer(pdir) is None:
        print(f'-> the room behind you: {say}: never blurred by itself; you are asked when the edit is approved '
              f'(python run.py blur {pdir.name} --offer: one moment before and after, and the minutes)')
    elif room['busy']:
        print(f'-> the room behind you: {say}, but the blur is off for this video (blur --off, or settings '
              '"background_blur": "off")')
    else:
        print(f'-> the room behind you: {say}: no blur needed'
              + ('' if mode() == 'ask' else ' (settings "background_blur": "always" blurs anyway)'))


if __name__ == '__main__':
    main()
