"""ZR toggle (--zr-toggle): a ZR press switches the speed-up on, the next one off. IPS=data/tog.ips ST=bt"""
import sys; sys.path.insert(0,'.')
from st import *
RAW=w(0x7be370); mgr=w(w(0x7be300)+8); DT=0x3d088889; ZR,A=0x20000,0x400
u=mk(0.0); steps=[0]; u.hook_add(UC_HOOK_CODE,lambda uc,a,z,d: steps.__setitem__(0,steps[0]+1),begin=0x19e45c,end=0x19e45c)
ck('hook in place: pad update calls the toggle', W(u,0x108be8)>>24==0xeb and (0x108be8+8+((W(u,0x108be8)&0xffffff)<<2))&0xffffff==0x724200)
u.mem_write(0x839fc6,b'\0')
def pad(held,new):             # what 0x108a00 passes on: held and newly pressed, straight from the hardware
    u.reg_write(UC_ARM_REG_S0,DT); call(u,0x724200,r0=RAW+4,r1=held,r2=new,r3=0)
    return W(u,RAW+0xc), u.mem_read(0x839fc6,1)[0]
def battle(): n=steps[0]; u.reg_write(UC_ARM_REG_S0,DT); call(u,0x1a2fb4,r0=mgr); return steps[0]-n
seq=[(0,0,0,'nothing'),(A,A,0,'A only'),(ZR,ZR,1,'ZR pressed: on'),(ZR,0,1,'ZR still held: on'),(0,0,1,'released: stays on'),(A,A,1,'A while on'),
     (ZR|A,ZR,0,'ZR pressed again: off'),(ZR,0,0,'held: stays off'),(0,0,0,'released: off'),(ZR,ZR,1,'on again')]
for held,new,on,what in seq:
    h,s=pad(held,new); want=(held&~ZR)|(ZR if on else 0); n=battle()
    ck('%-24s held word %#07x, state %d, battle steps %d'%(what,h,s,n), h==want and s&1==on and n==(2 if on else 1))
print(ST,'%d/%d'%tuple(ok))
