import lv,struct,collections
def recs(mode,mp):
    """every section record that ends in a tag: (key, layer, stride guess) -> tag: (offset)"""
    d=lv.bx(mode,mp); L=lv.layers(d,mode); size=0x448 if mode==3 else 0x328; out=[]
    for lid,s in L:
        for k in range(0,size,4):
            if s+k+8>len(d): break
            c,o=struct.unpack_from('<II',d,s+k)
            a=s+k+4+o
            if not(0<c<3000 and o>=size-k-4 and a<len(d)): continue
            if lv.u(d,a-4)!=0x26262626: continue
            hi=lid|(0x80 if mode==2 else 0)
            # stride: first tag position repeated
            for st in range(8,0x200,4):
                if a+st*c>len(d): break
                if all(d[a+st*i+st-1]==hi and d[a+st*i+st-2]<16 for i in range(c)) and (a+st*c+4>len(d) or lv.u(d,a+st*c)==0x26262626):
                    for i in range(c): q=a+st*i; out.append((k,st,lid,struct.unpack_from('<I',d,q+st-4)[0]&0x7fffffff,d[q:q+st]))
                    break
    return d,out
if __name__=='__main__':
    import sys
    A=recs(3,sys.argv[1])[1]; B={}
    for r in recs(2,sys.argv[1])[1]: B[r[3]]=r
    n=0
    cnt=collections.Counter((r[0],r[1]) for r in A); print({(hex(a),hex(b)):c for (a,b),c in cnt.items()})
    seen=collections.Counter()
    for r in A:
        if r[3] in B:
            b=B[r[3]]; key=(r[0],b[0]); seen[key]+=1
            if seen[key]<=2:
                f=[round(x,2) if abs(x)<1e4 and (abs(x)>1e-3 or x==0) else '.' for x in struct.unpack('<%df'%(r[1]//4),r[4])]
                print(hex(r[0]),hex(r[1]),hex(b[0]),hex(b[1]),r[2],hex(r[3]),f,'|',struct.unpack('<%dh'%(b[1]//2),b[4]))
    print({(hex(a),hex(b)):c for (a,b),c in seen.items()})
