"""Rebuild everything the tools here need. Run from this folder:
     python3 -m venv venv && venv/bin/pip install capstone unicorn numpy
     venv/bin/python setup.py "../../<game>.3ds"     (or .cia)
   Makes data/code.bin (the game's code), data/all.s (disassembly), the test builds, and unpacks state/*.zst (about 310 MB each)."""
import sys,struct,re,subprocess,glob,os,capstone
rom=sys.argv[1]; os.makedirs('data',exist_ok=True); B=0x100000
f=open(rom,'rb'); game=0x4000
if rom.lower().endswith('.cia'):     # header, certificates, ticket, title data (each padded to 64), then the game
    h=struct.unpack('<IHHIIIIQ',f.read(0x20)); pad=lambda x:(x+63)&~63; game=pad(h[0])+pad(h[3])+pad(h[4])+pad(h[5])
f.seek(game+0x2c00+0x200); d=f.read(0x6c3000); open('data/code.bin','wb').write(d)
for out,opt in (('code',[]),('chk',[]),('inv',['--invert']),('stereo',['--stereo']),('profile',['--profile']),('reproj',['--reproj','--no-tilt','--no-fast-forward']),('cull',['--cull']),('cullp',['--cull','--profile']),('catch',['--stereo','--both','--catchup']),('cullcatchp',['--cull','--profile','--catchup']),('cullcatch',['--cull','--catchup']),('catchp',['--profile','--both','--catchup']),('tog',['--zr-toggle'])): subprocess.run([sys.executable,'../build.py','data/code.bin',f'data/{out}.ips']+opt,check=True,stdout=subprocess.DEVNULL)
c=bytearray(d); b=open('data/code.ips','rb').read(); i=5
while i<len(b)-3:
    a=int.from_bytes(b[i:i+3],'big'); n=int.from_bytes(b[i+3:i+5],'big'); c[a:a+n]=b[i+5:i+5+n]; i+=5+n
open('data/patched.bin','wb').write(c)
for z in glob.glob('state/*.zst'): subprocess.run(['zstd','-q','-d','-f',z,'-o',z[:-3]+'bin'],check=True)
md=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM)
with open('data/all.s','w') as o:
    for a in range(0,0x625000,4):
        w=struct.unpack_from('<I',d,a)[0]; i=next(md.disasm(d[a:a+4],a+B),None); t=f'{i.mnemonic} {i.op_str}' if i else '.word'; x=''
        m=re.search(r'\[pc, #(-?)(0x[0-9a-f]+|\d+)\]',t)
        if m:
            p=a+8+int(m.group(2),0)*(-1 if m.group(1) else 1)
            if 0<=p<len(d)-4: v=struct.unpack_from('<I',d,p)[0]; g=struct.unpack('<f',struct.pack('<I',v))[0]; x=f' ; ={v:#x}'+(f' {g:g}f' if 1e-6<abs(g)<1e7 else '')
        o.write(f'{a+B:08x} {w:08x} {t}{x}\n')
print('ready')
