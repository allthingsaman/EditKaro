"""The storyboard page with its answer boxes, on this computer only, until he presses a button (2.1.0).

    python run.py storyboard <project> --first --open     the storyboard before B-roll
    python run.py storyboard <project> --open             the final storyboard

The owner (2026-12-14): "if in storyboard you could give me a button of reply there, and whatever I reply, and at the
end give me a submit button ... make a JSON file for this". Claude starts it in the background; the browser opens the
page; he writes under any beat and presses "Send my changes" or "Looks good, go ahead"; his answers are saved
(storyboard/first-replies.json or replies.json, and every send kept in storyboard/answers-history.jsonl), the
server stops and prints them, so Claude is told at once. What he types is kept as he types (a draft on disk and in the
browser), so a closed tab loses nothing.

Safety, as the review studio does it (Python's own small web server, nothing to install):
  - it listens on 127.0.0.1 only (no other computer can reach it);
  - a request must say Host 127.0.0.1:<port> or localhost:<port> (blocks "DNS rebinding" tricks);
  - a new key at every start: the printed link carries it once (?k=...), then a cookie other websites can't send
    (HttpOnly, SameSite=Strict); sending answers also needs the key in a header and this page's own Origin;
  - it serves only the page and its stills (B001.jpg ...), takes at most 1 MB, and checks what is sent;
  - it stops by itself after 12 hours.
"""
import datetime
import hashlib
import json
import re
import secrets
import socket
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .common import clock, load_json, save_json

MAX_BODY = 1_000_000                 # bytes a request may send
MAX_REPLY = 10_000                   # letters in one answer box
MAX_GENERAL = 20_000                 # letters in "anything about the whole video"
WAIT_S = 12 * 3600                   # the page stops by itself after 12 hours
PORTS = (8710, 8790)                 # a project's page keeps its port (its draft in the browser stays), if free
COOKIE = 'ekboard'                   # not the studio's cookie: cookies don't keep ports apart


def pick_port(pdir, first):
    """The project's own port when free (the browser keeps his draft per address), else any free one."""
    h = int(hashlib.md5(f'{Path(pdir).name}:{first}'.encode()).hexdigest(), 16)
    for k in range(5):
        port = PORTS[0] + (h + k) % (PORTS[1] - PORTS[0])
        with socket.socket() as s:
            try:
                s.bind(('127.0.0.1', port))
                return port
            except OSError:
                continue
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class BadSource(ValueError):
    """EK-025: a link or a path that can't be used: the beat, and why in simple words (the page shows it there).
    tried (EK-031): it is a page that failed before; he may send it all the same ("again")."""

    def __init__(self, n, wrong, tried=False):
        super().__init__(f'beat {n}: {wrong}')
        self.n, self.wrong, self.tried = n, wrong, tried


def clean_answers(body, beats, draft=False, tried=None):
    """His answers, checked: {'approve', 'general', 'replies': [{n, reply, source?, again?}]}; or raises ValueError with why.
    source (EK-025): a web address, or the path of a PDF, picture or video that is there (proof.check_source); while he
    still types (draft) it is only kept. tried (EK-031): (link, the beat's ids) -> what to say about a page that failed before."""
    from .proof import MOST_SOURCE, check_source
    if not isinstance(body, dict):
        raise ValueError('not an object')
    approve = body.get('approve', False)
    general = body.get('general', '') or ''
    replies = body.get('replies', []) or []
    if not isinstance(approve, bool) or not isinstance(general, str) or not isinstance(replies, list):
        raise ValueError('wrong kinds')
    if len(general) > MAX_GENERAL or len(replies) > len(beats) + 1:
        raise ValueError('too long')
    known = {b['n']: b.get('ids') or [] for b in beats}
    out = []
    for r in replies:
        if not isinstance(r, dict) or not isinstance(r.get('n'), int) or not isinstance(r.get('reply'), str):
            raise ValueError('a reply must be {"n": beat, "reply": text}')
        if r['n'] not in known:
            raise ValueError(f"no beat {r['n']}")
        if len(r['reply']) > MAX_REPLY:
            raise ValueError(f"beat {r['n']}: too long")
        source = r.get('source') or ''
        if not isinstance(source, str) or len(source) > MOST_SOURCE:
            raise ValueError(f"beat {r['n']}: the link is too long")
        if source.strip() and not draft:
            source, wrong = check_source(source)
            if wrong:
                raise BadSource(r['n'], wrong)
            before = tried(source, known[r['n']]) if tried and r.get('again') is not True else None
            if before:
                raise BadSource(r['n'], before, tried=True)
        if r['reply'].strip() or source.strip():
            out.append({'n': r['n'], 'reply': r['reply'].strip(), **({'source': source.strip()} if source.strip() else {}),
                        **({'again': True} if source.strip() and r.get('again') is True else {})})
    return {'approve': approve, 'general': general.strip(), 'replies': out}


class Board:
    """One storyboard page being answered: the files, the key, the port, and whether he has sent it."""
    sounds = False                       # EK-033: may this page play sounds (W01.m4a ... beside it)?

    def __init__(self, pdir, first=True, port=0, key=None):
        from .storyboard import page_paths
        self.pdir, self.first = Path(pdir), first
        self.page, _, made, self.stills, self.out = page_paths(self.pdir, first)
        self.made = load_json(made, {}) or {}
        self.port = port or pick_port(self.pdir, first)
        self.key = key or secrets.token_urlsafe(24)
        self.draft = self.out.with_name(self.out.stem + '-draft.json')
        self.sent = threading.Event()

    def origins(self):
        return (f'http://127.0.0.1:{self.port}', f'http://localhost:{self.port}')

    def host_ok(self, host):
        return host in (f'127.0.0.1:{self.port}', f'localhost:{self.port}')

    def tried(self, source, ids):
        """EK-031: this link was opened already and did not work: what to say (None: it is new)."""
        from .proof import check_source, tried_before
        source, wrong = check_source(source)
        return None if wrong else tried_before(self.pdir, source, ids)

    def save(self, answers):
        """His answers with what each beat was (its time, line, ids and what happens), for Claude and for learning."""
        beats = {b['n']: b for b in self.made.get('beats') or []}
        rec = {'submitted': datetime.datetime.now().isoformat(timespec='seconds'),
               'page': 'first' if self.first else 'last', 'sig': self.made.get('sig'),
               'approve': answers['approve'], 'general': answers['general'],
               'replies': [{'n': r['n'], 't': beats[r['n']].get('t'), 'line': beats[r['n']].get('line'),
                            'ids': beats[r['n']].get('ids'), 'what': beats[r['n']].get('what'), 'reply': r['reply'],
                            **{k: r[k] for k in ('source', 'again') if r.get(k)}}
                           for r in answers['replies']]}
        save_json(self.out, rec)
        with open(self.out.parent / 'answers-history.jsonl', 'a', encoding='utf-8') as f:   # every send kept
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        self.draft.unlink(missing_ok=True)
        return rec


def handler(board):
    stills = re.compile(rf'^/{board.stills}/B\d{{3}}\.jpg$')
    sounds = re.compile(r'^/W\d{2}\.m4a$')              # EK-033: the few seconds a row of `unclear` plays, on its page only

    class H(BaseHTTPRequestHandler):
        server_version = 'EditKaro'
        sys_version = ''

        def log_message(self, *args):                   # quiet: Claude reads only the answers
            pass

        def _send(self, code, body=b'', kind='text/plain; charset=utf-8', extra=None):
            self.send_response(code)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        def _cookie_ok(self):
            for part in (self.headers.get('Cookie') or '').split(';'):
                k, _, v = part.strip().partition('=')
                if k == COOKIE and secrets.compare_digest(v, board.key):
                    return True
            return False

        def do_GET(self):
            if not board.host_ok(self.headers.get('Host', '')):
                return self._send(403, b'wrong host')
            u = urlsplit(self.path)
            k = (parse_qs(u.query).get('k') or [''])[0]
            if k:
                if not secrets.compare_digest(k, board.key):
                    return self._send(403, b'wrong key: open the link EditKaro printed')
                return self._send(303, extra={'Location': '/', 'Set-Cookie':
                                              f'{COOKIE}={board.key}; HttpOnly; SameSite=Strict; Path=/'})
            if not self._cookie_ok():
                return self._send(403, '<!doctype html><meta charset="utf-8"><title>EditKaro storyboard</title><p style='
                                       '"font:16px system-ui;margin:15vh auto;max-width:520px">Open the storyboard with '
                                       'the link EditKaro printed.</p>'.encode(), 'text/html; charset=utf-8')
            if u.path == '/':
                html = board.page.read_text(encoding='utf-8')
                draft = load_json(board.draft, None)
                html = html.replace('<meta name="ek" content="">', f'<meta name="ek" content="{board.key}">', 1)
                if draft:
                    html = html.replace('<script id="draft" type="application/json">null</script>',
                                        '<script id="draft" type="application/json">'
                                        + json.dumps(draft, ensure_ascii=False).replace('</', '<\\/') + '</script>', 1)
                return self._send(200, html.encode('utf-8'), 'text/html; charset=utf-8',
                                  {'Content-Security-Policy': "default-src 'self'; img-src 'self'; media-src 'self'; style-src "
                                   "'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors "
                                   "'none'", 'X-Frame-Options': 'DENY'})
            if stills.match(u.path):
                f = board.page.parent / u.path.lstrip('/')
                if f.is_file():
                    return self._send(200, f.read_bytes(), 'image/jpeg')
            if board.sounds and sounds.match(u.path):
                f = board.page.parent / u.path[1:]
                if f.is_file():
                    return self._send(200, f.read_bytes(), 'audio/mp4')
            return self._send(404, b'not here')

        do_HEAD = do_GET

        def do_POST(self):
            if not board.host_ok(self.headers.get('Host', '')):
                return self._send(403, b'wrong host')
            u = urlsplit(self.path)
            if u.path not in ('/submit', '/draft'):
                return self._send(404, b'not here')
            if not (self._cookie_ok() and secrets.compare_digest(self.headers.get('x-editkaro', ''), board.key)
                    and self.headers.get('Origin') in board.origins()
                    and self.headers.get('Sec-Fetch-Site', 'same-origin') == 'same-origin'):
                return self._send(403, b'not allowed')
            try:
                n = int(self.headers.get('Content-Length') or 0)
            except ValueError:
                return self._send(400, b'bad length')
            if n <= 0 or n > MAX_BODY:
                return self._send(413, b'too big')
            try:
                body = json.loads(self.rfile.read(n).decode('utf-8'))
                if u.path == '/draft':
                    body = {**(body if isinstance(body, dict) else {}), 'approve': False}
                answers = clean_answers(body, board.made.get('beats') or [], draft=u.path == '/draft', tried=board.tried)
            except BadSource as e:
                return self._send(422, json.dumps({'n': e.n, 'wrong': e.wrong, 'tried': e.tried}, ensure_ascii=False).encode('utf-8'),
                                  'application/json; charset=utf-8')
            except (ValueError, UnicodeDecodeError) as e:
                return self._send(400, f'not saved: {e}'.encode())
            if u.path == '/draft':                      # kept as he types
                save_json(board.draft, {'general': answers['general'], 'replies': answers['replies']})
                ids = {b['n']: b.get('ids') or [] for b in board.made.get('beats') or []}
                known = [{'n': r['n'], 'wrong': w} for r in answers['replies'] if r.get('source') and not r.get('again')
                         and (w := board.tried(r['source'], ids[r['n']]))]        # (said while he still types: EK-031)
                return self._send(200, json.dumps({'ok': True, 'tried': known}, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')
            board.save(answers)
            self._send(200, b'{"ok": true}', 'application/json')
            board.sent.set()
    return H


def serve(pdir, first=True, open_browser=True, port=0, wait=WAIT_S, board=None, what=None, answer=None):
    """Serve the page until he presses a button (or `wait` seconds pass); print his answers. -> the answers or None.
    board, what, answer: another page than the storyboard's (shorten.py): its Board, its name, his answers as text."""
    from .firstboard import replies_text
    board = board or Board(pdir, first, port)
    if not board.page.exists() or not board.made:
        raise SystemExit(f'no storyboard page yet: python run.py storyboard {Path(pdir).name}'
                         + (' --first' if first else ''))
    httpd = ThreadingHTTPServer(('127.0.0.1', board.port), handler(board))
    httpd.daemon_threads = True
    url = f'http://127.0.0.1:{board.port}/?k={board.key}'
    name = board.made.get('name') or Path(pdir).name
    print(f'-> "{name}": {what or ("storyboard before B-roll" if first else "final storyboard")}, open for his answers:\n'
          f'   {url}\n   (only on this computer; it stops when he presses {"a button" if what else chr(34) + "Send my changes" + chr(34) + " or " + chr(34) + "Looks good" + chr(34)}, '
          f'or after {wait // 3600} hours)', flush=True)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    clock(waits=True)                                   # (the stopwatch: his time, not a step's)
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    got = board.sent.wait(wait)
    threading.Timer(0.5, httpd.shutdown).start()        # the browser gets its "sent" first
    t.join(5)
    httpd.server_close()
    if not got:
        print(f'-> no answer after {wait // 3600} hours: the page is closed (what he typed is kept: '
              f'{board.draft.name}). Open it again with the same command.')
        return None
    print('SUBMITTED')
    print(answer() if answer else replies_text(pdir, first), flush=True)
    if not answer:
        from .proof import take_answers                 # EK-025: his links and files, each put where it belongs
        take_answers(pdir, load_json(board.out))
    return load_json(board.out)
