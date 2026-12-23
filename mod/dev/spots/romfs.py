"""list romfs: python3 romfs.py <rom> > list   (offset size path)"""
import sys,struct
f=open(sys.argv[1],'rb')
f.seek(0x4000+0x1b0); ro,rs=struct.unpack('<II',f.read(8)); base=0x4000+ro*0x200
f.seek(base); h=f.read(0x60); assert h[:4]==b'IVFC',h[:16]
l3=base+0x1000
f.seek(l3); hd=struct.unpack('<10I',f.read(40))
_,dho,dhl,dmo,dml,fho,fhl,fmo,fml,fdo=hd
f.seek(l3+dmo); D=f.read(dml); f.seek(l3+fmo); F=f.read(fml)
def walk(d,p):
    par,sib,ch,fi,hh,nl=struct.unpack_from('<6I',D,d)
    n=D[d+24:d+24+nl].decode('utf-16le'); q=p+n+'/' if n else '/'
    x=fi
    while x!=0xffffffff:
        pr,s,o1,o2,z1,z2,hh,nl=struct.unpack_from('<8I',F,x)
        print(hex(l3+fdo+o1+(o2<<32)),z1,q+F[x+32:x+32+nl].decode('utf-16le')); x=s
    x=ch
    while x!=0xffffffff: walk(x,q); x=struct.unpack_from('<6I',D,x)[1]
sys.setrecursionlimit(10000); walk(0,'')
