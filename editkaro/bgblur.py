"""1.1.5: the background behind you blurred, you sharp (the owner, seventh look: "the background distracts the attention
from my face to the background ... adjust the opacity intelligently so it shouldn't blur my body edges"; only "my
videos in which I speak in front of the camera", never the B-roll or other clips).

    python run.py blur <project> --test     stills of a few moments, before and after (blur/test-*.jpg); nothing else
    python run.py blur <project>            the blurred copies of the clips where you talk (long: in the background)
    python run.py blur <project> --off      back to your original picture (the copies stay until the clean-up)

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
import subprocess
import time
import urllib.request
from fractions import Fraction
from pathlib import Path

import numpy as np

from .common import CACHE, die, fmt_size, fmt_ts, load_json, project_dir, rate, replace_file, save_json, settings, update_project

MODEL = 'rvm_resnet50_fp32'
MODEL_URL = 'https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_resnet50_fp32.onnx'
MODEL_SHA256 = '25db300fcb6ee27f941a1b52c97856e8d1f13c7f35817f81a612f89af0e8a85c'
MODEL_SIZE = '107 MB'
VERSION = 3                 # of the way a copy (and the plate) is made: one made another way is made again
WORK_W = 1920               # the model sees the picture this wide (and the outline is drawn at this size)
RATIO = 0.25                # ... and looks for you at a quarter of that (480 x 270; the owner's choice of four, 1.1.5)
STEP = 2                    # the model looks at every STEP-th frame; the ones between get the outline of both sides
WARM = 6                    # the first frame of a stretch is shown this often first (the model follows you over time)
HANDLE_S = 0.5              # seconds of room made around each used stretch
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
    import onnxruntime as ort
    model = str(model_file())
    if gpu and 'DmlExecutionProvider' in ort.get_available_providers():
        so = ort.SessionOptions()
        so.enable_mem_pattern = False                    # DirectML's own requirements
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        try:
            s = ort.InferenceSession(model, so, providers=['DmlExecutionProvider', 'CPUExecutionProvider'])
            s.on_gpu = True
            return s
        except Exception as e:                           # an old driver, no card: the processor
            print(f'   ! the graphics card could not run the model ({type(e).__name__}): the processor does it', flush=True)
    s = ort.InferenceSession(model, providers=['CPUExecutionProvider'])
    s.on_gpu = False
    return s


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


def hwaccel(src):
    """['-hwaccel', 'cuda'] when ffmpeg decodes this recording on the NVIDIA card (saves the processor for the model)."""
    if str(src) not in _HW:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-hwaccel', 'cuda', '-i', str(src), '-frames:v', '2', '-f', 'null', '-'],
                           capture_output=True)
        _HW[str(src)] = ['-hwaccel', 'cuda'] if r.returncode == 0 and not r.stderr.strip() else []
    return _HW[str(src)]


_HW = {}
_NVENC = None


def encoder(codec_args=None):
    """The copy's picture format: the edit copies' (where Resolve needs edit copies), else H.265 on the NVIDIA encoder
    (else H.264 on the processor)."""
    global _NVENC
    if codec_args:
        return list(codec_args)
    if _NVENC is None:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=256x144:d=0.1', '-c:v', 'hevc_nvenc',
                            '-f', 'null', '-'], capture_output=True)
        _NVENC = r.returncode == 0
    if _NVENC:
        return ['-c:v', 'hevc_nvenc', '-preset', 'p5', '-tune', 'hq', '-rc', 'vbr', '-cq', '18', '-b:v', '0',
                '-maxrate', '150M', '-bufsize', '300M', '-pix_fmt', 'yuv420p', '-tag:v', 'hvc1']
    return ['-c:v', 'libx264', '-preset', 'fast', '-crf', '16', '-pix_fmt', 'yuv420p']


def reader(src, t0, n, W, H, fps=None):
    """ffmpeg -> n RGB frames at W x H from t0 (BT.709, as the camera wrote them). fps: at that steady rate, frames
    picked by their time (a phone's frames come a little unevenly: as the edit copies do, 0.10.0)."""
    steady = f'fps={fps.numerator}/{fps.denominator},' if fps else ''
    return subprocess.Popen(['ffmpeg', '-v', 'error', *hwaccel(src), '-ss', f'{t0:.6f}', '-i', str(src),
                             '-vf', f'{steady}scale={W}:{H}:flags=area:in_color_matrix=bt709,format=rgb24', '-frames:v', str(n),
                             '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def frames_of(proc, W, H):
    size = W * H * 3
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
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
    pics, masks = [], []
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    for k in range(PLATE_SAMPLES):
        at = (k + 0.5) * total / PLATE_SAMPLES
        for a, b in spans:
            if at <= b - a:
                t = a + at
                break
            at -= b - a
        m = Matte(sess)
        proc = reader(src, max(0.0, t - 0.1), 4, W, H)
        last = alpha = None
        for rgb in frames_of(proc, W, H):
            alpha, last = m(rgb), rgb
        proc.wait()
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
        m = Matte(sess)
        proc = reader(src, a + f * (b - a), 1, W, H)
        alpha = None
        for rgb in frames_of(proc, W, H):
            for _ in range(WARM):
                alpha = m(rgb)
        proc.wait()
        seen += alpha is not None and has_person(alpha)
    return seen >= 2


def blur_stretch(sess, src, sound, t0, n, fps, dst, src_size, enc, sigma, plate=None, progress=None):
    """One stretch of a recording (n frames from t0) with the background blurred -> dst (a .mov with the sound)."""
    SW, SH = src_size
    W, H = work_size(SW, SH)
    dur = n / float(fps)
    other = sound and str(sound) != str(src)
    ins = ['-ss', f'{t0:.6f}', '-i', str(src)]
    if other:
        ins += ['-ss', f'{t0:.6f}', '-t', f'{dur:.6f}', '-i', str(sound)]
    pipe_in = 2 if other else 1
    amap = (['-map', '1:a:0', '-ac', '2', '-af', 'alimiter=limit=0.97:level=false:latency=1'] if other else ['-map', '0:a?'])
    # (both pictures counted frame by frame from 0: the recording's at a steady rate, as the reader gives them)
    pts = f'setpts=N*{fps.denominator}/{fps.numerator}/TB'
    graph = (f'[{pipe_in}:v]{pts},scale={SW}:{SH}:flags=bicubic:out_color_matrix=bt709:out_range=tv,format=yuva420p,'
             f'split[bgl][ml];[ml]alphaextract[m];[0:v]fps={fps.numerator}/{fps.denominator},{pts},format=yuv420p[o];'
             f'[o][m]alphamerge[fg];[bgl]format=yuv420p[bg];[bg][fg]overlay=format=yuv420,format=yuv420p[v]')
    err = open(Path(dst).with_suffix('.log'), 'w', encoding='utf-8')
    out = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', *hwaccel(src), *ins, '-f', 'rawvideo', '-pix_fmt', 'rgba',
                            '-s', f'{W}x{H}', '-framerate', f'{fps.numerator}/{fps.denominator}', '-i', '-',
                            '-filter_complex', graph, '-map', '[v]', *amap, '-frames:v', str(n), '-fps_mode', 'cfr',
                            '-r', f'{fps.numerator}/{fps.denominator}', *enc,
                            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
                            '-c:a', 'pcm_s16le', '-ar', '48000', '-t', f'{dur:.6f}', str(dst)],
                           stdin=subprocess.PIPE, stderr=err)
    import cv2
    import queue
    import threading
    from concurrent.futures import ThreadPoolExecutor
    m = Matte(sess)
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

def talking_spans(timeline):
    """{recording path: [[a, b], ...]}: the stretches of your recordings the edit shows on V1 (the cold open's tail
    too), HANDLE_S around each, merged. Only recordings (never B-roll, pictures, the held frame or the outro file)."""
    fps = rate(timeline['fps'])
    from .timeline import cold_open_tails
    items = list(timeline['tracks']['V1']) + [p for t in cold_open_tails(timeline.get('cold_open')) for p in t]
    by = {}
    for it in items:
        m = timeline['media'].get(it.get('media')) or {}
        if m.get('kind') not in (None, 'raw') or not m.get('fps') or m.get('polish'):
            continue
        dur = float(m.get('duration') or 1e9)
        a, b = max(0.0, float(it['src_in']) - HANDLE_S), min(dur, float(it['src_out']) + HANDLE_S)
        by.setdefault(m['path'], []).append([a, b])
    out = {}
    for path, spans in by.items():
        spans.sort()
        merged = []
        for a, b in spans:
            if merged and a <= merged[-1][1] + 2 * HANDLE_S:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        fr = []
        for a, b in merged:                              # whole frames
            fa, fb = int(round(Fraction(a).limit_denominator(100000) * fps)), int(round(Fraction(b).limit_denominator(100000) * fps))
            fr.append([fa, fb])
        out[path] = fr
    return out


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
    the same recordings (size and date), the same stretches, the same sound, the copies still there."""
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
    return True


def made_before(work, want, sound):
    """The stretches already made in work/ (an interrupted run goes on where it stopped): kept when they were made
    the same way (made-with.json), else deleted. -> the stretches found with no one in front of the camera."""
    made = work / 'made-with.json'
    old = load_json(made, {}) or {}
    if old.get('sig') == want and old.get('sound') == str(sound):
        skipped = [list(x) for x in old.get('skipped') or []]
    else:
        for p in work.glob('p*.mov'):
            p.unlink()
        skipped = []
    save_json(made, {'sig': want, 'sound': str(sound), 'skipped': skipped})
    return skipped


def make(pdir, strength=None, quiet=False):
    """The blurred copies of every recording the edit's talking clips use; turns the blur on."""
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
    if not quiet:
        print(f'-> background blur: {len(spans_by)} recording(s), {fmt_ts(total_fr / float(fps))} of your talking clips '
              f'(strength {strength:.2f})', flush=True)
    from .voice import sound_of as _sound_of
    if unchanged(pdir, state, spans_by, want, strength, timeline, lambda m: _sound_of(pdir, m)):
        if not quiet:
            print('-> nothing changed: the blurred copies are already made for this edit (the same recordings, '
                  'stretches and strength)', flush=True)
        return state
    enc = encoder(CODECS[cfg.get('edit_copy_codec', 'dnxhr_lb')][0] if need else None)   # (it asks ffmpeg: after the check)
    sess = session()
    if not quiet:
        print('   the model runs on the ' + ('graphics card' if getattr(sess, 'on_gpu', False) else 'processor'), flush=True)
    sigma = strength_sigma(strength)
    done_fr, said, t_start, before = [0], [0], time.time(), [0]

    def progress(nf, made=True):
        done_fr[0] += nf
        if not made:                                    # (made in an earlier run: no time spent now)
            before[0] += nf
        pct = done_fr[0] * 100 // max(1, total_fr)
        if quiet or pct < said[0] + 5 or done_fr[0] <= before[0]:   # a line every 5 %
            return
        said[0] = pct
        el = time.time() - t_start
        left = el / (done_fr[0] - before[0]) * max(0, total_fr - done_fr[0])
        print(f'   {done_fr[0] * 100 // max(1, total_fr)} % ({fmt_ts(el)} so far, about {fmt_ts(left)} left)', flush=True)

    for src, spans in spans_by.items():
        m = next(x for x in timeline['media'].values() if x.get('path') == src)
        W0, H0 = int(m.get('width') or timeline['width']), int(m.get('height') or timeline['height'])
        W, H = work_size(W0, H0)
        sound = sound_of(pdir, m)
        work = pdir / 'resolve' / 'media' / f'.{Path(src).stem}.blur-parts'
        work.mkdir(parents=True, exist_ok=True)
        made = work / 'made-with.json'
        skipped = made_before(work, want, sound)
        if not quiet:
            print(f'-> {Path(src).name}: {len(spans)} stretch(es)', flush=True)
        secs = [[fa / float(fps), fb / float(fps)] for fa, fb in spans]
        plate = None
        kept = []
        todo = [(fa, fb) for fa, fb in spans if not (work / f'p{fa}-{fb}.mov').exists()
                and [fa, fb] not in [s[:2] for s in skipped]]
        if todo:
            plate = plate_for(pdir, sess, src, secs, W, H, quiet)
        for fa, fb in spans:
            part = work / f'p{fa}-{fb}.mov'
            if [fa, fb] in [s[:2] for s in skipped]:
                continue
            if not part.exists():
                a, b = fa / float(fps), fb / float(fps)
                if not stretch_has_person(sess, src, a, b, W, H):
                    skipped.append([fa, fb, 'no one in front of the camera'])
                    save_json(made, {'sig': want, 'sound': str(sound), 'skipped': skipped})
                    if not quiet:
                        print(f'   {fmt_ts(a)}-{fmt_ts(b)}: no one in front of the camera: left as it is', flush=True)
                    progress(fb - fa)
                    continue
                tmp = part.with_name(part.stem + '.tmp.mov')
                blur_stretch(sess, src, sound, a, fb - fa, fps, tmp, (W0, H0), enc, sigma, plate, progress)
                tmp.replace(part)
            else:
                progress(fb - fa, made=False)
            kept.append([fa, fb])
        dst = copy_file(pdir, src)
        if kept:
            listing = ''.join(f"file 'p{fa}-{fb}.mov'\n" for fa, fb in kept)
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
        for fa, fb in kept:
            cmap.append([round(fa / float(fps), 6), round(fb / float(fps), 6), round(at / float(fps), 6)])
            at += fb - fa
        files[src] = {'copy': str(dst) if kept else None, 'map': cmap, 'skipped': skipped, 'sig': want,
                      'sound': str(sound), 'made': time.strftime('%Y-%m-%d %H:%M'), 'src': stat_of(src),
                      'spans': [list(s) for s in spans]}
        if not quiet and kept:
            print(f'   {dst.name}: {fmt_size(dst.stat().st_size)}', flush=True)
    state = {'on': True, 'strength': strength, 'files': files, 'room': state.get('room')}
    save_json(state_file(pdir), state)
    update_project(pdir, {'background_blur': True})     # 2.1.0: fresh, so what changed meanwhile (the name) stays
    if not quiet:
        print(f'-> done in {fmt_ts(time.time() - t_start)}: the talking clips (V1) point at the blurred copies in the '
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
        mt, rgb, alpha = Matte(sess), None, None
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


def wanted(pdir, cfg=None):
    """Is the blur wanted for this video? True / False / None (the room not measured yet). The owner (2026-12-12):
    "If the background is not purely plain, then we should apply the blur filter by default, and only when the user
    asks not to, we don't." settings "background_blur": "auto" (the default: when the room is busy), "always", "off"
    (never by itself, as before 1.2.0); `blur --off` on a video wins."""
    cfg = settings() if cfg is None else cfg
    project = load_json(pdir / 'project.json', {}) or {}
    if project.get('background_blur') is False:
        return False
    mode = cfg.get('background_blur', 'auto')
    if mode in (False, 'off', 'never'):
        return False
    if mode in (True, 'always', 'on'):
        return True
    room = (load_json(state_file(pdir), {}) or {}).get('room')
    return None if not room else bool(room.get('busy'))


def minutes_for(timeline, gpu=None):
    """About how long `blur` takes for this edit, in minutes."""
    fps = rate(timeline['fps'])
    n = sum(fb - fa for sp in talking_spans(timeline).values() for fa, fb in sp)
    gpu = gpu_wanted() if gpu is None else gpu
    return max(1, int(round(n * SPEED[bool(gpu)] / 60)))


def export_note(pdir, timeline, n_blur, cfg=None):
    """One line for export when the blur is wanted but not made, or not checked yet; '' otherwise."""
    if n_blur or not talking_spans(timeline):
        return ''
    w = wanted(pdir, cfg)
    if w:
        return (f'   the room behind you is busy: blurred by default (your rule). Make it: python run.py blur {pdir.name} '
                f'(about {minutes_for(timeline)} minutes, alone, in the background), then export again; '
                f'`blur {pdir.name} --off` keeps the room as it is')
    if w is None:
        return (f'   is the room behind you plain? python run.py blur {pdir.name} --check (a few seconds): busy rooms are '
                'blurred by default (your rule)')
    return ''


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
        m.pop('blur_copy', None)
        m.pop('blur_copy_map', None)
        f = (state.get('files') or {}).get(m.get('path')) if project.get('background_blur') else None
        if f and f.get('copy') and os.path.exists(f['copy']) and m.get('kind') in (None, 'raw'):
            m['blur_copy'], m['blur_copy_map'] = f['copy'], f['map']
            n += 1
    return n


def blur_time(m, t0, t1):
    """(start, end) in the blurred copy of a stretch t0-t1 of the recording, or None when it isn't in it."""
    for a, b, c in m.get('blur_copy_map') or []:
        if a - 1e-6 <= t0 and t1 <= b + 1e-6:
            return c + (t0 - a), c + (t1 - a)
    return None


def missing(timeline):
    """V1 clips of recordings with a blurred copy that lie outside it (brought back with `keep` since): their count."""
    n = 0
    for it in timeline['tracks']['V1']:
        m = timeline['media'].get(it['media']) or {}
        if m.get('blur_copy') and blur_time(m, it['src_in'], it['src_out']) is None:
            n += 1
    return n


def turn_off(pdir):
    project = load_json(pdir / 'project.json', {}) or {}
    project['background_blur'] = False
    save_json(pdir / 'project.json', project)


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
        mt = Matte(sess)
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
    ap.add_argument('--test', action='store_true', help='stills of a few moments, before and after; nothing else')
    ap.add_argument('--off', action='store_true', help='back to your original picture in the next export')
    ap.add_argument('--check', action='store_true', help='is the room behind you busy (blurred by default) or plain? '
                                                         'a few seconds; makes nothing')
    ap.add_argument('--strength', type=float, default=None, help='0 (light) - 1 (strong); default settings '
                                                                  '"background_blur_strength" (0.5)')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.off:
        turn_off(pdir)
        print(f'-> the background blur is off: the next export points at your original picture '
              f'(python run.py export {pdir.name}); the blurred copies stay until the clean-up')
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
        print(f'-> the room behind you: {say}: blurred by default (your rule). Next: python run.py blur {pdir.name} '
              f'(about {minutes_for(timeline)} minutes; --test first for stills), alone, in the background')
    elif room['busy']:
        print(f'-> the room behind you: {say}, but the blur is off for this video (blur --off, or settings '
              '"background_blur": "off")')
    else:
        print(f'-> the room behind you: {say}: no blur needed (settings "background_blur": "always" blurs anyway)')


if __name__ == '__main__':
    main()
