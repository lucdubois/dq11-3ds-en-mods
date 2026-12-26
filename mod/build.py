#!/usr/bin/env python3
"""Builds code.ips for Dragon Quest XI (3DS, English-patched ROM): C-stick up/down camera tilt, elastic C-stick nudge in cutscenes, battles and
fixed-camera rooms, ZR = faster battles; optionally a battle camera and stereoscopic 3D for a real New 3DS.
Works on the game with v1 or v1.1 of the World Tree Translation: the patch is the same for both.
usage: build.py <game.3ds or game.cia (decrypted), or code.bin> <out.ips> [options] [NAME=value ...]      (needs clang)
  --no-tilt  --no-nudge  --no-fast-battles  --no-fast-forward     leave a feature out
  --zr-toggle                                                   ZR switches the speed-up on and off (one press each) instead of having to be held
  --orbit                                                       battle camera: C-stick turns around the enemies, circle pad zooms (see ORBIT)
  --invert                                                      tilt, nudge and battle camera up/down swapped
  --stereo  --both  --cull  --catchup  --profile                the 3D build and its options (see STEREO, CULL, CATCH, PROFILE below)
  --zl                                                          with the 3D build: while ZL is held, everything is drawn (far characters, both eyes)
  NAME=value                                                    any setting from the 'tunables' below, e.g. BATTLE_SPEED=3 CULL_DIST=18"""
import sys, re, struct, subprocess, tempfile, os
def _settings(g):
    """NAME=value on the command line replaces a setting that has just been defined (same type as its default)"""
    for a in sys.argv[3:]:
        n, eq, v = a.partition('=')
        if eq and not n.startswith('-') and n in g and isinstance(g[n], (int, float)): g[n] = type(g[n])(float(v))
def asm(src):
    """assemble position-independent ARMv6/VFPv2 code with clang, return .text bytes"""
    with tempfile.TemporaryDirectory() as t:
        s, o = os.path.join(t, 'a.s'), os.path.join(t, 'a.o')
        open(s, 'w').write('.syntax unified\n.arm\n.fpu vfpv2\n.text\n' + src)
        subprocess.run(['clang', '-target', 'armv6k-none-eabi', '-c', s, '-o', o], check=True)
        e = open(o, 'rb').read()
    sh, n, si = struct.unpack_from('<I', e, 32)[0], *struct.unpack_from('<HH', e, 48)
    S = [struct.unpack_from('<10I', e, sh + 40*i) for i in range(n)]
    name = lambda x: e[S[si][4]+x[0]:e.index(b'\0', S[si][4]+x[0])]
    t = next(x for x in S if name(x) == b'.text'); code = bytearray(e[t[4]:t[4]+t[5]])
    y = next(x for x in S if x[1] == 2); st = S[y[6]][4]            # symbol table: label -> offset
    asm.labels = {e[st+a:e.index(b'\0', st+a)].decode(): v for a, v in (struct.unpack_from('<II', e, y[4]+16*i) for i in range(y[5]//16))}
    for x in S:                         # 'bl' to a label in the same snippet: clang leaves it to the linker
        if name(x) == b'.rel.text':
            for i in range(x[5]//8):
                off, info = struct.unpack_from('<II', e, x[4]+8*i); q = y[4]+16*(info >> 8); val = struct.unpack_from('<I', e, q+4)[0]; shndx = struct.unpack_from('<H', e, q+14)[0]
                assert info & 0xff == 28 and S[shndx] == t, 'unexpected relocation'
                w = struct.unpack_from('<I', code, off)[0]; add = (w & 0xffffff) - (w >> 23 & 1) * 0x1000000
                struct.pack_into('<I', code, off, w & 0xff000000 | (add + (val - off) // 4) & 0xffffff)
    return bytes(code)
# ---- tunables (degrees; negative pitch = looking down) ----
LOOK_UP = 25.0                      # max tilt up, away from the game's own angle
LOOK_DOWN = 30.0                    # max tilt down
ABS_TOP, ABS_BOTTOM = 12.0, -75.0   # never tilt past these absolute angles
GROUND_GAP = 0.3                    # the free camera stays this far above the ground (game units; the hero is about 1.9 tall)
DEADZONE = 0.30                     # so plain left/right pushes don't tilt
SPEED = 0.45                        # fraction of the left/right turn speed
CS_AMOUNT = 0.15                    # cutscenes/battles: max nudge, as a fraction of the shot's field of view
CS_SPRING, CS_DAMP = 0.12, 0.55     # cutscenes/battles: pull per frame, share of speed kept per frame
ORBIT_SPEED = 100.0                 # battles: the C-stick turns the camera around the enemies this fast (degrees per second; the field camera does 100)
ORBIT_ZOOM = 0.4                    # battles: the circle pad up/down narrows/widens the view by up to this share, on a spring (0 = no zoom)
BATTLE_SPEED = 2                    # battles run this many times faster while ZR is held (whole number; 1 = off)
FF_SPEED = 2.0                      # outside battles (walking around, menus, cutscenes) the game runs this many times faster while ZR is held
DEPTH = 0.18                        # --stereo: how far the distance shifts at full 3D slider, in half screen widths (0.10 = 20 pixels)
SURFACE = 0.3                       # --stereo: what sits at the screen surface (where text is), as a fraction of the distance to what the camera looks at.
                                    # Nearer things pop out in front of the text; smaller = fewer do
NEAR = 0.9                          # --stereo: the screen surface is never further than this share of the distance to the nearest thing in the picture, so
                                    # nothing comes out in front of the text (1.0 = the nearest thing is exactly at the text; 2.0 = it may come out by DEPTH)
ALT_ON, ALT_OFF = 0x1c000, 0x17000  # --stereo: busy scenes (this many bytes of top-screen commands; on above, off again below) redraw only one eye
if '--both' in sys.argv: ALT_ON = ALT_OFF = 0x100000      # both eyes always (the command buffer is 1 MB, so never reached)
                                    # per frame, in turn, and reuse the other eye's last picture. 0x100000 = never
ALT_REF = 1.0                       # --stereo: the reused picture is slid sideways by how far a point straight ahead moved since it was drawn, this many
                                    # look-at distances away (1 = things at the hero's distance stay put when the camera circles; large = far background)
ALT_MIN = 3                         # --stereo: no slide below this many pixels: it would make text tremble in slow camera moves
ALT_MAX = 24.0                      # --stereo: no slide beyond this many pixels (a cut)
CUT_DIST = 4.0                      # --stereo: assumed look-at distance in cutscenes (their actors stand around 3.5)
_settings(globals())
# The game's code ends at 0x72403c. When the game has a 'romfs' folder on the SD card (another mod's files), Luma3DS puts its own
# file loader there (0x11c bytes), over whatever a code.ips wrote. So our block starts after it. It ends where the translation's code starts:
# 0x7243c0 in v1, 0x7242c0 in v1.1 (which ends at 0x724fd0, v1 at 0x724fbc). The small pieces and TOGGLE are there. 'input' goes after the
# catch-up code in the second copy of 0x5b0430 (see CATCH), 'elastic' in a second copy of 0x29059c: 0x21b52c-0x21b6f0, the same 452 bytes,
# reached only through the table entry 0x75be24; its first instruction now jumps to the first copy. (GROUND has the third copy.)
BASE, CAVE, CAVE_END, INPUT_AT, COPY_END, ELASTIC_AT, ELASTIC_END = 0x100000, 0x724180, 0x7242c0, 0x5b1ecc, 0x5b2000, 0x21b530, 0x21b6f0
inv = -1.0 if '--invert' in sys.argv else 1.0
F = lambda x: '.word 0x%08x' % struct.unpack('<I', struct.pack('<f', x))[0]
# camera object: +0x100 pitch, +0x108 target pitch, +0x10c (unused by game) = our tilt, +0x11c target yaw, +0x170 mode: 0 fixed pitch, 1/2 pitch follows a path
SRC = {
'input': f'''                       /* r5=camera, s17 = yaw speed*dt */
  ldr r0, p_pad
  ldr r0, [r0]
  cmp r0, #0
  beq in_done
  vldr s2, [r0, #0x28]
  vabs.f32 s3, s2
  vldr s4, c_dead
  vcmpe.f32 s3, s4
  vmrs apsr_nzcv, fpscr
  ble in_done
  vsub.f32 s3, s3, s4
  vcmpe.f32 s2, #0
  vmrs apsr_nzcv, fpscr
  vnegmi.f32 s3, s3
  vldr s4, c_speed
  vmul.f32 s3, s3, s4
  vldr s0, [r5, #0x10c]
  vmla.f32 s0, s3, s17
  ldrb r1, [r5, #0x170]        /* s1/s8 = highest/lowest pitch the game itself uses here */
  cmp r1, #0
  ldreq r1, p_base
  vldreq s1, [r1]
  vmoveq.f32 s8, s1
  vldrne s1, [r5, #0x17c]      /* path camera: pitch at either end of the path */
  vldrne s8, [r5, #0x190]
  vldr s4, c_180
  vldr s9, c_360
  vcmpe.f32 s1, s4
  vmrs apsr_nzcv, fpscr
  vsubgt.f32 s1, s1, s9
  vcmpe.f32 s8, s4
  vmrs apsr_nzcv, fpscr
  vsubgt.f32 s8, s8, s9
  vcmpe.f32 s1, s8
  vmrs apsr_nzcv, fpscr
  vmovmi.f32 s9, s1
  vmovmi.f32 s1, s8
  vmovmi.f32 s8, s9
  vldr s7, c_zero
  vldr s4, c_top
  vsub.f32 s5, s4, s1
  vldr s4, c_up
  vcmpe.f32 s5, s4
  vmrs apsr_nzcv, fpscr
  vmovgt.f32 s5, s4
  vcmpe.f32 s5, #0
  vmrs apsr_nzcv, fpscr
  vmovmi.f32 s5, s7
  vldr s4, c_bot
  vsub.f32 s6, s4, s8
  vldr s4, c_down
  vcmpe.f32 s6, s4
  vmrs apsr_nzcv, fpscr
  vmovmi.f32 s6, s4
  vcmpe.f32 s6, #0
  vmrs apsr_nzcv, fpscr
  vmovgt.f32 s6, s7
  vcmpe.f32 s0, s5
  vmrs apsr_nzcv, fpscr
  vmovgt.f32 s0, s5
  vcmpe.f32 s0, s6
  vmrs apsr_nzcv, fpscr
  vmovmi.f32 s0, s6
  vstr s0, [r5, #0x10c]
in_done:
  vldr s0, [r5, #0x11c]
  bx lr
p_pad: .word 0x7be370
p_base: .word 0x7a6070
c_dead: {F(DEADZONE)}
c_speed: {F(inv*SPEED/(1-DEADZONE))}
c_180: {F(180)}
c_360: {F(360)}
c_zero: {F(0)}
c_top: {F(ABS_TOP)}
c_up: {F(LOOK_UP)}
c_bot: {F(ABS_BOTTOM)}
c_down: {F(-LOOK_DOWN)}
''',
'recenter': '''                    /* L+R pressed: drop the tilt */
  mov r0, #0
  str r0, [r5, #0x10c]
  mov r0, sp
  bx lr
''',
'pitch': '''                       /* r0=&base pitch, r4=camera -> s0/r0 = base + tilt */
  vldr s0, [r0]
  vldr s1, [r4, #0x10c]
  vadd.f32 s0, s0, s1
  vmov r0, s0
  bx lr
''',
'rail': '''                        /* path camera (modes 1, 2): s1 = path pitch, s0 = current. r0, r1 must survive. */
  vldr s2, [r4, #0x10c]
  vsub.f32 s1, s1, s0
  vadd.f32 s1, s1, s2
  bx lr
''',
'setparam': '''                    /* new base pitch. Flags, r1, r3 must survive. */
  mrs ip, cpsr
  ldr r0, [sp, #0x24]
  sub r0, r0, #0x440000
  sub r0, r0, #0x2000
  cmp r0, #0x1000
  vldr s0, [r4, #0x108]
  vldrlo s1, [r4, #0x10c]
  vsublo.f32 s0, s0, s1
  movhs r0, #0
  strhs r0, [r4, #0x10c]
  vmov r0, s0
  msr cpsr_f, ip
  bx lr
''',
'save': '''                        /* state kept across battles etc: store angle without tilt */
  vldr s16, [r0, #0x100]
  vldr s17, [r0, #0x10c]
  vsub.f32 s16, s16, s17
  bx lr
'''}
# In-engine cutscenes, 3D battles and rooms with a fixed camera: turn the finished view a little towards the C-stick, on a spring. The animated
# camera itself is never changed: the manager copies it to +0xb0 anew every frame, just before this.
SRC['elastic'] = f'''              /* r4 = camera manager, r1 = r4+0xb0: pos, target, up, fov. r0 = fov */
  str r0, [r1, #0x24]
  ldr ip, e_state              /* x, y, speed x, speed y */
  ldr r2, e_app
  ldr r2, [r2]
  cmp r2, #0
  ldrne r2, [r2, #8]
  cmpne r2, #0
  beq e_off
  ldrb r3, [r2, #0x3c]         /* 0 = walking around, 1 = battle, 2 = cutscene */
  ldrb r2, [r4, #0x6d]         /* 0 = 3D mode */
  cmp r2, #0
  bne e_off
  cmp r3, #2
  bhi e_off
  ldrb r2, [r4, #0x6c]         /* active camera; 13 = free camera, which has real C-stick control */
  cmp r3, #0
  cmpeq r2, #13
  beq e_off
  ldr r2, e_pad
  ldr r2, [r2]
  cmp r2, #0
  beq e_off
  vldr s2, [r2, #0x24]
  vldr s3, [r2, #0x28]
  vabs.f32 s0, s2
  vabs.f32 s1, s3
  vmul.f32 s2, s2, s0          /* squared: fine control, ignores stick noise */
  vmul.f32 s3, s3, s1
  vldr s0, e_x
  vldr s1, e_y
  vmul.f32 s2, s2, s0
  vmul.f32 s3, s3, s1
  vldmia ip, {{s4-s7}}
  vldr s0, e_spring
  vldr s1, e_damp
  vsub.f32 s2, s2, s4
  vsub.f32 s3, s3, s5
  vmul.f32 s6, s6, s1
  vmul.f32 s7, s7, s1
  vmla.f32 s6, s2, s0
  vmla.f32 s7, s3, s0
  vadd.f32 s4, s4, s6
  vadd.f32 s5, s5, s7
  vstmia ip, {{s4-s7}}
  vmul.f32 s0, s4, s4
  vmla.f32 s0, s5, s5
  vldr s1, e_tiny
  vcmpe.f32 s0, s1
  vmrs apsr_nzcv, fpscr
  bxmi lr                      /* at rest: view untouched */
  vldr s0, [r1, #0x24]
  vmul.f32 s4, s4, s0
  vmul.f32 s5, s5, s0
  vldmia r1, {{s8-s15}}
  vldr s3, [r1, #0x20]
  vsub.f32 s11, s11, s8        /* d = target - pos */
  vsub.f32 s12, s12, s9
  vsub.f32 s13, s13, s10
  vmul.f32 s0, s12, s3         /* r = d x up */
  vmls.f32 s0, s13, s15
  vmul.f32 s1, s13, s14
  vmls.f32 s1, s11, s3
  vmul.f32 s2, s11, s15
  vmls.f32 s2, s12, s14
  vmul.f32 s6, s0, s0
  vmla.f32 s6, s1, s1
  vmla.f32 s6, s2, s2
  vldr s7, e_tiny
  vcmpe.f32 s6, s7
  vmrs apsr_nzcv, fpscr
  bxle lr                      /* looking straight along up: leave it */
  vsqrt.f32 s6, s6
  vmul.f32 s7, s11, s11
  vmla.f32 s7, s12, s12
  vmla.f32 s7, s13, s13
  vsqrt.f32 s7, s7
  vdiv.f32 s5, s5, s6
  vmul.f32 s4, s4, s7
  vdiv.f32 s4, s4, s6
  vmul.f32 s8, s1, s13         /* r x d */
  vmls.f32 s8, s2, s12
  vmul.f32 s9, s2, s11
  vmls.f32 s9, s0, s13
  vmul.f32 s10, s0, s12
  vmls.f32 s10, s1, s11
  add r2, r1, #0xc
  vldmia r2, {{s11-s13}}
  vmla.f32 s11, s0, s4
  vmla.f32 s12, s1, s4
  vmla.f32 s13, s2, s4
  vmla.f32 s11, s8, s5
  vmla.f32 s12, s9, s5
  vmla.f32 s13, s10, s5
  vstmia r2, {{s11-s13}}
  bx lr
e_off:
  mov r2, #0
  mov r3, #0
  stmia ip!, {{r2, r3}}
  stmia ip, {{r2, r3}}
  bx lr
e_state: .word 0x839fe0        /* spare end of the .bss page, after the translation's last buffer */
e_app: .word 0x7be300
e_pad: .word 0x7be370
e_x: {F(CS_AMOUNT)}
e_y: {F(inv*CS_AMOUNT)}
e_spring: {F(CS_SPRING)}
e_damp: {F(CS_DAMP)}
e_tiny: {F(1e-9)}
'''
HOOKS = [  # address, original word, target
    (0x2aee40, 0xe5810024, 'elastic'),
 (0x442208, 0xed950a47, 'input'), (0x442168, 0xe1a0000d, 'recenter'),
 (0x441b5c, 0xed900a00, 'pitch'), (0x441ba4, 0xe5900000, 'pitch'), (0x441cd4, 0xee700ac0, 'rail'),
 (0x441a58, 0xe5940108, 'setparam'), (0x442294, 0xed908a40, 'save')]
# Battles: while ZR is held, run the whole battle step (0x19e45c: pad, actors, animations, camera, messages) and the effects step several times
# per drawn frame. The step length stays 1/30 s, because over a hundred places have it built in. The step polls the pad itself, so a button that
# is held through several steps still counts as one press. The game itself never uses ZR.
# Code space: the main loop's inlined "create the frame manager on first use" (see STEREO), replaced by a call to the shared version.
FAST = (0x1023bc, 0x102474, f'''        /* r0 = game manager, s0 = 1/30 */
  push {{r3-r5, lr}}
  vpush {{d8}}
  mov r4, r0
  vmov.f32 s16, s0
  mov r5, #{BATTLE_SPEED}
f_step:
  mov r0, r4
  vmov.f32 s0, s16
  ldr ip, f_battle
  blx ip
  subs r5, r5, #1
  beq f_done
  ldr r0, f_pad
  ldr r0, [r0]
  cmp r0, #0
  ldrne r0, [r0, #0xc]         /* buttons held */
  tst r0, #0x20000             /* ZR */
  beq f_done
  ldrb r0, [r4, #0x1c]         /* a change of game mode is waiting: battle over */
  cmp r0, #0x13
  ldreq r0, [r4, #0x14]
  ldreq r0, [r0, #4]           /* mode 3 = battle */
  cmpeq r0, #3
  bne f_done
  ldr r0, [r4, #0xb8]          /* what the game does after each step */
  str r0, [r4, #0xbc]
  mov r0, #0
  str r0, [r4, #0xb8]
  add r0, sp, #8               /* the saved r3: scratch */
  ldr ip, f_effects
  blx ip
  ldr r0, [r0]
  ldr ip, f_effstep
  blx ip
  b f_step
f_done:
  vpop {{d8}}
  pop {{r3-r5, pc}}
f_battle: .word 0x19e45c
f_pad: .word 0x7be370
f_effects: .word 0x6f229c
f_effstep: .word 0x626bc8
''')
# ---- ORBIT (--orbit): battles, C-stick = turn the camera around the enemies, circle pad up/down = zoom on a spring ----
# In every shot of the enemies the game aims at their middle, or at the one being chosen, and looks towards -z (the party stands at +z).
# So the finished view (after 'elastic', whose nudge is dropped in these shots) is swung around the point the shot looks at. The game's own camera is never changed. Shots of the party
# (victory, some attacks) stay as they are, and get the stick in their menus: the swing is eased in and out over 16 steps when the direction changes, at once when it is a cut.
# The game turns the circle pad into d-pad presses (0x5f9828); while it zooms, 'opad' leaves that out. The d-pad is not affected.
# RAM: 0x839ffc turn, 0x839ffe height (1/65536 of a full turn); 0x839fd7 how much of it is applied (0-16) * 8 + pad reads left without the circle pad;
# 0x839ff2 zoom (0x4000 = all of it), 0x839fd6 its speed (1/256 per step).
# Code space: five inlined "create the pad object / the app object on first use", each replaced by a call to the shared version (0x6f245c, 0x6f1eec).
ORBIT = {  # name: (start, end of free space, code)
'opad': (0x5f98e8, 0x5f9a20, """       /* the game goes on with r0 = r4 - 4 = pad object, r6 = C-stick x, r7, r8 = circle pad y, x */
  add r0, sp, #0x18
  bl 0x6f245c
  ldr r0, [r0]
  ldr r6, [r0, #0x24]
  ldr r1, n_used
  ldrb r2, [r1]
  tst r2, #7
  subne r2, r2, #1
  strbne r2, [r1]
  movne r7, #0                 /* the camera has the circle pad */
  movne r8, #0
  ldreq r7, [r0, #0x20]
  ldreq r8, [r0, #0x1c]
  b 0x5f9a2c
n_used: .word 0x839fd7
osin:                          /* r0 = angle, 0x10000 = full turn (low 16 bits count) -> s0 = sine. Uses r0, s1-s3 */
  sxth r0, r0
  cmp r0, #0x4000
  rsbgt r0, r0, #0x8000
  cmn r0, #0x4000
  addlt r0, r0, #0x8000
  rsblt r0, r0, #0
  vmov s0, r0
  vcvt.f32.s32 s0, s0
  vldr s1, n_unit
  vmul.f32 s0, s0, s1
  vmul.f32 s1, s0, s0
  vldr s2, n_7
  vldr s3, n_5
  vmla.f32 s3, s2, s1
  vldr s2, n_3
  vmla.f32 s2, s3, s1
  vmul.f32 s2, s2, s1
  vmla.f32 s0, s0, s2
  bx lr
turnmax:                       /* part of 'turn': not into the ground (or lower than the shot itself), not over the top */
  vdiv.f32 s0, s2, s3
  vldr s14, n_top
  vcmpe.f32 s0, s14
  vmrs apsr_nzcv, fpscr
  bgt n_over
  vcmpe.f32 s7, #0
  vmrs apsr_nzcv, fpscr
  bmi n_over
  vldr s14, n_low
  vmul.f32 s14, s14, s3
  vcmpe.f32 s9, s14
  vmrs apsr_nzcv, fpscr
  vmovmi.f32 s14, s9
  vcmpe.f32 s2, s14
  vmrs apsr_nzcv, fpscr
  bpl TURNGO
  vmov.f32 s2, s14
  vmul.f32 s0, s3, s3
  vmls.f32 s0, s2, s2
  vsqrt.f32 s7, s0
  mvn r10, #0
  b TURNGO
n_over:
  vmul.f32 s2, s3, s14
  vldr s0, n_side
  vmul.f32 s7, s3, s0
  mov r10, #1
  b TURNGO
n_top: .float 0.9659258        /* 75 degrees */
n_side: .float 0.2588190
n_low: .float 0.04
n_unit: .float 9.58737992e-5
n_3: .float -0.16666667
n_5: .float 0.0083333333
n_7: .float -0.00019176        /* so that a quarter turn gives exactly 1 */
"""),
'orbit': (0x220750, 0x220894, f"""     /* r4 = camera manager; the view is at +0xb0: position, target, up. Only r5 may change (and r0-r3, ip, s0-s15) */
  add r0, sp, #8               /* the game's own code goes on here */
  bl 0x6f245c
  b 0x22089c
orbit:
  push {{r4, r6-r9, lr}}
  ldr r5, o_state
  ldr r0, o_app
  ldr r0, [r0]
  cmp r0, #0
  ldrne r0, [r0, #8]
  cmpne r0, #0
  beq o_off
  ldrb r1, [r0, #0x3c]         /* 1 = battle */
  ldrb r2, [r4, #0x6d]         /* 0 = 3D mode */
  cmp r1, #1
  cmpeq r2, #0
  bne o_off
  ldrb r1, [r4, #0x6c]
  add r1, r4, r1, lsl #2
  ldr r6, [r1, #0xc]           /* the active camera */
  ldrsh r7, [r5, #2]           /* height before this step */
  ldrb r9, [r5, #-0x25]
  mov r9, r9, lsr #3
  vldr s0, [r6, #0x70]
  vldr s1, [r6, #0x7c]
  vcmpe.f32 s1, s0
  vmrs apsr_nzcv, fpscr
  mov r8, #0
  bpl o_party
  mov r8, #16                  /* a shot of the enemies */
  ldr r0, o_pad
  ldr r0, [r0]
  vldr s0, [r0, #0x24]         /* C-stick. (There is a pad: the game has just read it) */
  vldr s1, [r0, #0x28]
  vldr s4, o_dead
  vabs.f32 s2, s0
  vabs.f32 s3, s1
  vcmpe.f32 s2, s4
  vmrs apsr_nzcv, fpscr
  vsubmi.f32 s0, s0, s0
  vcmpe.f32 s3, s4
  vmrs apsr_nzcv, fpscr
  vsubmi.f32 s1, s1, s1
  vldr s2, o_speedx
  vldr s3, o_speedy
  vmul.f32 s0, s0, s2
  vmul.f32 s1, s1, s3
  vcvt.s32.f32 s0, s0
  vcvt.s32.f32 s1, s1
  vmov r0, s0
  vmov r1, s1
  ldrh r2, [r5]
  add r2, r2, r0
  strh r2, [r5]
  add r1, r7, r1
  cmp r1, #0x3500              /* 75 degrees up, 45 down; 'turn' also keeps every shot between the ground and 75 degrees */
  movgt r1, #0x3500
  cmn r1, #0x2000
  mvnlt r1, #0x1fc0
  strh r1, [r5, #2]
o_party:
  cmp r9, r8
  addlt r9, r9, #1
  subgt r9, r9, #1
  b ORBIT2
o_off:
  mov r0, #0
  str r0, [r5]
  strh r0, [r5, #-0x26]
  strh r0, [r5, #-0xa]
  ldr r5, [r4, #0x64]          /* the instruction the hook replaced */
  pop {{r4, r6-r9, pc}}
o_state: .word 0x839ffc
o_app: .word 0x7be300
o_pad: .word 0x7be370
o_speedx: {F(-ORBIT_SPEED*65536/360/30)}
o_dead: .float 0.2
o_speedy: {F(-inv*0.6*ORBIT_SPEED*65536/360/30)}
"""),
'orbit2': (0x4d8c14, 0x4d8d5c, """      /* r4-r7 as in 'orbit', r8 = how much of the turn this shot wants (0 or 16), r9 = how much it has now */
  add r0, sp, #8               /* the game's own code goes on here */
  bl 0x6f1eec
  ldr r0, [r0]
  b 0x4d8d5c
orbit2:
  cmp r8, #0
  addne r1, r6, #0x74          /* the C-stick turns: without the nudge */
  ldmne r1, {r0-r2}
  addne r3, r4, #0xbc
  stmne r3, {r0-r2}
o_again:
  ldr r0, [r5]
  cmp r0, #0
  moveq r9, r8                 /* not turned: the view is not touched */
  cmpne r9, #0
  beq o_end
  vldr s15, [r6, #0x70]        /* attacks are seen from high up and far back, over the party's shoulders: turn around the middle of the fight, so that */
  vldr s0, [r6, #0x6c]         /* both sides stay in the picture. Told apart by height x distance: 57 in attacks, 8 to 24 in menus (low or near). */
  vmul.f32 s15, s15, s0        /* The camera glides from one to the other, so does this */
  vldr s0, o_back
  vsub.f32 s15, s15, s0
  vldr s0, o_share
  vmul.f32 s15, s15, s0
  vldr s0, o_zero
  vcmpe.f32 s15, s0
  vmrs apsr_nzcv, fpscr
  vmovmi.f32 s15, s0
  vldr s0, o_mid
  vcmpe.f32 s15, s0
  vmrs apsr_nzcv, fpscr
  vmovgt.f32 s15, s0
  bl TURN
  cmp r9, r8
  beq o_put
  add r1, r4, #0xd8            /* on the way: was this a cut? (the view of the step before) */
  vldmia r1, {s0-s2}
  vsub.f32 s0, s0, s8
  vsub.f32 s1, s1, s9
  vsub.f32 s2, s2, s10
  vmul.f32 s0, s0, s0
  vmla.f32 s0, s1, s1
  vmla.f32 s0, s2, s2
  vldr s1, o_cut
  vcmpe.f32 s0, s1
  vmrs apsr_nzcv, fpscr
  movgt r9, r8                 /* yes: all of it or nothing, now */
  bgt o_again
o_put:
  ldrsh r1, [r5, #2]           /* against the ground or the top: no further */
  cmp r0, #0
  beq o_view
  blt o_low
  cmp r1, r7
  strhgt r7, [r5, #2]
  b o_view
o_low:
  cmp r1, r7
  strhlt r7, [r5, #2]
o_view:
  add r1, r4, #0xb0
  vstmia r1, {s8-s14}
  vstr s15, [r4, #0xd0]
o_end:
  b ZOOM
o_back: .float 35.0
o_share: .float 0.115          /* o_mid / 20 */
o_mid: .float 2.3
o_zero: .float 0.0
o_cut: .float 9.0              /* 3 units in a step, squared */
"""),
'zoom': (0x2b2a14, 0x2b2b58, f"""       /* the end of 'orbit': r8 = 16 in a shot of the enemies, else 0; r9 = how much of our changes to apply (0-16) */
  add r0, sp, #4               /* the game's own code goes on here */
  bl 0x6f1eec
  ldr r0, [r0]
  b 0x2b2b58
zoom:
  mov r3, #0
  cmp r8, #0
  beq z_spring
  ldr r0, z_pad
  ldr r0, [r0]
  vldr s0, [r0, #0x20]         /* circle pad, up = closer */
  vabs.f32 s1, s0
  vmul.f32 s0, s0, s1
  vldr s1, z_one
  vmul.f32 s0, s0, s1
  vcvt.s32.f32 s0, s0
  vmov r3, s0
z_spring:                      /* speed = 9/16 speed + 1/8 of the way to go; about the spring of the nudge */
  ldrsh r2, [r5, #-0xa]
  ldrsb r1, [r5, #-0x26]
  sub r3, r3, r2
  mov r0, r1, lsl #6
  add r0, r0, r0, lsl #3
  add r0, r0, r3, lsl #1
  mov ip, r0, asr #31
  add r0, r0, ip, lsr #28      /* rounded towards 0, so that it comes to rest */
  mov r0, r0, asr #4
  add r2, r2, r0
  strh r2, [r5, #-0xa]
  add r0, r0, ip, lsr #26
  mov r0, r0, asr #6
  strb r0, [r5, #-0x26]
  mul r0, r2, r9
  vmov s0, r0
  vcvt.f32.s32 s0, s0
  vldr s1, z_amount
  vldr s2, [r4, #0xd4]         /* the angle of view */
  vmul.f32 s0, s0, s1
  vmla.f32 s2, s2, s0
  vstr s2, [r4, #0xd4]
  mov r0, r9, lsl #3
  cmp r8, #0
  orrne r0, r0, #4             /* menus don't get the circle pad (the pad is read twice per step) */
  strb r0, [r5, #-0x25]
  ldr r5, [r4, #0x64]          /* the instruction the hook replaced */
  pop {{r4, r6-r9, pc}}
z_pad: .word 0x7be370
z_one: .float 16384.0
z_amount: {F(-ORBIT_ZOOM/262144)}
"""),
'turn': (0x4a8cc0, 0x4a8e04, """        /* r5 -> angles, r9 = how much of them, s15 = how far in front of the shot's target to turn -> s8-s10 position, s11-s13 target, s14, s15 up x, z; r0 = -1 too low, 1 too high, else 0 */
  add r0, sp, #4               /* the game's own code goes on here */
  bl 0x6f1eec
  ldr r0, [r0]
  b 0x4a8e04
turn:
  push {r7, r8, r10, lr}
  mov r10, #0
  ldrsh r0, [r5]
  mul r7, r0, r9
  asr r0, r7, #4
  bl OSIN
  vmov.f32 s4, s0              /* sine, cosine of the turn */
  asr r0, r7, #4
  add r0, r0, #0x4000
  bl OSIN
  vmov.f32 s5, s0
  ldrsh r0, [r5, #2]
  mul r7, r0, r9
  asr r0, r7, #4
  bl OSIN
  vmov.f32 s6, s0              /* sine, cosine of the height */
  asr r0, r7, #4
  add r0, r0, #0x4000
  bl OSIN
  add r1, r6, #0x68
  vldmia r1, {s8-s13}          /* the shot: position, target */
  vadd.f32 s13, s13, s15       /* the point to turn around */
  vsub.f32 s8, s8, s11         /* the camera as seen from the target */
  vsub.f32 s9, s9, s12
  vsub.f32 s10, s10, s13
  vldr s7, t_tiny
  vmul.f32 s1, s8, s8
  vmla.f32 s1, s10, s10
  vmla.f32 s1, s7, s7
  vmov.f32 s3, s1
  vmla.f32 s3, s9, s9
  vsqrt.f32 s1, s1             /* distance along the ground */
  vsqrt.f32 s3, s3             /* distance */
  vmov.f32 s2, s9
  vmov.f32 s7, s1
  cmp r7, #0
  beq t_go
  vmul.f32 s2, s9, s0          /* new height, new distance along the ground */
  vmla.f32 s2, s1, s6
  vmul.f32 s7, s1, s0
  vmls.f32 s7, s9, s6
  b TURNMAX
t_go:
  vdiv.f32 s7, s7, s1
  vmul.f32 s8, s8, s7
  vmul.f32 s10, s10, s7
  vmul.f32 s0, s8, s5
  vmla.f32 s0, s10, s4
  vmul.f32 s1, s10, s5
  vmls.f32 s1, s8, s4
  vadd.f32 s8, s11, s0
  vadd.f32 s9, s12, s2
  vadd.f32 s10, s13, s1
  add r1, r4, #0xbc            /* the view's own target may be off the shot's (C-stick nudge): turns along. So does 'up' */
  vldmia r1, {s0-s3}
  vldr s7, [r4, #0xd0]
  vsub.f32 s0, s0, s11
  vsub.f32 s2, s2, s13
  vmov.f32 s12, s1
  vmla.f32 s11, s0, s5
  vmla.f32 s11, s2, s4
  vmla.f32 s13, s2, s5
  vmls.f32 s13, s0, s4
  vmul.f32 s14, s3, s5
  vmla.f32 s14, s7, s4
  vmul.f32 s15, s7, s5
  vmls.f32 s15, s3, s4
  mov r0, r10
  pop {r7, r8, r10, pc}
t_tiny: .float 1e-4
"""),
}
ORBIT_HOOK = (0x2aee44, 0xe5945064)      # ldr r5, [r4, #0x64], right after the one 'elastic' takes
# ---- STEREO (experimental) ----
# The engine keeps a third, never used, top-screen-sized buffer per frame (frame manager +4 + 12*buffer + 8), and its SDK swap code still has the
# stereo mode. A frame's GPU work is an array of jobs (0x1c bytes each) that only starts running once complete. Right after the job that copies the
# finished picture to the left buffer, 'queue' appends all jobs so far once more: same clear, same menus, but the 3D scene's command lists are
# copied 512 KB further on in the same 1 MB buffer with the projection matrix (c86-c89) moved to the right eye, and the picture goes to the right
# buffer. The left picture is exactly the normal 2D one. Slider at 0: nothing extra is drawn.
# Code space: inlined copies of "create the frame manager on first use", each replaced by a call to the shared version at 0x1052c8.
STEREO = {  # name: (start, end of free space, code)
'queue': (0x57a374, 0x57a50c, """     /* r0 = frame manager, r1 = job list, r2 = 1, r3 = 1 */
  push {r3-r11, lr}
  vpush {d8}
  mov r5, r0
  mov r4, r1
  ldr ip, q_copy
  blx ip                       /* the game's own copy to the left buffer */
  ldr r7, q_flags
  ldrb r0, [r5, #0x1c]         /* buffer being built */
  add r7, r7, r0               /* r7 -> "right picture is valid" flag of that buffer */
  mov r0, #0
  strb r0, [r7]
  ldr ip, q_depth
  blx ip                       /* s16, s17 = matrix changes; r0 = 0: no 3D */
  cmp r0, #0
  beq q_done
  ldr r6, [r4, #0x20]          /* jobs so far */
  sub r0, r6, #1
  cmp r0, #80
  bhs q_done
  ldr r0, [r4, #8]
  cmp r0, #0x100000
  bne q_done
  ldr r0, [r4, #0xc]           /* leave the bottom screen's commands room before the copies */
  cmp r0, #0x70000
  bhs q_done
  ldr r0, [r4, #0x34]          /* a jump still waiting for its size */
  cmp r0, #0
  bne q_done
  ldr ip, q_plain
  blx ip
  ldr ip, q_alt
  blx ip                       /* busy scene: one eye only, all done there */
  cmp r0, #0
  bne q_done
  ldr r8, [r4, #0x18]
  rsb r0, r6, r6, lsl #3
  add r9, r8, r0, lsl #2
  mov r10, #0
  mov r11, r6
q_loop:
  ldmia r8!, {r0-r2}
  stmia r9!, {r0-r2}
  ldmia r8!, {r0-r3}
  stmia r9!, {r0-r3}
  ldrb ip, [r9, #-0x1c]        /* job type */
  cmp ip, #3
  beq q_xfer
  cmp ip, #1
  bne q_next
  ldr r0, [r9, #-0x18]
  ldr r1, [r4, #4]             /* its end: start of the next list, or everything written so far */
  sub ip, r0, r1
  cmp ip, #0x80000             /* a list kept elsewhere: use it as it is */
  bhs q_next
  ldr r2, [r4, #0x14]
  add r1, r1, r2
  mov r2, r8
  mov r3, r11
q_end:
  subs r3, r3, #1
  beq q_have
  ldrb ip, [r2], #0x1c
  cmp ip, #1
  bne q_end
  ldr r1, [r2, #-0x18]
q_have:
  add r2, r0, #0x80000
  str r2, [r9, #-0x18]
  mov r2, #0x80000
  ldr ip, q_eye
  blx ip
  add r10, r10, r0
  b q_next
q_xfer:
  ldrb r0, [r5, #0x1c]
  add r0, r0, r0, lsl #1
  add r0, r5, r0, lsl #2
  ldr r1, [r0, #4]
  ldr r2, [r9, #-0x14]
  cmp r1, r2
  ldreq r1, [r0, #0xc]
  streq r1, [r9, #-0x14]       /* left buffer -> right buffer */
q_next:
  subs r11, r11, #1
  bne q_loop
  cmp r10, #0
  beq q_done                   /* no 3D scene: drop the copies, both eyes get the left picture */
  ldr ip, q_near
  blx ip                       /* adds one job at r9 */
  ldr r0, [r4, #0x20]
  add r0, r0, r6
  add r0, r0, #1
  str r0, [r4, #0x20]
  mov r0, #1
  strb r0, [r7]
q_done:
  vpop {d8}
  pop {r3-r11, pc}
q_copy: .word 0x563244
q_depth: .word DEPTH_AT
q_eye: .word 0x577bdc
q_plain: .word 0x2bcf04
q_near: .word 0x23f680
q_alt: .word Q_ALT
q_flags: .word 0x839ff0        /* spare end of the .bss page */
"""),
'eye': (0x577bdc, 0x577d7c, """       /* right eye: copy the list r0..r1 to +r2 (0x80000, or 0: change it where it is). Returns matrices changed. */
  push {r4-r8, lr}
  mov r8, r2
  add r2, r0, r8
  mov r3, r0
y_copy:
  cmp r8, #0                   /* in place: nothing to copy */
  cmpne r3, r1
  ldmialo r3!, {r4-r7}
  stmialo r2!, {r4-r7}
  blo y_copy
  add r2, r0, r8
  add r3, r1, r8
  mov r0, #0
y_walk:
  cmp r2, r3
  bhs y_done
  ldr r5, [r2, #4]             /* command header: register, mask, extra words */
  uxth r6, r5
  lsl r7, r5, #4
  lsr r7, r7, #24
  cmp r6, #0x238
  bne y_mat
  cmp r7, #3
  blo y_next
  ldr r4, [r2, #0x10]          /* where model data returns to: physical address / 8 */
  add r4, r4, r8, lsr #3
  lsl r5, r4, #3
  add r5, r5, #0x10000000
  sub r5, r3, r5
  cmp r5, #0x80000
  strls r4, [r2, #0x10]
  b y_next
y_mat:
  cmp r6, #0x2c0               /* shader constants c85.. or c86.. as floats (stored w, z, y, x) */
  bne y_next
  ldr r4, [r2]
  subs r4, r4, #0x80000000
  beq y_menu
  rsb r4, r4, #0x56
  cmp r4, #1
  bhi y_next
  ldrh r5, [r2, #0xc]
  sub r5, r5, #0x2c0
  cmp r5, #1
  bne y_next
  add r4, r2, r4, lsl #4
  ldr r5, [r4, #0x40]          /* c89.z = -1: a perspective projection */
  add r5, r5, #0x40000000
  cmn r5, #0x800000
  bne y_next
  vldr s0, [r4, #0x1c]         /* c87 = left/right on screen (the screen is mounted sideways) */
  vldr s1, [r4, #0x20]
  vadd.f32 s0, s0, s17
  vadd.f32 s1, s1, s16
  vstr s0, [r4, #0x1c]
  vstr s1, [r4, #0x20]
  add r0, r0, #1
y_next:
  add r7, r7, #3
  lsl r7, r7, #2
  add r7, r7, #3
  bic r7, r7, #7
  add r2, r2, r7
  b y_walk
y_menu:                        /* top-screen menu projection, c1 = left/right (stored x, y, z, w): x becomes x + z + 1. */
EYE_DRY
  ldr r4, [r2, #0x1c]          /* Menus are at z = -1, so only icons that were given a depth move */
  ldr r5, y_scale
  cmp r4, r5
  streq r4, [r2, #0x24]
  streq r4, [r2, #0x28]
  b y_next
y_done:
  pop {r4-r8, pc}
y_scale: .word 0xbba3d70a      /* -2/400 */
"""),
# Busy scenes: both eyes cost twice the geometry and the frame rate drops. There, draw one eye per frame, left and right in turn, and fill the
# other eye's buffer with a GPU copy of its picture from the frame before (the other buffer set), slid sideways by whole pixels to follow the
# camera: a picture row in memory is one screen column, so sliding is an address offset. State at 0x839fc8: reference point (3 floats),
# +0xc eye drawn last, +0xd mode.
'alt': (0x7208b8, 0x720cd8, f"""        /* r4 = job list, r5 = frame manager, r6 = jobs so far, r7 -> this buffer's flag, s16, s17 -> r0 = 0: draw both eyes */
  push {{r8-r11, lr}}
  ldr r8, a_state
  ldr r0, a_app
  ldr r0, [r0]
  ldr r0, [r0, #8]
  ldr r0, [r0, #0x74]          /* camera manager ('depth' has checked it is there) */
  add r1, r0, #0x100           /* view matrix, rows */
  vldmia r8, {{s0-s2}}           /* the point that was straight ahead in the last frame */
  vldmia r1, {{s4-s7}}
  vmla.f32 s7, s4, s0
  vmla.f32 s7, s5, s1
  vmla.f32 s7, s6, s2          /* now this far to the right */
  add r1, r1, #0x20
  vldmia r1, {{s8-s11}}
  vmla.f32 s11, s8, s0
  vmla.f32 s11, s9, s1
  vmla.f32 s11, s10, s2        /* and minus this far ahead */
  mov r10, #0
  vcmpe.f32 s11, #0
  vmrs apsr_nzcv, fpscr
  bge a_point
  vldr s3, [r0, #0x160]        /* projection: sideways scale */
  vmul.f32 s7, s7, s3
  vldr s3, a_half
  vmul.f32 s7, s7, s3
  vdiv.f32 s7, s7, s11         /* pixels it moved to the right */
  vabs.f32 s3, s7
  vldr s4, a_max
  vcmpe.f32 s3, s4
  vmrs apsr_nzcv, fpscr
  bgt a_point                  /* a cut */
  vcvt.s32.f32 s7, s7
  vmov r10, s7
a_point:
  add r1, r0, #0xb0            /* position, look-at point */
  vldmia r1, {{s0-s5}}
  vsub.f32 s3, s3, s0
  vsub.f32 s4, s4, s1
  vsub.f32 s5, s5, s2
  vmul.f32 s7, s3, s3
  vmla.f32 s7, s4, s4
  vmla.f32 s7, s5, s5
  vldr s6, a_ref
  vldr s8, a_near2
  vcmpe.f32 s7, s8
  vmrs apsr_nzcv, fpscr
  bge a_far
  vsqrt.f32 s7, s7             /* cutscenes: the look-at point is only a direction, as in 'depth' */
  vldr s8, a_cut
  vdiv.f32 s6, s8, s7
a_far:
  vmla.f32 s0, s3, s6
  vmla.f32 s1, s4, s6
  vmla.f32 s2, s5, s6
  vstmia r8, {{s0-s2}}
  cmn r10, #{int(ALT_MAX)+1}                /* belt and braces for odd numbers */
  movlt r10, #0
  cmp r10, #{int(ALT_MAX)+1}
  movgt r10, #0
  add r0, r10, #{ALT_MIN-1}
  cmp r0, #{2*ALT_MIN-2}
  movls r10, #0                /* too small to bother */
PROFILE_ZL
  ldrb r1, [r8, #0xd]          /* busy? */
  ldr r0, [r4, #0xc]
  cmp r1, #0
  ldreq r2, a_on
  ldrne r2, a_off
  cmp r0, r2
  movhs r1, #1
  movlo r1, #0
  strb r1, [r8, #0xd]
  blo a_full
  ldrb r0, [r5, #0x1c]
  sub r2, r7, r0
  eor r1, r0, #1
  ldrb r2, [r2, r1]            /* the frame before must have both pictures */
  cmp r2, #1
  bne a_full
  add r0, r0, r0, lsl #1
  add r0, r5, r0, lsl #2
  add r2, r0, #4               /* r2 -> this set: left, bottom, right */
  add r1, r1, r1, lsl #1
  add r1, r5, r1, lsl #2
  add r3, r1, #4               /* r3 -> the other set */
  ldr r9, [r4, #0x18]
  rsb r0, r6, r6, lsl #3
  add r9, r9, r0, lsl #2       /* r9 -> next free job */
  ldrb r0, [r9, #-0x1c]        /* the last job must be the copy to the left buffer */
  cmp r0, #3
  ldreq r0, [r9, #-0x14]
  ldreq r1, [r2]
  cmpeq r0, r1
  bne a_full
  ldrb r11, [r8, #0xc]
  eor r11, r11, #1
  strb r11, [r8, #0xc]
  cmp r11, #0
  beq a_reuse                  /* left eye: the frame as it is */
  push {{r2, r3, r9}}
  ldr r8, [r4, #0x18]
  mov r9, r6
  mov r11, #0
a_loop:                        /* right eye: change the lists where they are */
  ldrb ip, [r8]
  cmp ip, #1
  bne a_next
  ldr r0, [r8, #4]
  ldr r1, [r4, #4]
  sub ip, r0, r1
  cmp ip, #0x80000
  bhs a_next
  ldr r2, [r4, #0x14]
  add r1, r1, r2
  add r2, r8, #0x1c
  mov r3, r9
a_end:
  subs r3, r3, #1
  beq a_have
  ldrb ip, [r2], #0x1c
  cmp ip, #1
  bne a_end
  ldr r1, [r2, #-0x18]
a_have:
  mov r2, #0
  ldr ip, a_eye
  blx ip
  add r11, r11, r0
a_next:
  add r8, r8, #0x1c
  subs r9, r9, #1
  bne a_loop
  cmp r11, #0
  pop {{r2, r3, r9}}
  beq a_full                   /* no 3D scene */
  ldr r0, [r2, #8]
  str r0, [r9, #-0x14]         /* picture to the right buffer */
  mov r11, #0                  /* the eye to reuse: 0 = left, 8 = right */
  b a_job
a_reuse:
  mov r11, #8
a_job:
  ldr r1, [r3, r11]            /* from: that eye in the frame before */
  ldr r2, [r2, r11]
  ldr r0, a_row
  cmp r10, #0
  mlage r2, r10, r0, r2        /* slide right: later rows of the target */
  rsblt r10, r10, #0
  mlalt r1, r10, r0, r1        /* slide left: later rows of the source */
  rsb r3, r10, #400
  mul r3, r0, r3
  mov r0, #4                   /* texture copy */
  stmia r9!, {{r0-r3}}
  mov r0, #0x10000             /* no gaps */
  mov r1, r0
  mov r2, #0
  stmia r9!, {{r0-r2}}
  ldr ip, a_near
  blx ip                       /* adds the depth sample job */
  add r0, r6, #2
  str r0, [r4, #0x20]
  mov r0, #1
  strb r0, [r7]
  pop {{r8-r11, pc}}
a_full:
  mov r0, #0
  pop {{r8-r11, pc}}
a_state: .word 0x839fc8        /* free: the translation's memory ends at 0x839fc6, ours starts at 0x839fe0 */
a_app: .word 0x7be300
a_eye: .word 0x577bdc
a_near: .word 0x23f680
a_on: .word {ALT_ON}
a_off: .word {ALT_OFF}
a_row: .word 720               /* 240 pixels of 3 bytes */
a_half: {F(-200)}
a_max: {F(ALT_MAX)}
a_ref: {F(ALT_REF)}
PROFILE_PAD
a_near2: {F(1.5*1.5)}
a_cut: {F(ALT_REF*CUT_DIST)}
"""),
# Icons over characters' heads are menu pieces placed at a projected 3D point, with depth (z) always 0. Give them as z the number of pixels
# that point is shifted for the right eye; 'eye' turns z into a sideways shift. Slider at 0: z = 0 as in the original.
'icon': (None, 0x720cd8, f"""       /* in place of 'project a 3D point' 0x57cef8: r0 = result, r1 = renderer, r2 = point, r3 = view. Also returns s2 = shift */
  push {{r4, r5, lr}}
  vpush {{d8}}
  mov r4, r1
  mov r5, r2
  ldr ip, i_proj
  blx ip
  ldr ip, i_depth
  blx ip
  vmov s2, r0                  /* 0 = 0.0 */
  cmp r0, #0
  beq i_done
  add r1, r4, #0x700           /* view matrix, third row: -distance in front of the camera */
  add r1, r1, #0x74
  vldmia r1, {{s4-s7}}
  vldmia r5, {{s8-s10}}
  vmla.f32 s7, s4, s8
  vmla.f32 s7, s5, s9
  vmla.f32 s7, s6, s10
  vcmpe.f32 s7, #0
  vmrs apsr_nzcv, fpscr
  bge i_done                   /* behind the camera (s2 = 1e-45, as good as 0) */
  vdiv.f32 s0, s17, s7
  vadd.f32 s0, s16, s0
  vldr s1, i_half
  vmul.f32 s2, s0, s1
  vldr s1, i_min
  vcmpe.f32 s2, s1
  vmrs apsr_nzcv, fpscr
  vmovlt.f32 s2, s1
i_done:
  ldr r1, i_last
  vstr s2, [r1]
  vpop {{d8}}
  pop {{r4, r5, pc}}
i_proj: .word 0x57cef8
i_depth: .word DEPTH_AT
i_last: .word 0x839ff4         /* spare end of the .bss page */
i_half: {F(200)}
i_min: {F(-30)}
"""),
'present': (0x21e94c, 0x21ead4, """   /* r0, r1 = left picture, r3, r4 = frame manager, r7 = buffer set -> r2 = right picture */
  push {r0, r3, lr}
  mov r2, r1
  ldr ip, p_mode
  mov r3, #0x700               /* 2D */
  ldr r0, p_slider
  ldr r0, [r0]
  cmp r0, #0x3c000000
  ble p_set
  cmp r0, #0x3f800000
  bgt p_set
  orr r3, r3, #2               /* stereo */
  ldr r0, p_flags
  ldrb lr, [r4, #0x1d]         /* buffer being shown */
  ldrb r0, [r0, lr]
  cmp r0, #1
  ldreq r2, [r7, #8]
p_set:
  str r3, [ip]
  pop {r0, r3, pc}
p_mode: .word 0x7e78e4
p_slider: .word 0x1ff81080     /* shared page: 3D slider, 0..1 */
p_flags: .word 0x839ff0
"""),
'depth': (None, 0x21ead4, f"""      /* s16 = slider * DEPTH, s17 = s16 * distance that ends up at the screen surface */
  mov r0, #0
  ldr r1, d_slider
  ldr r1, [r1]
  cmp r1, #0x3c000000          /* float bits: off, or not a sane number */
  bxle lr
  cmp r1, #0x3f800000
  bxgt lr
  ldr r2, d_app
  ldr r2, [r2]
  cmp r2, #0
  ldrne r2, [r2, #8]
  cmpne r2, #0
  ldrne r2, [r2, #0x74]        /* camera manager */
  cmpne r2, #0
  bxeq lr
  vmov s16, r1
  add r2, r2, #0xb0
  vldmia r2, {{s0-s5}}
  vsub.f32 s0, s0, s3
  vsub.f32 s1, s1, s4
  vsub.f32 s2, s2, s5
  vmul.f32 s0, s0, s0
  vmla.f32 s0, s1, s1
  vmla.f32 s0, s2, s2
  vsqrt.f32 s0, s0
  vldr s1, d_min
  vcmpe.f32 s0, s1
  vmrs apsr_nzcv, fpscr
  vldrlt s0, d_cut             /* cutscenes: look-at point is only a direction, 1 unit away. Also taken for NaN */
  vldr s1, d_max
  vcmpe.f32 s0, s1
  vmrs apsr_nzcv, fpscr
  vmovgt.f32 s0, s1
  vldr s1, d_depth
  vmul.f32 s16, s16, s1
  vldr s1, d_surf
  vmul.f32 s0, s0, s1
  ldr r1, d_limit              /* closer if 'near' found something close to the camera */
  ldr r1, [r1]
  cmp r1, #0                   /* 0: nothing measured yet */
  ble d_set
  vmov s1, r1
  vcmpe.f32 s0, s1
  vmrs apsr_nzcv, fpscr
  vmovgt.f32 s0, s1
d_set:
  vmul.f32 s17, s16, s0
  mov r0, #1
  bx lr
d_slider: .word 0x1ff81080
d_app: .word 0x7be300
d_limit: .word 0x839ff8
d_min: {F(1.5)}
d_max: {F(40)}
d_cut: {F(CUT_DIST)}
d_surf: {F(SURFACE)}
d_depth: {F(DEPTH)}
"""),
'setz': (None, 0x21ead4, """      /* r0 = widget, r1 = its 'set position' function: also set its depth to the last icon shift */
  ldr ip, [r0, #0x30]
  cmp ip, #0
  ldrne r2, z_last
  ldrne r2, [r2]
  strne r2, [ip, #0x24]
  bx r1
z_last: .word 0x839ff4
"""),
'setp': (None, 0x21ead4, """      /* r0 = marker, s0, s1 = position, s2 = shift: same for the markers moved by 0x3f37f0 */
  ldr ip, [r0, #0xc]
  cmp ip, #0
  vstrne s2, [ip, #0x24]
  ldr pc, p_move
p_move: .word 0x3f37f0
"""),
# A smiley beside an NPC is placed at the corner of its speech balloon while that shows: same depth as the balloon.
'corner': (None, 0x21ead4, """      /* r0 -> corner position (balloon window + 0x830) -> s0, s1 = position, s2 = the balloon's depth. Only r0, ip may change */
  vldmia r0, {s0, s1}
  ldr ip, [r0, #-0x6c8]        /* the balloon's layout piece */
  vldr s2, [ip, #0x24]
  bx lr
"""),
# Nearest thing in the picture. After the right eye's picture the GPU copies a sample of the depth buffer (24 bits, 0 = far, near clip / distance)
# to the unused end of the command buffer: 16 bytes of every other 8x8 tile, 32 x 50 of them. The next frame reads the sample the other
# buffer's frame left there. The limit for the surface distance follows quickly inwards and slowly outwards, so the depth doesn't jump.
'near': (0x23f680, 0x23f728, f"""       /* r4 = job list, r5 = frame manager, r9 -> next free job, s16, s17 from 'depth' */
  push {{r4, r6, r7, lr}}
  ldrb r0, [r5, #0x1c]
  eors r0, r0, #1              /* the other buffer */
  ldr r6, n_flags
  ldrb r6, [r6, r0]            /* 1: it had a right picture, so also a sample */
  ldreq r7, [r5, #0x24]        /* its command buffer */
  ldrne r7, [r5, #0x70]
  add r7, r7, #0xf8000
  mov r0, r7
  ldr ip, n_scan
  blx ip
  cmp r6, #1
  bne n_flush
  vmov s0, r0
  vcvt.f32.u32 s0, s0
  vldr s1, n_scale
  vdiv.f32 s0, s1, s0          /* wanted: NEAR * distance of the nearest thing (nothing there: infinite) */
  vdiv.f32 s1, s17, s16        /* used in this frame */
  vldr s2, n_out
  vmul.f32 s2, s1, s2
  vcmpe.f32 s0, s1
  vmrs apsr_nzcv, fpscr
  vldrlt s2, n_in
  vsublt.f32 s0, s0, s1
  vmlalt.f32 s1, s0, s2
  blt n_set
  vmov.f32 s1, s2
  vcmpe.f32 s0, s1
  vmrs apsr_nzcv, fpscr
  vmovlt.f32 s1, s0
n_set:
  ldr r0, n_flags
  vstr s1, [r0, #8]
n_flush:                       /* drop the sample from the CPU cache, so the next one is read from memory */
  mov r0, r7
  mov r1, #0x6400
  pop {{r4, r6, r7, lr}}
  ldr pc, n_gsp
n_flags: .word 0x839ff0
n_scan: .word 0x5884a8
n_scale: {F(NEAR*0.3*2**32)}
n_in: {F(0.6)}
n_out: {F(1.12)}
n_gsp: .word 0x1193ac
"""),
'scan': (0x5884a8, 0x588528, """       /* add the copy job at r9; r0 = sample -> r0 = nearest depth, 32 bits */
  mov r12, r0
  ldr r2, [r4, #4]
  add r2, r2, #0xf8000
  mov r1, #0x1f000000
  orr r1, r1, #0x300000        /* depth buffer, 512 wide */
  mov r0, #4                   /* texture copy */
  mov r3, #0x6400
  stmia r9!, {r0-r3}
  mov r1, #0x10000             /* to: no gaps */
  orr r0, r1, #31              /* from: 16 bytes, then skip 496 */
  mov r2, #0
  stmia r9!, {r0-r2}
  mov r0, #0
  mov r2, #50
s_row:
  mov r3, #16                  /* the picture is 240 wide: 15 samples, the 16th is empty */
s_loop:
  ldr r1, [r12], #16
  cmp r0, r1, lsl #8           /* top 8 bits = stencil */
  lsllo r0, r1, #8
  subs r3, r3, #1
  bne s_loop
  add r12, r12, #256
  subs r2, r2, #1
  bne s_row
  bx lr
"""),
# The top screen is normally drawn 480 wide and squashed to 240 for smooth edges. With two eyes to draw, use 240 directly: same pixel count as 2D.
'plain': (0x2bcf04, 0x2bcfbc, """     /* r4 = job list, r6 = jobs so far, the last one being the copy to the screen */
  push {r5-r8, lr}
  ldr r8, [r4, #0x18]
  subs r6, r6, #1
  ble n_done
  mov r7, #0
n_jobs:                        /* only frames made of plain lists and clears */
  ldrb r0, [r8]
  cmp r0, #1
  ldreq r1, [r8, #0xc]
  orreq r7, r7, r1
  cmpne r0, #2
  bne n_done
  add r8, r8, #0x1c
  subs r6, r6, #1
  bne n_jobs
  tst r7, #4                   /* with a 3D scene */
  beq n_done
  ldr r0, [r8, #0x14]
  cmp r0, #0x88
  ldreq r0, [r8, #0x10]
  ldreq r1, n_size
  cmpeq r0, r1
  bne n_done
  ldr r7, n_walk
  mov r0, #0
  blx r7
  cmp r0, #1                   /* exactly one viewport, the expected one */
  bne n_done
  blx r7                       /* r0 = 1: change it */
  ldr r0, n_size
  sub r0, r0, #0xf0
  str r0, [r8, #0x10]          /* 400 x 240, no squashing */
  mov r0, #8
  str r0, [r8, #0x14]
n_done:
  pop {r5-r8, pc}
n_size: .word 0x019001e0
n_walk: .word 0x2bd3e0
"""),
'plainwalk': (0x2bd3e0, 0x2bd48c, """ /* r0 = 0: count viewports (others than 480 wide count as 64), 1: halve viewport and cropping rectangles */
  push {r5-r7, lr}
  mov r5, r0
  ldr r2, [r4, #4]
  ldr r3, [r4, #0x14]
  add r3, r3, r2
  mov r0, #0
w_loop:
  cmp r2, r3
  bhs w_done
  ldr r6, [r2, #4]
  uxth r7, r6
  cmp r7, #0x41
  beq w_view
  cmp r7, #0x65
  cmpeq r5, #1
  bne w_next
  ldrh r1, [r2, #8]
  lsr r1, r1, #1
  strh r1, [r2, #8]
  ldrh r1, [r2, #0xc]
  lsr r1, r1, #1
  strh r1, [r2, #0xc]
  b w_next
w_view:
  ldr r1, [r2]
  ldr r7, w_480
  cmp r1, r7
  addne r0, r0, #64
  bne w_next
  add r0, r0, #1
  cmp r5, #1
  subeq r1, r1, #0x10000       /* 240.0 -> 120.0 */
  streq r1, [r2]
  ldreq r1, [r2, #8]           /* its inverse */
  addeq r1, r1, #0x1000000
  streq r1, [r2, #8]
w_next:
  lsl r6, r6, #4
  lsr r6, r6, #24
  lsl r6, r6, #2
  add r6, r6, #15
  bic r6, r6, #7
  add r2, r2, r6
  b w_loop
w_done:
  pop {r5-r7, pc}
w_480: .word 0x46e000
""")}
# the slimmed-down blocks: address, old first word, new words (add r0, sp, #scratch / bl 0x1052c8 / [ldr r0, [r0]] / b over the free space)
def _b(a, t, link): return (0xeb000000 if link else 0xea000000) | ((t-a-8) >> 2) & 0xffffff
SLIM = [
 (0x57a368, 0xe59fc59c, [0xe28d00d0, _b(0x57a36c, 0x1052c8, 1), _b(0x57a370, 0x57a50c, 0)]),
 (0x577bd0, 0xe3a00000, [0xe28d006c, _b(0x577bd4, 0x1052c8, 1), _b(0x577bd8, 0x577d7c, 0)]),
 (0x2bcef4, 0xe59f80dc, [0xe28d0004, _b(0x2bcef8, 0x1052c8, 1), 0xe5900000, _b(0x2bcf00, 0x2bcfbc, 0)]),
 (0x2bd3d0, 0xe59f9160, [0xe28d0000, _b(0x2bd3d4, 0x1052c8, 1), 0xe5900000, _b(0x2bd3dc, 0x2bd48c, 0)]),
 (0x21e93c, 0xe59fc260, [0xe28d001c, _b(0x21e940, 0x1052c8, 1), 0xe5900000, _b(0x21e948, 0x21ead4, 0)]),
 (0x23f67c, 0xe92d4070, [_b(0x23f67c, 0x23ef38, 0)]),        # two functions the game has twice: jump to the other copy
 (0x5884a4, 0xe92d4070, [_b(0x5884a4, 0x57ee1c, 0)]),
 (0x7208b4, 0xe92d43ff, [_b(0x7208b4, 0x720490, 0)])]
STEREO_HOOKS = [(0x2d2f40, 0xeb0a40bf, 'queue'), (0x104e78, 0xe1a02001, 'present'),
 (0x291154, 0xeb0baf67, 'icon'), (0x172b9c, 0xeb1028d5, 'icon'), (0x1f4ac8, 0xeb0e210a, 'icon'), (0x20d870, 0xeb0dbda0, 'icon'),
 (0x33302c, 0xeb0927b1, 'icon'), (0x3330d0, 0xeb092788, 'icon'), (0x333150, 0xe12fff31, 'setz'),     # enemy '!' / '?' bubble
 (0x329cf0, 0xe12fff31, 'setz'), (0x2e8c5c, 0xe12fff11, 'setz'), (0x3247a4, 0xe12fff11, 'setz'),
 (0x38b860, 0xe12fff31, 'setz'),                                                                     # battle: the arrow over the enemy being chosen (0x20ce5c has just projected the enemies)
 (0x3bbeb4, 0xec900a02, 'corner'), (0x3bbec4, 0xeb00de49, 'setp'), (0x3bbf38, 0xeb00de2c, 'setp'), (0x479e54, 0xebfde665, 'setp')]
# single instructions: keep s2 (the shift) alive from 'icon' to where the icon's z is stored
NOP = 0xe1a00000
STEREO_WORDS = [
 (0x29115c, 0xed9d1a00, 0xeddd1a00), (0x291168, 0xee310a40, 0xee310ac0),                             # s3 for the scratch value
 (0x1ca0cc, 0xed808a09, 0xed801a09),                                                                 # talk balloon: z = s2
 (0x2e9030, 0xed9f1a12, 0xeddf1a12), (0x2e9038, 0xee700ac1, 0xee700ae1), (0x2e903c, 0xed9f1a10, NOP), # markers: z = s2 instead of 0
 (0x32cb08, 0xed9f1a09, 0xeddf1a09), (0x32cb10, 0xee700ac1, 0xee700ae1), (0x32cb14, 0xed9f1a07, NOP),
 (0x4470b8, 0xed9f1a12, 0xeddf1a12), (0x4470c0, 0xee700ac1, 0xee700ae1), (0x4470c4, 0xed9f1a10, NOP)]
# ---- --reproj (test build, includes --profile): the right picture is made from the left one, the geometry is drawn once ----
# After the last 3D list, list A draws the colour buffer into a second target T, one screen-sized quad per pixel of shift, far to near:
# texture 0 = colour buffer, texture 1 = depth buffer read as RGBA8 (G = top byte of depth; depth = 0.3 / distance, so the shift is linear
# in it). The last combiner stage gives colour = texture 0, alpha = G * constant, the constant chosen so that one alpha step is one pixel
# of shift; each quad passes only its own alpha value (alpha test 'equal') and is slid by its shift through shader constant c0.
# Then the menus are drawn on the left picture as usual; for the right eye list B selects T, the menus are drawn again on it, and T is
# copied to the right buffer. Only registers that the menu list sets itself before drawing are touched (see dev/regs.py): combiner stages
# 1 and 2, the viewport and the scissor are NOT among them, hence the last stage and no viewport change.
RP_T = 0x1f400000                   # second target: video memory that was empty in the states looked at (512 x 512 RGBA8, 1 MB)
RP_MAX = 40                         # most quads
RP_SIGN = 1                         # which way the right picture slides
def _cmd(reg, *v, mask=0xf, inc=False):
    w = [v[0], reg | mask << 16 | (len(v)-1) << 20 | (inc << 31)] + list(v[1:])
    return w + [0] * (len(w) & 1)
def _f24(x):
    b = struct.unpack('<I', struct.pack('<f', x))[0]
    return 0 if x == 0 else ((b >> 7) - 0x400000) & 0x7fffff | (b >> 31) << 23
def _attr(x, y, z, w):
    ix, iy, iz, iw = map(_f24, (x, y, z, w))
    return _cmd(0x233, iw << 8 | iz >> 16, (iz << 16 | iy >> 8) & 0xffffffff, (iy << 24 | ix) & 0xffffffff, inc=True)
def _target(a): return _cmd(0x111, 1) + _cmd(0x110, 1) + _cmd(0x11d, (a - 0x7000000) >> 3) + _cmd(0x111, 1) + _cmd(0x110, 1)
_END = _cmd(0x10, 0x12345678)
RP_HEAD = (_target(RP_T) + _cmd(0x40, 0) + _cmd(0x100, 0xe40100) + _cmd(0x101, 0x01010000) + _cmd(0x107, 0xf00)
    + _cmd(0x112, 0) + _cmd(0x113, 0xf) + _cmd(0x114, 0) + _cmd(0x115, 0) + _cmd(0x8f, 0) + _cmd(0xe0, 0)
    + _cmd(0x80, 0x11003) + _cmd(0x82, 0x2000200) + _cmd(0x83, 0) + _cmd(0x84, 0) + _cmd(0x85, 0x3000000) + _cmd(0x8e, 0)
    + _cmd(0x92, 0x2000200) + _cmd(0x93, 0) + _cmd(0x94, 0) + _cmd(0x95, 0x3060000) + _cmd(0x96, 0)
    + _cmd(0xf8, 0xe40003) + _cmd(0xf9, 0x4000) + _cmd(0xfa, 0x10000) + _cmd(0xfb, 0) + _cmd(0xfc, 0)
    + _cmd(0x229, 0) + _cmd(0x253, 0, mask=3) + _cmd(0x244, 0, mask=1) + _cmd(0x227, 0x80000000) + _cmd(0x252, 0) + _cmd(0x2b9, 0xa0000001) + _cmd(0x242, 1) + _cmd(0x2bb, 0x10) + _cmd(0x2bc, 0)
    + _cmd(0x2ba, 0x7fff0000) + _cmd(0x2bd, 7) + _cmd(0x24a, 2) + _cmd(0x251, 2) + _cmd(0x4f, 3) + _cmd(0x50, 0x03020100)
    + _cmd(0x51, 0x1f1f0d0c) + _cmd(0x52, 0x1f1f0f0e) + _cmd(0x64, 1) + _cmd(0x6f, 0x301) + _cmd(0x25e, 0x102, mask=3)
    + _cmd(0x2cb, 0) + _cmd(0x2cc, 0x00220080, 0x00420080, 0x4c000000, 0x88000000)      # o1 = c0 + v1, o2 = c0 + v1, o0 = v0, end (a constant can only be the first operand)
    + _cmd(0x2bf, 1) + _cmd(0x2d5, 0) + _cmd(0x2d6, 0x0d86c36f))
RP_HEAD += _cmd(0x25f, 1) * (len(RP_HEAD) // 2 & 1)
RP_FB = RP_HEAD.index(0x000f00fb) - 1                                                   # the combiner constant
_U, _V = 240 / 512, 112 / 512       # the picture's corner of the 512 x 512 buffers
RP_LAYER = (_cmd(0x104, 0) + _cmd(0x2c0, 0x80000000) + _cmd(0x2c1, 0, 0, 0, 0, inc=True) + _cmd(0x25f, 1)
    + _cmd(0x253, 1, mask=1) + _cmd(0x245, 0, mask=1) + _cmd(0x232, 0xf)      # as citro3d's C3D_ImmDrawBegin / End: with 0x253 bit 0
                                                                                # off the real GPU never finishes the list (emulators don't mind)
    + _attr(-1, -1, -0.5, 1) + _attr(0, _V, 0, 0) + _attr(1, -1, -0.5, 1) + _attr(_U, _V, 0, 0)
    + _attr(-1, 1, -0.5, 1) + _attr(0, 1, 0, 0) + _attr(1, 1, -0.5, 1) + _attr(_U, 1, 0, 0)
    + _cmd(0x245, 1, mask=1) + _cmd(0x253, 0, mask=1) + _cmd(0x231, 1))
assert len(RP_LAYER) == 56 and len(RP_HEAD) % 4 == 0
RP_TAIL = _target(0x1f000000) + _END                                   # end of A: back to the colour buffer
RP_B = _target(RP_T) + _END                                            # B: the menus go on T
assert len(RP_TAIL) % 4 == 0 and len(RP_B) % 4 == 0
RP_DATA = 0x7208b8
_words = lambda l: '\n'.join('  .word ' + ', '.join('0x%08x' % x for x in l[i:i+8]) for i in range(0, len(l), 8))
RP = (0x5b1d44, 0x5b22d8, f"""     /* r4 = job list, r5 = frame manager, r6 = jobs so far, r7 -> this buffer's flag, s16, s17 -> r0 = 0: draw both eyes */
  push {{r8-r11, lr}}
  vpush {{d9}}
  ldr r0, rp_pad
  ldr r0, [r0]
  cmp r0, #0
  ldrne r0, [r0, #0xc]
  tst r0, #0x10000             /* ZL held: both eyes drawn, to compare */
  bne rp_no
  ldr r8, [r4, #0x18]
  mvn r10, #0
  mov r0, #0
  mov r1, r8
rp_find:                       /* r10 = the last 3D list */
  ldrb r2, [r1]
  ldr r3, [r1, #0xc]
  cmp r2, #1
  bne rp_f1
  tst r3, #4
  movne r10, r0
rp_f1:
  add r1, r1, #0x1c
  add r0, r0, #1
  cmp r0, r6
  blo rp_find
  cmn r10, #1
  beq rp_no
  ldrb r0, [r1, #-0x1c]        /* the last job must be the copy to the left buffer */
  cmp r0, #3
  bne rp_no
  ldrb r0, [r5, #0x1c]
  add r0, r0, r0, lsl #1
  add r0, r5, r0, lsl #2
  ldr r0, [r0, #4]
  ldr r2, [r1, #-0x14]
  cmp r0, r2
  bne rp_no
  vmov.f32 s18, s16
  vmov.f32 s19, s17
  vsub.f32 s16, s16, s16
  vsub.f32 s17, s17, s17
  vneg.f32 s16, s16            /* minus zero: adding it changes no bit of any number */
  vneg.f32 s17, s17
  mov r9, #0
  mov r11, #0
rp_dry:                        /* is there a 3D scene? 'eye' in place with nothing to add only counts the projections */
  ldrb ip, [r8]
  cmp ip, #1
  bne rp_dn
  ldr r0, [r8, #4]
  ldr r1, [r4, #4]
  sub ip, r0, r1
  cmp ip, #0x80000
  bhs rp_dn
  ldr r2, [r4, #0x14]
  add r1, r1, r2
  add r2, r8, #0x1c
  sub r3, r6, r9
rp_de:
  subs r3, r3, #1
  beq rp_dh
  ldrb ip, [r2], #0x1c
  cmp ip, #1
  bne rp_de
  ldr r1, [r2, #-0x18]
rp_dh:
  mov r2, #0
  ldr ip, rp_eye
  blx ip
  add r11, r11, r0
rp_dn:
  add r8, r8, #0x1c
  add r9, r9, #1
  cmp r9, r10
  bls rp_dry
  vmov.f32 s16, s18
  vmov.f32 s17, s19
  cmp r11, #0
  beq rp_no
  vldr s2, rp_200
  vmul.f32 s0, s16, s2         /* shift of the far distance, pixels */
  vldr s2, rp_k1
  vmul.f32 s1, s17, s2         /* pixels per step of the depth byte */
  vldr s2, rp_255
  vmul.f32 s3, s1, s2
  vcvt.s32.f32 s3, s3
  vmov r8, s3                  /* combiner constant: one alpha step = one pixel */
  cmp r8, #1
  movlt r8, #1
  cmp r8, #255
  movgt r8, #255
  vmov s3, r8
  vcvt.f32.s32 s3, s3
  vdiv.f32 s2, s2, s3
  vmul.f32 s1, s1, s2          /* pixels per alpha step */
  vdiv.f32 s3, s0, s1
  vcvt.s32.f32 s3, s3
  vmov r11, s3
  add r11, r11, #3             /* quads */
  cmp r11, #{RP_MAX}
  movgt r11, #{RP_MAX}
  cmp r11, #2
  movlt r11, #2
  vldr s2, rp_half
  vmls.f32 s0, s1, s2
  vldr s2, rp_dv
  ldr r9, [r4, #4]
  add r9, r9, #0xf0000         /* lists A and B: past the right-eye copies, before the depth sample */
  ldr r0, rp_ohead
  mov r1, #{len(RP_HEAD)}
  bl rp_copy
  lsl r0, r8, #24
  str r0, [r9, #-{4*(len(RP_HEAD)-RP_FB)}]
  mov r8, #0
rp_layer:
  ldr r0, rp_olay
  mov r1, #56
  bl rp_copy
  mov r0, #0
  cmp r8, #0                   /* the first quad fills everything; the others pass their own alpha only */
  orrne r0, r0, r8, lsl #8
  orrne r0, r0, #0x21
  add r1, r8, #1
  cmp r1, r11
  orreq r0, r0, #0x50          /* the last one: its alpha or more */
  str r0, [r9, #-224]
  vmul.f32 s3, s0, s2
  vstr s3, [r9, #-196]
  vsub.f32 s0, s0, s1
  add r8, r8, #1
  cmp r8, r11
  blo rp_layer
  ldr r0, rp_otail
  mov r1, #{len(RP_TAIL)+len(RP_B)}
  bl rp_copy
  ldr r0, [r4, #4]
  add r0, r0, #0xf0000         /* A */
  sub r2, r9, #{4*len(RP_B)}             /* B */
  sub r1, r2, r0
  push {{r0-r3}}
  sub r1, r9, r0
  ldr ip, rp_flush
  blx ip                       /* out of the CPU cache */
  ldr r8, [r4, #0x18]
  rsb r0, r6, r6, lsl #3
  add r2, r8, r0, lsl #2       /* r2 -> end of the jobs */
  rsb r0, r10, r10, lsl #3
  add r8, r8, r0, lsl #2
  add r8, r8, #0x1c            /* r8 -> the job after the last 3D list */
  add r11, r2, #0x1c
rp_mv:                         /* make room for A there */
  cmp r2, r8
  ldrhi r0, [r2, #-4]!
  strhi r0, [r2, #0x1c]
  bhi rp_mv
  mov r9, r8
  pop {{r1-r3, ip}}
  mov r8, r3
  bl rp_job                    /* A; r9 -> first job after it */
  mov r3, r9
  mov r9, r11                  /* r9 -> end of the jobs */
  mov r1, r8
  mov r2, #{4*len(RP_B)}
  mov r8, r3
  bl rp_job                    /* B */
  sub r11, r6, r10
  sub r11, r11, #1             /* jobs after the 3D lists: menus, copy */
rp_ov:
  ldmia r8!, {{r0-r2}}
  stmia r9!, {{r0-r2}}
  ldmia r8!, {{r0-r3}}
  stmia r9!, {{r0-r3}}
  ldrb ip, [r9, #-0x1c]
  cmp ip, #3
  beq rp_x
  cmp ip, #1
  bne rp_on
  ldr r0, [r9, #-0x18]
  ldr r1, [r4, #4]
  sub ip, r0, r1
  cmp ip, #0x80000
  bhs rp_on
  ldr r1, [r9, #-0x14]
  add r1, r0, r1
  add r2, r0, #0x80000
  str r2, [r9, #-0x18]
  mov r2, #0x80000
  ldr ip, rp_eye
  blx ip
  b rp_on
rp_x:
  ldr r0, rp_t
  str r0, [r9, #-0x18]         /* T -> right buffer */
  ldrb r0, [r5, #0x1c]
  add r0, r0, r0, lsl #1
  add r0, r5, r0, lsl #2
  ldr r0, [r0, #0xc]
  str r0, [r9, #-0x14]
rp_on:
  subs r11, r11, #1
  bne rp_ov
  ldr ip, rp_near
  blx ip                       /* adds the depth sample job */
  add r0, r6, r6
  sub r0, r0, r10
  add r0, r0, #2
  str r0, [r4, #0x20]
  mov r0, #1
  strb r0, [r7]
  b rp_out
rp_no:
  mov r0, #0
rp_out:
  vpop {{d9}}
  pop {{r8-r11, pc}}
rp_copy:                       /* r1 words from r0 to r9 */
  ldr r2, [r0], #4
  str r2, [r9], #4
  subs r1, r1, #1
  bne rp_copy
  bx lr
rp_job:                        /* a command list job at r9: r1 = address, r2 = size */
  mov r0, #1
  stmia r9!, {{r0-r2}}
  mov r1, #0
  mov r2, #0
  stmia r9!, {{r1, r2}}
  stmia r9!, {{r1, r2}}
  bx lr
rp_pad: .word 0x7be370
rp_eye: .word 0x577bdc
rp_near: .word 0x23f680
rp_flush: .word 0x1193ac
rp_t: .word {RP_T}
rp_ohead: .word {RP_DATA}
rp_olay: .word {RP_DATA+4*len(RP_HEAD)}
rp_otail: .word {RP_DATA+4*len(RP_HEAD)+224}
rp_200: {F(200)}
rp_k1: {F(200/76.8)}
rp_255: {F(255)}
rp_half: {F(-0.25)}             /* in steps; measured against the truly drawn right eye: 0 to -0.5 fit, +0.5 and -1 are a pixel off */
rp_dv: {F(RP_SIGN/512)}
""")
RP_WORDS = (RP_DATA, 0x720cd8, _words(RP_HEAD + RP_LAYER + RP_TAIL + RP_B) + chr(10))      # in the place of 'alt'
# ---- --cull: in busy scenes, characters far from the camera are not drawn (after the two attempts above; 2026-12-18) ----
# A busy frame is nearly all characters: about 5,000 vertices each, drawn at full detail however far away. The finished 3D lists are
# changed before the right eye's copies are made. Every model part is drawn by a call (burst write to 0x238-0x23c, 4 extra words) to
# an always identical block of 12 commands: 0x2b0, 0x25f, 0x227, 0x228, 0x245, 0x22f (draw), 0x245, 0x231, 0x25e, 0x25e, pad, 0x23d
# (return). The call must still be made: the list is a chain, each call returns into the next piece of it (0x239/0x23b), and a list
# that doesn't reach its end hangs the game. So a skipped part calls only the block's last 4 commands, which draw nothing. An object = the parts with the same model-to-view matrix (c0, sent in the list before each part); it is a character
# if one of its parts sends a bone palette (c25, more than one matrix): scenery never does. Two passes: note the far characters, then
# drop the calls of all their parts. State: 0x839fd5 = busy (as 'alt', which this replaces).
CULL_FADE = 26.0                    # --cull: characters fade out from this distance on; the same as CULL_DIST = no fade
CULL_DIST = 30.0                    # --cull: characters further than this from the camera are left out in busy scenes (game units; the
                                    # camera is 6 to 8 behind the hero)
_settings(globals())
CULL = (0x7208b8, 0x720cd8, f"""       /* r4 = job list, r5 = frame manager, r6 = jobs so far -> r0 = 0: go on with both eyes */
  push {{r4-r11, lr}}
CULL_ZL
  ldr ip, c_gate
  blx ip                       /* a heavy scene that really runs slowly? */
  cmp r0, #0
  beq c_out
  sub sp, sp, #0x48            /* far characters: count, 16 keys; number of fade blocks written */
  mov r0, #0
  str r0, [sp]
  str r0, [sp, #0x44]
  mov r11, #0                  /* pass: 0 = note them, 1 = drop their parts */
c_pass:
  ldr r8, [r4, #0x18]
  mov r9, r6
c_job:
  ldrb ip, [r8]
  cmp ip, #1
  bne c_nj
  ldr r0, [r8, #0xc]
  tst r0, #4                   /* a 3D list */
  beq c_nj
  ldr r2, [r8, #4]
  ldr r1, [r4, #4]
  sub ip, r2, r1
  cmp ip, #0x80000
  bhs c_nj
  ldr r3, [r4, #0x14]
  add r3, r1, r3               /* its end: the next list, or everything written so far */
  add r0, r8, #0x1c
  mov r1, r9
c_e:
  subs r1, r1, #1
  beq c_h
  ldrb ip, [r0], #0x1c
  cmp ip, #1
  bne c_e
  ldr r3, [r0, #-0x18]
c_h:
  mov r10, #0                  /* bit 0: the current object is far, bit 1: a bone palette was sent for this part */
  mov r5, #0                   /* shader constant being written */
c_w:
  cmp r2, r3
  bhs c_nj
  ldr r0, [r2, #4]
  uxth r1, r0
  lsl ip, r0, #4
  lsr ip, ip, #24              /* extra words */
  cmp r1, #0x2c0
  ldreq r5, [r2]
  beq c_n
  sub r0, r1, #0x2c0
  cmp r0, #1
  beq c_uni
  cmp r1, #0x238
  bne c_n
  cmp ip, #4
  bne c_n
  ldr r0, [r2, #0xc]           /* what it calls */
  lsl r0, r0, #3
  add r0, r0, #0x10000000
  sub r1, r0, #0x30000000
  cmp r1, #0x07000000
  bhs c_n
  ldrh r1, [r0, #4]
  ldrh r0, [r0, #0xc]
  cmp r1, #0x2b0
  subeq r0, r0, #0x250
  cmpeq r0, #0xf
  ldreq r0, [r2]
  cmpeq r0, #12
  bne c_n                      /* not a draw */
  tst r10, #5
  beq c_dn
  cmp r11, #0
  bne c_drop
  tst r10, #2
  beq c_dn
  bl c_find
  beq c_dn
  ldr r0, [sp]
  cmp r0, #16
  addlo r1, sp, r0, lsl #2
  strlo r7, [r1, #4]
  addlo r0, r0, #1
  strlo r0, [sp]
  b c_dn
c_drop:
  bl c_find
  bne c_dn
  tst r10, #1
  beq c_fd
  ldr r0, [r2, #0xc]
  add r0, r0, #8               /* call the block's tail only: 0x25e, 0x25e, pad, return */
  str r0, [r2, #0xc]
  mov r0, #4
  str r0, [r2]
  b c_dn
c_fd:                          /* fading: call a copy of the block that first sets 'blend by the constant alpha' */
  ldr r1, [sp, #0x44]
  cmp r1, #256
  bhs c_dn
  add r0, r1, #1
  str r0, [sp, #0x44]
  ldr r0, [r4, #4]
  add r0, r0, #0xf0000         /* past the right-eye copies, before the depth sample: 14 commands each, 128 bytes apart */
  add r1, r0, r1, lsl #7
  ldr r0, [r2, #0xc]
  lsl r0, r0, #3
  add r0, r0, #0x10000000
  ldr ip, c_bv
  str ip, [r1], #4
  ldr ip, c_bh                 /* 0x101: colour = new * alpha + old * (1 - alpha) */
  str ip, [r1], #4
  vmov ip, s6
  lsl ip, ip, #24
  str ip, [r1], #4
  ldr ip, c_ch                 /* 0x103: the constant */
  str ip, [r1], #4
  mov lr, #24                  /* then the block as it is: draw, return */
c_cp:
  ldr ip, [r0], #4
  str ip, [r1], #4
  subs lr, lr, #1
  bne c_cp
  sub r1, r1, #112
  sub r1, r1, #0x10000000
  lsr r1, r1, #3
  str r1, [r2, #0xc]
  mov r0, #14
  str r0, [r2]
c_dn:
  bic r10, r10, #2
c_n:
  ldr ip, [r2, #4]
  lsl ip, ip, #4
  lsr ip, ip, #24
  add ip, ip, #3
  lsl ip, ip, #2
  add ip, ip, #3
  bic ip, ip, #7
  add r2, r2, ip
  b c_w
c_uni:
  cmp ip, #11
  blo c_n
  cmp r5, #0x80000000
  beq c_pos
  ldr r0, c_bone
  cmp r5, r0
  bne c_n
  cmp ip, #11
  orrhi r10, r10, #2
  b c_n
c_pos:                         /* c0-c2, each stored w, z, y, x: the w's are where the object is, seen from the camera */
  vldr s0, [r2]
  vldr s1, [r2, #0x14]
  vldr s2, [r2, #0x24]
  vmul.f32 s3, s0, s0
  vmla.f32 s3, s1, s1
  vmla.f32 s3, s2, s2
  vldr s4, c_lim
  vcmpe.f32 s3, s4
  vmrs apsr_nzcv, fpscr
  bic r10, r10, #5
  orrgt r10, r10, #1
  bgt c_key
  vldr s5, c_fade
  vcmpe.f32 s3, s5
  vmrs apsr_nzcv, fpscr
  ble c_key
  orr r10, r10, #4             /* bit 2: fading; alpha 0-255 in s6, falling with the distance squared */
  vsub.f32 s6, s4, s3
  vldr s5, c_k
  vmul.f32 s6, s6, s5
  vcvt.s32.f32 s6, s6
c_key:
  ldr r7, [r2, #0x24]
  ldr r0, [r2]
  eor r7, r7, r0, ror #8
  ldr r0, [r2, #0x14]
  eor r7, r7, r0, ror #16      /* the object's key */
  b c_n
c_nj:
  add r8, r8, #0x1c
  subs r9, r9, #1
  bne c_job
  ldr r0, [sp]
  cmp r0, #0
  addne r11, r11, #1
  cmpne r11, #2
  blo c_pass
  ldr r1, [sp, #0x44]
  cmp r1, #0
  beq c_nf
  ldr r0, [r4, #4]
  add r0, r0, #0xf0000
  lsl r1, r1, #7
  ldr ip, c_fl
  blx ip                       /* out of the CPU cache, for the GPU */
c_nf:
  add sp, sp, #0x48
c_out:
  mov r0, #0
  pop {{r4-r11, pc}}
c_find:                        /* -> 'eq' if key r7 is noted */
  ldr r0, [sp]
  add r1, sp, #4
c_f1:
  subs r0, r0, #1
  bxmi lr
  ldr ip, [r1], #4
  cmp ip, r7
  bne c_f1
  bx lr
c_gate: .word 0x5b2100
c_bone: .word 0x80000019
c_lim: {F(CULL_DIST**2)}
c_fade: {F(CULL_FADE**2)}
c_k: {F(255.0/(CULL_DIST**2-CULL_FADE**2) if CULL_FADE < CULL_DIST else 0.0)}
c_bv: .word 0x01dc0000
c_bh: .word 0x000f0101
c_ch: .word 0x000f0103
c_fl: .word 0x1193ac
CULL_PAD
""")
# When 'cull' is on. On: the frame is heavy (ALT_ON bytes of commands, as for 'alt') and the last CGATE_N frames each took more than 1.25/30 s
# (time between screen swaps, frame manager +0x1e8; over 3/30 s = loading, not counted). Off: only when the scene gets lighter: under 3/4 of
# the bytes it had when switched on, or under ALT_OFF. Not when the speed recovers, since leaving people out is what makes it fast.
# With bytes alone, maps that run at 30 fps were culled too (seen on the console).
# RAM (the 'alt' state, unused with 'cull'): 0x839fc8 bytes when switched on, 0x839fcc last swap time, 0x839fd0 slow frames in a row, 0x839fd5 on.
# Code: 0x5b2100, in the second copy of 0x5b0430 (after the catch-up code and, with the bars, 'pcol').
# Not at all in cutscenes and battles (people there are placed for the shot; a fixed camera can be far away) and outdoors (one sees far, and
# monsters would vanish): the user's wish. Map numbers = places in the game's list of 1454 maps: 15-88 are the fields (f...), 1023-1029 the
# world map (w...), the rest towns, dungeons and rooms.
CGATE_N = 3
CULL_OUT = ((15, 88), (1023, 1029))
_settings(globals())
CGATE = (0x5b2100, 0x5b22d8, f"""      /* r4 = job list -> r0 = 1: leave out far characters */
  push {{r4-r6, lr}}
  ldr r5, g_ram
  ldr r0, g_app                /* only while the hero walks about or talks: */
  ldr r0, [r0]
  cmp r0, #0
  ldrne r0, [r0, #8]           /* the manager */
  cmpne r0, #0
  beq g_none
  ldrb r1, [r0, #0x3c]
  cmp r1, #0                   /* 1 = battle, 2 = cutscene */
  bne g_none
  ldr r1, [r0, #0x74]
  cmp r1, #0
  beq g_none
  ldrb r1, [r1, #0x6c]
  cmp r1, #13                  /* the camera that follows the hero, or the one for conversations */
  cmpne r1, #11
  bne g_none
  ldr r1, [r0, #0xb4]
  cmp r1, #0
  beq g_none
  ldrh r1, [r1, #0x14]         /* the map's number */
  sub r1, r1, #{CULL_OUT[0][0]}
  cmp r1, #{CULL_OUT[0][1]-CULL_OUT[0][0]}
  subhi r1, r1, #{CULL_OUT[1][0]-CULL_OUT[0][0]:#x}
  cmphi r1, #{CULL_OUT[1][1]-CULL_OUT[1][0]}
  bls g_field
  ldr r0, g_swap
  ldr r0, [r0]
  ldr r1, [r5, #4]
  str r0, [r5, #4]
  subs r0, r0, r1              /* ticks since the swap before */
  ldrb r6, [r5, #8]
  beq g_same                   /* called again in the same frame */
  ldr r2, g_t
  add r3, r2, r2, lsr #2
  cmp r0, r3
  add r3, r2, r2, lsl #1
  cmphi r3, r0
  addhi r6, r6, #1             /* between 1.25 and 3 frames: slow */
  movls r6, #0
  cmp r6, #200
  movhi r6, #200
  strb r6, [r5, #8]
g_same:
  ldr r0, [r4, #0xc]
  ldrb r1, [r5, #0xd]
  cmp r1, #0
  bne g_on
  ldr r2, g_bon
  cmp r0, r2
  cmphs r6, #{CGATE_N}
  strhs r0, [r5]
  movhs r1, #1
  b g_out
g_on:
  ldr r2, [r5]
  sub r2, r2, r2, lsr #2
  cmp r0, r2
  ldrhs r2, g_boff
  cmphs r0, r2
  movlo r1, #0
g_out:
  strb r1, [r5, #0xd]
  mov r0, r1
  pop {{r4-r6, pc}}
g_field:                       /* outdoors: forget the town before */
  mov r1, #0
  strb r1, [r5, #0xd]
g_none:                        /* a cutscene, a battle: as before afterwards */
  mov r0, #0
  pop {{r4-r6, pc}}
g_app: .word 0x7be300
g_ram: .word 0x839fc8
g_swap: .word {0x834090+0x1e8:#x}
g_t: .word {268111856//30}
g_bon: .word {ALT_ON}
g_boff: .word {ALT_OFF}
""")
CULL_ZL = """  ldr r0, c_pad
  ldr r0, [r0]
  cmp r0, #0
  ldrne r0, [r0, #0xc]
  tst r0, #0x10000             /* ZL held: everyone drawn, to compare */
  bne c_out"""
# ---- --profile: the 3D build with three bars at the top of the bottom screen, 4 pixels per millisecond, a yellow line every 1/60 s ----
# Top, green: CPU, from starting the GPU on one frame to having built the next. Middle, red: GPU, from that start to its last job done.
# Bottom, white: frame to frame. Averaged over about 4 frames. ZL held: both eyes drawn even in busy scenes, to compare.
# The main loop: build frame n while the GPU draws n-1; 'end of frame' 0x104dc0 waits for the GPU, sleeps up to 25 ms after the last swap,
# shows n-1; then 0x109e28 starts the GPU on n. Memory: the unused end of command buffer 0 (+0xfe400): +0 time GPU started, +4 time GPU done,
# +8 time of the last 'end of frame', +0xc CPU, GPU, frame (ticks), +0x18 their averages, +0x24 in pixels.
ZL_SRC = """  ldr r0, a_pad
  ldr r0, [r0]
  cmp r0, #0
  ldrne r0, [r0, #0xc]
  tst r0, #0x10000             /* ZL held: both eyes */
  bne a_full"""
PROFILE = {
'pmisc': (None, 0x577d7c, """
.Lnow:                         /* -> r0 = time in ticks (low word), r2 = profiler memory, or 0 with 'eq' */
  svc 0x28
  ldr r2, pr_fm
  ldr r2, [r2]
  cmp r2, #0
  addne r2, r2, #0xfe000
  addne r2, r2, #0x400
  bx lr
pr_fm: .word 0x8340b4          /* frame manager: command buffer 0 */
pr_run:                        /* main loop, right after the GPU was started on the frame just built */
  push {r4, lr}
  bl .Lnow
  strne r0, [r2]
  pop {r4, pc}
pr_done:                       /* GPU interrupt: a job finished. r5 = 0x7e7780, +0x11 = still running */
  push {r4, lr}
  bl .Lnow
  beq pr_d1
  ldrb r1, [r5, #0x11]
  cmp r1, #0
  ldreq r1, [r2]
  subeq r0, r0, r1
  streq r0, [r2, #0x10]
pr_d1:
  pop {r4, pc}
pr_end:                        /* in place of the call to 'end of frame'; r0-r2 are its arguments */
  push {r0-r2, lr}
  bl .Lnow
  beq pr_e1
  ldr r1, [r2, #8]
  str r0, [r2, #8]
  sub r1, r0, r1
  str r1, [r2, #0x14]
  ldr r1, [r2]
  sub r1, r0, r1
  str r1, [r2, #0xc]
pr_e1:
  pop {r0-r2, lr}
  ldr pc, pr_endf
pr_endf: .word 0x104dc0
"""),
'pcol': (None, 0x720cd8, """     /* r5 = bottom picture (240 x 320 x 3 bytes; a memory row is a screen column, bottom to top), r10 = profiler memory */
  cmp r5, #0
  beq c_out
  add r5, r5, #648             /* the top 24 pixels of each column */
  mov r9, #0
  mov r8, #0
c_col:
  add r8, r8, #3               /* a line every 66.7 pixels */
  cmp r8, #200
  subhs r8, r8, #200
  ldrhs r4, c_yel
  movlo r4, #0
  adr r6, c_tab
  add r7, r10, #0x2c
  mov r3, #3
c_bar:
  ldr r0, [r6], #4
  ldr r1, [r7], #-4
  cmp r9, r1
  movhs r0, r4
  mov r1, #8
  bl .Lput
  subs r3, r3, #1
  bne c_bar
  add r5, r5, #648
  add r9, r9, #1
  cmp r9, #320
  blo c_col
  sub r0, r5, #0x38000         /* back to the start (8 bytes on) */
  sub r0, r0, #0x680
  ldr r1, c_size
  ldr ip, c_flush
  blx ip                       /* out of the CPU cache, so the screen gets it */
c_out:
  pop {r4-r10, lr}
  svc 0x28
  bx lr
.Lput:                         /* r1 pixels of colour r0: blue, green, red from the low byte up */
  strb r0, [r5], #1
  lsr ip, r0, #8
  strb ip, [r5], #1
  lsr ip, r0, #16
  strb ip, [r5], #1
  subs r1, r1, #1
  bne .Lput
  bx lr
c_tab: .word 0xffffff, 0xff0000, 0xff00
c_yel: .word 0xffff00
c_size: .word 230400
c_flush: .word 0x1193ac
"""),
'pdraw': (0x28ef20, 0x28ef9c, """  /* in place of 'get the time' in 'end of frame', after the wait for the GPU. r4 = frame manager -> r0, r1 = time */
  push {r4-r10, lr}
  ldr ip, d_now
  blx ip
  beq d_out
  mov r10, r2
  add r3, r10, #0xc
  ldr r9, d_k
  mov r2, #3
d_avg:
  ldr r0, [r3], #4
  ldr r1, [r3, #8]
  sub r0, r0, r1
  add r1, r1, r0, asr #2
  str r1, [r3, #8]
  umull r0, ip, r1, r9
  str ip, [r3, #0x14]
  subs r2, r2, #1
  bne d_avg
  ldrb r1, [r4, #0x1d]         /* the buffer set about to be shown: the GPU is done with it */
  add r1, r1, r1, lsl #1
  add r1, r4, r1, lsl #2
  ldr r5, [r1, #8]
  ldr pc, d_col
d_out:
  pop {r4-r10, lr}
  svc 0x28
  bx lr
d_now: .word AT_pmisc
d_col: .word AT_pcol
d_k: .word 64078               /* 2^32 * 4 pixels per ms / 268112 ticks per ms */
""")}
PROFILE_HOOKS = [(0x1024cc, 0xe320f000, 'pmisc', 'pr_run'), (0x116064, 0xe320f000, 'pmisc', 'pr_done'), (0x102488, 0xeb000a4c, 'pmisc', 'pr_end'),
 (0x104dd8, 0xef000028, 'pdraw', None)]
PROFILE_SLIM = [(0x28ef1c, 0xe92d4010, [_b(0x28ef1c, 0x28ee90, 0)])]     # second copy of 0x28ee90; its literal at 0x28ef9c stays (used from 0x28ef18)
def stereo(code):
    recs, at, pos = [], {}, 0
    p = STEREO['present'][0]; depth_at = p + len(asm(STEREO['present'][2]))
    nxt = 0; rp = '--reproj' in sys.argv; prof = rp or '--profile' in sys.argv; zl = prof or '--zl' in sys.argv; parts = dict(STEREO); labels = {}
    if rp:                              # the command templates take the place of 'alt'; 'rp' itself lives elsewhere
        parts = {('rpdata' if n == 'alt' else n): (RP_WORDS if n == 'alt' else v) for n, v in STEREO.items()}; parts['rp'] = RP
    cull = '--cull' in sys.argv and not rp
    if '--cull' in sys.argv: parts = {('cull' if n == 'alt' else n): (CULL if n == 'alt' else v) for n, v in parts.items()}
    if prof:
        src_parts = parts                            # order: what is placed "right after the previous one" follows its neighbour
        parts = {}
        for n, v in src_parts.items():
            parts[n] = v
            if n == 'eye': parts['pmisc'] = PROFILE['pmisc']
            if n == ('rp' if rp else 'icon'): parts['pcol'] = ((0x5b2000 if cull else None), RP[1] if rp else 0x5b2100 if cull else 0x720cd8, PROFILE['pcol'][2])   # with 'cull' there is no room after 'icon': after the catch-up code
        parts['pdraw'] = PROFILE['pdraw']
    for n, (a, end, src) in parts.items():
        a = a or nxt                    # None: right after the previous one
        src = src.replace('PROFILE_ZL', ZL_SRC if zl else '').replace('PROFILE_PAD', 'a_pad: .word 0x7be370' if zl else '')
        src = src.replace('CULL_ZL', CULL_ZL if zl else '').replace('CULL_PAD', 'c_pad: .word 0x7be370' if zl else '')
        src = src.replace('Q_ALT', hex(RP[0] if rp else 0x7208b8)).replace('EYE_DRY', '  cmp r8, #0\n  beq y_next' if rp else '')
        for k, v in at.items(): src = src.replace('AT_' + k + '\n', hex(v) + '\n')
        b = asm(src.replace('DEPTH_AT', hex(depth_at))); labels[n] = asm.labels
        assert a + len(b) <= end, (n, 'too long by', a+len(b)-end)
        nxt = a + len(b); at[n] = a; recs.append((a, b)); print(f'  stereo {n}: {a:#x}, {end-a-len(b)} bytes spare')
    for a, old, new in SLIM:
        assert struct.unpack_from('<I', code, a-BASE)[0] == old, hex(a)
        recs.append((a, struct.pack('<%dI' % len(new), *new)))
    for a, old, n in STEREO_HOOKS:
        assert struct.unpack_from('<I', code, a-BASE)[0] == old, hex(a)
        recs.append((a, struct.pack('<I', _b(a, at[n], old != 0xe12fff11))))    # a tail jump (bx r1) stays one
    for a, old, new in STEREO_WORDS:
        assert struct.unpack_from('<I', code, a-BASE)[0] == old, hex(a)
        recs.append((a, struct.pack('<I', new)))
    assert at['depth'] == depth_at
    if cull:
        gb = asm(CGATE[2]); assert CGATE[0] + len(gb) <= CGATE[1]; recs.append((CGATE[0], gb)); print(f'  stereo cgate: {CGATE[0]:#x}, {CGATE[1]-CGATE[0]-len(gb)} bytes spare')
    if prof:
        for a, old, new in PROFILE_SLIM:
            assert struct.unpack_from('<I', code, a-BASE)[0] == old, hex(a)
            recs.append((a, struct.pack('<%dI' % len(new), *new)))
        for a, old, n, lab in PROFILE_HOOKS:
            assert struct.unpack_from('<I', code, a-BASE)[0] == old, hex(a)
            recs.append((a, struct.pack('<I', _b(a, at[n] + (labels[n][lab] if lab else 0), 1))))
    return recs
# Catch-up: the game moves a fixed 1/30 s per frame, so a scene that runs at 20 fps plays at 2/3 speed. When the time between two screen swaps
# (frame manager +0x1e8, system ticks) is longer than 1/30 s, the surplus is saved up, and each time it reaches 1/30 s the game logic and the
# scenes of the main loop (list 0x7cf324) except the first are stepped once more in that frame (20 fps: every second frame). The first
# scene queues the picture: stepping it twice draws everything twice. A gap over 3/30 s
# (loading) is forgotten. --catchup; CATCH_TEST = 1: an extra step every second frame whatever the speed (to try it in an emulator).
# Code space: the second copy of 0x5b0430 (see RP; so not together with --reproj). RAM 0x839fd8 last swap time, 0x839fdc surplus.
CATCH_TEST = int(os.environ.get("CATCH_TEST", 0))
# Fast-forward (in every build unless --no-fast-forward): the same extra steps while ZR is held, FF_SPEED steps per frame when walking around (game manager +0x3c = 0;
# also menus and talking) or in a cutscene (2). Not in battles (1): those have their own (FAST). With catch-up, a frame that owes one more
# step runs twice as many. The speed is a number in the code (k_speedup). Emulator: walking 2x exact, a cutscene's cuts 3x sooner at 3.
CATCH_ON = '--catchup' in sys.argv
FF_ON = '--no-fast-forward' not in sys.argv
CATCH = (0x5b1d44, 0x5b22d8, f"""        /* in place of the call to 0x1047b0: r0 = scene list (0x7cf324), s0 = 1/30 */
org:
  push {{r4-r8, lr}}
  vpush {{d8}}
  mov r4, r0
  vmov.f32 s16, s0
  bl k_st
  mov r8, r0                   /* the game's state before this frame's step */
  mov r0, r4
  bl org - {0x5b1d44 - 0x1047b0:#x}         /* 0x1047b0: the normal step */
  mov r7, #1                   /* steps this frame is worth: 2 when catching up */
""" + (f"""  ldr r5, k_ram
  ldr r0, k_swap
  ldr r0, [r0]
  ldr r1, [r5]
  str r0, [r5]
  sub r0, r0, r1               /* ticks since the swap before */
  ldr r2, k_t
  add r3, r2, r2, lsl #1
  cmp r0, r3
  movhi r0, #0                 /* more than 3 frames: loading, forget */
  strhi r0, [r5, #4]
  bhi k_ff
  {'mov r0, r2, lsr #1' if CATCH_TEST else 'sub r0, r0, r2'}
  cmp r0, r2, lsr #2
  blt k_ff                     /* on time */
  ldr r1, [r5, #4]
  add r1, r1, r0
  cmp r1, r2
  subhs r1, r1, r2
  str r1, [r5, #4]
  movhs r7, #2
""" if CATCH_ON else '') + """k_ff:
""" + ("""  ldr r0, k_pad
  ldr r0, [r0]
  cmp r0, #0
  ldrne r0, [r0, #0xc]         /* buttons held */
  tst r0, #0x20000             /* ZR */
  beq k_count
  bl k_st
  cmp r1, #0
  beq k_count
  ldrb r0, [r1, #0x3c]         /* 0 walking, 1 battle, 2 cutscene */
  cmp r0, #0
  cmpne r0, #2
  bne k_count
  vldr s0, k_speedup
  vcvt.s32.f32 s0, s0
  vmov r0, s0
  cmp r0, #1
  mulgt r7, r0, r7
""" if FF_ON else '') + f"""k_count:
  subs r7, r7, #1
  beq k_done
k_more:
  bl k_st                      /* one more step only in the field (2) or in battle (3), and only if that hasn't changed this frame: */
  cmp r0, r8                   /* stepping on from the start of a battle (3 steps in a frame) showed the map in the swirl */
  bne k_done
  cmp r0, #2
  cmpne r0, #3
  bne k_done
  mov r1, #0                   /* buttons count as newly pressed only in the first step */
  ldr r0, [r2, #0xc]
  str r1, [r0, #0x6c]
  str r1, [r0, #0x70]
  mov r5, #0x20                /* the scenes after the first (CATCH_FROM): what follows a step (vtable +0x20), then the step (+0x18) */
k_pass:
  ldr r6, [r4, #4]
  ldr r6, [r6, #4]
k_scene:
  ldr r0, [r6]
  ldr r1, [r4]
  cmp r0, r1
  beq k_passed
  ldrb r1, [r0, #0x85]
  cmp r1, #0
  vmovne.f32 s0, s16
  ldrne r1, [r0]
  ldrne r1, [r1, r5]
  blxne r1
  ldr r6, [r6, #4]
  b k_scene
k_passed:
  sub r5, r5, #8
  cmp r5, #0x18
  beq k_pass
  subs r7, r7, #1
  bne k_more
k_done:
  vpop {{d8}}
  pop {{r4-r8, pc}}
k_st:                          /* r0 = state of the game manager's second machine (2 field/cutscene, 3 battle, 11 going into battle; 0 = none), r1 = manager, r2 = app */
  mov r0, #0
  ldr r2, k_app
  ldr r2, [r2]
  movs r1, r2
  ldrne r1, [r2, #8]
  cmpne r1, #0
  ldrne r0, [r1, #0x14]
  cmpne r0, #0
  ldrne r0, [r0, #4]
  bx lr
k_ram: .word 0x839fd8
k_swap: .word {0x834090+0x1e8:#x}
k_t: .word {268111856//30}
k_app: .word 0x7be300
k_pad: .word 0x7be370
k_speedup: .float {FF_SPEED}
""")
def catchup(code):
    a, end, src = CATCH; b = asm(src); assert a + len(b) <= INPUT_AT and '--reproj' not in sys.argv; print(f'  catch-up: {a:#x}, {INPUT_AT-a-len(b)} bytes spare')
    assert struct.unpack_from('<I', code, 0x1021e0-BASE)[0] == 0xeb000972 and struct.unpack_from('<I', code, 0x5b1d40-BASE)[0] == 0xe92d41f0
    return [(a, b), (0x1021e0, struct.pack('<I', _b(0x1021e0, a, 1)))]
def orbit(code):
    """the pieces call each other, so they are assembled together, each at its own distance from the first"""
    names = {'OSIN': 'osin', 'TURNMAX': 'turnmax', 'TURNGO': 't_go', 'TURN': 'turn', 'ORBIT2': 'orbit2', 'ZOOM': 'zoom'}; nl = chr(10)
    low = min(a for a, _, _ in ORBIT.values()); src = 'org:' + nl
    for n, (a, end, s) in sorted(ORBIT.items(), key=lambda x: x[1][0]): src += f'.org {a-low:#x}' + nl + s + nl + f'end_{n}:' + nl
    src = re.sub(r'^(\s+b\w* )([A-Z]+[A-Z0-9]*)$', lambda m: m[1] + names[m[2]], src, flags=re.M)
    src = re.sub(r'^(\s+b\w* )(0x[0-9a-f]+)$', lambda m: f'{m[1]}org + ({int(m[2], 16)-low})', src, flags=re.M)
    b = asm(src); lab = asm.labels; out = []
    for n, (a, end, _) in ORBIT.items():
        e = lab['end_' + n] + low; assert e <= end, (n, hex(e)); print(f'  {n}: {a:#x}, {end-e} bytes spare'); out.append((a, b[a-low:e-low]))
    assert struct.unpack_from('<I', code, ORBIT_HOOK[0]-BASE)[0] == ORBIT_HOOK[1]
    for a, w in ((0x5f98e8, 0xe59f0388), (0x5f9a2c, 0xe2804004), (0x220750, 0xe59f01a8), (0x4d8c14, 0xe5d01000), (0x4a8cc0, 0xe5d01000), (0x2b2a14, 0xe5d01000)): assert struct.unpack_from('<I', code, a-BASE)[0] == w, hex(a)
    return out + [(ORBIT_HOOK[0], struct.pack('<I', _b(ORBIT_HOOK[0], low + lab['orbit'], 1)))]
# ZR toggle (--zr-toggle): one press of ZR switches the speed-up (fast battles, fast-forward) on, the next one off. Done where the game reads the
# buttons from the hardware, once per frame (0x108a00 -> 0x10e8d0(pad + 4, held, newly pressed, released)): while it is on, ZR counts as held,
# while it is off, as not held. So the speed-up code itself is unchanged. The game never uses ZR. RAM 0x839fc6 bit 0 = on (the translation's
# last buffer ends there). Code: in the block before the translation's code (see CAVE), after the tilt's pieces.
TOGGLE_HOOK = (0x108be8, 0xeb001738, 0x10e8d0)       # bl 0x10e8d0: r0 = pad + 4, r1 held, r2 newly pressed, r3 released
TOGGLE = (0x724200, 0x724230, """
  push {r4}
  ldr ip, t_state
  ldrb r4, [ip]
  tst r2, #0x20000             /* ZR newly pressed: switch */
  eorne r4, r4, #1
  strb r4, [ip]
  tst r4, #1
  biceq r1, r1, #0x20000       /* ZR held = the switch */
  orrne r1, r1, #0x20000
  pop {r4}
t_go:
  .word 0                      /* b 0x10e8d0, filled in below */
t_state: .word 0x839fc6
""")
def toggle(code):
    a, end, src = TOGGLE; b = bytearray(asm(src)); assert a + len(b) <= end and not any(code[a-BASE:end-BASE]); print(f'  ZR toggle: {a:#x}, {end-a-len(b)} bytes spare')
    h, old, target = TOGGLE_HOOK; assert struct.unpack_from('<I', code, h-BASE)[0] == old
    go = a + asm.labels['t_go']; struct.pack_into('<I', b, go - a, _b(go, target, 0))
    return [(a, bytes(b)), (h, struct.pack('<I', _b(h, a, 1)))]
# ---- GROUND (part of the tilt): the free camera is pushed towards the hero when it would go under the ground ----
# The game already pulls this camera in when a wall is behind the hero (0x440c64), but looks only at its own mesh for that (kind 1, *_vhit),
# which has no ground on nearly every map: without the tilt the camera never got that low. So we ask the mesh the hero walks on (kind 0,
# *_chit). Its test (0x2e7f08: ray -> hit; results in [0x7be318]: +0x28 distance, +0x3c the surface's direction, up part) finds surfaces
# from their front only, so a hit on ground means: the camera passes down through it. The ray runs GROUND_GAP lower than the line from the
# point looked at to the camera, so the camera stops that far above the ground. That mesh also has invisible walls: they are passed, up to
# 4 rays. It often ends before the camera does, so the camera never goes lower than the hero's feet + GROUND_GAP either.
# Only the finished view is changed (camera +0x68 position, +0x74 point looked at), not the camera's own position (+4): the game eases around
# walls starting from that one. Going in is immediate, coming out goes 5/32 of the way per step. Free bytes of the camera at +0x172: distance
# now * 1024, 0 = not held.
# Code space: 0x3a1cec-0x3a1eb0 is a second copy of 0x29059c (452 bytes, nothing points inside); its first instruction now jumps there.
GROUND = (0x3a1cf0, 0x3a1eb0, f'''        /* at the end of 0x440a74, in place of its 'add sp, sp, #0x28'. r4 = camera; r4-r6 and s16, s17 are free, the function restores them next */
org:
  push {{lr}}
  sub sp, sp, #0x1c            /* ray: from, direction, length */
  mov r0, sp
  add r1, r4, #0x74
  add r2, r4, #0x68
  bl org + ({0x574044-0x3a1cf0:#x})        /* ray from r1 to r2 */
  vldr s16, [sp, #0x18]        /* s16 = the distance the game wants, s17 = distance allowed */
  vmov.f32 s17, s16
  vldr s3, [r4, #0x14]         /* the hero's feet: the point the camera itself looks at is this much higher */
  vldr s0, [r4, #0xc8]
  vldr s1, [r4, #0xf8]
  vsub.f32 s3, s3, s0
  vsub.f32 s3, s3, s1
  vldr s0, g_gap
  vldr s1, [sp, #4]
  vldr s2, [sp, #0x10]
  vsub.f32 s1, s1, s0
  vstr s1, [sp, #4]
  vsub.f32 s3, s3, s1          /* feet, seen from the start of the ray */
  vcmpe.f32 s2, #0
  vmrs apsr_nzcv, fpscr
  bpl g_rays                   /* the camera is higher than what it looks at */
  vdiv.f32 s3, s3, s2
  vcmpe.f32 s3, s17
  vmrs apsr_nzcv, fpscr
  vmovmi.f32 s17, s3
g_rays:
  vstr s17, [sp, #0x18]        /* what is left of the ray */
  mov r5, #4
  ldr r6, g_world
  ldr r6, [r6]
  cmp r6, #0
  beq g_ease
g_ray:
  ldr r0, [sp, #0x18]
  cmp r0, #0
  ble g_ease
  mov r0, r6
  mov r1, sp
  mov r2, #0
  mov r3, #0
  bl org + ({0x2e7f08-0x3a1cf0:#x})
  cmp r0, #0
  beq g_ease
  vldr s7, [sp, #0x18]
  vldr s0, [r6, #0x28]
  vldr s1, [r6, #0x3c]
  vldr s2, g_half
  vcmpe.f32 s1, s2
  vmrs apsr_nzcv, fpscr
  bmi g_wall
  vsub.f32 s7, s7, s0          /* ground: take off what is behind it */
  vsub.f32 s17, s17, s7
  b g_ease
g_wall:                        /* go on behind it */
  vldr s1, g_step
  vadd.f32 s0, s0, s1
  vsub.f32 s7, s7, s0
  vldmia sp, {{s1-s6}}
  vmla.f32 s1, s4, s0
  vmla.f32 s2, s5, s0
  vmla.f32 s3, s6, s0
  vstmia sp, {{s1-s3}}
  vstr s7, [sp, #0x18]
  subs r5, r5, #1
  bne g_ray
g_ease:                        /* from here in whole numbers, 1024 = one unit */
  vldr s0, g_unit
  vmul.f32 s17, s17, s0
  vmul.f32 s16, s16, s0
  vcvt.u32.f32 s17, s17
  vcvt.u32.f32 s16, s16
  vmov r1, s17
  vmov r2, s16
  add r5, r4, #0x100
  ldrh r0, [r5, #0x72]         /* the distance of the step before */
  cmp r1, #0x330               /* 0.8: never into the hero's head */
  movlo r1, #0x330
  cmp r0, #0
  beq g_in
  subs r3, r1, r0              /* further than before: 5/32 of the way */
  addgt r3, r3, r3, lsl #2
  addgt r1, r0, r3, lsr #5
g_in:
  add r0, r1, #0x34
  cmp r0, r2
  movhs r1, #0                 /* nothing in the way */
  bhs g_done
  vmov s17, r1
  vcvt.f32.u32 s17, s17
  vdiv.f32 s17, s17, s0
  add r0, r4, #0x74
  vldmia r0, {{s1-s3}}
  add r0, sp, #0xc
  vldmia r0, {{s4-s6}}
  vmla.f32 s1, s4, s17
  vmla.f32 s2, s5, s17
  vmla.f32 s3, s6, s17
  add r0, r4, #0x68
  vstmia r0, {{s1-s3}}
g_done:
  strh r1, [r5, #0x72]
  add sp, sp, #0x1c
  pop {{lr}}
  add sp, sp, #0x28            /* the instruction we replaced */
  bx lr
g_world: .word 0x7be318
g_gap: {F(GROUND_GAP)}
g_half: {F(0.5)}
g_step: {F(0.05)}
g_unit: {F(1024)}
''')
def ground(code):
    a, end, src = GROUND; b = asm(src); print(f'  ground: {a:#x}, {end-a-len(b)} bytes spare'); assert a + len(b) <= end
    w = lambda x: struct.unpack_from('<I', code, x-BASE)[0]; assert (w(0x440c48), w(0x4439a0), w(a-4), w(0x29059c)) == (0xe28dd028, 0xe5c45170, 0xe92d40f0, 0xe92d40f0)
    return [(a, b), (a-4, struct.pack('<I', _b(a-4, 0x29059c, 0))), (0x440c48, struct.pack('<I', _b(0x440c48, a, 1))),
            (0x4439a0, struct.pack('<I', 0xe5845170))]      # constructor: clears the free bytes too (str instead of strb)
def fast(code):
    a, end, src = FAST; b = asm(src); assert a + len(b) <= end; print(f'  fast battles: {a:#x}, {end-a-len(b)} bytes spare')
    assert struct.unpack_from('<2I', code, 0x1023a8-BASE) == (0xe5c04000, 0xe59f9424) and struct.unpack_from('<I', code, 0x19f8e8-BASE)[0] == 0xebfffadb
    slim = [0xe24dd008, 0xe1a0000d, _b(0x1023b0, 0x1052c8, 1), 0xe28dd008, _b(0x1023b8, 0x102474, 0)]   # sub sp / mov r0, sp / bl / add sp / b over
    return [(a, b), (0x1023a8, struct.pack('<5I', *slim)), (0x19f8e8, struct.pack('<I', _b(0x19f8e8, a, 1)))]
def main():
    f = open(sys.argv[1], 'rb')
    if sys.argv[1].lower().endswith('.3ds'): f.seek(0x4000+0x2c00+0x200)   # .code of this ROM
    if sys.argv[1].lower().endswith('.cia'):                               # header, certificates, ticket, title data (each padded to 64), then the game
        h = struct.unpack('<IHHIIIIQ', f.read(0x20)); pad = lambda x: (x + 63) & ~63
        game = pad(h[0]) + pad(h[3]) + pad(h[4]) + pad(h[5]); f.seek(game + 0x100); ncch = f.read(0x90)
        assert ncch[:4] == b'NCCH' and ncch[0x8f] & 4, 'this .cia is encrypted: decrypt it first'
        f.seek(game+0x2c00+0x200)
    code = f.read(0x6c3000)
    recs, at, pos = [], {}, CAVE
    assert struct.unpack_from('<I', code, 0x5b1d40-BASE)[0] == 0xe92d41f0
    recs.append((0x5b1d40, struct.pack('<I', 0xea000000 | ((0x5b0430-0x5b1d40-8) >> 2) & 0xffffff)))   # in every build: the second copy of 0x5b0430 goes to the first, which frees its body
    off = {f for f in ('tilt', 'nudge', 'fast-battles') if '--no-' + f in sys.argv}
    part = lambda n: 'nudge' if n == 'elastic' else 'tilt'
    for n, s in SRC.items():
        if part(n) in off: continue
        b = asm(s)
        if n == 'input': assert INPUT_AT + len(b) <= COPY_END and '--reproj' not in sys.argv; at[n] = INPUT_AT; recs.append((INPUT_AT, b)); continue
        if n == 'elastic':
            assert ELASTIC_AT + len(b) <= ELASTIC_END and struct.unpack_from('<I', code, ELASTIC_AT-4-BASE)[0] == struct.unpack_from('<I', code, 0x29059c-BASE)[0] == 0xe92d40f0
            at[n] = ELASTIC_AT; recs += [(ELASTIC_AT-4, struct.pack('<I', _b(ELASTIC_AT-4, 0x29059c, 0))), (ELASTIC_AT, b)]; continue
        at[n] = pos; recs.append((pos, b)); pos += len(b)
    assert pos <= TOGGLE[0]
    assert not any(code[CAVE-BASE:CAVE_END-BASE]), 'code cave not empty - different game version?'
    for a, old, n in HOOKS:
        assert struct.unpack_from('<I', code, a-BASE)[0] == old, hex(a)
        if n in at: recs.append((a, struct.pack('<I', 0xeb000000 | ((at[n]-a-8) >> 2) & 0xffffff)))
    assert struct.unpack_from('<I', code, 0x44390c-BASE)[0] == 0xed840a43
    if 'tilt' not in off: recs.append((0x44390c, struct.pack('<I', 0xed848a43)))   # constructor: tilt = 0
    if 'tilt' not in off: recs += ground(code)
    if BATTLE_SPEED > 1 and 'fast-battles' not in off: recs += fast(code)
    if CATCH_ON or FF_ON: recs += catchup(code)
    if '--zr-toggle' in sys.argv: recs += toggle(code)
    if '--orbit' in sys.argv: recs += orbit(code)
    if {'--stereo', '--profile', '--reproj', '--cull'} & set(sys.argv): recs += stereo(code)
    out = b'PATCH'
    for a, b in sorted(recs): out += (a-BASE).to_bytes(3, 'big') + len(b).to_bytes(2, 'big') + b
    open(sys.argv[2], 'wb').write(out + b'EOF'); print({k: hex(v) for k, v in at.items()}, 'end', hex(pos))
main()
