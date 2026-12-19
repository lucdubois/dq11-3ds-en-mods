import struct,sys
from emu import *
from real import m,TX,RO,DA,W as RW
CAM=0x334f8c8c; HF,LF=0x96260e0,0x23a00e0
fl=lambda x:struct.pack('<f',x); w=lambda x:struct.pack('<I',x)
orig=open('data/code.bin','rb').read()
def ips(p):
    d=bytearray(orig[:0x625000]); b=open(p,'rb').read(); i=5
    while i<len(b)-3:
        o=int.from_bytes(b[i:i+3],'big'); n=int.from_bytes(b[i+3:i+5],'big'); d[o:o+n]=b[i+5:i+5+n]; i+=5+n
    return bytes(d)
class L:
    """a save state, running with a given code patch (None = unmodified game)"""
    def __init__(s,patch):
        u=s.u=Uc(UC_ARCH_ARM,UC_MODE_ARM); u.ctl_set_cpu_model(UC_CPU_ARM_1176)
        u.mem_map(0x100000,0x740000); u.mem_write(0x100000,ips(patch) if patch else orig[:0x625000])
        u.mem_write(0x725000,m[RO:RO+0x76000]); u.mem_write(0x79b000,m[DA:DA+0x9f000])
        u.mem_map(0x8000000,0x240000); u.mem_write(0x8000000,m[HF:HF+0x240000])
        u.mem_map(0x8ff0000,0x10000); u.mem_map(0x10000000,0x100000)
        u.mem_map(0x30000000,0x7000000); u.mem_write(0x30000000,m[LF:LF+0x7000000])
        u.reg_write(UC_ARM_REG_C1_C0_2,0xf<<20); u.reg_write(UC_ARM_REG_FPEXC,1<<30)
        s.raw=RW(0x7be370); s.app=RW(0x7be300); s.pad=struct.unpack('<I',u.mem_read(s.app+12,4))[0]
        s.mgr=struct.unpack('<I',u.mem_read(s.app+8,4))[0]
        if patch is not None or True: u.mem_write(CAM+0x10c,fl(0))   # forget tilt accumulated before the save
    def g(s,o,n=1): r=struct.unpack('<%df'%n,s.u.mem_read(CAM+o,4*n)); return r[0] if n==1 else r
    def stick(s,x,y,held=0,pressed=0):
        s.u.mem_write(s.raw+0x24,fl(x)+fl(y)); h=held|(0x1000 if x>.5 else 0)|(0x800 if x<-.5 else 0)
        s.u.mem_write(s.pad+0x6c,w(pressed)+w(0)+w(h))
    def frame(s,n=1,fn=(0x441b24,0x44205c)):
        for _ in range(n):
            for f in fn:
                s.u.reg_write(UC_ARM_REG_S0,struct.unpack('<I',fl(1/30))[0]); call(s.u,f,CAM)
    def mode(s): return s.u.mem_read(CAM+0x170,1)[0]
