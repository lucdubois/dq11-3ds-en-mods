#!/usr/bin/env python3
"""Checks the plugin's patch writer on a computer: random option sets are applied one after the other to a copy of the game's
code, and after each one the memory must equal the game with build.py's code.ips for those options (so switching leaves no trace).

    python3 plugin/test/run.py <game.3ds, game.cia or code.bin>"""
import sys, os, random, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..', '..'); sys.path.insert(0, os.path.join(ROOT, 'mod'))
from mkweb import code_of, SETTINGS
def flags(o, v):
    f = [x for x, on in (('--no-tilt', not o['tilt']), ('--no-nudge', not o['nudge']), ('--no-skip-intro', not o['skip']), ('--invert', o['invert']), ('--orbit', o['orbit']), ('--zr-toggle', o['zr'] == 1),
                         ('--no-fast-battles', not o['fast'] or o['zr'] == 2), ('--catchup', o['catchup']), ('--no-fast-forward', not o['ff'] or o['zr'] == 2), ('--profile', o['s3d'] and o['bars'])) if on]
    if o['fast'] and o['zr'] != 2: f.append('BATTLE_SPEED=%d' % o['fast'])
    if o['s3d']: f += ['--cull'] + ['--zl'] * o['zl'] if o['cull'] else ['--stereo', '--both']
    v = dict(v)
    if not o['fade'] or v['CULL_FADE'] > v['CULL_DIST']: v['CULL_FADE'] = v['CULL_DIST']
    return f + ['%s=%r' % kv for kv in v.items()]
def main():
    code = code_of(sys.argv[1]); rnd = random.Random(11); N = 24
    with tempfile.TemporaryDirectory() as t:
        cb, exe = os.path.join(t, 'code.bin'), os.path.join(t, 'host'); open(cb, 'wb').write(code)
        subprocess.run(['c++', '-std=c++11', '-O1', '-o', exe, os.path.join(HERE, 'host.cpp')], check=True)
        jobs = []; args = []
        for i in range(N):          # the option sets first: each run applies all sets up to its own, so the runs don't depend on each other
            o = {k: rnd.randint(0, 1) for k in ('tilt', 'nudge', 'skip', 'invert', 'catchup', 's3d', 'cull', 'fade', 'zl', 'bars', 'ff', 'orbit')}; o['fast'] = rnd.choice((0, 2, 3, 4)); o['zr'] = rnd.choice((0, 1, 2))
            v = {n: round(rnd.uniform(s[1], s[2]) / s[3]) * s[3] for n, s in SETTINGS.items()}
            v = {n: float('%g' % x) for n, x in v.items()}
            args += [''.join(str(o[k]) for k in ('tilt', 'nudge', 'skip', 'invert', 'fast', 'catchup', 's3d', 'cull', 'fade', 'zl', 'bars', 'ff', 'orbit', 'zr'))] + [repr(v[n]) for n in SETTINGS]
            jobs.append((i, o, v, list(args)))
        def one(job):
            i, o, v, args = job
            out, ips = os.path.join(t, '%d.bin' % i), os.path.join(t, '%d.ips' % i)
            subprocess.run([exe, cb, out] + args, check=True)
            subprocess.run([sys.executable, os.path.join(ROOT, 'mod', 'build.py'), cb, ips] + flags(o, v), check=True, stdout=subprocess.DEVNULL)
            want = bytearray(code); b = open(ips, 'rb').read(); p = 5
            while p < len(b) - 3:
                a = int.from_bytes(b[p:p+3], 'big'); n = int.from_bytes(b[p+3:p+5], 'big'); want[a:a+n] = b[p+5:p+5+n]; p += 5 + n
            got = bytearray(open(out, 'rb').read()); got[0x4b1d40:0x4b1d44] = want[0x4b1d40:0x4b1d44]; got = bytes(got)   # the plugin writes this one itself (InstallFrameHook)
            os.remove(out)
            # a number may differ in its last bit: the plugin keeps the settings as 32-bit numbers
            d = [x for x in range(0, len(got), 4) if got[x:x+4] != want[x:x+4] and abs(int.from_bytes(got[x:x+4], 'little') - int.from_bytes(want[x:x+4], 'little')) > 1] if got != bytes(want) else []
            if d: print('different after set %d: %s, %d words, first at 0x%x' % (i, args[-1 - len(SETTINGS)], len(d), 0x100000 + d[0]))
            return bool(d)
        with ThreadPoolExecutor(os.cpu_count() or 2) as ex: bad = sum(ex.map(one, jobs))
    print('%d/%d option sets, applied one after the other, give the same memory as build.py' % (N - bad, N)); sys.exit(1 if bad else 0)
if __name__ == '__main__': main()
