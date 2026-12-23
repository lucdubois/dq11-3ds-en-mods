import struct,os,sys
H=os.path.dirname(os.path.abspath(__file__))
IDX={l.split()[2]:(int(l.split()[0],16),int(l.split()[1])) for l in open(H+'/list.txt')}
def raw(p):
    o,n=IDX[p]
    with open(H+'/rom.3ds','rb') as f: f.seek(o); return f.read(n)
def blz(s):
    a,add=struct.unpack_from('<II',s,len(s)-8); clen=a&0xffffff; hl=a>>24
    out=bytearray(s)+bytes(add); r=len(s)-hl; w=len(out); lo=len(s)-clen
    while r>lo:
        r-=1; f=out[r]
        for _ in range(8):
            if f&0x80:
                r-=2; b1=out[r+1]; b2=out[r]; n=(b1>>4)+3; d=(b2|(b1&15)<<8)+3
                for _ in range(n): w-=1; out[w]=out[w+d]
            else: r-=1; w-=1; out[w]=out[r]
            if r<=lo: break
            f=f<<1&0xff
    return bytes(out)
def pack(p):
    s=raw(p) if isinstance(p,str) else p
    if s[:4]==b'PACA': n=struct.unpack_from('<I',s,4)[0]; s=s[:0]+b'PACK'+s[4:8]+blz(s[8:])
    return s
def files(s):
    cnt,h=struct.unpack_from('<HH',s,12); r=[]
    for i in range(cnt):
        o=struct.unpack_from('<I',s,h+4*i)[0]; hl,_,sz=struct.unpack_from('<HHI',s,o); r.append((s[o+8:o+hl].split(b'\0')[0].decode(),s[o+hl:o+hl+sz]))
    return r
