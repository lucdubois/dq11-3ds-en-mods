import struct,math,sys
from emu import *
import cs2
from live import ips,orig,fl,w
CM=0x334ea288; MGR=0x818cbb8; ST=0x839fe0
class K:
    def __init__(s,p,src=cs2):
        u=s.u=Uc(UC_ARCH_ARM,UC_MODE_ARM); u.ctl_set_cpu_model(UC_CPU_ARM_1176); m=cs2.m
        u.mem_map(0x100000,0x740000); u.mem_write(0x100000,ips(p) if p else orig[:0x625000])
        u.mem_write(0x725000,m[cs2.RO:cs2.RO+0x76000]); u.mem_write(0x79b000,m[cs2.DA:cs2.DA+0x9f000])
        u.mem_map(0x8000000,0x240000); u.mem_write(0x8000000,m[cs2.HF:cs2.HF+0x240000]); u.mem_map(0x8ff0000,0x10000); u.mem_map(0x10000000,0x100000)
        u.mem_map(0x30000000,0x7000000); u.mem_write(0x30000000,m[cs2.LF:cs2.LF+0x7000000])
        u.reg_write(UC_ARM_REG_C1_C0_2,0xf<<20); u.reg_write(UC_ARM_REG_FPEXC,1<<30)
    def f(s,a,n): return struct.unpack('<%df'%n,s.u.mem_read(a,4*n))
    def stick(s,x,y): s.u.mem_write(0x836f30+0x24,fl(x)+fl(y))
    def frame(s,n=1):
        for _ in range(n):
            s.u.reg_write(UC_ARM_REG_S0,struct.unpack('<I',fl(1/30))[0]); call(s.u,0x2aec9c,CM)
    def snap(s): return bytes(s.u.mem_read(CM,0x400))
    def view(s): return s.f(CM+0xd8,10)
    def mat(s): return s.f(CM+0x100,12)
def ang(a,b):
    # yaw(right+)/pitch(up+) of view b relative to a, degrees
    sub=lambda p,q:[x-y for x,y in zip(p,q)]; dot=lambda p,q:sum(x*y for x,y in zip(p,q)); cr=lambda p,q:[p[1]*q[2]-p[2]*q[1],p[2]*q[0]-p[0]*q[2],p[0]*q[1]-p[1]*q[0]]
    n=lambda p:[x/dot(p,p)**.5 for x in p]
    d=n(sub(a[3:6],a[0:3])); r=n(cr(d,a[6:9])); u=cr(r,d); e=n(sub(b[3:6],b[0:3]))
    return math.degrees(math.atan2(dot(e,r),dot(e,d))),math.degrees(math.atan2(dot(e,u),dot(e,d)))
R=[]
def chk(n,c,*i): R.append(bool(c)); print('PASS' if c else 'FAIL',n,*[round(x,3) if isinstance(x,float) else x for x in i])
o,n=K(None),K('data/code.ips')
for k in (o,n): k.stick(0,0); k.frame(5)
MODE=bytes(n.u.mem_read(MGR+0x3c,1)); CAMO=struct.unpack('<I',n.u.mem_read(CM+0xc+4*n.u.mem_read(CM+0x6c,1)[0],4))[0]; print('mode',MODE[0],'camera',hex(CAMO))
chk('scene, stick idle: identical to original',o.snap()==n.snap()); base=o.view(); fov=math.degrees(base[9]); mx=.15*fov; print('   shot fov %.1f, max nudge %.2f deg'%(fov,mx))
o.stick(1,1); o.frame(30); chk('original ignores the stick',o.view()==base); 
for nm,x,y in (('right',1,0),('left',-1,0),('up',0,1),('down',0,-1)):
    n.stick(x,y); path=[]
    for _ in range(45): n.frame(); path.append(ang(base,n.view()))
    e=path[-1]; pk=max(abs(a[0 if x else 1]) for a in path); step=max(abs(p[0]-q[0])+abs(p[1]-q[1]) for p,q in zip(path,path[1:]))
    chk(f'{nm}: settles at limit, right direction',abs(e[0]-x*mx)<.03 and abs(e[1]-y*mx)<.03,*e,'peak',pk,'step',step)
    v=n.view(); chk('   position, roll axis, zoom unchanged',v[:3]==base[:3] and v[6:]==base[6:])
    n.stick(0,0); back=[]
    for _ in range(60): n.frame(); back.append(ang(base,n.view())[0 if x else 1]*(x or y))
    t=next(i for i,b in enumerate(back) if abs(b)<mx*.1)+1
    chk('   springs back, then exactly original view',n.view()==base and n.mat()==o.mat(),'90% back in frames',t,'overshoot',-min(back))
n.stick(1,1); n.frame(40); e=ang(base,n.view()); chk('diagonal',abs(e[0]-mx)<.05 and abs(e[1]-mx)<.05,*e)
chk('animated camera object untouched',bytes(n.u.mem_read(CAMO,0xec))==bytes(o.u.mem_read(CAMO,0xec)))
n.stick(.12,.1); n.frame(60); e=ang(base,n.view()); chk('stick noise barely moves it',max(map(abs,e))<.05,*e)
n.stick(1,1); n.frame(40); n.u.mem_write(MGR+0x3c,b'\0'); n.frame(); chk('scene ends while held: released at once',n.view()[:6]==base[:6] and n.f(ST,4)==(0,0,0,0))
n.u.mem_write(MGR+0x3c,MODE); n.u.mem_write(CM+0x6d,b'\1'); n.frame(20); chk('2D mode: no effect',n.f(ST,4)==(0,0,0,0)); n.u.mem_write(CM+0x6d,b'\0')
i=K('data/inv.ips'); i.stick(0,1); i.frame(45); e=ang(base,i.view()); chk('inverted build: up looks down',abs(e[1]+mx)<.03,*e); i.stick(1,0); i.frame(60); chk('   right still right',ang(base,i.view())[0]>0)
print(sum(R),'/',len(R))
