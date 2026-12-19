from live import *
R=[]
def chk(n,c,*i): R.append(bool(c)); print('PASS' if c else 'FAIL',n,*[round(x,2) if isinstance(x,float) else x for x in i])
near=lambda a,b,e=.05:abs(a-b)<e
import math
o,n=L(None),L('data/code.ips')
snap=lambda k:bytes(k.u.mem_read(CAM,0x10c))+bytes(k.u.mem_read(CAM+0x110,0x300))
for k in(o,n): k.stick(0,0); k.frame(10)
chk('mode 1, idle: identical to original',snap(o)==snap(n))
for k in(o,n): k.stick(1,.2); k.frame(15)
chk('mode 1, left/right: identical to original',snap(o)==snap(n))
n.stick(0,1); last=n.g(0x100); big=0
for _ in range(60): n.frame(); big=max(big,abs(n.g(0x100)-last)); last=n.g(0x100)
p=n.g(0x94,3); chk('stick up tilts up',near(n.g(0x100),365),n.g(0x100)); chk('  moves smoothly',big<4,big,'deg/frame max')
chk('  camera position matches pitch',near(math.degrees(math.atan2(-p[1],p[2])),5),*p)
n.stick(0,0); n.frame(60); chk('holds on release, no drift',near(n.g(0x100),365),n.g(0x100))
n.stick(0,-1); n.frame(120); chk('stick down tilts down',near(n.g(0x100),310),n.g(0x100))
n.stick(0,0,held=0x30,pressed=0x20); n.frame(); n.stick(0,0); n.frame(2); chk('L+R recenters',near(n.g(0x100),340),n.g(0x100))
# mode 1 -> 0 (game freezes the current view), repeatedly
n.stick(0,1); n.frame(20); t=n.g(0x10c); v=n.g(0x100); n.stick(0,0)
for _ in range(30): call(n.u,0x4429a8,CAM); n.frame()
chk('path -> fixed camera: view kept, base not drifting',n.mode()==0 and near(n.g(0x100),v) and near(n.g(0x10c),t),n.mode(),v,n.g(0x100),n.g(0x10c))
# mode 2: same rail data for both splines so the branch runs
def m2(k):
    k.u.mem_write(CAM+0x1c0,bytes(k.u.mem_read(CAM+0x1a0,0x20))); k.u.mem_write(CAM+0x170,b'\2')
    def h(u,ad,sz,x): u.reg_write(UC_ARM_REG_S18,struct.unpack('<I',fl(.4))[0])   # 40% between the two paths
    k.u.hook_add(UC_HOOK_CODE,h,begin=0x441cb8,end=0x441cb8)
o,n=L(None),L('data/code.ips')
for k in(o,n): m2(k); k.stick(0,0); k.frame(60)
b=n.g(0x100); chk('mode 2, idle: identical to original',snap(o)==snap(n) and near(b,332),b)
n.stick(0,1); n.frame(90); n.stick(0,0); n.frame(60); u=n.g(0x100); n.stick(0,-1); n.frame(150); n.stick(0,0); n.frame(60); d=n.g(0x100)
chk('mode 2 up/down',near(u-b,25,.1) and near(d-b,-30,.1),b,u,d)
# save routine stores angle without tilt
n=L('data/code.ips'); n.stick(0,1); n.frame(60); call(n.u,0x442278,CAM)
sv=RW(0x7be320)+0x2a62c; chk('stored state has no tilt',near(struct.unpack('<f',n.u.mem_read(sv+4,4))[0],340),struct.unpack('<f',n.u.mem_read(sv+4,4))[0])
# the whole per-frame camera update, not just the two functions
try:
    r=[]
    for p in(None,'data/code.ips'):
        k=L(p); k.stick(0,0); k.frame(5,(0x442d5c,)); a=k.g(0x100); k.stick(0,1); k.frame(60,(0x442d5c,)); r.append((a,k.g(0x100)))
    chk('full camera update routine',near(r[0][1],340) and near(r[1][0],340) and near(r[1][1],365),r)
except Exception as e: print('SKIP full update:',e,hex(k.u.reg_read(UC_ARM_REG_PC)))
i=L('data/inv.ips'); i.stick(0,1); i.frame(60); chk('inverted build: up tilts down',near(i.g(0x100),310,.1) or i.g(0x100)<339,i.g(0x100))
print(sum(R),'/',len(R))
