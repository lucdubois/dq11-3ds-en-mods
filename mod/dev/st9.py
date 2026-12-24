"""Far characters left out in busy scenes (build.py --cull). Compares the frame the mod makes with the rule applied in Python (cullsim.py).
ST=busy or ST=close; a quiet state (ST=field) must come out untouched."""
import os; os.environ['IPS']='data/cullp.ips'      # with the bars: there ZL switches it off, which gives the frame to compare with
from st import *
import cullsim, math
import re; LIM,FADE=[float(re.search(r'^CULL_%s = ([\d.]+)'%k,open('../build.py').read(),re.M).group(1)) for k in ('DIST','FADE')]
T=268111856//30
def where(u,scene=0,cam=13,mapno=554):
    g=W(u,W(u,0x7be300)+8); u.mem_write(g+0x3c,bytes([scene])); u.mem_write(W(u,g+0x74)+0x6c,bytes([cam])); u.mem_write(W(u,g+0xb4)+0x14,struct.pack('<H',mapno))
def frame(zl=0,on=1,slow=0,d=T,scene=0,cam=13,mapno=554):      # as if the hero walked about in a town, whatever the state shows
    # the switch's memory: on with the frame's own size as reference (stays on if the frame is heavy), or off with 'slow' slow frames so far
    u,L,req,t=setup(1.0,0); u.mem_write(0x839ff0,b'\xaa\xaa'); u.mem_write(0x839fd5,bytes([on])); u.mem_write(0x839fc8,struct.pack('<II',W(u,L+0xc),(w(fm+0x1e8)-d)&0xffffffff)); u.mem_write(0x839fd0,bytes([slow]))
    where(u,scene,cam,mapno); pad=W(u,0x7be370); v=W(u,pad+0xc); u.mem_write(pad+0xc,struct.pack('<I',v|0x10000 if zl else v&~0x10000))
    u.hook_add(UC_HOOK_CODE,lambda uc,a,s,d: uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR)),begin=0x1193ac,end=0x1193ac)
    regs=dict(r4=0x11,r5=0x22,r6=0x33,r7=0x44,r8=0x55,r9=0x66,r10=0x77,r11=0x88); u.reg_write(UC_ARM_REG_D8,0x1234567812345678)
    call(u,0x57a374,r0=fm,r1=L,r2=1,r3=1,**regs)
    kept=all(u.reg_read(UC_ARM_REG_R0+int(k[1:]))==v for k,v in regs.items()) and u.reg_read(UC_ARM_REG_D8)==0x1234567812345678
    n=W(u,L+0x20); base=W(u,L+4)
    return u,L,t,n,kept,bytes(u.mem_read(base,0x100000)),base,bytes(u.mem_read(0x839fd5,1))[0]
used0=w(fm+0x20+0xc)
u,L,t,n,kept,quiet,base,mode=frame(zl=1)
ck('ZL held: both eyes, registers kept',n==2*(t+1)+1 and kept)
busy=used0>=0x1c000
u,L,t,n,kept,now,base,mode=frame()
ck('%s frame: both eyes (%d jobs), registers kept, mode %d'%('busy' if busy else 'quiet',n,mode),n==2*(t+1)+1 and kept and mode==busy)
R=cullsim.walk(0); chars={r[2] for r in R if r[4]}
D=lambda r:math.sqrt(sum(x*x for x in r[3]))
cut={r[1]-base for r in R if busy and r[2] in chars and D(r)>LIM}
fade={r[1]-base:D(r) for r in R if busy and r[2] in chars and FADE<D(r)<=LIM}
diff=[i for i in range(0,0x80000,4) if now[i:i+4]!=quiet[i:i+4]]
exp=sorted([o for o in cut]+[o+12 for o in cut]+[o for o in fade]+[o+12 for o in fade])
print(ST,'draws',len(R),'characters',len(chars),'fading parts',len(fade),'far parts',len(cut),'vertices left out',sum(r[5] for r in R if r[1]-base in cut),'of',sum(r[5] for r in R))
ck('left eye: exactly the far and the fading characters\' draw calls changed (%d words), nothing else'%len(diff),diff==exp)
g=lambda b,i:struct.unpack_from('<I',b,i)[0]
ck('each of them now calls only the last 4 commands of its block (which draw nothing and return)',all(g(quiet,o)==12 and g(now,o)==4 and g(now,o+12)==g(quiet,o+12)+8 for o in cut))
def faded(k,o):
    a=0xf0000+128*k; d=fade[o]; al=255*(LIM*LIM-d*d)/(LIM*LIM-FADE*FADE)
    src=bytes(u.mem_read((g(quiet,o+12)<<3)+0x10000000,96))
    return (g(now,o)==14 and (g(now,o+12)<<3)+0x10000000==base+a and g(now,a)==0x01dc0000 and g(now,a+4)==0x000f0101 and g(now,a+12)==0x000f0103
            and g(now,a+8)&0xffffff==0 and abs((g(now,a+8)>>24)-al)<=1.5 and now[a+16:a+112]==src)
ck('each fading part (%d) calls a copy of its block that first sets blending by a constant alpha, alpha by distance'%len(fade),all(faded(k,o) for k,o in enumerate(sorted(fade))))
rd_=[i for i in range(0x80000,0xf0000,4) if now[i:i+4]!=quiet[i:i+4]]
ck('right eye: the same calls changed in its copies',rd_==[i+0x80000 for i in exp])
if busy:
    m=lambda **k: frame(**k)[7]
    ck('off, 2 slow frames before, this one slow: on (third in a row)',m(on=0,slow=2,d=T*3//2)==1)
    ck('off, 1 slow frame before: stays off',m(on=0,slow=1,d=T*3//2)==0)
    ck('off, frame on time: stays off, and the count starts again',m(on=0,slow=9,d=T)==0)
    ck('off, a gap of 4 frames (loading): not counted',m(on=0,slow=2,d=4*T)==0)
    ck('on, frames on time again: stays on',m(on=1,slow=0,d=T)==1)
    u2=frame(on=1)[0]
    def lighter(frac):
        u,L,req,t=setup(1.0,0); where(u); u.mem_write(0x839fd5,b'\1'); u.mem_write(0x839fc8,struct.pack('<II',int(W(u,L+0xc)/frac),w(fm+0x1e8)-T)); u.mem_write(0x839fd0,b'\0')
        u.hook_add(UC_HOOK_CODE,lambda uc,a,s,d: uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR)),begin=0x1193ac,end=0x1193ac)
        call(u,0x57a374,r0=fm,r1=L,r2=1,r3=1); return bytes(u.mem_read(0x839fd5,1))[0]
    ck('on, scene now 70% of what it was when switched on: off; 80%: stays on',lighter(0.70)==0 and lighter(0.80)==1)
if busy:
    same=lambda **k: frame(**k)[5]==quiet
    ck('cutscene, battle, another camera: everyone drawn, the switch as it was',all(same(**k) and m(**k)==1 for k in (dict(scene=2),dict(scene=1),dict(cam=5),dict(cam=0))))
    ck('conversation: as when walking',frame(cam=11)[5]==now)
    ck('fields and world map (first and last): everyone drawn, the switch off',all(same(mapno=k) and m(mapno=k)==0 for k in (15,88,1023,1029)))
    ck('the maps next to them: left out',all(frame(mapno=k)[5]==now for k in (0,14,89,1022,1030,1453)))
print('%d/%d'%tuple(ok))
