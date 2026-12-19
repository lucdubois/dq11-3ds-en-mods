import io,contextlib,random
with contextlib.redirect_stdout(io.StringIO()): 
    from t3 import *
R.clear()
o,n=K(None),K('data/code.ips'); fov0=math.degrees(o.view()[9])
cams=[struct.unpack('<I',o.u.mem_read(CM+0xc+4*i,4))[0] for i in range(15)]
objs=lambda k:b''.join(bytes(k.u.mem_read(c,0xec)) for c in cams)
random.seed(1); same=True; worst=0; posok=True
for f in range(600):
    if f%20==0: x,y=random.choice([(0,0),(1,0),(-1,0),(0,1),(0,-1),(1,1),(.5,-.7)])
    for k in(o,n): k.stick(x,y); k.frame()
    a,b=o.view(),n.view(); same&=objs(o)==objs(n); posok&=a[:3]==b[:3] and a[6:]==b[6:]; worst=max(worst,*(abs(v)/math.degrees(a[9]) for v in ang(a,b)))
chk('600 frames random stick, lockstep: all 15 camera objects identical to original',same)
chk('   only look direction differs; nudge stays bounded',posok and worst<.16,'max fraction of fov',worst)
for k in(o,n): k.stick(0,0); k.frame(80)
chk('   no drift: view back to exactly original',o.view()==n.view() and o.mat()==n.mat())
n.stick(.12,.1); n.frame(60); o.frame(60); chk('stick noise under 0.5% of view',max(map(abs,ang(o.view(),n.view())))<.005*fov0)
for k in(o,n): k.stick(1,1); k.frame(40)
for k in(o,n): k.u.mem_write(MGR+0x3c,b'\0'); k.frame()
chk('scene ends while held: nudge gone at once',n.f(ST,4)==(0,0,0,0)); print('   view after switch orig/mod',[round(v,3) for v in o.view()[:6]],[round(v,3) for v in n.view()[:6]])
d=[]
for _ in range(90):
    for k in(o,n): k.stick(0,0); k.frame()
    d.append(max(map(abs,ang(o.view(),n.view()))))
print('   difference to original after leaving: first frame %.3f deg, after 1s %.3f, after 3s %.3f'%(d[0],d[29],d[89]))
t=n.f(0x334f8c8c+0x10c,1)[0]; print('   field tilt value after that one held frame: %.3f deg'%t)
for k in(o,n): k.u.mem_write(MGR+0x3c,MODE)
n.u.mem_write(0x334f8c8c+0x10c,fl(0))
o,n=K(None),K('data/code.ips')
for k in(o,n):
    k.stick(1,1); k.frame(40); k.stick(0,0); k.u.mem_write(MGR+0x3c,b'\0'); k.frame(90)
chk('   stick released on the switch: nothing left over',o.view()==n.view())
chk('   leftover is only the normal field tilt',abs(t-d[-1])<.01)
print(sum(R),'/',len(R))
