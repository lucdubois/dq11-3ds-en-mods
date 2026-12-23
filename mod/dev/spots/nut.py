"""small reader of Squirrel 3 bytecode (.cnut)"""
import struct,pk
class P:
    def __init__(s,b): s.b=b; s.i=0
    def u(s,f='<i'): v=struct.unpack_from(f,s.b,s.i)[0]; s.i+=struct.calcsize(f); return v
    def tag(s): t=s.b[s.i:s.i+4]; assert t in(b'TRAP',b'PART'),(t,s.i); s.i+=4
    def obj(s):
        t=s.u('<I')
        if t==0x08000010: n=s.u(); v=s.b[s.i:s.i+n].decode('shift_jis','replace'); s.i+=n; return v
        if t==0x05000002: return s.u()
        if t==0x05000004: return s.u('<f')
        if t==0x01000008: return bool(s.u())
        if t==0x01000001: return None
        raise Exception(hex(t))
    def fn(s):
        s.tag(); f=type('F',(),{})(); f.src=s.obj(); f.name=s.obj(); s.tag(); n=[s.u() for _ in range(8)]
        s.tag(); f.lit=[s.obj() for _ in range(n[0])]; s.tag(); f.par=[s.obj() for _ in range(n[1])]
        s.tag(); f.out=[(s.u(),s.obj(),s.obj()) for _ in range(n[2])]
        s.tag(); f.loc=[(s.obj(),s.u(),s.u(),s.u()) for _ in range(n[3])]
        s.tag(); s.i+=8*n[4]; s.tag(); s.i+=4*n[5]
        s.tag(); f.ins=[struct.unpack_from('<iBBBB',s.b,s.i+8*k) for k in range(n[6])]; s.i+=8*n[6]
        s.tag(); f.sub=[s.fn() for _ in range(n[7])]; f.stack=s.u(); s.i+=2; return f
def load(b): p=P(b); p.i=b.index(b"TRAP"); return p.fn()
def walk(f):
    yield f
    for g in f.sub: yield from walk(g)
def calls(f):
    """(name, args) of each call with the constants known in straight-line code"""
    R={}; O=[]
    for a1,op,a0,a2,a3 in f.ins:
        if op==1: R[a0]=f.lit[a1]                      # LOAD
        elif op==2: R[a0]=a1                           # LOADINT
        elif op==3: R[a0]=struct.unpack('<f',struct.pack('<i',a1))[0]
        elif op==4: R[a0]=f.lit[a1]; R[a2]=f.lit[a3]     # DLOAD
        elif op in (7,8): R[a0]=('fn',f.lit[a1] if op==8 else R.get(a1))      # PREPCALL(K)
        elif op==9: R[a0]=('fn',f.lit[a1])             # GETK
        elif op in (5,6):                              # TAILCALL, CALL
            g=R.get(a1); O.append((g[1] if isinstance(g,tuple) else g,[R.get(a2+k) for k in range(1,a3)]))
            if op==6 and a0!=255: R[a0]=('ret',O[-1][0])
        elif op==24: R[a0]=bool(a1)
        elif op==0x18: pass
    return O
if __name__=='__main__':
    import sys
    b=dict(pk.files(pk.pack(sys.argv[1])))['script.cnut']; print(b[:24])
    for g in walk(load(b)):
        print('##',g.name,g.par); 
        for c in calls(g): print('   ',c)
