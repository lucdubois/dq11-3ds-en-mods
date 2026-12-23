"""camera and ground: the free camera's whole step (0x442d5c, then 0x440a74) with and without the ground check (GROUND in build.py), on a saved
state of a walking scene: ST=bang | ques | field.  Needs data/code.ips."""
import struct,os,math
from unicorn import *; from unicorn.arm_const import *
from cs2 import m,TX,RO,DA,HF,LF,o as code
fl=lambda *v:struct.pack('<%df'%len(v),*v)
def ips(p,skip=()):
    d=bytearray(code[:0x625000]); b=open(p,'rb').read(); i=5
    while i<len(b)-3:
        a=int.from_bytes(b[i:i+3],'big'); n=int.from_bytes(b[i+3:i+5],'big')
        if a not in skip: d[a:a+n]=b[i+5:i+5+n]
        i+=5+n
    return bytes(d)
class T:
    def __init__(s,skip=()):
        u=s.u=Uc(UC_ARCH_ARM,UC_MODE_ARM); u.ctl_set_cpu_model(UC_CPU_ARM_1176); u.mem_map(0x100000,0x740000); u.mem_write(0x100000,ips('data/code.ips',skip)); u.mem_write(0x725000,m[RO:RO+0x76000]); u.mem_write(0x79b000,m[DA:DA+0x9f000])
        u.mem_map(0x8000000,0x240000); u.mem_write(0x8000000,m[HF:HF+0x240000]); u.mem_map(0x8ff0000,0x10000); u.mem_map(0x10000000,0x100000); u.mem_map(0x30000000,0x7000000); u.mem_write(0x30000000,m[LF:LF+0x7000000])
        u.reg_write(UC_ARM_REG_C1_C0_2,0xf<<20); u.reg_write(UC_ARM_REG_FPEXC,1<<30)
        app=s.w(0x7be300); s.cam=s.w(s.w(s.w(app+8)+0x74)+0x40); s.raw=s.w(0x7be370); s.pad=s.w(app+12); u.mem_write(s.cam+0x10c,fl(0)); u.mem_write(s.cam+0x171,b'\0\0\0')
    def w(s,a): return struct.unpack('<I',s.u.mem_read(a,4))[0]
    def f(s,a,n=1): r=struct.unpack('<%df'%n,s.u.mem_read(a,4*n)); return r[0] if n==1 else r
    def call(s,a,*r,s0=None):
        for k,v in enumerate(r): s.u.reg_write(UC_ARM_REG_R0+k,v)
        s.u.reg_write(UC_ARM_REG_SP,0x100f0000); s.u.reg_write(UC_ARM_REG_LR,0x8fffff0)
        if s0 is not None: s.u.reg_write(UC_ARM_REG_S0,struct.unpack('<I',fl(s0))[0])
        s.u.emu_start(a,0x8fffff0); return s.u.reg_read(UC_ARM_REG_R0)
    def step(s,x=0,y=0,n=1):
        s.u.mem_write(s.raw+0x24,fl(x,y)); h=(0x1000 if x>.5 else 0)|(0x800 if x<-.5 else 0); s.u.mem_write(s.pad+0x6c,struct.pack('<3I',0,0,h))
        for _ in range(n): s.call(0x442d5c,s.cam,s0=1/30); s.call(0x440a74,s.cam,s0=1/30)
    pos=property(lambda s:s.f(s.cam+0x68,3)); tgt=property(lambda s:s.f(s.cam+0x74,3)); own=property(lambda s:s.f(s.cam+4,6)); dist=property(lambda s:math.dist(s.pos,s.tgt))
    def above(s):
        """height of the camera over the ground (None: no ground there)"""
        p=s.pos; A,B,R=0x100e0000,0x100e0010,0x100e0020; s.u.mem_write(A,fl(p[0],p[1]+2.5,p[2])); s.u.mem_write(B,fl(p[0],p[1]-60,p[2])); s.call(0x574044,R,A,B); co=s.w(0x7be318)
        return p[1]-s.f(co+0x30) if s.call(0x2e7f08,co,R,0,0) else None
def way(s): d=s.dist; return [(b-a)/d for a,b in zip(s.pos,s.tgt)]
o,n=T((0x340c48,)),T(); R=[]
def chk(t,c,*i): R.append(bool(c)); print('PASS' if c else 'FAIL',t,*[round(x,2) if isinstance(x,float) else x for x in i])
both=lambda *a:[k.step(*a) for k in (o,n)]
both(0,0,20); chk('not tilted: as without the check',o.pos==n.pos and o.tgt==n.tgt,o.dist)
c=0
for _ in range(40): both(1,0,2); c+=o.pos==n.pos
chk('turning, not tilted: as without',c>=38,c,'/ 40')
both(0,1,70); a,b=o.above(),n.above(); chk('tilted up: above the ground',b is None or b>.25,'without',a,'with',b,'distance',o.dist,n.dist)
u=[0,0]; mn=9.; out=0; same=1; last=n.dist
for _ in range(110):
    both(1,0); q=[k.above() for k in (o,n)]; u=[x+(y is not None and y<.05) for x,y in zip(u,q)]; mn=min(mn,q[1] if q[1] is not None else 9.); out=max(out,n.dist-last); last=n.dist; same=min(same,sum(x*y for x,y in zip(way(o),way(n))))
chk('all the way round: never under',u[1]==0,'steps under without',u[0],'with',u[1],'lowest',mn); chk('comes out gently',out<.7*o.dist,out); chk('same direction of view, the camera itself untouched',same>.9999 and o.own==n.own)
both(0,-1,40); both(0,0,60); chk('tilted down again: as without, nothing kept',o.pos==n.pos and n.u.mem_read(n.cam+0x172,2)==b'\0\0')
print(sum(R),'/',len(R))
