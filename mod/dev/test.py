import struct,sys
from emu import *
APP,MGR,PL,SAVE,PADO,RAW,CAM=0x8000000,0x8001000,0x8002000,0x8100000,0x8003000,0x8004000,0x8005000
fl=lambda x:struct.pack('<f',x); w=lambda x:struct.pack('<I',x)
class G:
    def __init__(s,code):
        u=s.u=mk(code); W=u.mem_write
        W(0x7be2fc,b'\0');W(0x7be300,w(APP));W(APP+8,w(MGR));W(APP+12,w(PADO));W(MGR+0x48,w(PL))
        W(0x7be31c,b'\0');W(0x7be320,w(SAVE));W(0x7be36c,b'\0');W(0x7be370,w(RAW))
        for a,v in ((0x7e7000,(0,0,0)),(0x7e7018,(1,0,0)),(0x7e7024,(0,1,0)),(0x7e7030,(0,0,1)),(0x7e709c,(0,0,0,1))): W(a,b''.join(map(fl,v)))
        s.ok(1)
        W(CAM,b'\xaa'*0x300)   # garbage, so the constructor must init our field
        s.stub(0x4b65c0); s.stub(0x2aec34); s.stub(0x4b6590)
        s.ctor(); W(CAM+0x170,b'\0')
    def stub(s,a): s.u.mem_write(a,w(0xe12fff1e))
    def ok(s,v): s.u.mem_write(0x6343cc,w(0xe3a00000|v)+w(0xe12fff1e)); s.u.ctl_remove_cache(0x6343c0,0x6343e0)
    def ctor(s):  # run just the float-init part of the constructor
        u=s.u; u.reg_write(UC_ARM_REG_R4,CAM); u.reg_write(UC_ARM_REG_SP,0x100f0000)
        u.emu_start(0x44386c,0x443930)
    def g(s,o,b=CAM): return struct.unpack('<f',s.u.mem_read(b+o,4))[0]
    def p(s,o,v): s.u.mem_write(CAM+o,fl(v))
    def stick(s,x,y,held=0,pressed=0):
        s.u.mem_write(RAW+0x24,fl(x)+fl(y))
        h=held|(0x1000 if x>.5 else 0)|(0x800 if x<-.5 else 0)
        s.u.mem_write(PADO+0x6c,w(pressed)+w(0)+w(h))
    def frame(s,dt=1/30):
        for f in (0x441b24,0x44205c):
            s.u.reg_write(UC_ARM_REG_S0,struct.unpack('<I',fl(dt))[0]); call(s.u,f,CAM)
    def setp(s,pitch,dist=16.,dur=0.,lr=0x8fffff0):
        u=s.u; import math
        P=0x8010000; u.mem_write(P,fl(0)+fl(-dist*math.sin(math.radians(pitch)))+fl(dist*math.cos(math.radians(pitch)))+fl(0)*3+fl(dur)+w(0)*2)
        u.reg_write(UC_ARM_REG_S0,struct.unpack('<I',fl(pitch))[0]); u.reg_write(UC_ARM_REG_R4,0); u.reg_write(UC_ARM_REG_R5,0)
        call(u,0x441994,CAM,P,P+12,P+24,stop=lr)
    def internal(s):   # the game's own "freeze current view as new base" call
        call(s.u,0x4429a8,CAM)
    def height(s):
        Q=0x8020000; u=s.u
        for r,o in ((UC_ARM_REG_S0,0x118),(UC_ARM_REG_S1,0x100)): u.reg_write(r,struct.unpack('<I',u.mem_read(CAM+o,4))[0])
        u.reg_write(UC_ARM_REG_S2,0); u.mem_write(Q,fl(0)*3+fl(1)); call(u,0x1cec28,Q)
        x,y,z,q=struct.unpack('<4f',u.mem_read(Q,16)); d=sum(s.g(o)**2 for o in(0x94,0x98,0x9c))**.5
        return d*2*(y*z-q*x), d
    base=lambda s:struct.unpack('<f',s.u.mem_read(0x7a6070,4))[0]
def chk(n,c,*i): print('PASS' if c else 'FAIL',n,*[round(x,3) if isinstance(x,float) else x for x in i]); R.append(c)
R=[]; near=lambda a,b,e=.02:abs(a-b)<e
o=G('data/code.bin'); n=G('data/patched.bin')
chk('constructor zeroes tilt',n.g(0x10c)==0,n.g(0x10c))
for k in (o,n): k.setp(-27.); k.stick(0,0); k.frame()
cam=lambda k:bytes(k.u.mem_read(CAM,0x10c))+bytes(k.u.mem_read(CAM+0x110,0x1f0))
chk('idle identical to original',cam(o)==cam(n),n.g(0x100),n.height())
for k in (o,n): k.stick(1,.25); [k.frame() for _ in range(20)]
chk('right + slight diagonal: identical to original',cam(o)==cam(n),n.g(0x11c))
for k in (o,n): k.stick(0,1); k.frame()
h0=o.height()[0]; chk('original ignores up',near(o.g(0x100),-27))
[n.frame() for _ in range(15)]; chk('up tilts up smoothly, camera lowers',-27<n.g(0x100)<-2 and n.height()[0]<h0,n.g(0x100),h0,n.height()[0])
[n.frame() for _ in range(200)]; chk('up limit',near(n.g(0x100),-2),n.g(0x100),n.height())
n.stick(0,0); [n.frame() for _ in range(50)]; chk('holds when released',near(n.g(0x100),-2))
n.stick(0,-1); [n.frame() for _ in range(300)]; chk('down limit',near(n.g(0x100),-57),n.g(0x100),n.height())
call(n.u,0x442278,CAM); a=n.g(0x2a62c+4,SAVE); chk('saved state has base angle',near(a,-27),a)
for _ in range(50): n.stick(0,0); n.internal(); n.frame()
chk('50x talk/zoom: no drift',near(n.base(),-27) and near(n.g(0x100),-57),n.base(),n.g(0x100))
n.stick(0,0,held=0x30,pressed=0x20); n.frame(); n.stick(0,0); n.frame(); chk('L+R recenters',near(n.g(0x100),-27),n.g(0x100))
n.ok(0); n.stick(0,1); [n.frame() for _ in range(30)]; chk('ignored while game locks camera',near(n.g(0x100),-27)); n.ok(1)
n.stick(0,1); [n.frame() for _ in range(100)]; n.stick(0,0)
n.setp(320.); n.frame(); chk('new zone resets tilt (320 form)',near(n.g(0x100),320) and n.g(0x10c)==0,n.g(0x100))
n.stick(0,1); [n.frame() for _ in range(200)]; chk('320 base up',near(n.g(0x100),345),n.g(0x100))
n.stick(0,-1); [n.frame() for _ in range(400)]; chk('320 base down',near(n.g(0x100),290),n.g(0x100))
for b,hi,lo in((-5.,12,-35),(-50.,-25,-75),(-90.,-65,-90)):
    n.setp(b); n.stick(0,1); [n.frame() for _ in range(300)]; u=n.g(0x100); n.stick(0,-1); [n.frame() for _ in range(400)]; chk(f'base {b}',near(u,hi) and near(n.g(0x100),lo),u,n.g(0x100))
n.stick(float('nan'),float('nan')); n.frame(); chk('NaN stick safe',n.g(0x100)==n.g(0x100))
print(sum(R),'/',len(R))
