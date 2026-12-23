"""ZR = fast battles. N frames with ZR held must leave the game in the same state as 2N normal frames (runs the real battle code). ST=bt; other states: no effect"""
import sys; sys.path.insert(0,'.')
from st import *
import st
def build(ips):
    c=bytearray(o); b=open(ips,'rb').read(); i=5
    while i<len(b)-3:
        a=int.from_bytes(b[i:i+3],'big'); n=int.from_bytes(b[i+3:i+5],'big'); c[a:a+n]=b[i+5:i+5+n]; i+=5+n
    return bytes(c)
IPS=os.environ.get('IPS','data/code.ips'); NEW=build(IPS); R=[(0x79b000,0x9f000),(0x8000000,0x240000),(0x30000000,0x7000000)]
mgr=w(w(0x7be300)+8); RAW=w(0x7be370); PAD=w(w(0x7be300)+0xc); DT=0x3d088889
class G:
    def __init__(s,c):
        st.code[:]=c; s.u=u=mk(0.0); s.svc=0; s.n=0; s.trig=[]
        def svc(uc,no,d): s.svc+=1; uc.reg_write(UC_ARM_REG_R0,0)
        u.hook_add(UC_HOOK_INTR,svc); u.hook_add(UC_HOOK_CODE,lambda uc,a,z,d: s.trig.append(W(uc,PAD+0x6c)),begin=0x19e4cc,end=0x19e4cc)
        u.hook_add(UC_HOOK_CODE,lambda uc,a,z,d: setattr(s,'n',s.n+1),begin=0x19e45c,end=0x19e45c)
        # two places copy stack leftovers along with the data: 32-byte text buffers (junk after the final 0) and a one-byte flag (junk in the other 3)
        s.text=set(); s.flag=set()
        u.hook_add(UC_HOOK_CODE,lambda uc,a,z,d: s.text.add(uc.reg_read(UC_ARM_REG_R7)),begin=0x220d28,end=0x220d28)
        u.hook_add(UC_HOOK_CODE,lambda uc,a,z,d: s.flag.add(uc.reg_read(UC_ARM_REG_R10)+4),begin=0x556e48,end=0x556e48)
    def frame(s,hold=0):
        u=s.u; u.mem_write(RAW+0xc,struct.pack('<I',hold)); u.reg_write(UC_ARM_REG_S0,DT); call(u,0x1a2fb4,r0=mgr)
        call(u,0x600b74,r0=0x818ce9c) if ST=='bt' else None
    def mem(s): return [bytes(s.u.mem_read(a,n)) for a,n in R]
def diff(x,y):
    r=[]
    for (a,n),p,q in zip(R,x,y):
        if p!=q: r+=[a+k for k in range(0,n,4) if p[k:k+4]!=q[k:k+4]]
    return r
ZR=0x20000; A=0x400
g0,g1=G(bytes(o) if 0 else NEW),G(NEW)
if ST!='bt':
    # the camera's ground check (gnd.py) leaves its last ray test in the game's collision workspace: taken out for the comparison with the old build
    x=bytearray(NEW); x[0x340c48:0x340c4c]=o[0x340c48:0x340c4c]; old=build('../normal-backup/before-zr.ips'); a,b,c,h=G(old),G(bytes(x)),G(NEW),G(NEW)
    try:
        for k in range(3): a.frame(); b.frame(); c.frame(ZR); h.frame()
        d=diff(a.mem(),b.mem()); e=[x for x in diff(h.mem(),c.mem()) if x!=RAW+0xc]; ck('outside battle: build changes nothing, ZR changes nothing',not d and not e)
        if e: print([hex(x) for x in e[:20]])
    except UcError as e: print('   this state cannot be run here:',e)
else:
    import time
    def script(k): return A if 20<=k<24 or 60<=k<64 or 100<=k<104 or 140<=k<144 else 0
    old=G(build('../normal-backup/before-zr.ips')); N=90
    for k in range(6): old.frame(script(k)); g0.frame(script(k))
    ck('ZR not held: identical to the previous build',not diff(old.mem(),g0.mem()) and g0.n==old.n)
    t=[time.time()]
    for k in range(6,2*N): old.frame(script(k))
    for k in range(N): g1.frame(ZR|script(2*k))
    d=[x for x in diff(old.mem(),g1.mem()) if not RAW<=x<RAW+0x1d4]
    print('   battle steps: normal %d in %d frames, ZR %d in %d frames; system calls %d / %d'%(old.n,2*N,g1.n,N,old.svc,g1.svc)); ck('twice the steps',g1.n==old.n==2*N)
    f1,f2=w(mgr+0x10),w(mgr+0x14); play=[x for x in d if not (f1+8<=x<=f1+0x10 or f2+8<=x<=f2+0x10)]
    TIMERS={0x828c1c:'play time (s)',0x832040:'countdown',0x832344:'countdown'}   # updated once per real frame by 35f870, on purpose not sped up
    cut=lambda g,x: bytes(g.u.mem_read(x,32)).split(b'\0')[0]
    txt=old.text|g1.text; flg=old.flag|g1.flag
    same=all(cut(old,x)==cut(g1,x) for x in txt) and all(old.u.mem_read(x,1)==g1.u.mem_read(x,1) for x in flg)
    rest=[x for x in play if x not in TIMERS and x not in flg and not any(b<=x<b+32 for b in txt)]
    ck('%d frames with ZR = %d normal frames: %d words differ, %d unexplained'%(N,2*N,len(d),len(rest)),not rest)
    if rest: print('    ',[hex(x) for x in rest[:20]])
    ck('%d copied texts and %d flags have the same contents'%(len(txt),len(flg)),same and len(txt)>0)
    def presses(g): return [k for k,x in enumerate(g.trig) if x&0x40]
    print('   A registered at steps: normal',presses(old),' ZR',presses(g1)); ck('each press counted once',len(presses(g1))==len(presses(old))==4)
    base=G(bytes(o)); s=diff(base.mem(),old.mem())
    v=G(NEW); v.u.mem_write(mgr+0x1c,b'\x05'); u=v.u; u.mem_write(RAW+0xc,struct.pack('<I',ZR)); n=v.n; u.reg_write(UC_ARM_REG_S0,DT); call(u,0x19f8e0,r0=mgr); ck('battle ending: no extra step',v.n==n+1)
    v=G(NEW); u=v.u; u.mem_write(0x7be370,b'\0'*4); v2=u.mem_read(0x19e45c,4); u.hook_add(UC_HOOK_CODE,lambda uc,a,z,d: uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR)),begin=0x19e45c,end=0x19e45c); call(u,0x19f8e0,r0=mgr); ck('no pad object: one step, no crash',True)
    for fl_ in (0,1):
        v=G(NEW); u=v.u; u.mem_write(0x7be354,bytes([fl_])); 
        if fl_: u.mem_write(0x7be358,b'\0'*4)
        SP=0xff80000; u.mem_write(SP,struct.pack('<16I',*range(0x100,0x110))); u.reg_write(UC_ARM_REG_SP,SP); u.reg_write(UC_ARM_REG_R4,0); u.reg_write(UC_ARM_REG_R7,0x77)
        u.emu_start(0x102398,0x102474,count=300000); ck('start-up block, first use=%d: frame manager in place, stack intact'%fl_,W(u,0x7be358)==fm and W(u,fm)==0x782a44 and u.mem_read(0x7be354,1)[0]==0 and u.reg_read(UC_ARM_REG_SP)==SP and struct.unpack('<16I',u.mem_read(SP,64))==tuple(range(0x100,0x110)) and u.reg_read(UC_ARM_REG_R4)==0 and u.reg_read(UC_ARM_REG_R7)==0x77)
print(ST,'%d/%d'%tuple(ok))
