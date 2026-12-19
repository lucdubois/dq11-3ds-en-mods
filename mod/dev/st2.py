from st import *
def swap(slider,flag):
    u=mk(slider); u.mem_write(0x839ff0,bytes([flag,flag])); u.mem_write(fm+0x1c,bytes([1,0])); got=[]
    def h(uc,a,s,d):
        if a==0x113714:
            sp=uc.reg_read(UC_ARM_REG_SP); r=[uc.reg_read(UC_ARM_REG_R0+k) for k in range(4)]+[W(uc,sp),W(uc,sp+4)]; got.append([hex(x) for x in r]); uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
        if a==0x104ea4: uc.emu_stop()
    u.hook_add(UC_HOOK_CODE,h)
    # enter at the top/bottom swap code with the registers it expects
    for k,v in dict(R4=fm,R5=7,R6=7,R7=fm+4,R8=0x7ae61c).items(): u.reg_write(getattr(sys.modules['unicorn.arm_const'],'UC_ARM_REG_'+k),v)
    u.reg_write(UC_ARM_REG_SP,0xff80000); u.emu_start(0x104e64,0x104ea4,count=100000); return got
L0,R0=hex(w(fm+4)),hex(w(fm+12))
a=swap(1.0,1); print(a); ck('3D on: top screen gets left + right picture, 3D bit 0x20 set, 0x40 clear',a[0][2]==L0 and a[0][3]==R0 and int(a[0][5],16)&0x60==0x20)
ck('bottom screen unaffected',int(a[1][5],16)&0x60==0 and a[1][3]=='0x0')
b=swap(0.0,1); print(b); ck('slider 0: same call as the original game (0x141, same address twice)',b[0][2]==b[0][3]==L0 and int(b[0][5],16)&0xfff==0x141)
# slimmed blocks, flag already cleared vs first use
for start,end,sc in ((0x57a358,0x57a50c,0xd0),(0x577bbc,0x577d7c,0x6c),(0x21e920,0x21ead4,0x1c),(0x2bcedc,0x2bcfbc,4),(0x2bd3bc,0x2bd48c,0)):
    res=[]
    for fl_ in (0,1):
        u=mk(0); u.mem_write(0x7be354,bytes([fl_]));
        if fl_: u.mem_write(0x7be358,b'\0'*4)
        u.reg_write(UC_ARM_REG_SP,0xff80000); u.reg_write(UC_ARM_REG_R2,0x7be354); u.reg_write(UC_ARM_REG_R7,0xff70000); u.reg_write(UC_ARM_REG_R1,0xff71000); u.reg_write(UC_ARM_REG_R8,0x7be358)
        u.emu_start(start,end,count=200000); res.append((u.reg_read(UC_ARM_REG_PC)==end,W(u,0x7be358),u.mem_read(0x7be354,1)[0],W(u,fm)))
    ck('block %#x: existing object kept, first use creates it at the same place'%start,res[0][0] and res[1][0] and res[0][1]==fm and res[1][1:]==(fm,0,0x782a44))
print('%d/%d'%tuple(ok))
