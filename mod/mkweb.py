#!/usr/bin/env python3
"""Makes docs/data.js for the web builder (docs/index.html): every piece of the patch, assembled ahead of time, because a
browser cannot run clang. Run it after any change to build.py, then run docs/test.mjs:

    python3 mod/mkweb.py <game.3ds, game.cia or code.bin> [the same game with another version of the translation...]
    node docs/test.mjs   <game.3ds, game.cia or code.bin>

With several games, the pieces must come out the same for all of them: one patch serves every version.

The patch is the sum of five independent groups of records (address, bytes):
  std   camera tilt, nudge: one set per combination
  fast  fast battles: one set per speed (the speed is part of an instruction)
  orbit battle camera (C-stick turns, circle pad zooms): on or off
  toggle  ZR switches the speed-up on and off instead of being held: on or off
  s3d   3D, catch-up and fast-forward outside battles: one set per kind of 3D build, with or without the timing bars, catch-up, fast-forward
Settings that are plain numbers in the code ('holes') are found by building everything twice, with the defaults and with other
values, and matching each word that changed against the formulas in FORMULAS. docs/builder.js has the same formulas."""
import sys, os, re, json, struct, subprocess, tempfile, itertools, hashlib
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = os.path.join(HERE, 'build.py'); OUT = os.path.join(HERE, '..', 'docs', 'data.js')
# setting: (label, lowest, highest, step, other value used to find the holes)
SETTINGS = {
    'LOOK_UP':    ('Tilt up, most (degrees)', 0, 60, 1, 31.0),
    'LOOK_DOWN':  ('Tilt down, most (degrees)', 0, 60, 1, 17.0),
    'SPEED':      ('Tilt speed (share of the turn speed)', 0.1, 1.5, 0.05, 0.65),
    'DEADZONE':   ('C-stick dead zone for tilting', 0.05, 0.8, 0.05, 0.2),
    'CS_AMOUNT':  ('Nudge strength (share of the view)', 0.02, 0.4, 0.01, 0.22),
    'ORBIT_SPEED': ('Battle camera speed (degrees per second)', 20, 300, 10, 130.0),
    'ORBIT_ZOOM': ('Battle zoom strength (share of the view)', 0.05, 0.6, 0.05, 0.25),
    'DEPTH':      ('3D depth at full slider', 0.02, 0.2, 0.01, 0.07),
    'CULL_DIST':  ('Far NPCs gone beyond (units)', 6, 60, 1, 21.0),
    'CULL_FADE':  ('Far NPCs fade from (units)', 4, 60, 1, 13.0),
    'FF_SPEED':   ('Speed outside battles while ZR is held', 2, 4, 1, 3.0),
}
SPEEDS = (2, 3, 4)
f32 = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
FORMULAS = {    # the same as in docs/builder.js. v = the settings, plus INV (1, or -1 for inverted)
    'dead':  lambda v: v['DEADZONE'],
    'speed': lambda v: v['INV'] * v['SPEED'] / (1 - v['DEADZONE']),
    'up':    lambda v: v['LOOK_UP'],
    'down':  lambda v: -v['LOOK_DOWN'],
    'ex':    lambda v: v['CS_AMOUNT'],
    'ey':    lambda v: v['INV'] * v['CS_AMOUNT'],
    'orbx':  lambda v: -v['ORBIT_SPEED'] * 65536 / 360 / 30,
    'orby':  lambda v: -v['INV'] * 0.6 * v['ORBIT_SPEED'] * 65536 / 360 / 30,
    'zoom':  lambda v: -v['ORBIT_ZOOM'] / 262144,
    'depth': lambda v: v['DEPTH'],
    'lim':   lambda v: v['CULL_DIST'] ** 2,
    'fade':  lambda v: v['CULL_FADE'] ** 2,
    'ff':    lambda v: v['FF_SPEED'],
    'k':     lambda v: 255.0 / (v['CULL_DIST'] ** 2 - v['CULL_FADE'] ** 2) if v['CULL_FADE'] < v['CULL_DIST'] else 0.0,
}
def code_of(path):
    """the game's code from a .3ds, a .cia or a file that already is the code"""
    f = open(path, 'rb'); low = path.lower()
    if low.endswith('.3ds'): f.seek(0x4000 + 0x2c00 + 0x200)
    elif low.endswith('.cia'):
        h = struct.unpack('<IHHIIIIQ', f.read(0x20)); pad = lambda x: (x + 63) & ~63
        f.seek(pad(h[0]) + pad(h[3]) + pad(h[4]) + pad(h[5]) + 0x2c00 + 0x200)
    return f.read(0x6c3000)
def build(code_file, flags, values=None):
    """build.py with these options -> {address: bytes}"""
    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, 'o.ips')
        sets = ['%s=%r' % kv for kv in (values or {}).items() if kv[0] != 'INV'] + (['--invert'] if (values or {}).get('INV') == -1 else [])
        subprocess.run([sys.executable, BUILD, code_file, out] + list(flags) + sets, check=True, stdout=subprocess.DEVNULL)
        b = open(out, 'rb').read()
    i, r = 5, {}
    while i < len(b) - 3:
        a = int.from_bytes(b[i:i+3], 'big') + 0x100000; n = int.from_bytes(b[i+3:i+5], 'big'); assert a not in r; r[a] = b[i+5:i+5+n]; i += 5 + n
    return r
NO_STD = ['--no-tilt', '--no-nudge']; NO_FAST = ['--no-fast-battles']; NO_FF = ['--no-fast-forward']
def std_flags(key): return [f for f, on in zip(NO_STD, key) if on == '0'] + NO_FAST + NO_FF
def s3d_flags(key):
    kind, bars, catch, ff = key.split(',')
    return {'none': [], 'alt': ['--stereo'], 'both': ['--stereo', '--both'], 'cull': ['--cull'], 'cullzl': ['--cull', '--zl']}[kind] + ['--profile'] * (bars == '1') + ['--catchup'] * (catch == '1') + ['--no-fast-forward'] * (ff == '0') + NO_STD + NO_FAST
ALWAYS = 0x5b1d40
STD_KEYS = [''.join(k) for k in itertools.product('01', repeat=2)]
S3D_KEYS = ['%s,%d,%d,%d' % (k, b, c, f) for k in ('none', 'alt', 'both', 'cull', 'cullzl') for b in ((0,) if k == 'none' else (0, 1)) for c in (0, 1) for f in (0, 1)]
def pieces(code):
    with tempfile.NamedTemporaryFile(suffix='.bin') as cf:
        cf.write(code); cf.flush()
        text = open(BUILD).read()
        default = {n: float(re.search(r'^%s = ([-\d.]+)' % n, text, re.M).group(1)) for n in SETTINGS}; default['INV'] = 1
        other = {n: s[4] for n, s in SETTINGS.items()}; other['INV'] = -1
        vals = {f: (f32(fn(default)), f32(fn(other))) for f, fn in FORMULAS.items()}
        assert len(set(vals.values())) == len(vals) and all(a != b for a, b in vals.values()), 'two formulas cannot be told apart: change the other values'
        jobs = {('std', k): std_flags(k) for k in STD_KEYS}
        jobs.update({('s3d', k): s3d_flags(k) for k in S3D_KEYS})
        jobs.update({('fast', str(n)): NO_STD + NO_FF + ['BATTLE_SPEED=%d' % n] for n in SPEEDS})
        jobs[('orbit', '1')] = NO_STD + NO_FF + NO_FAST + ['--orbit']
        jobs[('toggle', '1')] = NO_STD + NO_FF + NO_FAST + ['--zr-toggle']
        with ThreadPoolExecutor(8) as ex:
            A = {k: ex.submit(build, cf.name, f) for k, f in jobs.items()}
            B = {k: ex.submit(build, cf.name, f, other) for k, f in jobs.items()}
        mods = {'std': {}, 's3d': {}, 'fast': {'0': []}, 'orbit': {'0': []}, 'toggle': {'0': []}}; holes = 0; always = None
        for (m, k) in jobs:
            a, b = A[(m, k)].result(), B[(m, k)].result(); assert [(x, len(a[x])) for x in a] == [(x, len(b[x])) for x in b], (m, k)
            recs = []
            for addr in sorted(a):
                if addr == ALWAYS:       # in every build, whatever the options: kept once, apart from the groups
                    assert a[addr] == b[addr] and always in (None, a[addr]); always = a[addr]; continue
                x, y = a[addr], b[addr]; hs = []
                if x != y:
                    assert len(x) % 4 == 0, hex(addr)
                    for o in range(0, len(x), 4):
                        if x[o:o+4] != y[o:o+4]:
                            w = struct.unpack('<I', x[o:o+4])[0], struct.unpack('<I', y[o:o+4])[0]
                            f = [n for n, v in vals.items() if v == w]; assert len(f) == 1, ('a number in the code that no formula explains', m, k, hex(addr + o), [hex(z) for z in w])
                            hs.append([o, f[0]]); holes += 1
                recs.append([addr, x.hex()] + ([hs] if hs else []))
            mods[m][k] = recs
    return mods, always, default, text, len(jobs), holes
def main():
    codes = [code_of(g) for g in sys.argv[1:]]; made = [pieces(c) for c in codes]
    assert all(m == made[0] for m in made), 'the patch is not the same for all these games'
    mods, always, default, text, n_pieces, holes = made[0]
    data = {'base': 0x100000, 'codeSize': len(codes[0]), 'codeSha1': [hashlib.sha1(c).hexdigest() for c in codes], 'speeds': list(SPEEDS),
            'settings': {n: {'label': s[0], 'min': s[1], 'max': s[2], 'step': s[3], 'default': default[n]} for n, s in SETTINGS.items()},
            'defaultSpeed': int(re.search(r'^BATTLE_SPEED = (\d+)', text, re.M).group(1)), 'always': [[ALWAYS, always.hex()]], 'modules': mods}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w').write('// made by mod/mkweb.py\nvar DQ11_DATA = ' + json.dumps(data, separators=(',', ':')) + ';\n')   # a script, not .json: the page then also works opened from disk
    print('wrote', os.path.normpath(OUT), os.path.getsize(OUT), 'bytes;', n_pieces, 'pieces,', holes, 'numbers that follow the settings')
if __name__ == '__main__': main()
