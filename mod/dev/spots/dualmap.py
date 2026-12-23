"""the developers' own 2D->3D table: for some maps leveldmap.bxon holds a 3D point for each corner of the 2D cells"""
import pk,struct,numpy as np
def load(m):
    """[(layer, floor index, x, y, H, array[h+1,w+1,3])]"""
    try: d=dict(pk.files(pk.pack(f'/level2d/{m}.pack'))).get('leveldmap.bxon')
    except KeyError: return []
    if not d: return []
    u=lambda a:struct.unpack_from('<I',d,a)[0]; n=u(0x2c); q=0x30+u(0x30); o=[]
    if not u(0x20): return []
    for i in range(n):
        c,of=u(q+12*i),u(q+12*i+4); f=q+12*i+4+of
        for k in range(c):
            b=f+60*k; x,y,w,h=struct.unpack_from('<4h',d,b+0x30); c2,o2=u(b+8),u(b+12)
            if not c2: continue
            assert c2==(w+1)*(h+1),(m,c2,w,h); a=np.frombuffer(d,'<f4',3*c2,b+12+o2).reshape(h+1,w+1,3); o.append((i,k,x,y,struct.unpack_from('<h',d,b+0x2e)[0],a))
    return o
if __name__=='__main__':
    import pickle
    names,rows=pickle.load(open('maps.pkl','rb')); R={}
    for n in dict.fromkeys(names):
        try: z=load(n)
        except Exception as e: print(n,repr(e)); continue
        if z: R[n]=z
    print(len(R),'maps with the table'); fl={}
    for n,r in zip(names,rows): fl.setdefault(n,r[11])
    print('flag 0x100 without',[n for n in fl if fl[n]&0x100 and n not in R and n[0]not in 'vz'],'table without flag',[n for n in R if not fl[n]&0x100])
    print(sorted(R)); 
    T={m:x[2]['pairs'] for x in pickle.load(open('tab.pkl','rb')) if isinstance(x[2],dict) for m in x[1]}
    for m in ('b002_001a','f001_001a','b011_001a','d001_001a'):
        if m not in R or m not in T: print(m,'-'); continue
        Z={(z[0],z[1]):z for z in R[m]}; e=[]; no=0
        for x,y,z,cx,cy,l,f,h,_ in T[m]:
            v=Z.get((l,f))
            if v is None: no+=1; continue
            p=v[5][min(max(cy-v[3],0),v[5].shape[0]-1),min(max(cx+1-v[2],0),v[5].shape[1]-1)]; e.append(((p[0]-x)**2+(p[2]-z)**2)**.5)
        print(m,'my match vs theirs, 3D units: median/75/95',np.percentile(e,[50,75,95]).round(1),'no floor',no, 'floors',[(z[0],z[1],z[5].shape,z[5].reshape(-1,3).min(0).round(1).tolist(),z[5].reshape(-1,3).max(0).round(1).tolist()) for z in R[m]][:3])
