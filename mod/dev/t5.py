import io,contextlib,random
with contextlib.redirect_stdout(io.StringIO()): from t3 import *
R.clear(); o,n=K(None),K('data/code.ips'); P=0x8195ab4
PL=struct.unpack('<I',n.u.mem_read(MGR+0x48,4))[0]
def step(x,y):
    for k in(o,n):
        k.stick(x,y); b=(0x1000 if x>.5 else 0)|(0x800 if x<-.5 else 0); k.u.mem_write(P+0x6c,w(b)+w(0)+w(b)); k.frame()
cams=[struct.unpack('<I',o.u.mem_read(CM+0xc+4*i,4))[0] for i in range(15)]; objs=lambda k:b''.join(bytes(k.u.mem_read(c,0xec)) for c in cams)
for _ in range(10): step(0,0)
chk('idle identical to original',o.snap()==n.snap()); random.seed(2); same=pos=True; wm=0
for f in range(600):
    if f%20==0: x,y=random.choice([(0,0),(1,0),(-1,0),(0,1),(0,-1),(1,1),(.5,-.7)])
    step(x,y); a,b=o.view(),n.view(); same&=objs(o)==objs(n); pos&=a[:3]==b[:3] and a[6:]==b[6:]; wm=max(wm,*(abs(v)/math.degrees(a[9]) for v in ang(a,b)))
chk('600 random frames: game cameras identical, position fixed, nudge bounded',same and pos and wm<.17,wm)
for _ in range(90): step(0,0)
chk('springs back to exactly original',o.view()==n.view() and o.mat()==n.mat())
# room -> free camera while holding: make the room camera inactive
idx=n.u.mem_read(CM+0x6c,1)[0]; step(1,1); [step(0,1) for _ in range(30)]; v=n.view(); out=[]
for k in(o,n): k.u.mem_write(cams[idx]+0x91,b'\0')
p=v
for _ in range(60):
    step(0,0); q=n.view(); qo=o.view(); out.append(max(abs(a) for a in ang(qo,q))); p=q
chk('leaving room for free camera: spring cleared, ends on original view',n.u.mem_read(CM+0x6c,1)[0]==13 and n.f(ST,4)==(0,0,0,0) and out[-1]<.01,'cam',n.u.mem_read(CM+0x6c,1)[0],'diff frames 1/10/60',out[0],out[9],out[-1])
print(sum(R),'/',len(R))
