"""shared objects of every map: tag -> 3D position, 2D cell"""
import ob,lv,pk,struct,pickle,collections
from concurrent.futures import ProcessPoolExecutor
P3={0x240:0x48,0x248:0x50,0x250:0x50,0x300:0x2c,0x308:0x28,0x1b8:0x10,0x2b8:0xc,0x3b8:0,0x3c0:4,0x3c8:0,0x1f0:None}
P2={0x120:0xc,0x128:0x1c,0x1a0:0x14,0x1b0:0x16,0xc0:0x10,0x188:0x10,0x308:0,0x300:2}
def one(m):
    try:
        A=ob.recs(3,m)[1]; B=ob.recs(2,m)[1]
    except Exception as e: return m,None,repr(e)
    b={}; un=collections.Counter()
    for r in B: b.setdefault(r[3],r)
    o=[]
    for r in A:
        if r[3] in b:
            q=b[r[3]]; un[(r[0],q[0])]+=1
            if P3.get(r[0]) is not None and q[0] in P2:
                fl=struct.unpack_from('<BB',q[4],0x1c) if 0 else None
                o.append((r[3],r[0],q[0],struct.unpack_from('<3f',r[4],P3[r[0]]),struct.unpack_from('<2h',q[4],P2[q[0]])))
        else: un[(r[0],'-')]+=1
    d=dict(pk.files(pk.pack(f'/level2d/{m}.pack'))).get('leveldmap.bxon')
    return m,o,(un,struct.unpack_from('<f',d,0x44)[0] if d and len(d)>0x48 else None)
if __name__=='__main__':
    ms=sorted(p[9:-5] for p in pk.IDX if p.startswith('/level3d/'))
    T=collections.Counter(); R={}; E=0; S=collections.Counter()
    with ProcessPoolExecutor(6) as ex:
        for m,o,x in ex.map(one,ms,chunksize=8):
            if o is None: E+=1; print(m,x) if E<4 else 0; continue
            R[m]=o; T+=x[0]; S[x[1]]+=1
    print('errors',E); print({(hex(a),hex(b) if b!='-' else b):c for (a,b),c in T.most_common(40)}); print('dual scale',S.most_common(8))
    pickle.dump(R,open('anch.pkl','wb'))
