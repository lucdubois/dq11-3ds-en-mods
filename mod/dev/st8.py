"""Right eye made from the left picture (build.py --reproj): the jobs and the two extra command lists of one frame. ST=church (or any 3D state).
What the GPU makes of the lists can't be checked here: see mkstate.py / az.py for pictures from the emulator."""
import os; os.environ['IPS']='data/reproj.ips'
from st import *
T=0x1f400000
def cmds(u,p,end):
    while p<end:
        v,h=struct.unpack('<II',u.mem_read(p,8)); k=(h>>20)&0xff
        yield p,h,[v]+list(struct.unpack('<%dI'%k,u.mem_read(p+8,4*k))); p+=(8+4*k+7)&~7
def frame(b=0,slider=1.0,zl=0):
    u,L,req,t=setup(slider,b); f=bytearray(b'\xaa\xaa'); u.mem_write(0x839ff0,bytes(f)); fl=[]
    pad=W(u,0x7be370); v=W(u,pad+0xc); u.mem_write(pad+0xc,struct.pack('<I',v|0x10000 if zl else v&~0x10000))
    def gsp(uc,a,s,d): fl.append((uc.reg_read(UC_ARM_REG_R0),uc.reg_read(UC_ARM_REG_R1))); uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,gsp,begin=0x1193ac,end=0x1193ac)
    regs=dict(r4=0x11,r5=0x22,r6=0x33,r7=0x44,r8=0x55,r9=0x66,r10=0x77,r11=0x88); u.reg_write(UC_ARM_REG_D8,0x1234567812345678); u.reg_write(UC_ARM_REG_D9,0x8765432187654321)
    call(u,0x57a374,r0=fm,r1=L,r2=1,r3=1,**regs)
    kept=all(u.reg_read(UC_ARM_REG_R0+int(k[1:]))==v for k,v in regs.items()) and u.reg_read(UC_ARM_REG_D8)==0x1234567812345678 and u.reg_read(UC_ARM_REG_D9)==0x8765432187654321
    n=W(u,L+0x20); J=[[W(u,req+0x1c*i+4*k) for k in range(7)] for i in range(n)]
    return u,L,t,J,kept,fl
u0,L,t,J0,k0,_=frame(zl=1); base=W(u0,L+4); full=bytes(u0.mem_read(base,0x100000))
ck('ZL held: both eyes drawn the old way (%d jobs), registers kept'%len(J0),len(J0)==2*(t+1)+1 and k0)
u,L,t,J,kept,fl=frame(); now=bytes(u.mem_read(base,0x100000))
m=max(i for i in range(t+1) if J0[i][0]&0xff==1 and J0[i][3]&4); ov=t-m
right=w(fm+12); sample=[4,0x1f300000,base+0xf8000,0x6400,0x1001f,0x10000,0]
print(ST,'jobs',t+1,'last 3D list',m,'->',len(J))
ck('job count, registers kept, flag set',len(J)==t+1+2+ov+1 and kept and bytes(u.mem_read(0x839ff0,1))==b'\1' and W(u,L+0x20)==len(J))
A=J[m+1]; B=J[t+2]
ck('left eye: its jobs unchanged, list A put after the last 3D list',J[:m+1]==J0[:m+1] and J[m+2:t+2]==J0[m+1:t+1] and A[0]==1 and A[1]==base+0xf0000 and A[3:]==[0]*4)
ck('left eye: command lists untouched',now[:0x80000]==full[:0x80000])
ck('B follows A, both 16-byte multiples, before the depth sample',B[0]==1 and B[1]==A[1]+A[2] and A[2]%16==0 and B[2]%16==0 and B[1]+B[2]<=base+0xf8000 and B[3:]==[0]*4)
ck('A and B dropped from the CPU cache',(A[1],A[2]+B[2]) in fl)
exp=[]
for q in J0[m+1:t+1]:
    q=list(q)
    if q[0]&0xff==1 and base<=q[1]<base+0x80000: q[1]+=0x80000
    if q[0]&0xff==3: q[1]=T; q[2]=right
    exp.append(q)
ck('right eye: menus again (their right-eye copies), then T copied to the right buffer, then the depth sample',J[t+3:t+3+ov]==exp and J[-1]==sample)
bad=0
for q in J0[t+1:]:
    if q[0]&0xff==1 and base+0x80000<=q[1]<base+0x100000 and [x for x in J0[:t+1] if x[1]==q[1]-0x80000 and not x[3]&4 and J0.index(x)>m]:
        bad+=now[q[1]-base:q[1]-base+q[2]]!=full[q[1]-base:q[1]-base+q[2]]
ck('right eye: the menu lists are what a both-eyes frame makes',bad==0)
# list A
def lst(q):
    C=list(cmds(u,q[1],q[1]+q[2])); return C
CA=lst(A); CB=lst(B)
reg=lambda c:c[1]&0xffff
ck('A, B end with the end-of-list command; B only selects T',reg(CA[-1])==0x10 and CA[-1][2]==[0x12345678] and reg(CB[-1])==0x10 and [(reg(c),c[2][0]) for c in CB[:-1]]==[(0x111,1),(0x110,1),(0x11d,0x3080000),(0x111,1),(0x110,1)])
tg=[c[2][0] for c in CA if reg(c)==0x11d]
ck('A draws on T and hands the colour buffer back',tg==[0x3080000,0x3000000])
al=[c[2][0] for c in CA if reg(c)==0x104]; dv=[struct.unpack('<f',struct.pack('<I',c[2][2]))[0] for c in CA if reg(c)==0x2c1]; n=len(al)
s16,s17=[struct.unpack('<f',bytes(u.mem_read(a,4)))[0] for a in (0,0)] if 0 else (None,None)
const=[c[2][0] for c in CA if reg(c)==0xfb][0]>>24
ck('%d quads: first passes everything, then one alpha value each, the last that or more'%n,n>=2 and al[0]==0 and al[1:-1]==[0x21|i<<8 for i in range(1,n-1)] and al[-1]==(0x71|(n-1)<<8))
steps=[round((dv[i]-dv[i+1])*512,3) for i in range(n-1)]
ck('slide falls by the same step per quad (%.3f px), first %.2f px, combiner constant %d'%(steps[0],dv[0]*512,const),len(dv)==n and max(steps)-min(steps)<0.01 and 0.5<steps[0]<4 and 1<=const<=255)
ck('draws: %d strips of 4 corners'%n,sum(reg(c)==0x232 and c[2][0]==0xf for c in CA)==n and sum(reg(c)==0x233 for c in CA)==8*n and sum(reg(c)==0x231 for c in CA)==n)
only=set('040 100 101 104 107 110 111 112 113 114 115 08f 0e0 080 082 083 084 085 08e 092 093 094 095 096 0f8 0f9 0fa 0fb 0fc 229 252 227 244 2b9 242 2bb 2bc 2ba 2bd 24a 251 04f 050 051 052 064 06f 25e 25f 2cb 2cc 2bf 2d5 2d6 2c0 2c1 2c2 2c3 2c4 253 245 232 233 234 235 231 11d 010'.split())
wr=set()
for c in CA:
    for j in range(len(c[2])): wr.add('%03x'%(reg(c)+(j if c[1]>>31 else 0)))
ck('A writes no register outside the checked set',wr<=only)
seq=[(reg(c),c[2][0],(c[1]>>16)&0xf) for c in CA]; i=[k for k,x in enumerate(seq) if x[0]==0x232][0]; j=[k for k,x in enumerate(seq) if x[0]==0x231][0]
ck('each strip: vertex submission on (0x253), draw mode (0x245), corners, config mode, submission off, cache cleared (as citro3d does)',
   seq[i-3:i+1]==[(0x25f,1,0xf),(0x253,1,1),(0x245,0,1),(0x232,0xf,0xf)] and seq[j-2:j+1]==[(0x245,1,1),(0x253,0,1),(0x231,1,0xf)])
# no 3D scene -> nothing done by rp
u2,L2,t2,J2,k2,_=frame(slider=0.0)
ck('slider at 0: frame left alone',len(J2)==t2+1 and k2)
print('%d/%d'%tuple(ok))
if now[:0x80000]!=full[:0x80000]:
    d=[i for i in range(0,0x80000,4) if now[i:i+4]!=full[i:i+4]]; print('differing words',len(d),[(hex(i),now[i:i+4][::-1].hex(),full[i:i+4][::-1].hex()) for i in d[:8]])
