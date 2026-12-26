"""The files behind the maps (EK-032): where the coasts, the rivers, today's countries and the borders of old states come from.

    land, rivers, lakes, towns, today's countries     Natural Earth (public domain). The countries are its file for India's point of
                                                      view: all of Jammu and Kashmir, Ladakh with Aksai Chin, and Arunachal Pradesh are
                                                      India there. `check_india` holds seven places against it: when the file comes, and
                                                      again before every map of today.
    the borders of old states, year by year           Cliopatria (CC BY 4.0): about 1,600 states from 3400 BC on, each shape with the
                                                      years it holds for

`map --get` fetches them once (88 MB) into the cache, checks each against its size and its SHA-256, and packs them small: the points of
all shapes in one file that is read in place, so a state opens in a moment instead of reading 177 MB again. where-from.txt beside them
says what came from where. Nothing here draws (mapdraw.py) or decides (maps.py).
"""
import hashlib
import json
import re
import shutil
import unicodedata
import zipfile
from pathlib import Path

import numpy as np

from .common import CACHE, die, load_json, save_json

HOME = CACHE / 'maps'
VERSION = 1
NE = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/'
FILES = {       # name: (address, bytes, sha256)
    'land': (NE + 'ne_10m_land.geojson', 10157965, '1ac90796408bc6ad6911d69448485d3c4dbf2190370080368a09976e1c9f7416'),
    'rivers': (NE + 'ne_10m_rivers_lake_centerlines.geojson', 7307743, 'bb854a900ecbd3b408df46d5e16e3e0f974ba55993f9d8b5c26e855273c0905a'),
    'lakes': (NE + 'ne_10m_lakes.geojson', 5043554, '2d036f53dedec578001c5c30c2959ee7d4eebc1306900fa4367c49929ec8f2d9'),
    'countries': (NE + 'ne_10m_admin_0_countries_ind.geojson', 13242091,
                  '3e67a5a6ddeff3247ca8400cd2514fd4a5ac6e5432823b25d610a7028597d45f'),
    'towns': (NE + 'ne_10m_populated_places_simple.geojson', 4932147, 'fd3fa867a320cbd5c5b6bb5bc550afeec2939fb2cef688e508007282a55ac42f'),
    'borders': ('https://raw.githubusercontent.com/Seshat-Global-History-Databank/cliopatria/v0.2.2/cliopatria.geojson.zip', 47151553,
                '20d8e38baf8ea958d149883bc9b8e10f72c703bfdc79cb655b4fe16534c2f003'),
}
SAID = """The map files of EditKaro (python run.py map --get)

Coasts, rivers, lakes, towns and today's countries: Natural Earth 5.1.2, public domain, https://www.naturalearthdata.com
  The countries: its file for India's point of view (ne_10m_admin_0_countries_ind).
The borders of old states: Cliopatria 0.2.2, CC BY 4.0, https://github.com/Seshat-Global-History-Databank/cliopatria
  Used on screen it is named, and the video's description says that it is, with its licence, and that the lines were simplified.

"""
INDIA = (('Gilgit', 74.31, 35.92), ('Skardu', 75.63, 35.30), ('Muzaffarabad', 73.47, 34.36), ('Siachen', 77.10, 35.42),
         ('Shaksgam', 76.60, 36.00), ('Aksai Chin', 79.20, 35.20), ('Tawang', 91.87, 27.59))
NEAR_YEARS = 25                 # no shape for the year: the nearest one this close, and "about"; further: no border at all
MODERN = 1947                   # from this year on no border of the old states' file is drawn (its lines around India are not India's)


class Missing(Exception):
    """The map files are not on this computer (`map --get`)."""


# ---------------------------------------------------------------- getting them

def ready():
    return (load_json(HOME / 'files.json', {}) or {}).get('version') == VERSION


def need():
    if not ready():
        raise Missing('the map files are not here yet: python run.py map --get   (once, 88 MB)')


def _whole(path, size, sha):
    if not path.is_file() or path.stat().st_size != size:
        return False
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest() == sha


def _fetch(url, to, size, sha):
    """One file, whole and unchanged, else an error (what is there of it is read on from, after a break)."""
    import urllib.request
    from .assets import UA
    part = to.with_name(to.name + '.part')
    have = part.stat().st_size if part.is_file() else 0
    if not 0 < have < size:
        part.unlink(missing_ok=True)
        have = 0
    req = urllib.request.Request(url, headers={'User-Agent': UA, **({'Range': f'bytes={have}-'} if have else {})})
    with urllib.request.urlopen(req, timeout=60) as r, open(part, 'ab' if have and r.status == 206 else 'wb') as f:
        shutil.copyfileobj(r, f, 1 << 18)
    if not _whole(part, size, sha):
        if part.stat().st_size >= size:
            part.unlink()
        raise OSError(f'{url} came incomplete or is not the file it was (its size or its SHA-256 differs)')
    part.replace(to)


def get(folder=None, again=False, quiet=False):
    """Fetches and packs the map files. folder: where they lie already (each is still checked)."""
    if ready() and not again:
        if not quiet:
            print(f'[ok] the map files are here: {HOME}')
        return True
    raw = HOME / 'raw'
    raw.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(raw).free < 0.5e9:
        die(f'less than half a GB is free where the map files go ({HOME})')
    paths = {}
    for name, (url, size, sha) in FILES.items():
        base = url.rsplit('/', 1)[-1]
        given = Path(folder) / base if folder else None
        if given is not None and _whole(given, size, sha):
            paths[name] = given
            continue
        paths[name] = raw / base
        if not _whole(paths[name], size, sha):
            print(f'  {base} ({size / 1e6:.0f} MB) ...', flush=True)
            try:
                _fetch(url, paths[name], size, sha)
            except OSError as e:
                die(f'the map files could not be fetched ({e}). Run the same command again: it goes on where it stopped.')
    print('  packing them ...', flush=True)
    pack(paths)
    shutil.rmtree(raw, ignore_errors=True)
    print(f'[ok] the map files are ready: {HOME}  (what came from where: where-from.txt in it)')
    return True


# ---------------------------------------------------------------- packing

def _rings(geometry):
    """The rings (or lines) of a GeoJSON geometry, as lists of (lon, lat)."""
    t, c = (geometry or {}).get('type'), (geometry or {}).get('coordinates') or []
    if t == 'Polygon' or t == 'MultiLineString':
        return c
    if t == 'MultiPolygon':
        return [r for p in c for r in p]
    return [c] if t == 'LineString' else []


class _Pack:
    """Shapes, one after another: all points in one array, `ring` = where each ring begins, `of` = each shape's first ring."""

    def __init__(self):
        self.pts, self.ring, self.of, self.n = [], [0], [0], 0

    def add(self, geometry):
        for r in _rings(geometry):
            a = np.asarray([p[:2] for p in r], np.float32)
            if len(a) >= 2:
                self.pts.append(a)
                self.n += len(a)
                self.ring.append(self.n)
        self.of.append(len(self.ring) - 1)

    def save(self, folder, name):
        np.save(folder / f'{name}-points.npy', np.concatenate(self.pts) if self.pts else np.zeros((0, 2), np.float32))
        np.savez(folder / f'{name}-rings.npz', ring=np.asarray(self.ring, np.int64), of=np.asarray(self.of, np.int64))


def _features(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))['features']


def _lines_of(path):
    """The features of the borders' file, one at a time (each stands on a line of its own, so it is never read whole)."""
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith('.geojson') and not n.startswith('__'))
        with z.open(name) as f:
            for line in f:
                line = line.strip().rstrip(b',')
                if line.startswith(b'{') and line.endswith(b'}') and b'"geometry"' in line:
                    x = json.loads(line)
                    yield from x['features'] if x.get('type') == 'FeatureCollection' else [x]


def pack(paths):
    """The fetched files ({name: path}) as the small ones the maps read."""
    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / 'files.json').unlink(missing_ok=True)
    _open.clear()                                       # (Windows: an open file can't be written again)
    for name in ('land', 'rivers', 'lakes', 'countries'):
        p, facts = _Pack(), []
        for x in _features(paths[name]):
            q = {k.lower(): v for k, v in x['properties'].items()}
            p.add(x['geometry'])
            facts.append({'name': q.get('name_en') or q.get('name') or '', 'also': sorted({str(q.get(k)) for k in ('name', 'name_long', 'admin') if q.get(k)}),
                          'kind': q.get('featurecla') or '', 'rank': q.get('scalerank')})
        p.save(HOME, name)
        save_json(HOME / f'{name}.json', facts)
    towns = [[q['name'], round(q['latitude'], 4), round(q['longitude'], 4), q.get('adm0name') or '', q.get('adm1name') or '', q.get('scalerank')]
             for q in (x['properties'] for x in _features(paths['towns']))]
    save_json(HOME / 'towns.json', towns)
    p, states = _Pack(), []
    for x in _lines_of(paths['borders']):
        q = x['properties']
        p.add(x['geometry'])
        states.append([q['Name'], int(q['FromYear']), int(q['ToYear']), round(float(q.get('Area') or 0)), q.get('Wikipedia') or ''])
    p.save(HOME, 'borders')
    save_json(HOME / 'borders.json', states)
    _open.clear()
    check_india()
    (HOME / 'where-from.txt').write_text(SAID + ''.join(f'{url}\n  {size} bytes, SHA-256 {sha}\n' for url, size, sha in FILES.values()),
                                         encoding='utf-8')
    save_json(HOME / 'files.json', {'version': VERSION, 'files': {k: v[0] for k, v in FILES.items()}})


# ---------------------------------------------------------------- reading them

_open = {}


def _load(name):
    if name not in _open:
        try:
            z = np.load(HOME / f'{name}-rings.npz')
            _open[name] = (np.load(HOME / f'{name}-points.npy', mmap_mode='r'), z['ring'], z['of'], load_json(HOME / f'{name}.json') or [])
        except (OSError, ValueError, KeyError):
            raise Missing('the map files are not here yet: python run.py map --get   (once, 88 MB)') from None
    return _open[name]


def shape(name, n):
    """Shape n of a file: its rings (lon, lat)."""
    pts, ring, of, _ = _load(name)
    return [pts[ring[k]:ring[k + 1]] for k in range(of[n], of[n + 1])]


def facts(name):
    return _load(name)[3]


def rings(name, keep=None):
    """All rings of a file; keep(fact) chooses its shapes."""
    return [r for n, f in enumerate(facts(name)) if keep is None or keep(f) for r in shape(name, n)]


def plain(s):
    """Letters only, small, without accents: "Bagan (Pagan)" -> "bagan pagan"."""
    s = ''.join(c for c in unicodedata.normalize('NFKD', str(s or '')) if not unicodedata.combining(c) or '\u0900' <= c <= '\u097f')
    return ' '.join(re.findall(r'\w+', s.lower()))


def _step(y):
    return y if y < 0 else y - 1            # (there is no year 0: 1 BC is followed by 1 AD)


def states(name):
    """The shapes of one old state: [(shape number, from, to)], by its exact name, by time."""
    want = plain(name)
    return sorted(((n, s[1], s[2]) for n, s in enumerate(facts('borders')) if plain(s[0]) == want), key=lambda x: x[1:])


def border(name, year):
    """The shape a state had in `year`: {'n', 'from', 'to', 'about': the year it is really of, or None}. None when there is none within
    NEAR_YEARS (then no border is drawn)."""
    best = None
    for n, a, b in states(name):
        off = 0 if a <= year <= b else min(abs(_step(year) - _step(a)), abs(_step(year) - _step(b)))
        if best is None or off < best[0]:
            best = (off, n, a, b)
    if best is None or best[0] > NEAR_YEARS:
        return None
    off, n, a, b = best
    return {'n': n, 'from': a, 'to': b, 'about': None if not off else (a if _step(year) < _step(a) else b)}


def like(words, most=12):
    """Old states whose name has these words: [(name, first year, last year, how many shapes)]."""
    want, got = plain(words).split(), {}
    for s in facts('borders'):
        if all(w in plain(s[0]) for w in want):
            g = got.setdefault(s[0], [s[1], s[2], 0])
            got[s[0]] = [min(g[0], s[1]), max(g[1], s[2]), g[2] + 1]
    return sorted(((k, *v) for k, v in got.items()), key=lambda x: (x[0].startswith('('), -x[3]))[:most]


def country(name):
    """The number of a country of today, by any of its names, or None."""
    want = plain(name)
    for n, f in enumerate(facts('countries')):
        if want in {plain(f['name']), *(plain(a) for a in f['also'])}:
            return n
    return None


def towns(name, land=None):
    """Towns of this name: [(name, lat, lon, country, state)], the bigger first."""
    if 'towns' not in _open:
        _open['towns'] = load_json(HOME / 'towns.json') or []
    want, where = plain(name), plain(land)
    got = [t for t in _open['towns'] if plain(t[0]) == want and (not where or where in (plain(t[3]), plain(t[4])))]
    return [tuple(t[:5]) for t in sorted(got, key=lambda t: t[5] if t[5] is not None else 99)]


# ---------------------------------------------------------------- India's outline

def holds(shape_rings, lon, lat):
    """Is the point inside (rings inside rings are holes)?"""
    inside = False
    for r in shape_rings:
        a = np.asarray(r, np.float64)
        x, y = a[:, 0], a[:, 1]
        x2, y2 = np.roll(x, -1), np.roll(y, -1)
        cross = (y > lat) != (y2 > lat)
        if cross.any():
            at = x[cross] + (lat - y[cross]) * (x2[cross] - x[cross]) / (y2[cross] - y[cross])
            inside ^= bool(np.count_nonzero(at > lon) % 2)
    return inside


def outside_india(shape_rings):
    """Which of the seven places this outline of India leaves out (none, or it is not used)."""
    return [name for name, lon, lat in INDIA if not holds(shape_rings, lon, lat)]


def check_india():
    """Stops everything when India's outline is not the one it must be: no map of today is drawn from another one."""
    n = country('India')
    bad = [p[0] for p in INDIA] if n is None else outside_india(shape('countries', n))
    if bad:
        die(f"the outline of India in the map file leaves out {', '.join(bad)}: no map of today is drawn from it "
            '(python run.py map --get --again)')
    others = [f['name'] for k, f in enumerate(facts('countries')) if k != n and any(holds(shape('countries', k), lon, lat) for _, lon, lat in INDIA)]
    if others:
        die(f"the map file gives a part of India to {', '.join(others)} too: no map of today is drawn from it")
    return True
