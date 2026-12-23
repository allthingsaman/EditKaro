"""2.1.0 (vision 010 phase 5, the owner's yes of 17 Dec 2026: "approve the model download"): the B-roll library's
search by meaning, not only by words. "A sweet moment between Ram and Sita" finds the moment described as "Ram and Sita
smile at each other under a tree", and "Ram aur Sita ka pyaar" finds it too.

The model: indic-e5-small v2 (MIT licence, 47 M parameters; its int8 ONNX file, 53 MB, and its tokenizer, 5 MB,
downloaded once into EditKaro's models folder, a fixed version: vision.MODELS). It was trained so that Hinglish typed in
Roman letters lands near the same words in Hindi letters and in English. It also knows other Indian languages; EditKaro
only gives it Hindi, Hinglish and English (rule 7). onnxruntime and tokenizers were already installed.

Each moment of the library (who, what happens, the mood, the shot, the source's title) gets a vector of 384 numbers,
kept in the library's database (table `meanings`, made again only when the moment's words or the model change). A
place's words get one too; the closer two vectors (cosine), the closer the meaning. The library's ranking
(libraryfirst.Snapshot.ranks) joins this to the word search by Reciprocal Rank Fusion. Settings "library_meaning":
false = words alone, as before. The tests never load the model (EDITKARO_MEANING=off) unless a test asks for it."""
import hashlib
import os

import numpy as np

from . import card as hw
from .common import settings

MODEL_ID = 'indic-e5-small-v2-int8'     # in each vector's signature: another model makes them all again
DIM = 384
MAX_TOKENS = 128          # a moment is a line or two
BATCH = 32
_LOADED = {}


def on(cfg=None):
    """The search by meaning is wanted (settings "library_meaning", default true) and allowed (the tests: off)."""
    if os.environ.get('EDITKARO_MEANING') == 'off':
        return False
    return bool((settings() if cfg is None else cfg).get('library_meaning', True))


def _model(quiet=False):
    """(tokenizer, onnx session), loaded once; None when the model can't be had (no internet the first time)."""
    if 'model' in _LOADED:
        return _LOADED['model']
    got = None
    try:
        from . import vision
        mp, tp = vision.model_file('meaning', quiet), vision.model_file('meaning-tokenizer', quiet)
        if mp and tp:
            ort = vision._ort()                     # 2.1.2: never the other onnxruntime before the card's
            from tokenizers import Tokenizer
            tok = Tokenizer.from_file(str(tp))
            tok.enable_truncation(MAX_TOKENS)
            tok.enable_padding(pad_id=tok.token_to_id('<pad>') or 1, pad_token='<pad>')
            got = (tok, ort.InferenceSession(str(mp), providers=['CPUExecutionProvider']))
    except Exception as e:                              # a broken download, an old onnxruntime ...: words alone
        if not quiet:
            print(f'   ! the meaning model could not be loaded ({type(e).__name__}: {str(e)[:120]}): words alone', flush=True)
    if got:
        hw.used('meaning', False)
    _LOADED['model'] = got
    return got


def available(quiet=True):
    return _model(quiet) is not None


def embed(texts, kind='passage', quiet=True):
    """Unit vectors (float32, len(texts) x 384) for these texts, kind 'query' (a place's words) or 'passage' (a
    moment): e5's prefixes, the mean of the word vectors. None when the model can't be had."""
    m = _model(quiet)
    if m is None:
        return None
    tok, sess = m
    prefix = 'query: ' if kind == 'query' else 'passage: '
    out = []
    for i in range(0, len(texts), BATCH):
        enc = tok.encode_batch([prefix + (t or '') for t in texts[i:i + BATCH]])
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        h = sess.run(None, {'input_ids': ids, 'attention_mask': mask, 'token_type_ids': np.zeros_like(ids)})[0]
        v = (h * mask[..., None]).sum(1) / np.maximum(mask.sum(1, keepdims=True), 1)
        out.append((v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-12)).astype(np.float32))
    return np.vstack(out) if out else np.zeros((0, DIM), np.float32)


def moment_text(s, title=''):
    """The words a moment's vector is made from: who, what happens, its mood and shot, the source's title."""
    who = (s.get('who') or '').strip()
    body = f"{who}: {s.get('what') or ''}" if who else (s.get('what') or '')
    return f"{body} ({s.get('mood') or 'other'}, {s.get('shot') or ''}) - {title}".strip()


def sig(text):
    return hashlib.md5(f'{MODEL_ID}\n{text}'.encode('utf-8')).hexdigest()[:16]


def vectors(con, rows, quiet=False):
    """[(moment id, text)] -> {moment id: vector}: kept ones from the database, the missing or changed ones made now
    (and kept). con: a library connection that may write. {} when the model can't be had."""
    have = {}
    for mid, s, blob in con.execute('SELECT moment, sig, vec FROM meanings'):
        have[mid] = (s, blob)
    out, todo = {}, []
    for mid, text in rows:
        old = have.get(mid)
        if old and old[0] == sig(text):
            out[mid] = np.frombuffer(old[1], dtype=np.float16).astype(np.float32)
        else:
            todo.append((mid, text))
    if todo:
        if len(todo) > 200 and not quiet:
            print(f'   the meaning of {len(todo)} library moments (first time only, about half a minute) ...', flush=True)
        vecs = embed([t for _, t in todo], 'passage', quiet)
        if vecs is None:
            return {}
        con.execute('BEGIN IMMEDIATE')
        try:
            con.executemany('INSERT INTO meanings (moment, sig, vec) VALUES (?, ?, ?) ON CONFLICT(moment) DO UPDATE '
                            'SET sig = excluded.sig, vec = excluded.vec',
                            [(mid, sig(t), v.astype(np.float16).tobytes()) for (mid, t), v in zip(todo, vecs)])
            con.execute('COMMIT')
        except BaseException:
            con.execute('ROLLBACK')
            raise
        for (mid, _), v in zip(todo, vecs):
            out[mid] = v
    return out
