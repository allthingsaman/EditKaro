"""EK-047: the voice model speaks. This file runs in the model's OWN Python (voicemodel.py), never in EditKaro's: it imports nothing of
EditKaro. `say` starts it with a job file and reads what it prints ("@" and one JSON object a line).

    job: {"code", "weights": folders, "out": where the tries go, "takes": 4, "seed": 1,
          "voices": {id: {"clip": wav, "text": its exact words, "lang": "hi"|"en"} or {"named": "Jahnavi"}},
          "lines": [{"name", "voice": id, "text", "lang"}]}

The model's own page asks for a 12 GB card and Linux. This is a simpler way that needs 3.3 GB: its large part in 8 bits (one scale a
row), its table of words in the computer's memory, the four tries of a line at once. (Moved here from the tool that made EditKaro's demo
video, 26 Dec 2026; the sampling is the makers' own: Maya 2 Native, Apache-2.0.)
"""
import functools
import json
import sys
import time
from pathlib import Path

CUDA = 'cuda'


def tell(**fact):
    print('@' + json.dumps(fact, ensure_ascii=False), flush=True)


def main(job):
    sys.path[:] = [p for p in sys.path if Path(p or '.').resolve() != Path(__file__).resolve().parent]     # (EditKaro's files have names of their own)
    sys.path.insert(0, job['code'])
    import numpy as np
    import soundfile as sf
    import torch
    from torch import nn
    from torch.nn import functional as F
    from maya3.api import Ecapa, load_audio
    from maya3.prompt import NamedSpeakerBuilder, V5Builder, Voice
    from maya3.text import normalise_text
    from scripts import s2_serve_controls as S
    from transformers import MimiModel
    from tts.data.packing_v2 import PackerV2
    from tts.model import load_s3 as LS, tts_model_v2 as T
    from tts.model.backbone import Backbone
    from tts.model.depth_v2 import GROUP_OF_LEVEL
    from tts.tokens import AEOS_CLASS
    code, weights = Path(job['code']), Path(job['weights'])

    class Q8(nn.Module):
        """A layer's weights in 8 bits, one scale a row."""

        def __init__(self, lin):
            super().__init__()
            w = lin.weight.detach().to(CUDA).float()
            s = w.abs().amax(1, keepdim=True).clamp_min(1e-8) / 127
            self.register_buffer('w', (w / s).round().to(torch.int8), persistent=False)
            self.register_buffer('s', s.to(torch.bfloat16), persistent=False)
            self.b = None if lin.bias is None else nn.Parameter(lin.bias.detach().to(CUDA, torch.bfloat16), requires_grad=False)

        def forward(self, x):
            return F.linear(x, self.w.to(torch.bfloat16) * self.s, self.b)

    def load():
        T.Backbone = functools.partial(Backbone, dtype=torch.bfloat16)
        torch.set_default_dtype(torch.bfloat16)
        parts = {k[len(LS.MODEL_PREFIX):]: v for k, v in LS._load_safetensors(LS._safetensors_files(str(weights))).items()}
        cfg = json.loads((weights / 'maya3_config.json').read_text(encoding='utf-8'))['model']
        m = LS.build_eval_model({'backbone': str(weights / 'backbone'), 'attn': 'sdpa'}, cfg['speaker_anchor'], 1.0, True)
        m.load_state_dict(parts, strict=True, assign=True)
        del parts
        torch.set_default_dtype(torch.float32)
        m.eval().requires_grad_(False)
        lm = m.backbone.lm.model
        for layer in lm.layers:
            for part in (layer.self_attn, layer.mlp):
                for n, c in list(part.named_children()):
                    if isinstance(c, nn.Linear):
                        setattr(part, n, Q8(c))
            layer.to(CUDA)
        for part in (lm.norm, lm.rotary_emb, m.backbone.cb0_head, m.audio_in, m.speaker_anchor):
            part.to(CUDA)
        m.depth.to(CUDA, torch.float16)
        table = lm.embed_tokens
        m.backbone.embed_text = lambda ids: table(ids.cpu()).to(CUDA)
        return m

    t0 = time.time()
    m = load()
    mimi = MimiModel.from_pretrained(str(weights / 'mimi')).to(CUDA).eval()
    pack = PackerV2(m.backbone.tokenizer, m.backbone.token_ids, max_tokens=8192)
    prior = S.load_prior(str(code / 'configs' / 'text_frames_prior.json'))
    tell(loaded=round(time.time() - t0, 1), card_mb=round(torch.cuda.memory_allocated() / 1e6))
    ecapa = None

    @torch.inference_mode()
    def voice(name, v):
        nonlocal ecapa
        if v.get('named'):
            got = Voice(v['named'], 'named', builder=NamedSpeakerBuilder(), meta={'name': v['named']})
            got.prefix, got.spk_refs = None, np.zeros((1, 192), np.float32)
            nothing = True
        else:
            ecapa = ecapa or Ecapa(weights / 'ecapa', 'cpu')
            w = load_audio(v['clip'])
            codes = mimi.encode(torch.as_tensor(w, device=CUDA)[None, None], num_quantizers=32).audio_codes[0].cpu().numpy().astype(np.int64)
            got = Voice(name, 'icl_spk', clips=[{'text': v['text'], 'codes': codes, 'lang': v.get('lang', 'hi')}], ecapa=ecapa(w), builder=V5Builder())
            got.prefix, got.spk_refs = got.builder.prefix(pack, got), got.ecapa.reshape(1, 192)
            nothing = False
        got.mem = m.depth.spk_memory(torch.as_tensor(got.spk_refs, device=CUDA)[None].half(), 'ecapa', null_mask=torch.tensor([nothing], device=CUDA))
        got.rmask = torch.ones(1, 1, dtype=torch.bool, device=CUDA)
        return got

    @torch.inference_mode()
    def say(v, text, lang, n, seed, temp=.9, depth_temp=.7, rep=.8, top_k=64):
        """n tries of one line at once. -> [(sound at 24 kHz, did it end by itself)]"""
        g = torch.Generator(CUDA).manual_seed(seed)
        p, _ = S.prompt_from_example(v.builder.example(pack, v, text, lang), m, CUDA, torch.bfloat16, 32)
        long, _ = S.expected_frames(prior, lang, len(text))
        cap, low = int(2.0 * long + 50), max(4, int(.4 * long))
        h, past = m.backbone(p.to(torch.bfloat16).expand(n, -1, -1), use_cache=True)
        h = h[:, -1]
        mem, rm = v.mem.expand(n, -1, -1), v.rmask.expand(n, -1)
        D, out, done, ends = m.depth, [], torch.zeros(n, dtype=torch.bool, device=CUDA), [None] * n

        def pick(lg, t):
            return torch.multinomial(torch.where(lg < lg.topk(top_k, -1).values[:, -1:], -torch.inf, lg / t).softmax(-1), 1, generator=g).squeeze(-1)
        for t in range(cap):
            lg = m.backbone.cb0_logits(h).float()
            if out:                                     # (what was just said is a little less likely: no endless vowels)
                seen = torch.zeros_like(lg)
                seen.scatter_(1, torch.stack([o[:, 0] for o in out[-12:]], 1), 1.0)
                lg = lg - rep * seen
            if t < low:
                lg[:, AEOS_CLASS] = -torch.inf
            c0 = pick(lg, temp)
            for i in ((c0 == AEOS_CLASS) & ~done).nonzero().flatten().tolist():
                ends[i] = t
            done |= c0 == AEOS_CLASS
            if bool(done.all()):
                break
            c0 = torch.where(c0 == AEOS_CLASS, 0, c0)
            codes, hd = [c0], h.half()
            for level in range(1, 32):
                x = D._prefix(hd, torch.stack(codes, 1), level)
                codes.append(pick(D.heads[level - 1](D._run(x, GROUP_OF_LEVEL[level], mem, rm)).float(), depth_temp))
            fr = torch.stack(codes, -1)
            out.append(fr)
            h, past = m.backbone(m.audio_in.frames(fr, 32)[:, None].to(torch.bfloat16), past_key_values=past, use_cache=True)
            h = h[:, -1]
        C = torch.stack(out, -1)                        # tries, 32, frames
        del past
        return [(mimi.decode(C[i:i + 1, :, :ends[i] or C.shape[-1]])[0][0, 0].float().cpu().numpy(), ends[i] is not None) for i in range(n)]

    out = Path(job['out'])
    out.mkdir(parents=True, exist_ok=True)
    voices, at_once = {}, int(job.get('takes', 4))
    for line in job['lines']:
        t, vid = time.time(), line['voice']
        if vid not in voices:
            voices[vid] = voice(vid, job['voices'][vid])
        text, lang = line['text'], line.get('lang', 'hi')
        if any(c.isdigit() for c in text):              # "24 minute" is said as words, not as signs
            text = normalise_text(text, lang)
        got, seed = [], int(job.get('seed', 1))
        while len(got) < int(job.get('takes', 4)):
            n = min(at_once, int(job.get('takes', 4)) - len(got))
            try:
                got += say(voices[vid], text, lang, n, seed + 1000 * len(got))
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache()
                if n == 1:
                    raise
                at_once = max(1, n // 2)                # (a long line: fewer tries at once)
        takes = []
        for k, (w, ended) in enumerate(got):
            f = out / f'{line["name"]}-{seed}{"abcdefghijklmnop"[k]}.wav'
            sf.write(f, w, 24000)
            takes.append({'file': str(f), 'seconds': round(len(w) / 24000, 2), 'ended': ended})
        tell(line=line['name'], spoken=text, takes=takes, seconds=round(time.time() - t, 1))
    tell(done=True, peak_mb=round(torch.cuda.max_memory_allocated() / 1e6), held_mb=round(torch.cuda.max_memory_reserved() / 1e6))


if __name__ == '__main__':
    try:
        main(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))
    except Exception as e:                              # noqa: BLE001 (EditKaro says it in plain words)
        tell(error=f'{type(e).__name__}: {" ".join(str(e).split())[:300]}')
        sys.exit(1)
