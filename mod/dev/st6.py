"""Busy scenes: one eye per frame. Checks the jobs and command lists of a left-eye and a right-eye frame against a normal both-eyes frame,
the sideways slide of the reused picture against the frame's own matrices, and when the mode switches. Use a busy state: ST=busy or ST=close."""
from st import *
A=0x839fc8
def cmds(u,p,end):
    while p<end:
        v,h=struct.unpack('<II',u.mem_read(p,8)); k=(h>>20)&0xff
        yield p,h,[v]+list(struct.unpack('<%dI'%k,u.mem_read(p+8,4*k))); p+=(8+4*k+7)&~7
def frame(b=0,prev=1,eye=None,mode=0,ref=None,used=None,slider=1.0):
    u,L,req,t=setup(slider,b); f=bytearray(b'\xaa\xaa'); f[1-b]=prev; u.mem_write(0x839ff0,bytes(f))
    if eye is not None: u.mem_write(A+0xc,bytes([eye,mode]))
    if ref: u.mem_write(A,struct.pack('<3f',*ref))
    if used: u.mem_write(L+0xc,struct.pack('<I',used))
    u.hook_add(UC_HOOK_CODE,lambda uc,a,s,d: uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR)),begin=0x1193ac,end=0x1193ac)
    regs=dict(r4=0x11,r5=0x22,r6=0x33,r7=0x44,r8=0x55,r9=0x66,r10=0x77,r11=0x88); u.reg_write(UC_ARM_REG_D8,0x1234567812345678)
    call(u,0x57a374,r0=fm,r1=L,r2=1,r3=1,**regs)
    kept=all(u.reg_read(UC_ARM_REG_R0+int(k[1:]))==v for k,v in regs.items()) and u.reg_read(UC_ARM_REG_D8)==0x1234567812345678
    n=W(u,L+0x20); J=[[W(u,req+0x1c*i+4*k) for k in range(7)] for i in range(n)]
    return u,L,t,J,kept
used0=w(fm+0x20+0xc)
u0,L,t,J0,_=frame(prev=0xaa)                          # the frame before had no right picture: both eyes, as always
base=W(u0,L+4); used=W(u0,L+0x14); full=bytes(u0.mem_read(base,0x100000))
print(ST,'top-screen commands',hex(W(u0,L+0xc)),'jobs',t+1)
ck('frame before without a right picture: both eyes drawn',len(J0)==2*(t+1)+1)
top=[w(fm+4+12*x) for x in (0,1)]; right=[w(fm+12+12*x) for x in (0,1)]
sample=[4,0x1f300000,base+0xf8000,0x6400,0x1001f,0x10000,0]
# left-eye frame
u,L,t,J,kept=frame(eye=1,mode=0); now=bytes(u.mem_read(base,0x100000))
ck('left frame: %d jobs (frame, reused picture, depth sample)'%len(J),len(J)==t+3 and J[-1]==sample)
ck('left frame: jobs and lists exactly the left half of a both-eyes frame',J[:t+1]==J0[:t+1] and now[:0x80000]==full[:0x80000])
ck('left frame: right picture copied whole from the frame before',J[t+1]==[4,right[1],right[0],400*720,0x10000,0x10000,0])
ck('left frame: flag set, mode on, registers kept',bytes(u.mem_read(0x839ff0,1))==b'\1' and bytes(u.mem_read(A+0xc,2))==b'\0\1' and kept)
# right-eye frame
u,L,t,J,kept=frame(eye=0,mode=1); now=bytes(u.mem_read(base,0x100000))
ck('right frame: %d jobs, flag set, registers kept'%len(J),len(J)==t+3 and J[-1]==sample and bytes(u.mem_read(0x839ff0,1))==b'\1' and kept and bytes(u.mem_read(A+0xc,2))==b'\1\1')
exp=[list(q) for q in J0[:t+1]]; exp[t][2]=right[0]
ck('right frame: same jobs, picture to the right buffer',J[:t+1]==exp and J0[t][2]==top[0])
ck('right frame: left picture copied whole from the frame before',J[t+1]==[4,top[1],top[0],400*720,0x10000,0x10000,0])
# its lists, changed in place, must be what a both-eyes frame puts in the right eye's copies
bad=0; tot=0; three=[i for i in range(t+1) if J0[i][0]&0xff==1 and base<=J0[i][1]<base+0x80000]
for i in three:
    end=([q[1] for q in J0[i+1:t+1] if q[0]&0xff==1]+[base+used])[0]; s0=J0[i][1]
    for (p,h1,d1),(q,h2,d2) in zip(cmds(u,s0,end),cmds(u0,s0+0x80000,end+0x80000)):
        tot+=1
        if h1!=h2 or q-p!=0x80000: bad+=1
        elif h1&0xffff==0x238 and len(d1)>3: bad+= d1[:3]+d1[4:]!=d2[:3]+d2[4:] or d2[3]-d1[3] not in (0,0x10000)
        elif d1!=d2: bad+=1
ck('right frame: all %d commands equal the right-eye copies of a both-eyes frame'%tot,bad==0 and tot>1000)
ck('right frame: nothing written beyond the lists',now[used:0xf8000]==bytes(u0.mem_read(base,0x100000))[used:used+1]*0+bytes(setup(1.0,0)[0].mem_read(base+used,0xf8000-used)))
# when
for name,kw,alt in (('light frame (%#x): both eyes'%0x10000,dict(eye=0,mode=0,used=0x10000),False),('in between, mode off: both eyes',dict(eye=0,mode=0,used=0x19000),False),
                    ('in between, mode on: stays one eye',dict(eye=0,mode=1,used=0x19000),True),('light again: back to both eyes',dict(eye=0,mode=1,used=0x16000),False),
                    ('busy, slider 0: plain 2D frame',dict(eye=0,mode=1,slider=0.0),None)):
    u,L,t,J,kept=frame(**kw)           # (a made-up size makes the game's own copy job start one more list, so go by the kind of the jobs)
    how=None if J[-1][0]&255==3 else True if J[-2][:1]+J[-2][3:]==[4,288000,0x10000,0x10000,0] else False if J[-2][0]&255==3 and len(J)%2 else 'odd'
    ck(name,how==alt and kept and (alt is None or u.mem_read(A+0xd,1)[0]==alt))
u,L,t,J,kept=frame(b=1,eye=1,mode=1); ck('other buffer set: buffers the other way round',J[t+1]==[4,right[0],right[1],400*720,0x10000,0x10000,0] and J[t][2]==top[1])
# slide: where does the old straight-ahead point land now? From the frame's own projection matrix and the renderer's view matrix
p=[q[1] for q in J0 if q[0]&255==1 and q[3]&4][0]
def mat(p):
    for q,h,d in cmds(u0,p,p+0x8000):
        if h&0xffff==0x2c0 and d[0]==0x80000056:
            f=struct.unpack('<16f',bytes(u0.mem_read(q+8,4))+bytes(u0.mem_read(q+16,60))); return [[f[4*r+3-c] for c in range(4)] for r in range(4)]
ML=mat(p); ren=w(0x7be388); V=struct.unpack('<12f',rd(ren+0x754,48)); R=[V[0:4],V[4:8],V[8:12]]
view=lambda q:tuple(sum(R[r][c]*q[c] for c in range(3))+R[r][3] for r in range(3))
def col(q): c=[sum(ML[r][k]*x for k,x in enumerate(view(q)+(1,))) for r in range(4)]; return 200-200*c[1]/c[3]
cm=w(w(w(0x7be300)+8)+0x74); P=fl(cm+0xb0,6); pos,tg=P[:3],P[3:]; ahead=[tg[k]-pos[k] for k in range(3)]; d=math.hypot(ahead[0],ahead[2])
ok_=True; n=0; shown=[]; REF=1.0 if math.dist(pos,tg)>=1.5 else 4.0/math.dist(pos,tg)
for deg in (-6,-3.4,-1,-0.5,-0.2,0,0.2,0.4,0.6,0.7,2,3.9,6,170):
    a=math.radians(deg); f=[ahead[0]*math.cos(a)-ahead[2]*math.sin(a),ahead[1],ahead[0]*math.sin(a)+ahead[2]*math.cos(a)]
    old=[pos[k]+REF*f[k] for k in range(3)]; want=col(old)-200 if abs(deg)<90 else 0; want=int(want) if abs(want)<=24 else 0; want=want if abs(want)>=3 else 0
    for eye in (0,1):
        u,L,t,J,_=frame(eye=eye,mode=1,ref=old); q=J[t+1]; src0,dst0=(top[1],top[0]) if eye==0 else (right[1],right[0])
        k=want; e=[4,src0+(720*-k if k<0 else 0),dst0+(720*k if k>0 else 0),(400-abs(k))*720,0x10000,0x10000,0]; ok_&=q==e; n+=1
        ok_&=q[1]+q[3]<=src0+288000 and q[2]+q[3]<=dst0+288000 and q[1]%16==0 and q[2]%16==0 and q[3]%16==0
    shown.append('%g deg: %+d px'%(deg,want))
print('   the old view was turned by:',', '.join(shown))
ck('%d slides: whole pixels the old centre moved, into the right rows, never outside the buffer; none under 3 px, past 24 px or behind'%n,ok_)
u,L,t,J,_=frame(eye=0,mode=1); ck('reference point kept for the next frame: at the look-at point (4 units ahead in cutscenes)',max(abs(a-(pos[k]+REF*ahead[k])) for k,a in enumerate(struct.unpack('<3f',u.mem_read(A,12))))<1e-2)
u,L,t,J,_=frame(eye=0,mode=1,ref=(float('nan'),)*3); ck('odd numbers: no slide',J[t+1][3]==288000)
print(ST,'%d/%d'%tuple(ok))
