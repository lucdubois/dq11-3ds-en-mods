"""leveldmap.bxon -> layers[layer][floor] = dict(x,y,w,h,height,tile,attr array[h,w],hi array)"""
import pk,struct,numpy as np
def load(m):
    d=dict(pk.files(pk.pack(f'/level2d/{m}.pack'))).get('leveldmap.bxon'); return parse(d) if d else []
def parse(d):
    u=lambda a:struct.unpack_from('<I',d,a)[0]
    n=u(0x20); p=0x24+u(0x24)     # layer records of 12 bytes: floors, offset, scale
    if not n: return []
    n=u(p-0x2c+0x2c) if 0 else u(0x2c)
    q=0x30+u(0x30)
    out=[]
    for i in range(n):
        c,o=u(q+12*i),u(q+12*i+4); f=q+12*i+4+o; L=[]
        for k in range(c):
            b=f+60*k; cnt,off=u(b),u(b+4); x,y,w,h=struct.unpack_from('<4h',d,b+0x30)
            t,l2,l3,fl,z,H=struct.unpack_from('<4B2h',d,b+0x28)
            a=np.frombuffer(d,'u1',2*cnt,b+4+off) if cnt else np.zeros(0,'u1')
            assert cnt==w*h,(cnt,w,h)
            a=a.reshape(h,w,2); L.append(dict(x=x,y=y,w=w,h=h,H=H,t=t,l2=l2,l3=l3,a=a[:,:,0],b=a[:,:,1]))
        out.append(L)
    return out
if __name__=='__main__':
    import sys,collections
    for m in sys.argv[1:]:
        for i,L in enumerate(load(m)):
            for k,f in enumerate(L): print(m,i,k,{x:f[x] for x in 'x y w h H t l2 l3'.split()},collections.Counter(f['a'].ravel().tolist()).most_common(8),collections.Counter(f['b'].ravel().tolist()).most_common(8))
