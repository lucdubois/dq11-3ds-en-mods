import ob,struct,sys
def shapes(mode,m):
    """trigger areas: (tag, layer, [(slot, count, bytes)])"""
    d,R=ob.recs(mode,m); key=0x188 if mode==3 else 0xa8
    out=[]
    for r in R:
        if r[0]!=key: continue
        b=r[4]; a=d.find(b)   # tag makes it unique
        s=[]
        for k in range(0,len(b)-8,4):
            c,o=struct.unpack_from('<II',b,k)
            if 0<c<64 and len(b)<=o+k+4<len(b)+0x8000 : s.append((k,c,a+k+4+o))
        out.append((r[3],r[2],s))
    return d,out
if __name__=='__main__':
    mode=int(sys.argv[1]); d,o=shapes(mode,sys.argv[2])
    pts=sorted({p for x in o for _,_,p in x[2]})
    for t,l,s in o[:int(sys.argv[3]) if len(sys.argv)>3 else 99]:
        print(l,hex(t),[(hex(k),c) for k,c,p in s])
        for k,c,p in s:
            n=next((q for q in pts if q>p),p+0x40); w=d[p:min(n,p+0x80)]
            if mode==3: print('   ',hex(k),c,hex(p),len(w),[round(x,2) if x==0 or 1e-3<abs(x)<1e4 else hex(struct.unpack('<I',struct.pack('<f',x))[0]) for x in struct.unpack('<%df'%(len(w)//4),w[:len(w)//4*4])])
            else: print('   ',hex(k),c,hex(p),len(w),struct.unpack('<%dh'%(len(w)//2),w))
