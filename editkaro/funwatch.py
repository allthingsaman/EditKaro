"""What makes an edited video fun, laid out so that a helper can name it (EK-040 phase 1). A tool for whoever builds EditKaro, not for an edit.

    python -m editkaro.funwatch <video.mp4> --out <folder> [--info video.info.json] [--words]

Code finds what can be measured: the seconds people replay the most (YouTube's own curve, in yt-dlp's info), white flashes, frozen
pictures, sudden sounds that are neither a voice nor the game's usual noise, and how loud they are against the voice. The pictures
(one every two seconds, sheets of 36) and the words lie beside it. A helper then says what each thing is, why it comes there and how
long it stays. The numbers go into docs/knowledge/gaming.md; no channel is named there.
"""
import argparse
import csv
import json
import subprocess
from pathlib import Path

import numpy as np

from .common import own_clock

STEP_S = 2.0                  # a picture every ...
COLS, ROWS, PIC = 6, 6, (320, 180)
FAST = 15                     # pictures a second for flashes and frozen pictures
SR = 16000
TALK = set(range(0, 13)) | {24, 25, 26, 27, 28, 29, 30, 31, 32, 494, 500, 506}          # YAMNet: speech, singing, silence, inside
LIKELY = 0.25                 # YAMNet's score for a sound to be named
REPLAY_TOPS = 6


def replays(info, total, n=REPLAY_TOPS):
    """[(second, 0-1)]: the most replayed places, each a top of its own."""
    rows = [(float(r['start_time']), float(r['end_time']), float(r['value'])) for r in (info or {}).get('heatmap') or []]
    out = []
    for a, b, v in sorted(rows, key=lambda r: -r[2]):
        t = (a + b) / 2
        if t < 0.04 * total or any(abs(t - x) < 0.04 * total for x, _ in out):       # (the start is always replayed: no moment)
            continue
        out.append((round(t, 1), round(v, 2)))
        if len(out) == n:
            break
    return sorted(out)


def small_pictures(video, until=None, fps=FAST, w=64, h=36):
    r = subprocess.run(['ffmpeg', '-v', 'error', *(['-t', str(until)] if until else []), '-i', str(video), '-an', '-vf', f'fps={fps},scale={w}:{h}', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'],
                       capture_output=True)
    n = len(r.stdout) // (w * h)
    return np.frombuffer(r.stdout, np.uint8, count=n * w * h).reshape(n, h, w).astype(np.float32)


def flashes(g, fps=FAST):
    """Seconds where the picture turns nearly white for a moment and is a picture again within half a second."""
    m, out = g.mean((1, 2)), []
    for i in range(2, len(m) - 1):
        near = m[max(0, i - fps // 2):i - 1]
        after = m[i + 1:i + 1 + fps // 2]
        if m[i] > 165 and m[i] == m[max(0, i - 2):i + 3].max() and m[i] - near.min() > 55 and m[i] - after.min() > 40:
            if not out or i / fps - out[-1] > 0.5:
                out.append(round(i / fps, 2))
    return out


def frozen(g, fps=FAST, least=0.5, most=6.0):
    """[(from, to)]: the picture stands still while the video goes on."""
    d = np.concatenate([[9.0], np.abs(g[1:] - g[:-1]).mean((1, 2))])
    out, a = [], None
    for i, x in enumerate([*d, 9.0]):
        if x < 0.25:
            a = i if a is None else a
        elif a is not None:
            if least <= (i - a) / fps <= most:
                out.append((round(a / fps, 1), round(i / fps, 1)))
            a = None
    return out


def level(x, a, b):
    y = x[max(0, int(a * SR)):max(1, int(b * SR))]
    return 10 * np.log10(float(np.mean(y ** 2)) + 1e-10) if len(y) else -100.0


def sounds(wav, names):
    """[(second, its name, score, dB against the 3 s before)]: where a sound begins that wasn't there a moment ago."""
    import soundfile as sf
    from . import sound as sd
    yam = sd.open_model()
    if yam is None:
        return []
    rows = list(sd._rows(yam, wav))
    x = sf.read(str(wav), dtype='float32')[0]
    out, last = [], {}
    for t, row in rows:
        for k in np.argsort(row)[::-1][:6]:
            if int(k) in TALK or row[k] < LIKELY:
                continue
            was, last[int(k)] = last.get(int(k), -99.0), t
            if t - was > 2.0:
                out.append((round(t, 1), names[int(k)], round(float(row[k]), 2), round(level(x, t, t + 1.0) - level(x, t - 3.0, t), 1)))
    return out


def sheets(video, out, until=None):
    import cv2
    w, h = PIC
    r = subprocess.Popen(['ffmpeg', '-v', 'error', *(['-t', str(until)] if until else []), '-i', str(video), '-an', '-vf', f'fps=1/{STEP_S:g}:round=near,scale={w}:{h}', '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'],
                         stdout=subprocess.PIPE)
    names, k, page = [], 0, np.zeros((ROWS * h, COLS * w, 3), np.uint8)

    def keep():
        f = out / f'sheet-{len(names) + 1:02d}.jpg'
        cv2.imencode('.jpg', page, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tofile(str(f))
        names.append(f)
    while True:
        b = r.stdout.read(w * h * 3)
        if len(b) < w * h * 3:
            break
        im = np.frombuffer(b, np.uint8).reshape(h, w, 3).copy()
        text = own_clock(k * STEP_S)
        cv2.rectangle(im, (0, 0), (9 * len(text) + 8, 18), (0, 0, 0), -1)
        cv2.putText(im, text, (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
        i = k % (ROWS * COLS)
        y, x = divmod(i, COLS)
        page[y * h:(y + 1) * h, x * w:(x + 1) * w] = im
        k += 1
        if i == ROWS * COLS - 1:
            keep()
            page[:] = 0
    if k % (ROWS * COLS):
        keep()
    r.wait()
    return names


def captions(path):
    """[(second, line)] of YouTube's own captions (yt-dlp's json3)."""
    rows = []
    for e in json.loads(Path(path).read_text(encoding='utf-8')).get('events') or []:
        text = ' '.join(''.join(s.get('utf8', '') for s in e.get('segs') or []).split())
        if text:
            rows.append((round(e.get('tStartMs', 0) / 1000, 1), text))
    return rows


def packet(video, out, info=None, words=False, names_csv=None, subs=None, until=None):
    video, out = Path(video), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    info = json.loads(Path(info).read_text(encoding='utf-8')) if info and Path(info).exists() else {}
    wav = out / 'sound16k.wav'
    if not wav.exists():
        subprocess.run(['ffmpeg', '-y', '-v', 'error', *(['-t', str(until)] if until else []), '-i', str(video), '-vn', '-ac', '1', '-ar', str(SR), str(wav)], check=True)
    import soundfile as sf
    total = sf.info(str(wav)).duration
    names = {}
    if names_csv:
        with open(names_csv, encoding='utf-8') as f:
            names = {int(r['index']): r['display_name'] for r in csv.DictReader(f)}
    g = small_pictures(video, until)
    rows = [(t, 'FLASH') for t in flashes(g)] + [(a, f'FROZEN PICTURE until {own_clock(b)}') for a, b in frozen(g)]
    rows += [(t, f'MOST REPLAYED ({v:.2f} of 1)') for t, v in replays(info, total)]
    rows += [(t, f'sound: {n} ({p:.2f}{f", {db:+.0f} dB" if abs(db) >= 3 else ""})') for t, n, p, db in (sounds(wav, names) if names else [])]
    if subs:
        rows += [(t, f'"{x}"') for t, x in captions(subs)]
    elif words:
        heard = out / 'words.json'
        if heard.exists():
            ws = json.loads(heard.read_text(encoding='utf-8'))
        else:
            from .quickwords import listen
            ws = listen(sf.read(str(wav), dtype='float32')[0])[0]
            heard.write_text(json.dumps(ws, ensure_ascii=False), encoding='utf-8')
        from .transcribe import sentences
        for s in sentences(ws):
            rows.append((s['s'], '"' + ' '.join(w['w'] for w in ws if s['s'] - 0.01 <= w['s'] and w['e'] <= s['e'] + 0.01) + '"'))
    if until:                              # (a very long video: only its first part is studied)
        rows, total = [r for r in rows if r[0] < until], min(total, until)
    pics = sheets(video, out, until)
    L = [f'VIDEO: {info.get("title") or video.stem}   {own_clock(total)} long, {info.get("view_count") or "?"} views',
         f'SHEETS (a picture every {STEP_S:g} s, its time over it): ' + ', '.join(str(p) for p in pics), '',
         'TIMELINE (words in quotes are written down by a machine; FLASH, FROZEN and sounds are measured by code, and code can be wrong)',
         *(f'{own_clock(t):>7}  {x}' for t, x in sorted(rows)), '', f'WRITE: {out / "fun.json"}']
    (out / 'watch.txt').write_text('\n'.join(L) + '\n', encoding='utf-8')
    return out / 'watch.txt', len(pics), len(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('video')
    ap.add_argument('--out', required=True)
    ap.add_argument('--info')
    ap.add_argument('--words', action='store_true', help='write down the words too (graphics card)')
    ap.add_argument('--subs', help="YouTube's captions of it (json3) instead of --words")
    ap.add_argument('--until', type=float, help='only the first so many seconds')
    ap.add_argument('--names', help="YAMNet's yamnet_class_map.csv: names the sounds")
    a = ap.parse_args()
    f, n, k = packet(a.video, a.out, a.info, a.words, a.names, a.subs, a.until)
    print(f'-> {f}: {n} sheets, {k} lines')


if __name__ == '__main__':
    main()
