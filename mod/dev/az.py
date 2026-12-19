"""Drive the Azahar copy in ../../azahar-mac over its scripting port (Emulation > Configure > Debug: RPC server on).
   python3 az.py press A [seconds]   |  shot out.png  |  patch build.ips  |  hot old.ips new.ips  |  save N  |  load N  |  seq A,1 DOWN,0.3 A,2 ..."""
import sys, time, struct, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../azahar-mac/app/azahar-macos-arm64-2127.1.1/scripting'))
from AzaharRPC import AzaharRPC
c = AzaharRPC(timeout=3)
try: c.set_process(next(iter(c.process_list())))       # a restart or a loaded state forgets the selected process
except Exception: pass
def press(b, hold=0.15, wait=0.5):
    c.set_input(tuple(x for x in b.split('+') if x)); time.sleep(hold); c.set_input(); time.sleep(wait)
def shot(path): open(path, 'wb').write(c.screenshot())
def patch(ips):
    b = open(ips, 'rb').read(); i = 5; n = 0
    while i < len(b) - 3:
        a = int.from_bytes(b[i:i+3], 'big'); k = int.from_bytes(b[i+3:i+5], 'big'); d = b[i+5:i+5+k]; i += 5 + k
        if c.read_memory(a + 0x100000, k) != d: assert c.write_memory(a + 0x100000, d); n += 1
    return n
def recs(ips):
    b = open(ips, 'rb').read(); i = 5; r = {}
    while i < len(b) - 3:
        a = int.from_bytes(b[i:i+3], 'big'); k = int.from_bytes(b[i+3:i+5], 'big'); r[a + 0x100000] = b[i+5:i+5+k]; i += 5 + k
    return r
def hot(old, new):
    """Swap one build for another in the running game: unhook (single words back to the game's own), write the bodies, hook again."""
    code = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data/code.bin'), 'rb').read()
    o, n = recs(old), recs(new)
    orig = lambda a: code[a-0x100000:a-0x100000+4]
    twin = lambda a: orig(a)[2:] == b'\x2d\xe9'      # a 'push': the start of a function whose body we took; its jump away must stay
    for a, d in o.items():      # every hook, also those that don't change: what they call may move
        if len(d) == 4 and not twin(a): assert c.write_memory(a, orig(a))
    time.sleep(0.3)
    for a, d in n.items():
        if (len(d) > 4 or twin(a)) and c.read_memory(a, len(d)) != d: assert c.write_memory(a, d)
    for a, d in o.items():      # bodies the new build doesn't have: harmless leftovers, but put the game's code back
        if len(d) > 4 and a not in n: assert c.write_memory(a, code[a-0x100000:a-0x100000+len(d)])
    for a, d in n.items():
        if len(d) == 4 and not twin(a): assert c.write_memory(a, d)
    return all(c.read_memory(a, len(d)) == d for a, d in n.items())
rd = lambda a, n=4: c.read_memory(a, n)
w = lambda a: struct.unpack('<I', rd(a))[0]
if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'press': press(a[1], 0.15, float(a[2]) if len(a) > 2 else 0.5)
    elif a[0] == 'seq':
        for x in a[1:]:
            b, _, t = x.partition(','); press(b, 0.15, float(t or 0.5))
    elif a[0] == 'shot': shot(a[1])
    elif a[0] == 'patch': print('records written:', patch(a[1]))
    elif a[0] == 'hot': print('in place:', hot(a[1], a[2]))
    elif a[0] == 'save': print(c.save_state(int(a[1])))
    elif a[0] == 'load': print(c.load_state(int(a[1])))
