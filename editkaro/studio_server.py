"""The review studio's local web server: the page (web/studio/) and its small API. Only reachable from this laptop.

Safety (copied from PostKaro, same owner, MIT):
  - it listens on 127.0.0.1 only, so other devices on the Wi-Fi can't reach it;
  - requests must say Host 127.0.0.1:<port> or localhost:<port> (blocks "DNS rebinding" tricks);
  - a key is made at each start: the link carries it once (?k=...), then a cookie other websites can't send
    (SameSite=Strict); every change also needs the key in a header and no foreign Origin;
  - the page sends ids, never file paths: the server decides which files to touch; nothing is loaded from the internet.
"""
import json
import re
import secrets
import socket
import threading
import webbrowser
from pathlib import Path

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import studio
from .common import ROOT, clock, load_json

WEB = ROOT / 'web' / 'studio'
SAFE_MEDIA = re.compile(r'proxy\.(mp4|webm)|strip-\d{3}\.jpg')
SAFE_NAME = re.compile(r'[A-Za-z0-9_-]{1,60}')         # an A/B test's name


class Studio:
    """One project's studio: its folder, the key, the port and the background job."""

    def __init__(self, pdir, port, key=None, runner=None):
        self.pdir, self.port, self.key = Path(pdir), port, key or secrets.token_urlsafe(24)
        self.jobs = studio.Jobs(self.pdir, runner)

    def host_ok(self, request):
        return request.headers.get('host', '') in (f'127.0.0.1:{self.port}', f'localhost:{self.port}')

    def authed(self, request, write=False):
        k = self.key
        ok = secrets.compare_digest(request.cookies.get('ek', ''), k) or secrets.compare_digest(request.query_params.get('k', ''), k)
        if write:
            origin = request.headers.get('origin')
            ok = ok and secrets.compare_digest(request.headers.get('x-editkaro', ''), k) \
                and (origin is None or origin in (f'http://127.0.0.1:{self.port}', f'http://localhost:{self.port}')) \
                and request.headers.get('sec-fetch-site', 'same-origin') == 'same-origin'
        return ok


def make_app(st):
    def api(fn):
        async def endpoint(request: Request):
            if not st.host_ok(request):
                return JSONResponse({'error': 'wrong host'}, 403)
            if not st.authed(request, write=request.method != 'GET'):
                return JSONResponse({'error': 'Open the studio with its link (python run.py studio <project>).'}, 403)
            body = {}
            if request.method == 'POST':
                raw = await request.body()
                body = json.loads(raw) if raw else {}
            try:
                out = await run_in_threadpool(fn, request, body)
            except studio.StudioError as e:
                return JSONResponse({'error': str(e)}, 409)
            except (ValueError, KeyError) as e:
                return JSONResponse({'error': f'{type(e).__name__}: {e}'}, 400)
            return JSONResponse(out if out is not None else {'ok': True})
        return endpoint

    def after_build():                                  # the browser copy and the strips follow the new preview
        for fmt in ('mp4', 'webm'):
            if (st.pdir / 'studio' / f'proxy.{fmt}').exists():
                studio.make_proxy(st.pdir, fmt)
        studio.make_strips(st.pdir)

    def take_back():
        """A step failed: the files go back as they were before this apply, and the video is built from them again."""
        try:
            u = studio.undo(st.pdir)
        except studio.StudioError as e:
            return str(e)
        outs = []
        for s in u['steps']:
            if s[0] == 'cut' and len(s) > 1:
                continue
            code, out = st.jobs.runner(s)
            outs.append(f"{' '.join(s)}: {'ok' if code == 0 else 'failed'}")
        return 'your change was taken back (the files as before, built again): ' + '; '.join(outs)

    def project(request, body):
        return studio.project_info(st.pdir)

    def decisions(request, body):
        return {'decisions': studio.decisions(st.pdir), 'base': studio.base(st.pdir)}

    def candidates(request, body):
        return {'candidates': studio.candidates(st.pdir, request.path_params['did'])}

    def line(request, body):
        tl = load_json(st.pdir / 'timeline.json')
        lid, text = studio.line_at(st.pdir, tl, float(request.query_params.get('t', 0)))
        return {'line': lid, 'text': text}

    def apply(request, body):
        if st.jobs.state.get('running'):
            raise studio.StudioError('EditKaro is still building the last change: wait for it to finish')
        res = studio.apply(st.pdir, body)
        if res.get('warnings'):
            return res
        st.jobs.start(res['steps'], on_fail=take_back, after=after_build)
        return res

    def undo(request, body):
        if st.jobs.state.get('running'):
            raise studio.StudioError('EditKaro is still building: wait for it to finish')
        res = studio.undo(st.pdir)
        st.jobs.start([s for s in res['steps'] if s != ['cut', '--check']], after=after_build)
        return res

    def full_render(request, body):
        st.jobs.start([['render', '--anyway'], ['export'], ['qa']], after=after_build)
        return {'ok': True}

    def proxy(request, body):
        fmt = 'webm' if body.get('format') == 'webm' else 'mp4'
        ready = (st.pdir / 'studio' / f'proxy.{fmt}').exists() and (st.pdir / 'studio' / 'strip.json').exists()
        if not ready and not st.jobs.state.get('running'):
            def make():
                studio.make_proxy(st.pdir, fmt)
                studio.make_strips(st.pdir)
                return 0, f'proxy.{fmt} and the thumbnails made'
            st.jobs.start([make])
        return {'format': fmt, 'ready': ready, 'strip': load_json(st.pdir / 'studio' / 'strip.json', {}) or {}}

    def job(request, body):
        return dict(st.jobs.state)

    def rules(request, body):
        return {'rules': studio.read_rules(), 'for_claude': load_json(st.pdir / 'studio' / 'for-claude.json', {}) or {}}

    def shorts(request, body):
        path, cmd = studio.shorts(st.pdir)
        return {'hints': str(path), 'command': cmd}

    def abtests(request, body):
        out = []
        for p in sorted((st.pdir / 'abtest').glob('*/abtest.json')):
            out.append(studio.ab_view(load_json(p)))
        return {'tests': out}

    def ab_judge(request, body):
        if not SAFE_NAME.fullmatch(request.path_params['name']):
            raise studio.StudioError('no such A/B test')
        return studio.ab_judge(st.pdir, request.path_params['name'], int(body['n']), str(body['choice']), body.get('note', ''))

    async def index(request: Request):
        if not st.host_ok(request):
            return Response('wrong host', 403)
        if not st.authed(request):
            return HTMLResponse('<!doctype html><meta charset="utf-8"><title>EditKaro studio</title>'
                                '<p style="font:16px system-ui;margin:15vh auto;max-width:520px">Open the studio with the '
                                'link the terminal printed (python run.py studio &lt;project&gt;).</p>', 403)
        if request.query_params.get('k'):               # drop the key from the address bar
            r = RedirectResponse('/', 303)
        else:
            html = (WEB / 'index.html').read_text(encoding='utf-8').replace('{{KEY}}', st.key).replace('{{PROJECT}}', st.pdir.name)
            r = HTMLResponse(html, headers={'Cache-Control': 'no-store'})
        r.set_cookie('ek', st.key, httponly=True, samesite='strict')
        return r

    async def media(request: Request):
        if not st.host_ok(request) or not st.authed(request):
            return Response('no', 403)
        name = request.path_params['name']
        if not SAFE_MEDIA.fullmatch(name):              # exact names only: no paths, no ".." (nor a Windows "\\")
            return Response('not found', 404)
        f = st.pdir / 'studio' / name
        if not f.exists():
            return Response('not found', 404)
        return FileResponse(f, headers={'Cache-Control': 'no-cache'})

    async def ab_media(request: Request):
        """An A/B excerpt's version, as "1" or "2" (which is A or B stays on the server until all are judged)."""
        if not st.host_ok(request) or not st.authed(request):
            return Response('no', 403)
        name, n, which = request.path_params['name'], int(request.path_params['n']), request.path_params['which']
        if not SAFE_NAME.fullmatch(name):
            return Response('not found', 404)
        test = load_json(st.pdir / 'abtest' / name / 'abtest.json')
        if not test or which not in ('1', '2'):
            return Response('not found', 404)
        e = next((x for x in test['excerpts'] if x['n'] == n), None)
        if not e:
            return Response('not found', 404)
        vdir = st.pdir / 'abtest' / name / e['shown_as'][which]
        f = vdir / ('preview.mp4' if (vdir / 'preview.mp4').exists() else 'clean.mp4')
        return FileResponse(f, media_type='video/mp4', headers={'Cache-Control': 'no-store'})

    R = Route
    return Starlette(routes=[
        R('/', index),
        R('/api/project', api(project)), R('/api/decisions', api(decisions)),
        R('/api/candidates/{did}', api(candidates)), R('/api/line', api(line)), R('/api/job', api(job)),
        R('/api/rules', api(rules)), R('/api/abtests', api(abtests)),
        R('/api/apply', api(apply), methods=['POST']), R('/api/undo', api(undo), methods=['POST']),
        R('/api/full-render', api(full_render), methods=['POST']), R('/api/proxy', api(proxy), methods=['POST']),
        R('/api/shorts', api(shorts), methods=['POST']),
        R('/api/abtest/{name}/judge', api(ab_judge), methods=['POST']),
        R('/media/ab/{name}/{n:int}/{which}', ab_media), R('/media/{name}', media),
        Mount('/static', StaticFiles(directory=WEB), name='static'),
    ])


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def serve(pdir, port=0, open_browser=True):
    import uvicorn
    port = port or free_port()
    st = Studio(pdir, port)
    url = f'http://127.0.0.1:{port}/?k={st.key}'
    print(f'-> the review studio for {Path(pdir).name}: {url}\n   (only on this laptop; stop it with Ctrl+C)', flush=True)
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    clock(waits=True)                    # (the stopwatch: his time, not a step's)
    uvicorn.run(make_app(st), host='127.0.0.1', port=port, log_level='warning', log_config=None)
