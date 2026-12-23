"""2D ground that reaches the edge of its floor's grid is outside the walls"""
import walk,walk_old,cut,cut_old,pickle,pk,numpy as np,collections
from concurrent.futures import ProcessPoolExecutor
def f(m):
    r=[]
    for w,c in ((walk_old,cut_old),(walk,cut)):
        try:
            b=w.g2(m)
            if b is None: return m,None
            c.cut(b,2,(m,)); e=0
            for li,fi,F,ids in b.F:
                k=np.zeros(ids.shape,bool); k[0]=k[-1]=k[:,0]=k[:,-2:]=True; j=ids[k&(ids>=0)]; e+=b.ok[j].sum()
            loc=sum(1 for _ in ()); r.append((int(b.ok.sum()),int(e)))
        except Exception as x: return m,repr(x)
    return m,r
if __name__=='__main__':
    ms=[x[1][0] for x in pickle.load(open('tab.pkl','rb')) if isinstance(x[2],dict)]
    with ProcessPoolExecutor(6) as ex: R=dict(ex.map(f,ms,chunksize=8))
    G={m:r for m,r in R.items() if isinstance(r,list)}; print(len(ms),len(G),[ (m,r) for m,r in R.items() if not isinstance(r,list)][:5])
    print('maps whose reachable ground touches the grid edge (>12 cells): before',sum(r[0][1]>12 for r in G.values()),'after',sum(r[1][1]>12 for r in G.values()))
    print('kept cells before/after',sum(r[0][0] for r in G.values()),sum(r[1][0] for r in G.values())); print(sorted(((r[1][1],m,r) for m,r in G.items() if r[1][1]>12),reverse=True)[:30])
