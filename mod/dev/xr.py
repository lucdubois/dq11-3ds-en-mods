import re,struct,sys
c=open('data/code.bin','rb').read()
L=open('data/all.s').read().split('\n')
def fn(i):
    while i>0 and not re.search(r'(push|stmdb sp!,) \{.*lr\}',L[i]): i-=1
    return L[i][:8]
adr={}
for k,l in enumerate(L):
    g=re.search(r'(add|sub) \w+, pc, #(0x[0-9a-f]+|\d+)$',l)
    if g: adr.setdefault(0x100000+4*k+8+(1 if g.group(1)=='add' else -1)*int(g.group(2),0),[]).append((l[:8],fn(k)))
def xr(a):
    r=[]; j=c.find(struct.pack('<I',a))
    while j>=0: r.append((hex(j+0x100000),fn(j//4) if j<0x625000 else 'data')); j=c.find(struct.pack('<I',a),j+1)
    return r+adr.get(a,[])
if __name__=='__main__':
    for s in sys.argv[1:]:
        if s.startswith('0x'): print(s,xr(int(s,16))); continue
        j=c.find(s.encode())
        while j>=0:
            b=j
            while c[b-1]!=0 and b>j-60: b-=1
            for x in {b,j}: 
                q=xr(x+0x100000)
                if q: print(s,'|',c[b:c.find(b'\0',j)][:50],hex(x+0x100000),q[:6])
            if not xr(b+0x100000): print(s,'|',c[b:c.find(b'\0',j)][:50],hex(b+0x100000),'no refs')
            j=c.find(s.encode(),j+1)
