@ Reached once per frame from the game's main loop, in place of its call to 0x10490c (see InstallFrameHook in main.cpp).
@ The game is between two frames here and none of the patch code is running, which makes it the safe moment to change it.
    .arm
    .fpu    vfpv2
    .text
    .align 2
    .global DQ_FrameHook
    .type DQ_FrameHook, %function
DQ_FrameHook:
    push    {r0-r3, r12, lr}
    bl      DQ_OnFrame
    pop     {r0-r3, r12, lr}
    ldr     pc, =0x10490c           @ the call that was replaced; it returns to the main loop
    .pool

@ The game's own 'read this file' (0x56faac), whose first two instructions hold the jump to DQ_LoadFile (cache.hpp).
    .global DQ_ReadFile
    .type DQ_ReadFile, %function
DQ_ReadFile:
    push    {r4-r11, lr}
    sub     sp, sp, #0x64
    ldr     pc, =0x56fab4
    .pool

@ Called by 'queue' in place of 'alt'/'cull' (AreasPatch in areas.hpp): r4 = job list, r6 = jobs so far, s16, s17 = the right eye's
@ matrix changes -> r0 = 0: go on with both eyes. That piece runs first; r6 grows by the jobs added here.
    .global DQ_ListHook
    .type DQ_ListHook, %function
DQ_ListHook:
    push    {r3, lr}
    ldr     ip, =0x7208b8
    blx     ip
    cmp     r0, #0
    popne   {r3, pc}
    mov     r0, r4
    mov     r1, r6
    vmov.f32 s0, s16
    vmov.f32 s1, s17
    bl      DQ_Areas
    add     r6, r6, r0
    mov     r0, #0
    pop     {r3, pc}
    .pool

@ Called by 'queue' in place of 'depth' (TitlePatch in title.hpp): r4 = job list, r5 = frame manager, r7 -> "right picture is ready" -> r0, s16,
@ s17 as from 'depth'. When that says "no 3D" the title screen may still get a right picture.
    .global DQ_DepthHook
    .type DQ_DepthHook, %function
DQ_DepthHook:
    push    {r3, lr}
    ldr     ip, =DQ_DepthAt
    ldr     ip, [ip]
    blx     ip
    cmp     r0, #0
    popne   {r3, pc}
    mov     r0, r4
    mov     r1, r5
    mov     r2, r7
    bl      DQ_Title
    mov     r0, #0
    pop     {r3, pc}
    .pool
