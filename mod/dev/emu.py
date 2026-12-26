import struct,gc
from unicorn import *
_init=Uc.__init__
def _init_gc(self,*a,**k): gc.collect(); _init(self,*a,**k)     # an old machine (120 MB) is only freed by the collector: without this a test takes 6-16 GB
Uc.__init__=_init_gc
from unicorn.arm_const import *
B=0x100000
def mk(code='data/code.bin'):
    d=open(code,'rb').read()
    u=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    u.ctl_set_cpu_model(UC_CPU_ARM_1176)
    u.mem_map(B,0x800000); u.mem_write(B,d)
    u.mem_map(0x8000000,0x1000000); u.mem_map(0x10000000,0x100000)
    u.reg_write(UC_ARM_REG_C1_C0_2,0xf<<20); u.reg_write(UC_ARM_REG_FPEXC,1<<30)
    return u
def call(u,a,*r,stop=0x8fffff0,n=0):
    for k,v in enumerate(r): u.reg_write(UC_ARM_REG_R0+k,v)
    u.reg_write(UC_ARM_REG_SP,0x100f0000); u.reg_write(UC_ARM_REG_LR,stop)
    u.emu_start(a,stop,count=n)
    return u.reg_read(UC_ARM_REG_R0)
