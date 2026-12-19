"""python mkstate.py church old.ips new.ips 2: make Azahar state slot 2 from state/church.bin (taken with build old.ips) with build new.ips
in it. The way to try a build on the Mac: the emulator keeps its translated code when memory is written from outside (az.py patch crashes
a running game), but loading a state starts clean. Then: python az.py load 2
The compressed stream must carry its size (--stream-size), or Azahar stops with 'input stream error'."""
import sys, os, subprocess
here = os.path.dirname(os.path.abspath(__file__)); AZ = os.path.join(here, '../../azahar-mac/app/azahar-macos-arm64-2127.1.1/user/states/')
def recs(p):
    b = open(p, 'rb').read(); i = 5; r = {}
    while i < len(b) - 3:
        a = int.from_bytes(b[i:i+3], 'big'); k = int.from_bytes(b[i+3:i+5], 'big'); r[a] = b[i+5:i+5+k]; i += 5 + k
    return r
name, old, new, slot = sys.argv[1:5]
m = bytearray(open(f'{here}/state/{name}.bin', 'rb').read()); code = open(f'{here}/data/code.bin', 'rb').read()
img = bytearray(code[:0x625000])
for a, d in recs(old).items(): img[a:a+len(d)] = d
key = bytes(img[0x200400:0x200460]); at = []; p = m.find(key)
while p >= 0: at.append(p - 0x200400); p = m.find(key, p + 1)
n = 0
for t in at:
    if sum(x != y for x, y in zip(m[t:t+0x625000:4], img[::4])) > 8: continue       # a copy of the code with the old build in it (a few literals may have been changed by hand)
    for a, d in recs(old).items(): m[t+a:t+a+len(d)] = code[a:a+len(d)]
    for a, d in recs(new).items(): m[t+a:t+a+len(d)] = d
    n += 1
assert n, 'the old build is not in this state'
src = [f for f in os.listdir(AZ) if f.endswith('.cst')][0]; head = open(AZ + src, 'rb').read(0x100)
z = subprocess.run(['zstd', '-1', '-c', '-q', '--stream-size=%d' % len(m)], input=bytes(m), stdout=subprocess.PIPE, check=True).stdout
out = AZ + src[:17] + '%02d.cst' % int(slot); open(out, 'wb').write(head + z); print('copies patched:', n, 'of', len(at), '->', out)
