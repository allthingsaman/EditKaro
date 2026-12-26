"""The graphics chips in this computer, whoever made them (EK-038): which there are, which one EditKaro uses, and what each
make is asked for. card.py is the place every step asks; this file only knows the makes.

    cards()     every chip: maker, name, its own memory, its driver, inside the processor or a card of its own
    chosen()    the one EditKaro uses, by the setting "card": "auto" (NVIDIA, else AMD, else Intel, else the processor),
                "nvidia" (everything as before EK-038), "amd", "intel", "off" (the processor does everything)
    make()      its maker in one word: 'nvidia', 'amd', 'intel' or 'off'
    now(chip)   its memory in use and how hard it works (Windows' own counters, Linux' own files)

A computer with two chips gives them numbers, and the numbers differ from computer to computer: a chip is always found by its
maker, never by "0". Nothing here is a package: Windows is asked through its own libraries (DXGI, DXCore, its counters).
"""
import ctypes
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from .common import settings

VENDORS = {0x10DE: 'nvidia', 0x1002: 'amd', 0x1022: 'amd', 0x8086: 'intel'}
NAMES = {'nvidia': 'NVIDIA', 'amd': 'AMD', 'intel': 'Intel'}
SETTINGS = ('auto', *NAMES, 'off')
_FOUND, _SAID = {}, set()
_looking = threading.Lock()

# What each make is asked for. 'read': before "-i" (the chip's number is put in); 'stay': where its pictures can wait while
# nobody looks at them; 'h264' / 'hevc': its encoders; 'save', 'upload', 'blur', 'small': how they are asked in each kind of job.
# The NVIDIA row is what EditKaro always asked (tests/test_card_photo.py compares it letter by letter): never tidy it up.
# The others: {q} is a quality number, tried on this computer (trials.writes_as); STEPS from the best picture to the smallest file.
MAKES = {
    'nvidia': {
        'read': ['-hwaccel', 'cuda'], 'stay': 'cuda', 'h264': 'h264_nvenc', 'hevc': 'hevc_nvenc',
        'save': ['-c:v', 'h264_nvenc', '-preset', 'p6', '-tune', 'hq', '-rc', 'vbr', '-cq', '23', '-b:v', '0',
                 '-spatial-aq', '1', '-temporal-aq', '1', '-bf', '3', '-b_ref_mode', 'middle'],
        'upload': ['-c:v', 'h264_nvenc', '-preset', 'p6', '-tune', 'hq', '-rc', 'vbr', '-cq', '19', '-b:v', '0'],
        'blur': ['-c:v', 'hevc_nvenc', '-preset', 'p5', '-tune', 'hq', '-rc', 'vbr', '-cq', '18', '-b:v', '0',
                 '-maxrate', '150M', '-bufsize', '300M', '-pix_fmt', 'yuv420p', '-tag:v', 'hvc1'],
        'small': ['-c:v', 'h264_nvenc', '-preset', 'p4', '-tune', 'hq', '-rc', 'vbr', '-cq', '{q}', '-b:v', '0',
                  '-spatial-aq', '1', '-pix_fmt', 'yuv420p'],
    },
    'amd': {
        'read': ['-hwaccel', 'd3d11va', '-hwaccel_device', '{number}'], 'stay': 'd3d11', 'h264': 'h264_amf', 'hevc': 'hevc_amf',
        'save': ['-c:v', 'h264_amf', '-quality', 'quality', '-rc', 'cqp', '-qp_i', '{q}', '-qp_p', '{q+2}', '-g', '250'],
        'upload': ['-c:v', 'h264_amf', '-quality', 'quality', '-rc', 'cqp', '-qp_i', '{q}', '-qp_p', '{q+2}'],
        'blur': ['-c:v', 'hevc_amf', '-quality', 'quality', '-rc', 'cqp', '-qp_i', '{q}', '-qp_p', '{q+2}', '-g', '250',
                 '-pix_fmt', 'yuv420p', '-tag:v', 'hvc1'],
        'small': ['-c:v', 'h264_amf', '-quality', 'balanced', '-rc', 'cqp', '-qp_i', '{q}', '-qp_p', '{q+2}', '-g', '250', '-pix_fmt',
                  'yuv420p'],
    },
    # (Intel: by ffmpeg's documentation, nobody here has one. A quality number alone asks for its "intelligent constant quality".)
    'intel': {
        'read': ['-hwaccel', 'd3d11va', '-hwaccel_device', '{number}'], 'stay': 'd3d11', 'h264': 'h264_qsv', 'hevc': 'hevc_qsv',
        'save': ['-c:v', 'h264_qsv', '-preset', 'medium', '-global_quality', '{q}'],
        'upload': ['-c:v', 'h264_qsv', '-preset', 'medium', '-global_quality', '{q}'],
        'blur': ['-c:v', 'hevc_qsv', '-preset', 'medium', '-global_quality', '{q}', '-pix_fmt', 'nv12', '-tag:v', 'hvc1'],
        'small': ['-c:v', 'h264_qsv', '-preset', 'fast', '-global_quality', '{q}', '-pix_fmt', 'nv12'],
    },
}
STEPS = (16, 17, 18, 19, 20, 21, 22, 23)
# On Linux AMD's and Intel's chips are read through VAAPI, by their file (/dev/dri/renderD128). Their encoders above take ordinary
# pictures there too, where the driver and ffmpeg have them (Intel's more often than AMD's); else the processor writes.
LINUX_READS = {'read': ['-hwaccel', 'vaapi', '-hwaccel_device', '{number}'], 'stay': 'vaapi'}


def asks(maker, purpose, q=None):
    """A make's encoder with its arguments for this kind of job, at quality step q."""
    put = {'{q}': str(q), '{q+2}': str((q or 0) + 2)}
    return [put.get(a, a) for a in MAKES[maker][purpose]]


# ---------------------------------------------------------------- which chips are there

def _made_up(text):
    """EDITKARO_CHIPS (the tests): "nvidia", "amd,nvidia" (in this order), "none"."""
    return [{'make': m, 'name': f'{NAMES[m]} (made up)', 'number': i, 'own_mb': 4096, 'shared_mb': 8000, 'driver': '1.0',
             'inside': m == 'intel', 'luid': None} for i, m in enumerate(x.strip() for x in text.split(',')) if m in NAMES]


class _GUID(ctypes.Structure):
    _fields_ = [('a', ctypes.c_uint32), ('b', ctypes.c_uint16), ('c', ctypes.c_uint16), ('d', ctypes.c_ubyte * 8)]

    def __init__(self, text):
        a, b, c, d, e = text.split('-')
        super().__init__(int(a, 16), int(b, 16), int(c, 16), (ctypes.c_ubyte * 8)(*bytes.fromhex(d + e)))


class _Luid(ctypes.Structure):
    _fields_ = [('low', ctypes.c_uint32), ('high', ctypes.c_int32)]


class _Desc(ctypes.Structure):          # DXGI_ADAPTER_DESC1
    _fields_ = [('name', ctypes.c_wchar * 128), ('vendor', ctypes.c_uint32), ('device', ctypes.c_uint32), ('sub', ctypes.c_uint32),
                ('rev', ctypes.c_uint32), ('own', ctypes.c_size_t), ('system', ctypes.c_size_t), ('shared', ctypes.c_size_t),
                ('luid', _Luid), ('flags', ctypes.c_uint32)]


def _call(thing, at, *args, kinds=()):
    """One function of a Windows object (number `at` in its table). -> its answer (0 = done)."""
    table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(table[at])
    return fn(thing, *args)


RELEASE, ENUM_ADAPTERS1, CHECK_INTERFACE, GET_DESC1 = 2, 12, 9, 10
ADAPTER_BY_LUID, GET_PROPERTY, IS_INTEGRATED = 4, 6, 12


def _windows():
    """Every chip as Windows lists them (DXGI): their order is the number ffmpeg and onnxruntime go by."""
    P, by = ctypes.c_void_p, ctypes.byref
    factory, out = P(), []
    if ctypes.WinDLL('dxgi').CreateDXGIFactory1(by(_GUID('770aae78-f26f-4dba-a829-253c83d1b387')), by(factory)) != 0:
        raise OSError('Windows lists no graphics chips')
    try:
        for k in range(16):
            chip, d, version = P(), _Desc(), ctypes.c_int64()
            if _call(factory, ENUM_ADAPTERS1, k, by(chip), kinds=(ctypes.c_uint32, P)) != 0:
                break
            try:
                if _call(chip, GET_DESC1, by(d), kinds=(P,)) != 0 or d.flags & 2 or d.vendor not in VENDORS:     # (2: made of software)
                    continue
                got = _call(chip, CHECK_INTERFACE, by(_GUID('54ec77fa-1377-44e6-8c32-88fd5f44c84c')), by(version), kinds=(P, P))
                v = version.value & (1 << 64) - 1
                own = d.own // (1 << 20)
                out.append({'make': VENDORS[d.vendor], 'name': d.name.strip(), 'number': k, 'own_mb': own, 'shared_mb': d.shared // (1 << 20),
                            'driver': '.'.join(str(v >> s & 0xFFFF) for s in (48, 32, 16, 0)) if got == 0 else '?',
                            'inside': _inside(d.luid, own), 'luid': (d.luid.high, d.luid.low)})
            finally:
                _call(chip, RELEASE)
    finally:
        _call(factory, RELEASE)
    return out


def _inside(luid, own_mb):
    """Is this chip part of the processor (it uses the computer's memory)? Windows knows (DXCore, Windows 10 2004 and later); older
    ones: a chip with hardly any memory of its own."""
    P, by = ctypes.c_void_p, ctypes.byref
    factory, chip = P(), P()
    try:
        if ctypes.WinDLL('dxcore').DXCoreCreateAdapterFactory(by(_GUID('78ee5945-c36e-4b13-a669-005dd11c0f06')), by(factory)) == 0:
            try:
                if _call(factory, ADAPTER_BY_LUID, by(luid), by(_GUID('f0db4c7f-fe5a-42a2-bd62-f2a6cf6fc83e')), by(chip), kinds=(P, P, P)) == 0:
                    yes = ctypes.c_bool()
                    got = _call(chip, GET_PROPERTY, IS_INTEGRATED, 1, by(yes), kinds=(ctypes.c_uint32, ctypes.c_size_t, P))
                    _call(chip, RELEASE)
                    if got == 0:
                        return bool(yes.value)
            finally:
                _call(factory, RELEASE)
    except (OSError, AttributeError):
        pass
    return own_mb < 1024


def _windows_slowly():
    """The same from Windows' list of devices (a second): without their numbers."""
    import json
    r = subprocess.run(['powershell', '-NoProfile', '-Command', 'Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion, '
                        'AdapterRAM, PNPDeviceID | ConvertTo-Json'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
    rows, out = json.loads(r.stdout or '[]'), []
    for x in rows if isinstance(rows, list) else [rows]:
        at = str(x.get('PNPDeviceID') or '').upper().partition('VEN_')[2][:4]
        maker = VENDORS.get(int(at, 16)) if len(at) == 4 else None
        if maker:
            own = int(x.get('AdapterRAM') or 0) // (1 << 20)
            out.append({'make': maker, 'name': str(x.get('Name') or '').strip(), 'number': None, 'own_mb': own, 'shared_mb': 0,
                        'driver': str(x.get('DriverVersion') or '?'), 'inside': own < 1024, 'luid': None})
    return out


def _word(path, default=''):
    try:
        return Path(path).read_text(encoding='utf-8', errors='replace').strip()
    except OSError:
        return default


def _linux(at='/sys/class/drm'):
    """Every chip Linux has a driver for: the file ffmpeg opens (renderD128) is its number."""
    out = []
    for d in sorted(Path(at).glob('renderD*')):
        maker = VENDORS.get(int(_word(d / 'device' / 'vendor', '0') or '0', 16))
        if maker:
            own = int(_word(d / 'device' / 'mem_info_vram_total', '0') or 0) // (1 << 20)
            name = _word(d / 'device' / 'product_name') or f"{NAMES[maker]} graphics ({_word(d / 'device' / 'device', '?')})"
            out.append({'make': maker, 'name': name, 'number': f'/dev/dri/{d.name}', 'own_mb': own,
                        'shared_mb': int(_word(d / 'device' / 'mem_info_gtt_total', '0') or 0) // (1 << 20),
                        'driver': os.uname().release if hasattr(os, 'uname') else '?', 'luid': None,
                        'inside': maker != 'nvidia' and own < 1024, 'files': str(d / 'device')})
    return out


def _by_nvidias_own_tool():
    """An NVIDIA card the system's list leaves out (Linux without its screen part, a card for computing only) still answers its own
    tool, which every step asked before EK-038: it stays the one that is used. [] on a computer without that tool."""
    if not shutil.which('nvidia-smi'):
        return []
    r = subprocess.run(['nvidia-smi', '--query-gpu=name,driver_version,memory.total', '--format=csv,noheader,nounits'], capture_output=True,
                       text=True, encoding='utf-8', errors='replace', timeout=15)
    rows = [[v.strip() for v in line.split(',')] for line in r.stdout.splitlines()] if r.returncode == 0 else []
    return [{'make': 'nvidia', 'name': x[0], 'number': None, 'own_mb': int(x[2]), 'shared_mb': 0, 'driver': x[1], 'inside': False, 'luid': None}
            for x in rows if len(x) == 3 and x[2].isdigit()]


def cards():
    """Every graphics chip in this computer (looked for once a run), in the computer's own order. [] when it can't be asked."""
    made_up = os.environ.get('EDITKARO_CHIPS')
    if made_up:
        return _made_up(made_up)
    with _looking:
        if 'all' not in _FOUND:
            found = []
            for look in ((_windows, _windows_slowly) if os.name == 'nt' else (_linux,) if sys.platform.startswith('linux') else ()):
                try:
                    found = look()
                except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
                    found = []
                if found:
                    break
            if not any(c['make'] == 'nvidia' for c in found):
                try:
                    found = found + _by_nvidias_own_tool()
                except (OSError, ValueError, subprocess.SubprocessError):
                    pass
            _FOUND['all'] = found
    return _FOUND['all']


# ---------------------------------------------------------------- which one EditKaro uses

def setting(cfg=None):
    want = str((settings() if cfg is None else cfg).get('card', 'auto') or 'auto').strip().lower()
    if want not in SETTINGS:
        if want not in _SAID:
            _SAID.add(want)
            print(f'   ! settings "card" is "{want}": it can be {", ".join(SETTINGS)}; "auto" is used')
        want = 'auto'
    return want


def make(cfg=None):
    """Whose card EditKaro uses: 'nvidia', 'amd', 'intel' or 'off'. "auto" on a computer that lists no chip it knows: NVIDIA's way,
    which tries itself, as before EK-038."""
    want = setting(cfg)
    if want in ('nvidia', 'off'):
        return want
    there = {c['make'] for c in cards()}
    if want != 'auto':
        return want if want in there else 'off'
    return next((m for m in NAMES if m in there), 'nvidia')


def chosen(cfg=None):
    """The chip EditKaro uses, or None. Of two by one maker: a card of its own before one inside the processor, then the bigger."""
    m = make(cfg)
    mine = [c for c in cards() if c['make'] == m]
    return max(mine, key=lambda c: (not c['inside'], c['own_mb'])) if mine else None


def others(cfg=None):
    """Is it a card of another make than NVIDIA's (every step has to try itself there)?"""
    return make(cfg) in ('amd', 'intel')


def read_args(cfg=None):
    """What ffmpeg gets before "-i" to read on the chosen card, or [] when there is none (or its number isn't known)."""
    m = make(cfg)
    if m == 'nvidia':
        return list(MAKES[m]['read'])
    chip = chosen(cfg)
    row = LINUX_READS if sys.platform.startswith('linux') else MAKES.get(m)
    return [str(chip['number']) if a == '{number}' else a for a in row['read']] if chip and chip['number'] is not None else []


def directml_number(ort=None):
    """The number DirectML knows the chosen chip by: onnxruntime's own list with its maker (1.22 and later), else Windows' order."""
    chip = chosen()
    if chip is None:
        return None
    try:
        mine = [d for d in ort.get_ep_devices() if d.ep_name == 'DmlExecutionProvider' and VENDORS.get(d.device.vendor_id) == chip['make']]
        same = [d for d in mine if d.device.metadata.get('Description', '').strip() == chip['name']] or mine
        return int(same[0].ep_options['device_id'])
    except (AttributeError, KeyError, IndexError, ValueError, TypeError):
        return chip['number'] if isinstance(chip['number'], int) else None


def stay(cfg=None):
    """Where the chosen card's pictures wait ("-hwaccel_output_format")."""
    m = make(cfg)
    return (LINUX_READS if m in ('amd', 'intel') and sys.platform.startswith('linux') else MAKES.get(m) or {}).get('stay')


# ---------------------------------------------------------------- how busy is it

class _Value(ctypes.Structure):         # PDH_FMT_COUNTERVALUE_ITEM_W with a double in it
    _fields_ = [('name', ctypes.c_wchar_p), ('status', ctypes.c_uint32), ('value', ctypes.c_double)]


def _counters(wanted, twice_s=0.0):
    """Windows' counters, all places of each: {name: {place: number}}. twice_s: asked again after so many seconds (a share of
    time needs two looks)."""
    import time
    pdh, P, by = ctypes.WinDLL('pdh'), ctypes.c_void_p, ctypes.byref
    q, out, handles = P(), {}, {}
    if pdh.PdhOpenQueryW(None, 0, by(q)) != 0:
        return {}
    try:
        for name in wanted:
            h = P()
            if pdh.PdhAddEnglishCounterW(q, ctypes.c_wchar_p(name), 0, by(h)) == 0:
                handles[name] = h
        pdh.PdhCollectQueryData(q)
        if twice_s:
            time.sleep(twice_s)
            pdh.PdhCollectQueryData(q)
        for name, h in handles.items():
            size, count = ctypes.c_uint32(0), ctypes.c_uint32(0)
            pdh.PdhGetFormattedCounterArrayW(h, 0x200, by(size), by(count), None)
            if not size.value:
                continue
            buf = ctypes.create_string_buffer(size.value)
            if pdh.PdhGetFormattedCounterArrayW(h, 0x200, by(size), by(count), buf) == 0:
                rows = ctypes.cast(buf, ctypes.POINTER(_Value))
                out[name] = {rows[i].name: rows[i].value for i in range(count.value) if rows[i].status in (0, 1)}
    finally:
        pdh.PdhCloseQuery(q)
    return out


OWN, SHARED, WORK = (r'\GPU Adapter Memory(*)\Dedicated Usage', r'\GPU Adapter Memory(*)\Shared Usage',
                     r'\GPU Engine(*)\Utilization Percentage')


def now(chip):
    """{'name', 'driver', 'total_mb', 'used_mb', 'busy' (%), 'inside'} of a chip that isn't NVIDIA's, or None when it can't be asked. A chip
    inside the processor uses the computer's memory: both kinds count."""
    if not chip:
        return None
    own, shared, busy = None, 0.0, 0.0
    try:
        if chip.get('files'):
            at = Path(chip['files'])
            own = int(_word(at / 'mem_info_vram_used')) / (1 << 20)
            shared = int(_word(at / 'mem_info_gtt_used', '0') or 0) / (1 << 20)
            busy = float(_word(at / 'gpu_busy_percent', '0') or 0)
        elif chip.get('luid') and os.name == 'nt':
            got = _counters((OWN, SHARED, WORK), 0.2)
            key = 'luid_0x%08X_0x%08X' % (chip['luid'][0] & 0xFFFFFFFF, chip['luid'][1])
            mine = {n: {p: v for p, v in rows.items() if key.lower() in p.lower()} for n, rows in got.items()}
            own, shared = (sum(mine[n].values()) / (1 << 20) if mine.get(n) else None for n in (OWN, SHARED))
            work = {}
            for place, v in (mine.get(WORK) or {}).items():         # (each program and each part of the chip: the busiest part)
                part = place.rpartition('_eng_')[2]
                work[part] = work.get(part, 0.0) + v
            busy = max(work.values(), default=0.0)
    except (OSError, ValueError, AttributeError):
        own = None
    if own is None:
        return None
    total = chip['own_mb'] + (chip['shared_mb'] if chip['inside'] else 0)
    return {'name': chip['name'], 'driver': chip['driver'], 'total_mb': total, 'used_mb': int(own + ((shared or 0) if chip['inside'] else 0)),
            'busy': int(min(100, busy)), 'inside': chip['inside']}


def told(chip):
    """A chip in plain words, for the list: its maker, its memory, where it sits."""
    where = 'inside the processor, shares the computer\'s memory' if chip['inside'] else 'a card of its own'
    return f"{chip['name']} ({NAMES[chip['make']]}, {chip['own_mb'] / 1024:.1f} GB of its own memory, {where}; driver {chip['driver']})"
