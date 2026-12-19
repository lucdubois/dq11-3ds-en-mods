# decompress a PACA/PACK at romfs offset with the game's own routine; split into files
import sys,struct,os
from emu import *
f=open(sys.argv[1],'rb'); f.seek(int(sys.argv[2],16)); s=f.read(int(sys.argv[3],16)); out=sys.argv[4]
if s[:4]==b'PACA':
    n=struct.unpack_from('<I',s,4)[0]; u=mk(); p=0x8000000; u.mem_write(p,s); call(u,0x502038,p+8,len(s)-8,n-8); s=b'PACK'+bytes(u.mem_read(p+4,n-4))
open(out,'wb').write(s); cnt,h=struct.unpack_from('<HH',s,12); print(s[:4],len(s),cnt)
for i in range(cnt):
    o=struct.unpack_from('<I',s,h+4*i)[0]; hl,_,sz=struct.unpack_from('<HHI',s,o); print(hex(o),s[o+8:o+hl].split(b'\0')[0].decode(),hex(sz))
