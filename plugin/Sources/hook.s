@ Reached once per frame from the game's main loop, in place of its call to 0x10490c (see InstallFrameHook in main.cpp).
@ The game is between two frames here and none of the patch code is running, which makes it the safe moment to change it.
    .arm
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
