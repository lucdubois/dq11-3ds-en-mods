"""level files -> layers of (count, address) sections"""
import pk,struct,sys
u=lambda d,a:struct.unpack_from('<I',d,a)[0]
def bx(mode,mp):
    n='level3d' if mode==3 else 'level2d'
    return [x for k,x in pk.files(pk.pack(f'/{n}/{mp}.pack')) if k==n+'.bxon'][0]
def layers(d,mode):
    p=0x64 if mode==3 else 0x60; c,o=u(d,p),u(d,p+4)
    if not c: return []
    q=p+4+o; r=[]
    for i in range(c):
        assert u(d,q+16*i+12)>>8==0x404040,hex(q+16*i)
        n,of=u(d,q+16*i+4),u(d,q+16*i+8)
        if n: r.append((u(d,q+16*i+12)&0xff,q+16*i+8+of))
    return r
def secs(d,s,n=0x140):
    r={}
    for k in range(0,0x480,4):
        if s+k+8>len(d): break
        c,o=u(d,s+k),u(d,s+k+4)
        if 0<c<2000 and 0x20<o<0x40000 and s+k+4+o<len(d) and u(d,s+k+4+o-4)==0x26262626: r[k]=(c,s+k+4+o)
    return r
if __name__=='__main__':
    for mode in (3,2):
        d=bx(mode,sys.argv[1]); L=layers(d,mode); print('mode',mode,L)
        for lid,s in L: print(' layer',lid,hex(s),{hex(k):(c,hex(a)) for k,(c,a) in secs(d,s).items()})
