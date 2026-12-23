from st import *
def jobs(u,req,a,n): return [[W(u,req+0x1c*i+4*k) for k in range(7)] for i in range(a,a+n)]
def cmds(u,p,end):
    while p<end:
        v,h=struct.unpack('<II',u.mem_read(p,8)); k=(h>>20)&0xff
        yield p,h,[v]+list(struct.unpack('<%dI'%k,u.mem_read(p+8,4*k))); p+=(8+4*k+7)&~7
for b in (0,1):
    u,L,req,t=setup(1.0,b)
    regs=dict(r0=fm,r1=L,r2=1,r3=1,r4=0x11,r5=0x22,r6=0x33,r7=0x44,r8=0x55,r9=0x66,r10=0x77,r11=0x88)
    before=bytes(u.mem_read(W(u,L+4),W(u,L+0xc)+0x100))
    cnt=[0]; h=u.hook_add(UC_HOOK_CODE,lambda uc,a,s,d: cnt.__setitem__(0,cnt[0]+1))
    u.reg_write(UC_ARM_REG_D8,0x1234567812345678)
    call(u,0x57a374,**regs); print(ST,'buffer',b,'instructions',cnt[0])
    n=W(u,L+0x20); ck('job count doubled, plus the depth sample (%d -> %d)'%(t+1,n),n==2*(t+1)+1)
    q=jobs(u,req,n-1,1)[0]; ck('last job = copy of the depth sample',q==[4,0x1f300000,W(u,L+4)+0xf8000,0x6400,0x1001f,0x10000,0])
    A=jobs(u,req,0,t+1); B=jobs(u,req,t+1,t+1); lb=w(fm+4+12*b); rb=w(fm+12+12*b)
    orig=[[w(req+0x1c*i+4*k) for k in range(7)] for i in range(t+1)]
    orig[-1][4]=0x19000f0; orig[-1][5]=8; ck('first-eye jobs same except the copy: 240 wide, no squash',[[x&0xff if j==0 else x for j,x in enumerate(q)] for q in A]==[[x&0xff if j==0 else x for j,x in enumerate(q)] for q in orig])
    now=bytes(u.mem_read(W(u,L+4),len(before))); ch=[(hex(k*4),hex(struct.unpack_from('<I',before,k*4)[0]),hex(struct.unpack_from('<I',now,k*4)[0])) for k in range(len(before)//4) if before[k*4:k*4+4]!=now[k*4:k*4+4]]; print('    ',ch)
    ck('first-eye commands: only width, its inverse and cropping changed',[c[1:] for c in ch[:3]]==[('0x46e000','0x45e000'),('0x37111112','0x38111112'),('0x1ff01df','0x1ff00ef')] and len(ch)<=3+4)
    ck('second copy goes to the right buffer',B[-1][2]==rb and A[-1][2]==lb and B[-1][1]==A[-1][1] and B[-1][3:]==A[-1][3:])
    diff=[i for i in range(t) if A[i]!=B[i]]; three=[i for i in range(t) if A[i][0]&0xff==1]
    ck('every command list was copied: %s'%diff,diff==three and len(three)>0)
    ck('registers kept',all(u.reg_read(UC_ARM_REG_R0+int(k[1:]))==v for k,v in regs.items() if int(k[1:])>=4 and int(k[1:])<=11) and u.reg_read(UC_ARM_REG_D8)==0x1234567812345678)
    ck('valid flag set for this buffer only',bytes(u.mem_read(0x839ff0,2))==bytes([1,0xaa] if b==0 else [0xaa,1]))
    tot=0;bad=0;mats=[];ui=[]
    for i in three:
        end=([q[1] for q in A[i+1:] if q[0]&0xff==1]+[W(u,L+4)+W(u,L+0x14)])[0]
        s0,s1=A[i][1],B[i][1]; ck('list %d copied by +0x80000'%i,s1==s0+0x80000)
        for (p,h1,d1),(q,h2,d2) in zip(cmds(u,s0,end),cmds(u,s1,s1+end-s0)):
            tot+=1
            if h1!=h2 or len(d1)!=len(d2) or q-p!=0x80000: bad+=1; continue
            if h1&0xffff==0x238:
                if d1[:3]+d1[4:]!=d2[:3]+d2[4:] or d2[3]-d1[3]!=0x10000: bad+=1
            elif d1!=d2 and h1==0x13f02c1 and d1[4]==0xbba3d70a: ui.append((i,[j for j in range(len(d1)) if d1[j]!=d2[j]],p))
            elif d1!=d2:
                f=lambda d:[struct.unpack('<f',struct.pack('<I',x))[0] for x in d]; mats.append((p,[ (round(a,4),round(c,4)) for a,c in zip(f(d1),f(d2)) if a!=c],[j for j in range(len(d1)) if d1[j]!=d2[j]]))
    ck('all %d copied commands match, returns relocated, %d matrices changed'%(tot,len(mats)),bad==0 and len(mats)>0)
    print('      menu changes',ui); ck('menu projection changed only in the menu list, c1 z and w; 3D matrices only in 3D lists',len(ui)>0 and all(A[i][3]&4==0 and c==[6,7] for i,c,_ in ui))
    for x in mats[:3]: print('     ',hex(x[0]),x[1],x[2])
for sl,name in ((0.0,'slider 0'),(float('nan'),'slider NaN'),(-1.0,'slider negative')):
    u,L,req,t=setup(sl,0); call(u,0x57a374,r0=fm,r1=L,r2=1,r3=1)
    ck(name+': frame exactly as unmodded, flag clear',W(u,L+0x20)==t+1 and u.mem_read(0x839ff0,1)[0]==0)
# geometry: where do points land for each eye?
u,L,req,t=setup(1.0,0); call(u,0x57a374,r0=fm,r1=L,r2=1,r3=1)
p=[W(u,req+0x1c*i+4) for i in range(t+1) if W(u,req+0x1c*i+12)&4 and W(u,req+0x1c*i)&0xff==1][0]
def mat(p): 
    for q,h,d in cmds(u,p,p+0x8000):
        if h&0xffff==0x2c0 and d[0]==0x80000056:
            f=struct.unpack('<16f',bytes(u.mem_read(q+8,4))+bytes(u.mem_read(q+16,60))); return [[f[4*r+3-c] for c in range(4)] for r in range(4)]
ML,MR=mat(p),mat(p+0x80000)
cm=w(w(w(0x7be300)+8)+0x74); pos=fl(cm+0xb0,6); D=math.dist(pos[:3],pos[3:]); D=(D if D>=1.5 else 4.0); D0=D; D*=0.3; print('screen-surface distance',round(D,2))
def px(M,x,y,z):
    c=[sum(M[r][k]*v for k,v in enumerate((x,y,z,1))) for r in range(4)]; return 200-200*c[1]/c[3]   # pixel column, left to right
for name,dist in (('half the distance',D/2),('at the look-at point',D),('5x further',5*D),('look-at point',D0),('very far',1000*D)):
    l,r=px(ML,0.3,0.2,-dist),px(MR,0.3,0.2,-dist); print('   %-22s left x=%.2f right x=%.2f  shift %+.2f px'%(name,l,r,r-l))
s=lambda d:px(MR,0.3,0.2,-d)-px(ML,0.3,0.2,-d)
ck('look-at point sits at the screen surface',abs(s(D))<0.05); ck('far = behind the screen, near = in front',s(5*D)>0 and s(D/2)<0); import re; FAR=200*float(re.search(r'^DEPTH = ([\d.]+)',open('../build.py').read(),re.M).group(1)); ck('far things shift by DEPTH (%g px) and never more'%FAR,.975*FAR<s(1000*D)<=FAR+.01)
# presenting
for sl,flag,mode,right in ((1.0,1,0x702,True),(1.0,0,0x702,False),(0.0,1,0x700,False)):
    u=mk(sl); u.mem_write(0x839ff0,bytes([9,flag])); u.mem_write(fm+0x1d,b'\x01'); bs=fm+4+12; lft=w(bs)
    call(u,0x21e94c,r0=0x400,r1=lft,r3=0xf0,r4=fm,r7=bs)
    ck('present slider %g flag %d: mode %#x, right eye %s'%(sl,flag,mode,'own picture' if right else '= left'),W(u,0x7e78e4)==mode and u.reg_read(UC_ARM_REG_R2)==(w(bs+8) if right else lft) and (u.reg_read(UC_ARM_REG_R0),u.reg_read(UC_ARM_REG_R1),u.reg_read(UC_ARM_REG_R3))==(0x400,lft,0xf0))
print(ST,'%d/%d'%tuple(ok))
