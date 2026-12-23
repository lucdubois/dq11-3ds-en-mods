"""3D collision meshes (_yhit floor, _vhit walls, _chit camera)"""
import pk,struct,numpy as np
def parse(d):
    assert d[:4]==b'rcbl'; o,=struct.unpack_from('<I',d,0x14); n,=struct.unpack_from('<H',d,0x30); T=[];A=[]
    for i in range(n):
        q=o+0x60*i; f,nx,nt,nv,vo,to=struct.unpack_from('<4H2I',d,q)
        if not nt: continue
        v=np.frombuffer(d,'<f4',nv*3,vo).reshape(-1,3); t=np.frombuffer(d,'<u2',nt*4,to).reshape(-1,4)
        T.append(v[t[:,:3]]); A.append(t[:,3].astype(int)|(f<<16))
    return (np.concatenate(T),np.concatenate(A)) if T else (np.zeros((0,3,3),'f4'),np.zeros(0,int))
def load(m,kind,parts=False):
    F=dict(pk.files(pk.pack(f'/3d/bg/{m}.pack')))
    if parts:       # with the numbered pieces some maps are made of
        L=[parse(F[k]) for k in sorted(F) if k.startswith(m+'_') and k.endswith(kind+'.rcb')]; return (np.concatenate([a for a,_ in L]),np.concatenate([b for _,b in L])) if L else None
    ks=[k for k in F if k==f'{m}_{kind}.rcb']; return parse(F[ks[0]]) if ks else None
def heights(T,x,z):
    """floor heights below/above the point"""
    a,b,c=T[:,0],T[:,1],T[:,2]
    d=(b[:,2]-c[:,2])*(a[:,0]-c[:,0])+(c[:,0]-b[:,0])*(a[:,2]-c[:,2]); ok=np.abs(d)>1e-6; d=np.where(ok,d,1)
    u=((b[:,2]-c[:,2])*(x-c[:,0])+(c[:,0]-b[:,0])*(z-c[:,2]))/d; v=((c[:,2]-a[:,2])*(x-c[:,0])+(a[:,0]-c[:,0])*(z-c[:,2]))/d; w=1-u-v
    k=ok&(u>=-1e-3)&(v>=-1e-3)&(w>=-1e-3); return u[k]*a[k,1]+v[k]*b[k,1]+w[k]*c[k,1],k
if __name__=='__main__':
    import collections,pickle,sys
    R=pickle.load(open('anch.pkl','rb')); L=pickle.load(open('lv.pkl','rb')) if 0 else None
    import grid
    tot=collections.Counter(); at=collections.Counter(); g2=collections.Counter(); miss=collections.Counter(); fl=collections.Counter()
    X=pickle.load(open('npc.pkl','rb')); pts=collections.defaultdict(list)
    for m,o in R.items():
        for t,k3,k2,p,q in o: pts[m].append((k3,p,q))
    for m,_,r3,_,r2 in X: pts[m].append((0x1f0,struct.unpack_from('<3f',r3,0x20),struct.unpack_from('<2h',r2,0x22)))
    for m in list(pts)[::4]:
        try: T,A=load(m,'yhit')
        except Exception as e: miss[type(e).__name__]+=1; T=None
        try: G=[f for l in grid.load(m)[:1] for f in l if f['w']]
        except Exception as e: miss['2'+repr(e)[:40]]+=1; G=None
        for k,p,q in pts[m]:
            if T is not None:
                h,_=heights(T,p[0],p[2]); tot[hex(k),'n']+=1; tot[hex(k),'near']+=bool(len(h) and np.abs(h-p[1]).min()<1)
            if G:
                s=[int(f['a'][q[1]-f['y'],q[0]-f['x']]) for f in G if 0<=q[0]-f['x']<f['w'] and 0<=q[1]-f['y']<f['h']]
                g2[hex(k),'n']+=1; g2[hex(k),'free']+=any(not a&1 for a in s); g2[hex(k),'out']+=not s
    print('3D floor under it',{k:(tot[k,'near'],tot[k,'n']) for k in {a for a,_ in tot}}); print('2D free cell',{k:(g2[k,'free'],g2[k,'out'],g2[k,'n']) for k in {a for a,_ in g2}}); print(miss)
