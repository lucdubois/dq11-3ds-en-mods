import nut,pk,collections
from concurrent.futures import ProcessPoolExecutor
def f(k):
    o=[]
    try: F=dict(pk.files(pk.pack(k)))
    except Exception: return k,'pack',o
    b=F.get('script.cnut')
    if not b or b'DisplayMode' not in b: return k,None,o
    try:
        for g in nut.walk(nut.load(b)):
            C=nut.calls(g)
            for i,c in enumerate(C):
                if c[0]=='SetDisplayMode': o.append((g.name,c[1],C[max(0,i-3):i+5]))
    except Exception as e: return k,repr(e),o
    return k,None,o
if __name__=='__main__':
    K=[k for k in pk.IDX if k.startswith('/script/') or '/script' in k]
    with ProcessPoolExecutor(6) as ex: R=list(ex.map(f,K,chunksize=16))
    print(len(K),collections.Counter(e for _,e,_ in R)); print(collections.Counter(str(x[1]) for _,_,o in R for x in o))
    for k,_,o in R:
        for n,a,c in o:
            if a and a[0] not in(0,1): print(k,n,a,[x for x in c])
