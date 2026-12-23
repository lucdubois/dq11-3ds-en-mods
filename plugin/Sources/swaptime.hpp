// Measuring only (make SWAPTIME=1): what every frame of a switch waits for, written to swap-times.txt next to the plugin.
    struct FrameLog { u32 us; u8 step, state, phase, wait; };        // one for all frames that wait for the same
    static u16 gLogFrames[400];
    static FrameLog gLog[400];
    static volatile u32 gLogged = 0, gLogDone = 0;
    static u64 gLogStart = 0;

    static u32 Single(u32 getter) { u32 p = 0; GAME(getter, void (*)(u32 *))(&p); return p; }

    static void LogStart(void) { gLogged = 0; gLogDone = 0; gLogStart = svcGetSystemTick(); }

    static void LogFrame(void)
    {
        if (!gLogStart || gLogged >= 400) return;
        u32 mgr = Manager();
        if (!mgr) return;
        typedef int (*F)(u32);
        FrameLog &l = gLog[gLogged];
        l.us = (u32)((svcGetSystemTick() - gLogStart) / 268);
        l.step = *(u8 *)(mgr + 0x1d); l.phase = *(u8 *)(mgr + 0x1c); l.state = Word(mgr + 0x14) ? Word(Word(mgr + 0x14) + 4) : 0xff;
        u8 w = 0;
        if (l.state == 10)
        {
            u32 res = Single(0x6f1df8), fs = Single(0x124fa0), gfx = Single(0x6f1d50), app2 = Single(0x6f229c);
            switch (l.step)
            {
                case 2:
                    w = (int(Word(res + 0xdc)) > 0) | (Word(res + 0x18) && GAME(0x10efc4, F)(Word(res + 0x18)) ? 2 : 0) | (Word(res + 0x18) && GAME(0x10f0c8, F)(Word(res + 0x18)) ? 4 : 0) |
                        (Word(gfx + 0xc) ? 8 : 0) | (GAME(0x66d168, F)(app2) != 1 ? 16 : 0) | (GAME(0x645608, F)(fs) ? 32 : 0) | (GAME(0x645638, F)(fs) ? 64 : 0);
                    break;
                case 4: w = GAME(0x645608, F)(fs) ? 1 : 0; break;
                case 5: w = (GAME(0x66a904, F)(Word(mgr + 0xb4)) ? 0 : 1) | (GAME(0x636b48, F)(Word(mgr + 0x6c)) ? 0 : 2) | (GAME(0x645608, F)(fs) ? 4 : 0) | (int(Word(res + 0xd8)) > 0 ? 8 : 0); break;
                case 9: w = GAME(0x36175c, int (*)(u32, u32))(Word(mgr + 0x60), 6) ? 0 : 1; break;
                case 10: w = (GAME(0x66d18c, F)(app2) ? 0 : 1) | (*(u8 *)(Word(mgr + 0x88) + 4) ? 0 : 2) | (GAME(0x66a874, F)(Word(mgr + 0xb4)) ? 0 : 4); break;
                case 11: w = GAME(0x62b32c, F)(Word(mgr + 0x54)) ? 0 : 1; break;
                case 12: w = (GAME(0x62b32c, F)(Word(mgr + 0x54)) ? 0 : 1) | (GAME(0x668bb4, F)(Word(mgr + 0x8c)) ? 0 : 2) | (int(Word(res + 0xd8)) > 0 ? 4 : 0) | (GAME(0x630a18, F)(Word(mgr + 0x94)) ? 0 : 8); break;
            }
        }
        static bool loading;
        if (l.state == 10) loading = true;
        l.wait = w;
        FrameLog *p = gLogged ? &gLog[gLogged - 1] : nullptr;
        if (p && p->step == l.step && p->state == l.state && p->wait == w && !(loading && l.state == 2)) gLogFrames[gLogged - 1]++;
        else { gLogFrames[gLogged] = 1; gLogged = gLogged + 1; }
        if (loading && l.state == 2 && GAME(0x1659e8, F)(0) && GAME(0x1659e8, F)(1)) { loading = false; gLogStart = 0; gLogDone = 1; }
    }

    static void LogWrite(void)          // on the menu's thread
    {
        if (gLogDone != 1) return;
        gLogDone = 2;
        File f;
        if (File::Open(f, "swap-times.txt", File::RWC | File::APPEND) != 0) return;
        static char text[400 * 48];
        int n = snprintf(text, sizeof(text), "switch to %uD map %u\n", GAME(0x14db64, u32 (*)(void))() ? 3 : 2, (unsigned)GAME(0x14c25c, u32 (*)(void))());
        for (u32 i = 0; i < gLogged; i++) n += snprintf(text + n, sizeof(text) - n, "%u ms: state %u step %u wait %u, %u frames\n", (unsigned)gLog[i].us / 1000, gLog[i].state, gLog[i].step, gLog[i].wait, gLogFrames[i]);
        f.Write(text, n);
    }
