import walk,cut,numpy as np,sys,ob,struct
from PIL import Image,ImageDraw
def pic(m,k=4):
    b=walk.g2(m); cut.cut(b,2,(m,)); N=b.N; lo=N.min(0)-2; hi=N.max(0)+3; im=Image.new('RGB',(int((hi[0]-lo[0])*k),int((hi[1]-lo[1])*k)),(20,20,30)); d=ImageDraw.Draw(im)
    xy=lambda p:((p[0]-lo[0])*k,(p[1]-lo[1])*k); col={}
    for i in np.argsort(b.ok,kind='stable'):
        c=b.comp[i]; x,y=xy(N[i]); d.rectangle((x,y,x+k,y+k),fill=col.setdefault(c,tuple(int(v) for v in np.random.RandomState(c).randint(90,255,3))) if b.ok[i] else (70,70,70))
    for e in b.exits: x,y=xy(e[1:3]); d.rectangle((x,y,x+e[3]*k,y+e[4]*k),outline=(255,0,0),width=2)
    for r in ob.recs(2,m)[1]:
        if r[0]==0xc0: x,y=xy(struct.unpack_from('<2h',r[4],0x10)); d.ellipse((x-4,y-4,x+4,y+4),fill=(255,255,0))
        if r[0]==0xd8: x,y=xy(struct.unpack_from('<2h',r[4],0x22)); d.ellipse((x-3,y-3,x+3,y+3),fill=(0,255,255))
    return im
