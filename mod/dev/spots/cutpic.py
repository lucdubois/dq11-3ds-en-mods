import walk,cut,numpy as np,sys,ob,struct
from PIL import Image,ImageDraw
def pic(m,mark=None,k=9):
    a=walk.g3(m); cut.cut(a,3,(m,)); N=a.N; lo=N.min(0)-2; hi=N.max(0)+2; W=int((hi[0]-lo[0])*k); H=int((hi[2]-lo[2])*k); im=Image.new('RGB',(W,H),(20,20,30)); d=ImageDraw.Draw(im)
    xy=lambda p:((p[0]-lo[0])*k,(p[2]-lo[2])*k)
    sz=np.bincount(a.comp); col={}
    for i in np.flatnonzero(a.free):
        x,y=xy(N[i]); c=a.comp[i]
        q=col.setdefault(c,tuple(int(v) for v in np.random.RandomState(c).randint(90,255,3))) if a.ok[i] else (70,70,70)
        d.rectangle((x-2,y-2,x+2,y+2),fill=q)
    for e in a.exits:
        if e[0]=='box':
            c,s=np.cos(e[2]),np.sin(e[2]); w,h,q=e[3]; P=[]
            for u,v in ((-1,-1),(1,-1),(1,1),(-1,1)):
                x,z=u*w/2,v*q/2; P.append(xy((e[1][0]+x*c+z*s,0,e[1][2]-x*s+z*c)))
            d.polygon(P,outline=(255,0,0),width=3)
        else: x,y=xy(e[1]); r=e[2]*k; d.ellipse((x-r,y-r,x+r,y+r),outline=(255,0,0),width=3)
    for r in ob.recs(3,m)[1]:
        if r[0]==0x1b8: x,y=xy(struct.unpack_from('<3f',r[4],0x10)); d.ellipse((x-5,y-5,x+5,y+5),fill=(255,255,0))
        if r[0]==0x1f0: x,y=xy(struct.unpack_from('<3f',r[4],0x20)); d.ellipse((x-3,y-3,x+3,y+3),fill=(0,255,255))
    if mark: x,y=xy(mark); d.ellipse((x-9,y-9,x+9,y+9),outline=(255,0,255),width=4)
    return im
if __name__=="__main__":
    ms=sys.argv[2:]; I=[pic(m) for m in ms]
    import cutpic2
    I=[y for m,i in zip(ms,I) for y in (i,cutpic2.pic(m))]
    for i in I: i.thumbnail((620,900))
    o=Image.new('RGB',(sum(i.width+10 for i in I),max(i.height for i in I))); x=0
    for i in I: o.paste(i,(x,0)); x+=i.width+10
    o.save(sys.argv[1]); print(o.size)
