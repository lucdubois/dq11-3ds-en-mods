"""The measuring build (build.py --profile): timing hooks and the three bars on the bottom screen. Run with IPS=data/profile.ips."""
import os; os.environ['IPS']='data/profile.ips'
from st import *
def bl(u,a):
    x=struct.unpack('<I',u.mem_read(a,4))[0]; assert x>>24==0xeb,hex(x); x&=0xffffff; return a+8+4*(x-(x>>23<<24))
u=mk(1.0); now=[0]
def svc(uc,no,d):
    pc=uc.reg_read(UC_ARM_REG_PC); n=struct.unpack('<I',uc.mem_read(pc-4,4))[0]&0xffffff
    if n==0x28: uc.reg_write(UC_ARM_REG_R0,now[0]&0xffffffff); uc.reg_write(UC_ARM_REG_R1,now[0]>>32); uc.reg_write(UC_ARM_REG_R2,0xdead); uc.reg_write(UC_ARM_REG_R3,0xdead); uc.reg_write(UC_ARM_REG_R12,0xdead)
u.hook_add(UC_HOOK_INTR,svc)
flushed=[]; ended=[]
def stub(at,fn):
    def h(uc,a,s,d): fn(uc); uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,h,begin=at,end=at)
stub(0x1193ac,lambda uc: flushed.append((uc.reg_read(UC_ARM_REG_R0),uc.reg_read(UC_ARM_REG_R1))))
stub(0x104dc0,lambda uc: ended.append(tuple(uc.reg_read(UC_ARM_REG_R0+k) for k in range(3))))
run_,done_,end_,draw_=bl(u,0x1024cc),bl(u,0x116064),bl(u,0x102488),bl(u,0x104dd8)
print('hooks at',[hex(x) for x in (run_,done_,end_,draw_)])
M=W(u,fm+0x24)+0xfe400; MS=268112; shown=rd(fm+0x1d,1)[0]; bot=w(fm+4+12*shown+4); R=lambda k:u.reg_read(UC_ARM_REG_R0+k)
u.mem_write(M,b'\0'*0x40); u.mem_write(0x7e7780+0x11,b'\0')
def frame(cpu,gpu,period,t0):
    """one turn of the main loop, times in ms"""
    now[0]=t0; call(u,run_)                                   # GPU started
    now[0]=t0+int(gpu*MS); call(u,done_,r5=0x7e7780)          # ... and done
    now[0]=t0+int(cpu*MS); call(u,end_,r0=fm,r1=7,r2=7)       # next frame built
    now[0]=t0+int(max(cpu,gpu)*MS); regs={k:0x100+k for k in range(5,11)}; u.reg_write(UC_ARM_REG_R4,fm)
    for k,v in regs.items(): u.reg_write(UC_ARM_REG_R0+k,v)
    call(u,draw_,r4=fm); ok_=R(0)==now[0]&0xffffffff and R(1)==now[0]>>32 and R(4)==fm and all(R(k)==v for k,v in regs.items())
    return ok_
u.mem_write(M+8,struct.pack('<I',(1<<32)-int(50*MS)+0 & 0xffffffff))
t=0; good=True
for i in range(40): good&=frame(12,41,50,t); t+=int(50*MS)
raw=struct.unpack('<3I',u.mem_read(M+0xc,12)); avg=struct.unpack('<3I',u.mem_read(M+0x18,12)); px=struct.unpack('<3I',u.mem_read(M+0x24,12))
print('   CPU 12 ms, GPU 41 ms, frame 50 ms -> measured',[round(x/MS,2) for x in raw],'averages',[round(x/MS,2) for x in avg],'pixels',px)
ck('times measured: CPU, GPU, frame',[round(x/MS,1) for x in raw]==[12,41,50]); ck('bars: 4 pixels per ms',px==(47,163,199) or px==(48,164,200))
ck('time returned to the game, its registers kept',good); ck("the game's end-of-frame still called with its arguments",ended and all(e==(fm,7,7) for e in ended))
ck('picture dropped from the CPU cache each time',len(flushed)==40 and all(f==(bot+8,230400) for f in flushed))
import numpy as np
fb=np.frombuffer(bytes(u.mem_read(bot,230400)),'u1').reshape(320,240,3)[:,::-1,::-1]      # [x][y from top] = r, g, b
col={'green':(0,255,0),'red':(255,0,0),'white':(255,255,255),'yellow':(255,255,0),'black':(0,0,0)}
def is_(x,y,c): return tuple(int(v) for v in fb[x,y])==col[c]
lines=[x for x in range(320) if is_(x,3,'yellow') or (is_(x,11,'yellow')) or is_(x,19,'yellow')]
ck('top bar green to %d px, middle red to %d, bottom white to %d'%px,all(is_(x,y,'green') for x in range(px[0]) for y in range(8)) and all(is_(x,y,'red') for x in range(px[1]) for y in range(8,16)) and all(is_(x,y,'white') for x in range(px[2]) for y in range(16,24)))
ck('beyond the bars: black, with a yellow line every 1/60 s: %s'%[x for x in range(320) if is_(x,3,'yellow')],[x for x in range(px[2],320) if is_(x,3,'yellow')]==[x for x in (66,133,199,266) if x>=px[2]] and all(is_(x,20,'black') or is_(x,20,'yellow') for x in range(px[2],320)) and is_(300,3,'black') and is_(266,3,'yellow') and is_(133,3,'yellow'))
before=np.frombuffer(rd(bot,230400),'u1').reshape(320,240,3); after=np.frombuffer(bytes(u.mem_read(bot,230400)),'u1').reshape(320,240,3)
ck('only the top 24 lines of the bottom screen touched',(before[:,:216]==after[:,:216]).all() and bytes(u.mem_read(bot+230400,64))==rd(bot+230400,64) and bytes(u.mem_read(bot-64,64))==rd(bot-64,64))
# a GPU job that is not the last one must not count
u.mem_write(0x7e7780+0x11,b'\1'); g=struct.unpack('<I',u.mem_read(M+0x10,4))[0]; now[0]+=999; call(u,done_,r5=0x7e7780); ck('jobs in the middle of a frame are not taken as its end',struct.unpack('<I',u.mem_read(M+0x10,4))[0]==g)
# no command buffer yet: nothing happens
v=mk(1.0); v.hook_add(UC_HOOK_INTR,svc); v.mem_write(fm+0x24,b'\0'*4); snap=bytes(v.mem_read(bot,230400))
def st2(at):
    v.hook_add(UC_HOOK_CODE,lambda uc,a,s,d: uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR)),begin=at,end=at)
st2(0x104dc0); call(v,run_); call(v,done_,r5=0x7e7780); call(v,end_,r0=fm,r1=7,r2=7); call(v,draw_,r4=fm)
ck('before the frame manager has its buffers: nothing written',bytes(v.mem_read(bot,230400))==snap and v.reg_read(UC_ARM_REG_R0)==now[0]&0xffffffff)
# ZL: both eyes even when busy (needs a busy state)
if w(fm+0x20+0xc)>0x1c000 or ST in ('busy','close'):
    for zl,name in ((0,'busy, ZL up: one eye'),(0x10000,'busy, ZL held: both eyes')):
        x,L,req,t_=setup(1.0,0); x.mem_write(0x839ff0,b'\xaa\x01'); pad=W(x,0x7be370); x.mem_write(pad+0xc,struct.pack('<I',zl))
        x.hook_add(UC_HOOK_CODE,lambda uc,a,s,d: uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR)),begin=0x1193ac,end=0x1193ac)
        call(x,0x57a374,r0=fm,r1=L,r2=1,r3=1); n=W(x,L+0x20); ck(name+' (%d jobs)'%n,n==(2*(t_+1)+1 if zl else t_+3))
print(ST,'%d/%d'%tuple(ok))
