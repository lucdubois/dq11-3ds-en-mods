"""ST=busy python cullsim.py [limit]: what 'skip far characters' would remove from the saved frame. The rule, as the mod applies it to the
finished command lists: an object = all draws with the same model-to-view matrix (c0); it is a character if one of its draws sends a bone
palette (c25, more than one matrix); it is far if its origin is more than the limit from the camera. Far characters lose their draw calls."""
import struct,regs,collections,math,sys
from cs2 import *
def walk(L):
    res=[]
    for J in [i for i,q in enumerate(regs.jobs) if q[0]==1 and q[3]&4 and i<[k for k,x in enumerate(regs.jobs) if x[0]==3][0]]:
        base=regs.jobs[J][1]; nx=[x[1] for x in regs.jobs[J+1:] if x[0]==1][0]; p=base; idx=None; pos=None; key=None; skin=0
        while p<nx:
            v,h=struct.unpack('<II',rd(p,8)); reg=h&0xffff; k=(h>>20)&0x7ff
            if reg==0x2c0: idx=v
            elif reg==0x2c1 and idx==0x80000000 and k>=11: f=struct.unpack('<12f',rd(p,4)+rd(p+8,44)); pos=(f[0],f[4],f[8]); key=rd(p,4)+rd(p+0x14,4)+rd(p+0x24,4)
            elif reg==0x2c1 and idx==0x80000019 and k>11: skin=1
            elif reg==0x238 and k==4:
                a=(struct.unpack('<I',rd(p+12,4))[0]<<3)+0x10000000
                if 0x30000000<=a<0x37000000:
                    h1,_,h2=struct.unpack('<4xI4sI',rd(a,16)) if 0 else (struct.unpack('<I',rd(a+4,4))[0],0,struct.unpack('<I',rd(a+12,4))[0])
                    if h1&0xffff==0x2b0 and h2&0xffff==0x25f:
                        n=struct.unpack('<I',rd(a+24,4))[0]; res.append((J,p,key,pos,skin,n)); skin=0
            p+=(8+4*k+7)&~7
    return res
if __name__=='__main__':
    R=walk(0); tot=sum(r[5] for r in R); chars={r[2] for r in R if r[4]}
    print(ST,'draws',len(R),'vertices',tot,'characters',len(chars),'with',sum(r[5] for r in R if r[2] in chars),'vertices')
    for L in ([float(sys.argv[1])] if len(sys.argv)>1 else (15,20,25,30,35)):
        cut=[r for r in R if r[2] in chars and math.sqrt(sum(x*x for x in r[3]))>L]
        print('  limit %4.0f: skips %d characters, %3d draws, %5d vertices (%2d%%)'%(L,len({r[2] for r in cut}),len(cut),sum(r[5] for r in cut),100*sum(r[5] for r in cut)//tot))
