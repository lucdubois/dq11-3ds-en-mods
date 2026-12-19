"""Nothing in front of the text: feeds real and made-up depth buffers through the depth sample job and 'near', over several frames"""
from st import *
import st
import random
LG=lambda b: fm+0x20+b*0x4c
def copyjob(buf,q):                    # what the GPU does for job type 4 (addresses in bytes, sizes in units of 16)
    src,dst,size,a,c=q[1]-0x1f300000,q[2],q[3],q[4],q[5]; wi,gi,wo,go=(a>>16)*16,(a&0xffff)*16,(c>>16)*16,(c&0xffff)*16
    out=b''; assert wi==wo and go==0
    while len(out)<size: out+=buf[src:src+wi]; src+=wi+gi
    assert src-gi<=len(buf); return dst,out
def vram(w0,ws=lambda x,y:None,wide=240):   # depth buffer of a picture 240 high (x) and 400 wide (y): distance w0, or ws(x,y)
    import struct as s
    b=bytearray(0x200000)
    for ty in range(50):
        for tx in range(30):
            for k in range(4):                # only the 4 pixels that are sampled
                d=ws(tx*8,ty*8) or w0; v=min(0xffffff,int(0.3/d*0xffffff)) if d else 0
                s.pack_into('<I',b,(ty*64+tx)*256+4*k,v|0x5f000000)
    return bytes(b)
def run(scenes,slider=1.0):
    """scenes: depth buffer per frame. Returns the surface distance used in each"""
    out=[]; mem={}; lim=b'\0'*4; flushed=[]
    for n,dz in enumerate(scenes):
        b=n&1; u,L,req,t=setup(slider,b); u.mem_write(0x839ff8,lim); u.mem_write(0x839ff0,bytes([1 if 1-b in mem else 0]*2))
        for k,v in mem.items(): u.mem_write(*v)
        call0=[]
        def fl_(uc,a,s,d): call0.append((uc.reg_read(UC_ARM_REG_R0),uc.reg_read(UC_ARM_REG_R1))); uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
        u.hook_add(UC_HOOK_CODE,fl_,begin=0x1193ac,end=0x1193ac); s=[]
        u.hook_add(UC_HOOK_CODE,lambda uc,a,z,d: s.append(struct.unpack('<2f',struct.pack('<2I',uc.reg_read(UC_ARM_REG_S16),uc.reg_read(UC_ARM_REG_S17)))),begin=0x23f680,end=0x23f680)
        call(u,0x57a374,r0=fm,r1=L,r2=1,r3=1); lim=bytes(u.mem_read(0x839ff8,4)); k=W(u,L+0x20)-1
        q=[W(u,req+0x1c*k+4*j) for j in range(7)]; assert q[0]==4; mem[b]=copyjob(dz,q); out.append(s[0][1]/s[0][0]); flushed.append(call0==[(W(u,LG(1-b)+4)+0xf8000,0x6400)])
    return out,all(flushed)
if __name__=='__main__':
    far=vram(0); r,f=run([far]*4); D=r[0]; print(ST,'surface without anything near: %.2f'%D); ck('empty picture: as before',all(abs(x-D)<1e-5 for x in r)); ck('sample dropped from the CPU cache every frame',f)
    shift=lambda d,w_: 20*(1-d/w_)
    for wn in (1.0,0.5,0.3):
        one=vram(8,lambda x,y: wn if (x,y)==(32,200) else None); r,_=run([one]*24); print('   nearest thing at %.1f: surface'%wn,[round(x,2) for x in r[:12]],'... shift there %.1f -> %.1f px'%(shift(D,wn),shift(r[-1],wn)))
        ck('ends at NEAR x nearest, never outside it',abs(r[-1]-min(D,.9*wn))<0.02 and shift(r[-1],wn)>=1.0 and all(a>=b-1e-6 for a,b in zip(r,r[1:])))
    r,_=run([vram(8,lambda x,y: .5 if y>300 else None)]*14+[far]*30); ck('thing gone: smoothly back (%d frames)'%next(i for i,x in enumerate(r[14:]) if x>D-1e-3),r[-1]>D-1e-3 and all(b<=a*1.13 for a,b in zip(r[14:],r[15:])))
    for x,y in ((0,0),(224,0),(0,392),(224,392),(112,200)):
        r,_=run([vram(8,lambda a,b: .5 if (a,b)==(x,y) else None)]*16); ck('seen at corner/centre %d,%d'%(x,y),r[-1]<.5)
    random.seed(1); ok2=True
    for _ in range(12):            # any scene: with a still picture nothing ends up in front of the text
        near=random.uniform(.3,6); g={(8*random.randrange(0,30,2),8*random.randrange(50)):random.uniform(near,9) for _ in range(40)}; r,_=run([vram(20,lambda a,b: g.get((a,b)))]*24); ok2&=shift(r[-1],min(g.values()))>=0
    ck('12 random scenes: nothing in front of the text',ok2)
    dup=True
    for a,b in ((0x23f67c,0x23ef38),(0x5884a4,0x57ee1c)): dup&=struct.unpack_from('<I',code,a-0x100000)[0]==0xea000000|((b-a-8)>>2)&0xffffff
    ck('the two reused functions jump to their twins',dup)
    print(ST,'%d/%d'%tuple(ok))
