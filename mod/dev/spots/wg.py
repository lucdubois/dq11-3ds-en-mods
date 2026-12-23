"""ground of the 2D world map: geo[y,x] per cell of 8 pixels, from the Geography blocks of its .chp"""
import pk,struct,re,numpy as np
def load(m):
    d=dict(pk.files(pk.pack(f'/2d/bg/{m}.pack')))[m+'.chp']; B=[x.start() for x in re.finditer(b'BlockInfo\0',d)]; G=[x.start() for x in re.finditer(b'Geography\0',d)]; o=np.full((620,760),255,'u1'); hi=0
    for b,g in zip(B,G):
        v=struct.unpack_from('<8H',d,b+0x20); x0,y0,x1,y1=v[4:8]; n=struct.unpack_from('<I',d,g-4)[0]; w=x1-x0+1; h=y1-y0+1
        assert n==w*h,(v,n); o[y0:y1+1,x0:x1+1]=np.frombuffer(d,'u1',n,g+0x20).reshape(h,w)
    return o
if __name__=='__main__':
    import collections,pickle
    from PIL import Image
    V=pickle.load(open('link.pkl','rb')); O={v:load('w001_001'+v) for v in 'abcd'}
    a=O['a']; print(collections.Counter(a.ravel().tolist())); print({v:int((O[v]!=a).sum()) for v in O})
    L=[x[1][:2] for x in V['w001_001a'][2][0].values()]; print('locators on',collections.Counter(int(a[y,x]) for x,y in L),collections.Counter(int(a[y,x+1]) for x,y in L))
    pal=np.random.RandomState(4).randint(60,255,(256,3)).astype('u1'); pal[8]=(20,40,110); pal[255]=0; im=pal[a]
    for x,y in L: im[y-1:y+2,x-1:x+2]=(255,0,0)
    Image.fromarray(im).resize((1520,1240),0).save('wg.png'); print({k:pal[k].tolist() for k in set(a.ravel().tolist())})
