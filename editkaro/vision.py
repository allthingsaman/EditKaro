"""Looking at pictures (Phases 2 and 3): faces and whose face it is, what a picture shows, and text on screen.

Claude never watches video. Code looks at single frames and gives Claude short facts and small contact sheets.

The models (all local, downloaded once into ~/.cache/editkaro/models, then offline; without one, that measure is
simply left out):
  - faces: YuNet (OpenCV model zoo, MIT, 0.2 MB) finds faces; SFace (OpenCV model zoo, Apache 2.0, 39 MB) turns a
    face into a fingerprint, so the same person can be recognised across a video (the host);
  - what a picture shows: SigLIP 2 base (Google, Apache 2.0) as ONNX files (onnx-community, 8-bit), run with
    onnxruntime, no PyTorch: the picture half (95 MB) and the text half (283 MB, loaded only for new descriptions:
    the descriptions' fingerprints are kept in a small cache file). A picture and a description that match get
    close fingerprints, so "a scene from a movie" or "Batman in the rain" can be scored on any frame;
  - text on screen: RapidOCR (Apache 2.0) with its small English models (copied from ClipKaro's subtitles.py, same
    owner, MIT: the reader never enlarges a picture, 6-40 ms a frame).
Research and versions: docs/research.md (section 10).
"""
import contextlib
import json
import os
import threading
import time
import urllib.request

import numpy as np

from . import card as hw
from .common import CACHE, settings

MODELS_DIR = CACHE / 'models'
SIGLIP_REPO = 'https://huggingface.co/onnx-community/siglip2-base-patch16-224-ONNX/resolve/' \
              'ba1f3b0843f24bc5417d38e19c37b287d719b2f4/'          # a fixed version (checked 2026-11-24)
MEANING_REPO = 'https://huggingface.co/cidcodes/indic-e5-small/resolve/ffd733c5a6bf7176ac423d683da51a1fae3462a8/'
MODELS = {
    'yunet': ('https://huggingface.co/opencv/face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx',
              'face_detection_yunet_2023mar.onnx', '0.2 MB'),
    'sface': ('https://huggingface.co/opencv/face_recognition_sface/resolve/main/face_recognition_sface_2021dec.onnx',
              'face_recognition_sface_2021dec.onnx', '39 MB'),
    'siglip-vision': (SIGLIP_REPO + 'onnx/vision_model_int8.onnx', 'siglip2-vision_model_int8.onnx', '95 MB'),
    # 2.1.2: the same half at full quality, for the graphics card (its answers are the original's; the 8-bit file's are
    # only about 0.63 like them: docs/research.md)
    'siglip-vision-card': (SIGLIP_REPO + 'onnx/vision_model_fp16.onnx', 'siglip2-vision_model_fp16.onnx', '186 MB'),
    'siglip-text': (SIGLIP_REPO + 'onnx/text_model_int8.onnx', 'siglip2-text_model_int8.onnx', '283 MB'),
    'siglip-tokenizer': (SIGLIP_REPO + 'tokenizer.json', 'siglip2-tokenizer.json', '34 MB'),
    # your face and hands (1.6.0, gestures.py): MediaPipe's hand models as the OpenCV model zoo converted them, and
    # HSEmotion's expression model (as ClipKaro uses it); fixed versions (checked 2026-12-13)
    'palm': ('https://huggingface.co/opencv/palm_detection_mediapipe/resolve/233e619dcea1759bf6de707b9b904fe30881ea55/'
             'palm_detection_mediapipe_2023feb.onnx', 'palm_detection_mediapipe_2023feb.onnx', '4 MB'),
    'hand': ('https://huggingface.co/opencv/handpose_estimation_mediapipe/resolve/4b2a0b446e5cf2f11fb6b2c7251091c035d2c1f7/'
             'handpose_estimation_mediapipe_2023feb.onnx', 'handpose_estimation_mediapipe_2023feb.onnx', '4 MB'),
    'expressions': ('https://raw.githubusercontent.com/sb-ai-lab/EmotiEffLib/af833487321c3efdcb1768a91a6c656a1986fdf6/'
                    'models/affectnet_emotions/onnx/enet_b0_8_best_vgaf.onnx', 'enet_b0_8_best_vgaf.onnx', '16 MB'),
    # the B-roll library's search by meaning (2.1.0, vision 010 phase 5, meaning.py): indic-e5-small v2, its int8 ONNX
    # file and its tokenizer; a fixed version (checked 2026-12-17)
    'meaning': (MEANING_REPO + 'onnx/model_quantized.onnx', 'indic-e5-small-v2-int8.onnx', '53 MB'),
    'meaning-tokenizer': (MEANING_REPO + 'tokenizer.json', 'indic-e5-small-v2-tokenizer.json', '5 MB'),
    # whose voice it is, in a talk with one microphone for two people (EK-029, whotalks.py): WeSpeaker's ResNet34, its makers' own
    # ONNX file, CC BY 4.0 (free also for videos that earn money); a fixed version (checked 2026-12-26)
    'who': ('https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM/resolve/f0c48c298fd835726c27956a5d617bad7115627e/'
            'voxceleb_resnet34_LM.onnx', 'voxceleb_resnet34_LM.onnx', '26 MB'),
}
SHA256 = {'who': '7bb2f06e9df17cdf1ef14ee8a15ab08ed28e8d0ef5054ee135741560df2ec068'}      # checked when it comes
SAME_PERSON = 0.36            # SFace: two faces with a fingerprint likeness (cosine) at least this are one person
                              # (OpenCV's own threshold is 0.363)
FACE_MIN = 0.04               # faces smaller than this share of the picture's height are left out
TEMPERATURE = 100.0           # descriptions' scores -> shares (like CLIP's softmax over the descriptions)
SMALL = 'siglip2-base-patch16-224-int8'      # which picture model made a fingerprint (frames.json "model")
FULL = 'siglip2-base-patch16-224-fp16'
CARD_SLOWEST = 0.1            # a "card" slower than this a picture (seconds) is no real one: the processor
_LOADED = {}


def model_file(name, quiet=False):
    """Local path of a model, downloading it (with retries) the first time. None if it can't be had."""
    url, fname, size = MODELS[name]
    path = MODELS_DIR / fname
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.part')
    for attempt in range(1, 4):
        try:
            if not quiet:
                print(f'   downloading the {name} model ({size}, first time only) ...', flush=True)
            with urllib.request.urlopen(url, timeout=60) as r, open(tmp, 'wb') as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            if name in SHA256:
                import hashlib
                if hashlib.sha256(tmp.read_bytes()).hexdigest() != SHA256[name]:
                    tmp.unlink()
                    raise ValueError('not the file it should be')
            tmp.replace(path)
            return path
        except Exception as e:                      # network trouble: retry, then give up quietly
            if not quiet:
                print(f'   ! {name} model download failed ({type(e).__name__}); retry {attempt}/3', flush=True)
            time.sleep(3 * attempt)
    return None


def card(quiet=True):
    """2.1.2 (the owner: "for any kind of work, if we can use the graphic card ... you should do that"): True when the
    models here run on the graphics card: Windows, settings "vision_gpu" not false, and this run's onnxruntime is the
    add-on `blur` uses too (DirectML; any make of card). Asked before onnxruntime is first loaded (`_ort`): a run that
    already loaded the other one stays on the processor. EDITKARO_CARD=off: the tests."""
    if 'card' not in _LOADED:
        _LOADED['card'] = False
        if os.name == 'nt' and os.environ.get('EDITKARO_CARD') != 'off' and settings().get('vision_gpu', True) is not False \
                and hw.chips.make() != 'off':
            try:
                from . import bgblur
                if bgblur.gpu_ready(quiet):
                    import onnxruntime
                    _LOADED['card'] = 'DmlExecutionProvider' in onnxruntime.get_available_providers()
            except Exception as e:                  # a broken add-on: the processor, as before
                print(f'   ! the graphics card add-on could not be loaded ({type(e).__name__}): the processor does it', flush=True)
    return _LOADED['card']


def _ort():
    """onnxruntime: the one that knows the graphics card when it is wanted and there, else the usual one."""
    card()
    import onnxruntime
    return onnxruntime


def _card_session(name):
    """A model on the graphics card, tried once; None when it can't (no real card, an old driver)."""
    path = model_file(name)
    if path is None:
        return None
    ort = _ort()
    if hw.chips.others():                           # EK-038: another make: only when it earned it (faster than the small model here)
        return hw.try_card(ort, path, 'the picture model') if hw.earned('pictures', path) else None

    def fast(s):
        x = np.zeros((4, 3, 224, 224), np.float32)
        s.run(['pooler_output'], {'pixel_values': x})
        t = time.perf_counter()
        s.run(['pooler_output'], {'pixel_values': x})
        return (time.perf_counter() - t) / len(x) <= CARD_SLOWEST
    return hw.try_card(ort, path, 'the picture model', trial=fast)


def _pictures():
    """(session, FULL or SMALL): SigLIP 2's picture half, on the graphics card at full quality, else the 8-bit one on
    the processor; None without either."""
    if 'pictures' not in _LOADED:
        s = _card_session('siglip-vision-card') if card() else None
        if s is None:
            s, kind = _session('siglip-vision'), SMALL
        else:
            kind = FULL
            hw.used('pictures', True)
        _LOADED['pictures'] = (s, kind) if s is not None else None
    return _LOADED['pictures']


def print_model():
    """Which model makes this run's picture fingerprints: FULL (on the card) or SMALL."""
    return (_pictures() or (None, SMALL))[1] if card() else SMALL


SMALL_MODELS = ('palm', 'hand', 'expressions')     # EK-016: one picture at a time, many times: card.model() chooses where


def here(name):
    """This model's file is on the computer already."""
    return (MODELS_DIR / MODELS[name][1]).exists()


def _options(ort):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 4) - 1))
    return opts


def open_small(name, again=False):
    """A small model where it is faster on this computer: the processor or the card."""
    return hw.model(model_file(name), name, hw.picture_exam(), _options, again)


def _session(name):
    if name in SMALL_MODELS and name not in _LOADED and model_file(name) is not None:
        _LOADED[name] = open_small(name)
    if name not in _LOADED:
        path = model_file(name)
        if path is None:
            _LOADED[name] = None
        else:
            ort = _ort()
            _LOADED[name] = ort.InferenceSession(str(path), _options(ort), providers=['CPUExecutionProvider'])
            hw.used('pictures' if name == 'siglip-vision' else name, False)
    return _LOADED[name]


# ---------------------------------------------------------------- faces

def faces(img, min_h=FACE_MIN):
    """The faces in a BGR picture: [(cx, cy, h, row)] with the centre and height as shares of the picture, biggest
    first; `row` is YuNet's own result (needed for the fingerprint). Each thread has a finder of its own (EK-016: one can
    look at only one picture at a time)."""
    import cv2
    me = threading.current_thread()
    key = 'yunet' if me is threading.main_thread() else f'yunet-{me.ident}'
    if key not in _LOADED:
        path = model_file('yunet')
        _LOADED[key] = cv2.FaceDetectorYN.create(str(path), '', (320, 320), 0.6, 0.3, 5000) if path else None
    det = _LOADED[key]
    if det is None:
        return []
    hw.used('faces', False)
    h, w = img.shape[:2]
    det.setInputSize((w, h))
    _, rows = det.detect(img)
    out = []
    for r in (rows if rows is not None else []):
        x, y, fw, fh = (float(v) for v in r[:4])
        if fh / h >= min_h:
            out.append(((x + fw / 2) / w, (y + fh / 2) / h, fh / h, r))
    return sorted(out, key=lambda f: -f[2])


def fingerprint(img, face):
    """A face's fingerprint (SFace, 128 numbers, length 1), or None."""
    import cv2
    if 'sface' not in _LOADED:
        path = model_file('sface')
        _LOADED['sface'] = cv2.FaceRecognizerSF.create(str(path), '') if path else None
    rec = _LOADED['sface']
    if rec is None:
        return None
    feat = rec.feature(rec.alignCrop(img, face[3])).flatten().astype(np.float32)
    n = float(np.linalg.norm(feat))
    return feat / n if n else None


def groups(prints, same=SAME_PERSON):
    """Group fingerprints into people: [group number per fingerprint] (None stays None). Each fingerprint joins
    the group whose average it is most like (at least `same`), else starts a new one."""
    centres, members, out = [], [], []
    for p in prints:
        if p is None:
            out.append(None)
            continue
        best, k = -1.0, None
        for j, c in enumerate(centres):
            s = float(np.dot(p, c / (np.linalg.norm(c) or 1)))
            if s > best:
                best, k = s, j
        if k is not None and best >= same:
            centres[k] = centres[k] + p
            members[k] += 1
            out.append(k)
        else:
            centres.append(p.copy())
            members.append(1)
            out.append(len(centres) - 1)
    return out


def host_group(found, duration):
    """The host among the face groups: the group seen in the most screen time, provided it appears across the
    whole video (in at least 3 of its 4 quarters). found: [(t, length, group)]. None when nobody qualifies."""
    time_by, quarters = {}, {}
    for t, ln, g in found:
        if g is None:
            continue
        time_by[g] = time_by.get(g, 0.0) + ln
        q0 = min(3, int(4 * t / max(duration, 1e-6)))
        q1 = min(3, int(4 * max(t, t + ln - 1e-6) / max(duration, 1e-6)))
        quarters.setdefault(g, set()).update(range(q0, q1 + 1))     # every quarter the shot covers
    ok = [g for g in time_by if len(quarters[g]) >= 3]
    return max(ok, key=lambda g: time_by[g]) if ok else None


# ---------------------------------------------------------------- what a picture shows (SigLIP 2)

def _pixels(imgs):
    import cv2
    out = np.empty((len(imgs), 3, 224, 224), np.float32)
    for i, img in enumerate(imgs):
        rgb = cv2.cvtColor(cv2.resize(img, (224, 224), interpolation=cv2.INTER_LINEAR), cv2.COLOR_BGR2RGB)
        out[i] = ((rgb.astype(np.float32) / 255.0 - 0.5) / 0.5).transpose(2, 0, 1)
    return out


def _unit(x):
    n = np.linalg.norm(x, axis=1, keepdims=True)
    n[n == 0] = 1
    return x / n


def image_prints(imgs, batch=16):
    """SigLIP 2 fingerprints of BGR pictures: an (n, 768) array (length 1 each), or None without the model."""
    got = _pictures()
    if got is None:
        return None
    if not len(imgs):
        return np.zeros((0, 768), np.float32)
    sess, kind = got
    out = []
    try:
        for i in range(0, len(imgs), batch):
            out.append(sess.run(['pooler_output'], {'pixel_values': _pixels(imgs[i:i + batch])})[0])
    except Exception as e:
        if kind != FULL:
            raise
        print(f'   ! the graphics card stopped ({type(e).__name__}): the processor does the pictures from here', flush=True)
        s = _session('siglip-vision')               # never half of a video by one model, half by the other
        _LOADED['pictures'] = (s, SMALL) if s is not None else None
        return image_prints(imgs, batch)
    return _unit(np.concatenate(out).astype(np.float32))


def _text_cache():
    path = MODELS_DIR / 'siglip2-text-prints.json'
    if 'text-cache' not in _LOADED:
        try:
            _LOADED['text-cache'] = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            _LOADED['text-cache'] = {}
    return _LOADED['text-cache'], path


def text_prints(texts):
    """SigLIP 2 fingerprints of descriptions: an (n, 768) array, or None without the model. Descriptions seen
    before come from a small cache file, so the 283 MB text model is loaded only for new ones."""
    cache, path = _text_cache()
    todo = [t for t in dict.fromkeys(texts) if t.lower() not in cache]
    if todo:
        sess = _session('siglip-text')
        tok_path = model_file('siglip-tokenizer')
        if sess is None or tok_path is None:
            return None
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(str(tok_path))       # pads to 64 and adds the end token itself
        tok.enable_truncation(64)
        ids = np.array([e.ids for e in tok.encode_batch([t.lower() for t in todo])], np.int64)
        vecs = _unit(sess.run(['pooler_output'], {'input_ids': ids})[0].astype(np.float32))
        for t, v in zip(todo, vecs):
            cache[t.lower()] = [round(float(x), 6) for x in v]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache), encoding='utf-8')
    return _unit(np.array([cache[t.lower()] for t in texts], np.float32))


def scores(img_prints, kinds):
    """How well each picture matches each kind: [{kind: share}] (shares add up to 1 per picture). kinds: {kind:
    [descriptions]}; a kind scores its best description."""
    names = list(kinds)
    texts = [d for k in names for d in kinds[k]]
    tp = text_prints(texts)
    if img_prints is None or tp is None:
        return None
    sims = img_prints @ tp.T
    per_kind = np.zeros((len(img_prints), len(names)), np.float32)
    j = 0
    for k, name in enumerate(names):
        n = len(kinds[name])
        per_kind[:, k] = sims[:, j:j + n].max(axis=1)
        j += n
    z = per_kind * TEMPERATURE
    z -= z.max(axis=1, keepdims=True)
    p = np.exp(z)
    p /= p.sum(axis=1, keepdims=True)
    return [{name: round(float(v), 3) for name, v in zip(names, row)} for row in p]


def likeness(img_prints, text):
    """How well each picture matches one description (cosine, about -0.1 to 0.3 for SigLIP 2): an array."""
    tp = text_prints([text])
    if img_prints is None or tp is None:
        return None
    return (img_prints @ tp[0]).astype(np.float32)


# ---------------------------------------------------------------- text on screen

@contextlib.contextmanager
def _other_card(path):
    """EK-038: the text reader opened in here runs on another make's card by its number, and only when it earned it (it hands its own
    "dml_ep_cfg" setting on in a form onnxruntime refuses, so the number is put in where it asks). NVIDIA, the processor: nothing changes."""
    if not hw.chips.others() or _LOADED.get('ocr-processor') or not card():
        yield
        return
    from . import modeltrials
    if not modeltrials.in_trial() and not hw.earned('words', path):
        _LOADED['ocr-processor'] = True
        yield
        return
    from rapidocr.inference_engine.onnxruntime.provider_config import ProviderConfig
    number, was = hw.chips.directml_number(_ort()), ProviderConfig.dml_ep_cfg
    ProviderConfig.dml_ep_cfg = lambda self: {'device_id': number}
    try:
        yield
    finally:
        ProviderConfig.dml_ep_cfg = was


def ocr_engine(side=960):
    """The text reader with the English models only (None when rapidocr isn't installed or its models can't be
    had). It looks at the picture at most `side` pixels on its longer side and never enlarges it."""
    key = f'ocr-{side}'
    if key not in _LOADED:
        try:
            _ort()                                  # (the one with the card first)
            from rapidocr import LangDet, LangRec, ModelType, OCRVersion, RapidOCR
            root = MODELS_DIR / 'ocr'
            root.mkdir(parents=True, exist_ok=True)
            with _other_card(root):
                _LOADED[key] = RapidOCR(params={
                    'Global.use_cls': False, 'Global.model_root_dir': str(root), 'Global.log_level': 'error',
                    'EngineConfig.onnxruntime.intra_op_num_threads': 2,
                    'EngineConfig.onnxruntime.use_dml': card() and not _LOADED.get('ocr-processor'),   # 2.1.2: the same words
                    'Det.lang_type': LangDet.EN, 'Det.ocr_version': OCRVersion.PPOCRV4, 'Det.model_type': ModelType.MOBILE,
                    'Det.limit_type': 'max', 'Det.limit_side_len': side,
                    'Rec.lang_type': LangRec.EN, 'Rec.ocr_version': OCRVersion.PPOCRV5, 'Rec.model_type': ModelType.MOBILE})
            hw.used('words', card() and not _LOADED.get('ocr-processor'))
        except Exception as e:
            print(f'   (text on screen not read: the text reader is not available: {type(e).__name__})')
            _LOADED[key] = None
    return _LOADED[key]


def read_text(img, min_score=0.6):
    """Text on a BGR picture: (share of the picture it covers, the words, [(x0, y0, x1, y1) boxes as shares])."""
    lines, area = _read(img, min_score)
    return area, ' '.join(t for t, _ in lines), [b for _, b in lines]


def read_lines(img, min_score=0.6):
    """Every piece of text on a BGR picture with its place: [(text, (x0, y0, x1, y1) as shares)] (EK-028)."""
    return _read(img, min_score)[0]


def _read(img, min_score):
    """([(text, box)], the share of the picture they cover)."""
    eng = ocr_engine()
    if eng is None:
        return [], 0.0
    h, w = img.shape[:2]
    try:
        res = eng(img)
    except Exception:
        if not card() or _LOADED.get('ocr-processor'):
            return [], 0.0
        _LOADED['ocr-processor'] = True             # the card stopped: the processor reads this one and the rest
        for k in [k for k in _LOADED if k.startswith('ocr-') and k != 'ocr-processor']:
            del _LOADED[k]
        return _read(img, min_score)
    boxes, txts, scs = getattr(res, 'boxes', None), getattr(res, 'txts', None), getattr(res, 'scores', None)
    if boxes is None or txts is None:
        return [], 0.0
    area, out = 0.0, []
    for b, t, s in zip(boxes, txts, scs if scs is not None else [1.0] * len(txts)):
        if s < min_score or not str(t).strip():
            continue
        xs, ys = [float(p[0]) for p in b], [float(p[1]) for p in b]
        x0, x1, y0, y1 = max(0.0, min(xs)), min(float(w), max(xs)), max(0.0, min(ys)), min(float(h), max(ys))
        area += (x1 - x0) * (y1 - y0) / (w * h)
        out.append((str(t).strip(), (round(x0 / w, 3), round(y0 / h, 3), round(x1 / w, 3), round(y1 / h, 3))))
    return out, round(float(min(1.0, area)), 4)
