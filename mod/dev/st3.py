from st import *
f1=lambda u,a,n:struct.unpack('<%df'%n,u.mem_read(a,4*n))
S=lambda u,k:u.reg_read(UC_ARM_REG_S0+k)
fl1=lambda x:struct.unpack('<f',struct.pack('<I',x))[0]
def cmds(u,p,end):
    while p<end:
        v,h=struct.unpack('<II',u.mem_read(p,8)); k=(h>>20)&0xff
        yield p,h&0xffff,[v]+list(struct.unpack('<%dI'%k,u.mem_read(p+8,4*k))); p+=(8+4*k+7)&~7
u,L,req,t=setup(1.0,0); call(u,0x57a374,r0=fm,r1=L,r2=1,r3=1)
J=[[W(u,req+0x1c*i+4*k) for k in range(7)] for i in range(2*(t+1))]
# projection matrices of both eyes, from the command lists
p=[q[1] for q in J if q[0]&255==1 and q[3]&4][0]
def mat(p):
    for q,h,d in cmds(u,p,p+0x8000):
        if h==0x2c0 and d[0]==0x80000056:
            f=struct.unpack('<16f',bytes(u.mem_read(q+8,4))+bytes(u.mem_read(q+16,60))); return [[f[4*r+3-c] for c in range(4)] for r in range(4)]
ML,MR=mat(p),mat(p+0x80000)
def px(M,v):
    c=[sum(M[r][k]*x for k,x in enumerate(v+(1,))) for r in range(4)]; return -200*c[1]/c[3],c[3]
# menu projection of both eyes
def ui(j):
    q=J[j]; out=[]
    for a,h,d in cmds(u,q[1],q[1]+q[2]):
        if h==0x2c0 and d[0]==0x80000000:
            f=struct.unpack('<16f',bytes(u.mem_read(a+8,4))+bytes(u.mem_read(a+16,60))); out.append([f[4*r:4*r+4] for r in range(4)])
    return [m for m in out if abs(m[1][0]+0.005)<1e-6]
men=[i for i in range(t+1) if J[i][0]&255==1 and J[i][3]&4==0 and ui(i)]; UL,UR=ui(men[0]),ui(men[0]+t+1); ck('menu list found for both eyes',len(men)==1 and len(UL)==len(UR)>0)
def uipx(M,x,y,z): c=[sum(a*b for a,b in zip(r,(x,y,z,1))) for r in M]; return -200*c[1]/c[3],-120*c[0]/c[3],c[2]
for M,N in zip(UL,UR):
    ck('text and other menus (z = -1): identical in both eyes',all(max(abs(a-b) for a,b in zip(uipx(M,x,30,-1),uipx(N,x,30,-1)))<1e-3 for x in(-200,0,137)))
    ck('icon with depth 12.5: left eye unmoved, right eye +12.5 px',abs(uipx(M,10,30,11.5)[0]-10)<1e-3 and abs(uipx(N,10,30,11.5)[0]-22.5)<1e-3 and uipx(M,10,30,11.5)[1]==uipx(N,10,30,11.5)[1])
# world points in front of the camera
ren=w(0x7be388); V=struct.unpack('<12f',rd(ren+0x754,48)); R=[V[0:4],V[4:8],V[8:12]]
def world(x,y,z):  # inverse of a rigid view matrix
    v=[x-R[0][3],y-R[1][3],z-R[2][3]]; return tuple(sum(R[r][c]*v[r] for r in range(3)) for c in range(3))
view=lambda q:tuple(sum(R[r][c]*q[c] for c in range(3))+R[r][3] for r in range(3))
cnt=0; worst=0; same=True
for dist in (2,3,5,9,20,100):
    for dx in (-0.2,0,0.3):
        P=world(dx*dist,0.1*dist,-dist)
        for addr,args in ((0x2910e4,dict(r0=0xff60000,r1=1)),):
            res=[]
            for sl in (1.0,0.0):
                v=mk(sl); v.mem_write(0xff60000,struct.pack('<3f',*P)); v.reg_write(UC_ARM_REG_D8,0x1122334455667788); v.reg_write(UC_ARM_REG_D9,0x99)
                call(v,addr,r4=7,r5=8,**args); res.append([fl1(S(v,k)) for k in range(3)]); same&=v.reg_read(UC_ARM_REG_D8)==0x1122334455667788 and v.reg_read(UC_ARM_REG_D9)==0x99 and (v.reg_read(UC_ARM_REG_R4),v.reg_read(UC_ARM_REG_R5))==(7,8) and f1(v,0x839ff4,1)[0]==res[-1][2]
            same&=res[0][:2]==res[1][:2] and res[1][2]==0
            l,_=px(ML,view(P)); r,_=px(MR,view(P)); worst=max(worst,abs(max(r-l,-30)-res[0][2])); cnt+=1
            if dx==0.3: print('   distance %5.1f: icon x %.1f (3D point lands at %.1f), shift %+.2f px, 3D scene there %+.2f'%(dist,res[0][0],l,res[0][2],r-l))
ck('%d points: icon shift = shift of the 3D scene there (worst %.4f px)'%(cnt,worst),worst<0.02)
ck('position itself unchanged, registers kept, slider 0 gives shift 0',same)
v=mk(1.0); v.mem_write(0xff60000,struct.pack('<3f',*world(0,0,5))); call(v,0x2910e4,r0=0xff60000,r1=1); ck('behind the camera: no shift',abs(fl1(S(v,2)))<1e-30)
v=mk(1.0); v.mem_write(0xff60000,struct.pack('<3f',*world(0,0,-5))); call(v,0x2910e4,r0=0xff60000,r1=0); v0=[fl1(S(v,k)) for k in(0,1)]; v=mk(1.0); v.mem_write(0x100000,bytes(o[:0x625000])); v.mem_write(0xff60000,struct.pack('<3f',*world(0,0,-5))); call(v,0x2910e4,r0=0xff60000,r1=0); ck('bottom screen projection unchanged',v0==[fl1(S(v,k)) for k in(0,1)])
# whole routines, original against modified: the layout piece (pane) must get the same x, y and the shift as z
P=world(0.5,0.2,-6); sh=px(MR,view(P))[0]-px(ML,view(P))[0]; W0,PN=0xff61000,0xff63000
def base(sl,org):
    v=mk(sl)
    if org: v.mem_write(0x100000,bytes(o[:0x625000]))
    v.mem_write(PN+0x1c,struct.pack('<3f',1,2,0)); v.mem_write(0xff60000,struct.pack('<3f',*P)); return v
def run(name,fn):
    r={}
    for key,(sl,org) in dict(orig=(0.0,1),off=(0.0,0),on=(1.0,0)).items():
        v=base(sl,org); fn(v); r[key]=(f1(v,PN+0x1c,3),v.mem_read(PN+0x44,1)[0])
    ck('%-28s z %+.2f (3D %+.2f), x y as before'%(name,r['on'][0][2],sh),r['orig']==r['off'] and r['orig'][0][:2]==r['on'][0][:2]!=(1,2) and r['orig'][1]==r['on'][1]&0xff and abs(r['on'][0][2]-sh)<0.02 and r['orig'][0][2]==0)
def stub(v,at,fn):
    def h(uc,a,s,d):
        if a==at: fn(uc); uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    v.hook_add(UC_HOOK_CODE,h,begin=at,end=at)
def talk(v):
    stub(v,0x3a66bc,lambda uc:uc.mem_write(uc.reg_read(UC_ARM_REG_R0),b'\0'*12))
    v.mem_write(W0+0x6e0,struct.pack('<3f',*P)); v.mem_write(W0+0x30,struct.pack('<I',PN)); v.mem_write(W0+0x6dc,b'\x02'); call(v,0x1ca060,r0=W0)
run('talk balloon',talk)
def mark(v): v.mem_write(W0+0xb0,struct.pack('<3f',*P)); v.mem_write(W0+0x30,struct.pack('<I',PN)); call(v,0x32caf4,r0=W0)
run('marker 32caf4',mark)
def part(v0_,start,end,pos,**r):
    def go(v):
        v.mem_write(W0+0x30,struct.pack('<I',PN)); v.reg_write(UC_ARM_REG_SP,0xff80000); v.mem_write(0xff80000+pos,struct.pack('<3f',*P))
        for k,x in r.items(): v.reg_write(getattr(sys.modules['unicorn.arm_const'],'UC_ARM_REG_'+k),x)
        v.emu_start(start,end,count=100000)
    run(v0_,go)
part('target marker 2e8fb4',0x2e9024,0x2e9058,0,R6=W0)
part('target marker 44703c',0x4470ac,0x4470e0,0,R6=W0)
def emo(v):
    v.mem_write(W0,struct.pack('<I',0x763e68)); v.mem_write(W0+0x14,b'\1'); v.mem_write(W0+0x30,struct.pack('<I',PN)); v.mem_write(W0+0x60,struct.pack('<I',0xff64000)); v.mem_write(0xff64000,struct.pack('<I',0xff65000)); v.mem_write(0xff65024,struct.pack('<I',0xff66000)); v.mem_write(0xff66000,struct.pack('<I',0xe12fff1e))
    v.mem_write(W0+0x68,struct.pack('<3f',*P)); v.mem_write(W0+0x74,b'\0'*12); call(v,0x329b68,r0=W0)
run('emotion icon',emo)
def bang(v):                           # enemy '!' / '?' bubble 0x332fbc; its screen-edge helper is replaced by 'visible, same position'
    C=0xff66000; v.mem_write(C,struct.pack('<5I',0xe12fff1e,0xe3a00001,0xe12fff1e,0xe8920006,0xe8800006)+struct.pack('<I',0xe12fff1e))
    v.mem_write(W0,struct.pack('<I',0x76494c)); v.mem_write(W0+0x14,b'\1'); v.mem_write(W0+0x30,struct.pack('<I',PN)); v.mem_write(W0+0x60,struct.pack('<I',0xff64000)); v.mem_write(0xff64000,struct.pack('<I',0xff65000))
    v.mem_write(0xff65014,struct.pack('<4I',C+4,C+12,0,C))
    v.mem_write(W0+0x68,struct.pack('<3f',*P)); v.mem_write(W0+0x74,b'\0'*12); call(v,0x332fbc,r0=W0)
run("enemy '!' bubble",bang)
def obj(v,start,end,pos):
    v.mem_write(W0+0x11c,struct.pack('<3fI',0,0,0,PN)); v.mem_write(W0+0x194,b'\0'); v.reg_write(UC_ARM_REG_SP,0xff80000); v.mem_write(0xff80000+pos,struct.pack('<3f',*P)); v.reg_write(UC_ARM_REG_R4,W0)
    v.reg_write(UC_ARM_REG_R0,0xff80000+pos); v.reg_write(UC_ARM_REG_R1,1); v.emu_start(start,end,count=100000)
run('cursor 3bbe54',lambda v:obj(v,0x3bbf1c,0x3bbf3c,0)); run('cursor 479dbc',lambda v:obj(v,0x479e40,0x479e58,0xc))
def smiley(v):                         # talk balloon first, then the smiley at its corner: the real code of both
    MG,OUT,BP,TW=0xff68000,0xff6a000,0xff6c000,0xff6d000; B=OUT+0x138
    stub(v,0x3a66bc,lambda uc:uc.mem_write(uc.reg_read(UC_ARM_REG_R0),b'\0'*12)); stub(v,0x6282e8,lambda uc:uc.reg_write(UC_ARM_REG_R0,1))
    I=lambda a,x: v.mem_write(a,struct.pack('<I',x))
    v.mem_write(B+0x6e0,struct.pack('<3f',*P)); I(B+0x30,BP); v.mem_write(B+0x6dc,b'\0'); I(B+0x4c+0xc,TW); v.mem_write(TW+0x3c,struct.pack('<f',80)); call(v,0x1ca060,r0=B)
    v.mem_write(0x839ff4,struct.pack('<f',-7))     # another icon was placed in between
    I(W0+0x1b0,MG); I(MG+0xd8,OUT); v.mem_write(W0+0x11c,struct.pack('<3fI',0,0,0,PN)); v.mem_write(W0+0x194,b'\0'); v.reg_write(UC_ARM_REG_SP,0xff80000); v.reg_write(UC_ARM_REG_R4,W0)
    v.emu_start(0x3bbe94,0x3bbf4c,count=100000); smiley.same=f1(v,BP+0x24,1)==f1(v,PN+0x24,1)
run('smiley beside a balloon',smiley); ck('smiley and balloon at the same depth',smiley.same)
def num(fnstart,end,setup_):
    def go(v):
        wd=0xff67000; v.mem_write(wd,struct.pack('<I',0x7613ac)); v.mem_write(wd+0x14,b'\1'); v.mem_write(wd+0x30,struct.pack('<I',PN)); v.mem_write(wd+0x134,b'\0'); v.mem_write(W0+0x11c,struct.pack('<I',wd)); stub(v,0x2e2e00,lambda uc:None); stub(v,0x1235a4,lambda uc:None); setup_(v,wd)
    return go
def n1(v,wd):
    call(v,0x2910e4,r0=0xff60000,r1=1); x=struct.pack('<2I',S(v,0),S(v,1)); v.mem_write(0xff62000,x); v.mem_write(0xff80000,b'\0'*4); call(v,0x2e8b94,r0=W0,r1=1,r2=2,r3=0xff62000)
def n2(v,wd):
    x=struct.unpack('<I',v.mem_read(0x1f4ac8,4))[0]&0xffffff; call(v,0x1f4ac8+8+4*(x-(x>>23<<24)),r0=0xff68000,r1=ren,r2=0xff60000,r3=0); a,b=f1(v,0xff68000,2); v.mem_write(0xff62000,struct.pack('<2f',a-200,30-(b-120))); v.mem_write(0xff80000,b'\0'*4); call(v,0x3246f0,r0=W0,r1=1,r2=2,r3=0xff62000)
run('battle numbers 2e8b94',num(0,0,n1)); run('battle numbers 3246f0',num(0,0,n2))
print(ST,'%d/%d'%tuple(ok))
