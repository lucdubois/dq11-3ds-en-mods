import struct
from emu import *
w=lambda *a:struct.pack('<%dI'%len(a),*a)
APP,MGR,SC,CFG,UI,PAD,SM=0x8100000,0x8101000,0x8102000,0x8102114,0x8103000,0x8104000,0x8106000
def env(code):
    u=mk(code); u.mem_write(0x7be2fc,b'\0'); u.mem_write(0x7be300,w(APP))
    u.mem_write(APP+8,w(MGR)); u.mem_write(APP+0x10,w(PAD)); u.mem_write(MGR+0xb0,w(SC)); u.mem_write(MGR+0x6c,w(SM)); u.mem_write(SM+0x960,b'\1')
    return u
def gate(code,cid,seen,mode=2):
    u=env(code); u.mem_write(MGR+0x3c,bytes([mode])); u.mem_write(CFG,struct.pack('<HBBBB',cid,0,0,seen,255))
    hit=[]
    def h(u,a,s,x):
        if a in(0x17c95c,0x17c9dc): hit.append(a==0x17c95c); u.emu_stop()
    u.hook_add(UC_HOOK_CODE,h); u.reg_write(UC_ARM_REG_R5,0)
    call(u,0x17c910,UI); assert bytes(u.mem_read(CFG,6))==struct.pack('<HBBBB',cid,0,0,seen,255)
    return hit[0]
O,N='data/code.bin','data/patched.bin'; R=[]
def chk(n,c,*i): R.append(c); print('PASS' if c else 'FAIL',n,*i)
chk('original: unseen prologue has no prompt',not gate(O,0,0))
chk('patched: unseen prologue has prompt',gate(N,0,0))
chk('patched: prologue outside cutscene mode has none',not gate(N,0,0,mode=1))
diff=[i for i in range(1,647) for s in(0,1) if gate(N,i,s)!=bool(s)] if 0 else [i for i in (1,2,31,262,481,589,645,0xffff) for s in(0,1) if gate(N,i,s)!=gate(O,i,s)]
chk('other cutscenes unchanged (unseen: no, seen: yes)',not diff,diff)
def hold(bit):   # frames of holding until the prompt reports "done"
    u=env(N); P=0x8108000; u.mem_write(P+0x98,w(0x8109000)); u.mem_write(0x8109000+0x2c,w(0x8ffff00)); u.mem_map(0x8fff000+0x1001000,0x1000) if 0 else None
    u.mem_write(P+0x14c,b'\1'); u.mem_write(P+0x224,struct.pack('<f',1.0)); u.mem_write(PAD+0x74,w(bit))
    def h(u,a,s,x):
        if a==0x8ffff00 or 0x3dfe00<=a<0x3e0600 or a in(0x29126c,0x649b80):
            if a==0x3e0088: u.mem_write(u.reg_read(UC_ARM_REG_R0)+0x18,w(u.reg_read(UC_ARM_REG_S0)))
            u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    u.mem_write(0x8ffff00,w(0xe12fff1e)); u.hook_add(UC_HOOK_CODE,h)
    for f in range(1,200):
        try: call(u,0x1ce658,P)
        except Exception: print('fault pc',hex(u.reg_read(UC_ARM_REG_PC)),[hex(u.reg_read(UC_ARM_REG_R0+i)) for i in range(4)]); raise
        if call(u,0x62c078,P): return f
hy,ha=hold(0x200),hold(0x40); chk('hold Y completes the skip gauge',hy and 80<hy<100,hy,'frames'); chk('holding A does not',ha is None)
print(sum(R),'/',len(R))
