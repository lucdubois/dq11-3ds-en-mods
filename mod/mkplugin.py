#!/usr/bin/env python3
"""Makes plugin/Sources/patches.inc for the 3GX plugin from docs/data.js (run mkweb.py first):

    python3 mod/mkplugin.py <game.3ds, game.cia or code.bin> [the same game with another version of the translation...]

The plugin holds the same pieces as the web builder and writes them into the running game. The game files are only read
to store checksums of their code, so that the plugin leaves any other version of the game alone."""
import sys, os, re, json, zlib, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from mkweb import code_of, FORMULAS, SETTINGS
DATA = os.path.join(HERE, '..', 'docs', 'data.js'); OUT = os.path.join(HERE, '..', 'plugin', 'Sources', 'patches.inc')
LUMA = (0x72403c, 0x724180)
EXTRA = (0x1021e8, 0x5b0430, 0x5b1d40, 0x5b22cc)     # what the plugin's own hook reads or writes (InstallFrameHook in main.cpp)
KINDS = ('none', 'alt', 'both', 'cull', 'cullzl')
def main():
    d = json.loads(re.sub(r'^[^{]*', '', open(DATA).read()).rstrip().rstrip(';'))
    codes = [code_of(g) for g in sys.argv[1:]]; assert [hashlib.sha1(c).hexdigest() for c in codes] == d['codeSha1'], 'run mkweb.py with the same games first'
    blob = bytearray(); where = {}; recs = []; rec_of = {}; holes = []; lists = []
    fn = list(FORMULAS)
    def rec(r):
        key = json.dumps(r)
        if key not in rec_of:
            b = bytes.fromhex(r[1])
            if b not in where: where[b] = len(blob); blob.extend(b); blob.extend(b'\0' * (-len(blob) % 4))
            hs = r[2] if len(r) > 2 else []
            rec_of[key] = len(recs); recs.append((r[0], where[b], len(b), len(holes), len(hs)))
            holes.extend((o, fn.index(f)) for o, f in hs)
        return rec_of[key]
    def piece(m, k):
        ids = [rec(r) for r in d['modules'][m][k]]; lists.append((len(ids), ids)); return len(lists) - 1
    std = [piece('std', format(i, '02b')) for i in range(4)]
    fast = [piece('fast', str(n)) for n in [0] + d['speeds']]
    orb = [piece('orbit', str(i)) for i in (0, 1)]
    tog = [piece('toggle', str(i)) for i in (0, 1)]
    s3d = [piece('s3d', '%s,%d,%d,%d' % (k, b if k != 'none' else 0, c, f)) for k in KINDS for b in (0, 1) for c in (0, 1) for f in (0, 1)]
    flat = []; start = []
    pages = sorted({x & ~0xfff for r in recs for x in (r[0], r[0] + r[2] - 1)} | {x & ~0xfff for x in EXTRA})
    # checked ranges: whole pages, except where Luma3DS puts its file loader when the game has a 'romfs' folder (see CAVE in build.py)
    assert not any(r[0] < LUMA[1] and r[0] + r[2] > LUMA[0] for r in recs), 'a patch writes where Luma puts its file loader'
    ranges = []
    for p in pages: ranges += [(p, LUMA[0] - p), (LUMA[1], p + 0x1000 - LUMA[1])] if p <= LUMA[0] < p + 0x1000 else [(p, 0x1000)]
    for n, ids in lists: start.append((len(flat), n)); flat.extend(ids)
    o = ['// made by mod/mkplugin.py from docs/data.js. Do not edit.',
         '// every part of the game that a patch touches (4 KB pages; start, length), with the checksum it must have before, for each version of the\n// translation (in the order given to mkplugin.py; all of one column must match). (The framework changes a few',
         '// instructions elsewhere in the game for itself, so the whole code cannot be checked)',
         '#define N_VERSIONS %d' % len(codes),
         'static const u32 kCheck[][2 + N_VERSIONS] = {' + ' '.join('{0x%x,0x%x,%s},' % (p, n, ','.join('0x%08xu' % zlib.crc32(c[p-0x100000:p-0x100000+n]) for c in codes)) for p, n in ranges) + '};',
         '#define N_SPEEDS %d' % len(d['speeds']), 'static const int kSpeeds[] = {%s};' % ', '.join(map(str, d['speeds'])),
         '#define DEFAULT_SPEED %d' % d['defaultSpeed'],
         'enum { %s, N_SETTINGS };' % ', '.join('S_' + n for n in d['settings']),
         'enum { %s };' % ', '.join('F_' + n.upper() for n in fn),
         'struct Setting { const char *name; float min, max, step, def; };',
         'static const Setting kSettings[] = {'] + \
        ['    {"%s", %rf, %rf, %rf, %rf},' % (SETTINGS[n][0], float(s['min']), float(s['max']), float(s['step']), float(s['default'])) for n, s in d['settings'].items()] + \
        ['};', 'struct Rec { u32 addr; u16 off, len, hole, nholes; };', 'struct Hole { u16 off, formula; };', 'struct Piece { u16 first, count; };',
         'static const Rec kRecs[] = {'] + ['    {0x%x, %d, %d, %d, %d},' % r for r in recs] + \
        ['};', 'static const Hole kHoles[] = {' + ' '.join('{%d,%d},' % h for h in holes) + '};',
         'static const u16 kRecList[] = {' + ','.join(map(str, flat)) + '};',
         'static const Piece kPieces[] = {' + ' '.join('{%d,%d},' % s for s in start) + '};',
         'static const u8 kStd[4] = {%s};          // tilt*2 + nudge' % ','.join(map(str, std)),
         'static const u8 kFast[N_SPEEDS + 1] = {%s};   // 0 = off, then kSpeeds' % ','.join(map(str, fast)),
         'static const u8 kOrbit[2] = {%s};         // battle camera: off, on' % ','.join(map(str, orb)),
         'static const u8 kToggle[2] = {%s};        // ZR switches the speed-up: off, on' % ','.join(map(str, tog)),
         'enum { K_NONE, K_ALT, K_BOTH, K_CULL, K_CULLZL };',
         'static const u8 kS3d[5][2][2][2] = {%s};   // kind, timing bars, catch-up, fast-forward' % ', '.join('{{{%d,%d},{%d,%d}},{{%d,%d},{%d,%d}}}' % tuple(s3d[i:i+8]) for i in range(0, 40, 8)),
         'static const u8 kBlob[] __attribute__((aligned(4))) = {']
    o += ['    ' + ','.join(map(str, blob[i:i+48])) + ',' for i in range(0, len(blob), 48)] + ['};', '']
    os.makedirs(os.path.dirname(OUT), exist_ok=True); open(OUT, 'w').write('\n'.join(o))
    print('wrote', os.path.normpath(OUT), '-', len(recs), 'records,', len(blob), 'bytes,', len(holes), 'numbers that follow the settings')
if __name__ == '__main__': main()
