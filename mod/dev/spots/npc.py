"""which offsets of the NPC records hold the position: compare with the span of the known anchors"""
import ob,struct,pickle,numpy as np,collections
from concurrent.futures import ProcessPoolExecutor
R=pickle.load(open('anch.pkl','rb'))
def one(m):
    A=[r for r in ob.recs(3,m)[1] if r[0]==0x1f0]; B={}
    for r in ob.recs(2,m)[1]:
        if r[0]==0xd8: B.setdefault(r[3],r)
    return [(m,r[1],r[4],B[r[3]][1],B[r[3]][4]) for r in A if r[3] in B]
if __name__=='__main__':
    ms=[m for m in R if len({x[3] for x in R[m]})>=5]
    with ProcessPoolExecutor(6) as ex: X=[x for l in ex.map(one,ms,chunksize=8) for x in l]
    print(len(X),collections.Counter((x[1],x[3]) for x in X)); pickle.dump(X,open('npc.pkl','wb'))
    box={}
    for m in ms:
        P=np.array([x[3] for x in R[m]]);Q=np.array([x[4] for x in R[m]]); box[m]=(P.min(0)-3,P.max(0)+3,Q.min(0)-6,Q.max(0)+6)
    for o in range(0,0x58,4):
        n=0
        for x in X:
            if o+12<=len(x[2]):
                p=np.array(struct.unpack_from('<3f',x[2],o)); b=box[x[0]]
                n+=bool(np.all((p>=b[0])&(p<=b[1]))) and np.abs(p).sum()>1e-2
        if n>len(X)*.3: print('3D',hex(o),n)
    for o in range(0,0x38,2):
        n=0;vals=set()
        for x in X:
            if o+4<=len(x[4]):
                p=np.array(struct.unpack_from('<2h',x[4],o)); b=box[x[0]]
                n+=bool(np.all((p>=b[2])&(p<=b[3]))); vals.add(tuple(p))
        if n>len(X)*.3: print('2D',hex(o),n,len(vals))
