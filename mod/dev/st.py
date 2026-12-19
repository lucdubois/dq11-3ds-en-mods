import sys,struct,os; sys.path.insert(0,'.')
from cs2 import *
from unicorn import *; from unicorn.arm_const import *
import math
code=bytearray(o); ips=open(os.environ.get('IPS','data/stereo.ips'),'rb').read(); i=5
while ips[i:i+3]!=b'EOF' or i<len(ips)-3:
    a=int.from_bytes(ips[i:i+3],'big'); n=int.from_bytes(ips[i+3:i+5],'big'); code[a:a+n]=ips[i+5:i+5+n]; i+=5+n
ok=[0,0]
def ck(n,c): ok[0]+=bool(c); ok[1]+=1; print('PASS' if c else 'FAIL',n)
def mk(slider):
    u=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    u.mem_map(0x100000,0x740000); u.mem_write(0x100000,bytes(code[:0x625000])); u.mem_write(0x725000,m[RO:RO+0x76000]); u.mem_write(0x79b000,m[DA:DA+0x9f000])
    u.mem_map(0x8000000,0x240000); u.mem_write(0x8000000,m[HF:HF+0x240000])
    u.mem_map(0x30000000,0x7000000); u.mem_write(0x30000000,m[LF:LF+0x7000000])
    u.mem_map(0x1ff81000,0x1000); u.mem_write(0x1ff81080,struct.pack('<f',slider))
    u.mem_map(0xff00000,0x100000); u.mem_map(0xe000000,0x1000); u.mem_map(0x1ff82000,0x10000); u.reg_write(UC_ARM_REG_C13_C0_3,0x1ff82000)   # thread memory, for system calls
    u.reg_write(UC_ARM_REG_C1_C0_2,0xf00000); u.reg_write(UC_ARM_REG_FPEXC,0x40000000)
    def svc(uc,no,d): pass
    u.hook_add(UC_HOOK_INTR,svc); return u
W=lambda u,a:struct.unpack('<I',u.mem_read(a,4))[0]
def call(u,pc,**r):
    R={'r%d'%k:getattr(sys.modules['unicorn.arm_const'],'UC_ARM_REG_R%d'%k) for k in range(13)}
    for k,v in r.items(): u.reg_write(R[k],v)
    u.reg_write(UC_ARM_REG_SP,0xff80000); u.reg_write(UC_ARM_REG_LR,0xe000000)
    u.emu_start(pc,0xe000000,count=20000000); assert u.reg_read(UC_ARM_REG_PC)==0xe000000,hex(u.reg_read(UC_ARM_REG_PC))
fm=0x834090
def setup(slider,b):
    u=mk(slider); L=fm+0x20+b*0x4c; req=w(L+0x18); n=w(L+0x20)
    top=[w(fm+4+12*x) for x in (0,1)]
    t=[k for k in range(n) if w(req+0x1c*k)&0xff==3 and w(req+0x1c*k+8)==w(fm+4+12*b)][0]
    base=w(L+4)                         # rewind the finished frame to just before its copy to the top screen. Next list: the bottom
    nxt=[w(req+0x1c*k+4) for k in range(t+1,n) if w(req+0x1c*k)&0xff==1 and base<=w(req+0x1c*k+4)<base+0x80000][0]   # screen's (a state taken in 3D has the right eye's jobs in between)
    u.mem_write(L+0x20,struct.pack('<I',t)); used=nxt-w(L+4)
    u.mem_write(L+0xc,struct.pack('<I',used)); u.mem_write(L+0x14,struct.pack('<I',used)); u.mem_write(L+0x28,b'\0'*4)
    u.mem_write(req+0x1c*t,b'\0'*0x1c*(n-t)); u.mem_write(fm+0x1c,bytes([b,1-b]))
    # the list that is being built is never the one the GPU is working on
    u.mem_write(0x7e7780+0xa0,struct.pack('<I',fm+0x20+(1-b)*0x4c)); u.mem_write(0x839ff0,b'\xaa\xaa')
    return u,L,req,t
