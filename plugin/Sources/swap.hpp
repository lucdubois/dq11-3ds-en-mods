// ZL pressed twice quickly: the switch itself, on the game's own thread (called from DQ_OnFrame). It does what the game's church does (SetDisplayMode, then
// loading the map again), but asks for a position instead of the church's door.
extern "C" const u8 kSpots[];

    enum { SW_IDLE, SW_FADE, SW_LEAVE, SW_LOAD, SW_ARRIVE };
    enum { MSG_NONE, MSG_NO_PLACE, MSG_BUSY, MSG_DUAL, MSG_VEHICLE };
    static volatile u8 gSwapMessage = MSG_NONE;

    struct JumpRequest              // what the game's LoadField (0x165b14) fills in
    {
        u8 one, pad1; u16 map; u8 locator, type, pad2[2]; u32 all;
        float pos[3], dir[3]; u32 zero; s32 cx, cy; u8 dir2D, pad3[3]; s32 layer, height, floor;
        u8 mode, vehicle, vehicle2, zero2; float fade; u32 rest[6];
    };
    static_assert(sizeof(JumpRequest) == 0x60, "the game's structure");

    #define GAME(address, type) ((type)(address))
    static u32 Word(u32 a) { return *(u32 *)a; }

    static u32 Actor(u32 handle)    // the game's handles: slot number in the low 11 bits, a serial number above
    {
        const u32 *slot = (const u32 *)(0x7b80c0 + 8 * (handle & 0x7ff));
        return slot[1] == handle >> 11 ? slot[0] : 0;
    }

    static u32 Manager(void)
    {
        u32 app = Word(0x7be300);
        return app ? Word(app + 8) : 0;
    }

    static bool Walking(u32 mgr)    // the hero walks about: no loading, battle, menu, conversation or cutscene
    {
        if (!mgr || *(u8 *)(mgr + 0x3c) || Word(mgr + 0x1c) != 0x13 || *(u16 *)(mgr + 0x44)) return false;
        u32 machine = Word(mgr + 0x14), scene = Word(mgr + 0x6c);
        if (!machine || Word(machine + 4) != 2 || !scene || !Word(mgr + 0x48) || !Word(mgr + 0xb4)) return false;
        return !GAME(0x636afc, int (*)(u32))(scene);        // an event script is running
    }

    static void Fade(bool out, u32 frames)
    {
        for (u32 screen = 0; screen < 2; screen++) GAME(out ? 0x14a9ac : 0x14868c, void (*)(u32, u32, u32))(screen, frames, 1);
    }

    static u32 FreeCamera(u32 mgr)  // the camera that follows the hero in 3D, 0 = another one is on (2D, rooms with a fixed camera)
    {
        u32 cams = Word(mgr + 0x74);
        return cams && *(u8 *)(cams + 0x6c) == 13 ? Word(cams + 0x40) : 0;
    }

    static bool FadeDone(void) { return GAME(0x1659e8, int (*)(u32))(0) && GAME(0x1659e8, int (*)(u32))(1); }

    // The game looks at what it is loading once per frame, and holds frames to 30 per second (at least 25 ms after the last picture, then
    // the screen's next refresh). With the screens black there is nothing to show at a steady pace.
    static void Hurry(bool on)
    {
        *(vu32 *)0x104ecc = on ? 0 : 24999;     // microseconds: 0x104dc0 sleeps until then
        *(vu32 *)0x108504 = on ? 0 : 33332;     // 0x108430 waits for the refresh when less than this has passed,
        static u8 always = 0;                   // or always when this byte of the frame manager is set
        u8 *flag = (u8 *)Word(0x7be358) + 0x1f1;
        if (on) { always = *flag; *flag = 0; } else *flag = always;
    }

#ifdef SWAP_TIMING
    #include "swaptime.hpp"
#endif

    static void SwapFrame(bool enabled)
    {
        static u8 state = SW_IDLE, wait;
        static bool held;
        static Place to;
        static JumpRequest req;
        static u64 since;
        static float angle, facing[3];  // where the camera and the hero looked in 3D when it was last left
        static u8 facing2D;             // the same for the hero, as sent to 2D
        static bool hadAngle = false;
        static s8 aim = 0;              // on arrival the camera goes: 1 = behind the hero, 2 = to 'angle'
        u32 mgr = Manager();
        if (state != SW_IDLE)
        {
            u32 machine = mgr ? Word(mgr + 0x14) : 0, now = machine ? Word(machine + 4) : 0;
            wait++;
            if (state == SW_FADE)
            {
                if (!Walking(mgr)) { state = SW_IDLE; if (now == 2) Fade(false, 5); }       // something else came first
                else if (wait > 2 && FadeDone())
                {
                    GAME(0x14e060, void (*)(u32))(to.mode);         // SetDisplayMode
                    GAME(0x1a342c, void (*)(u32, void *))(mgr, &req);
                    state = SW_LEAVE; wait = 0;
                    Hurry(true);
                    since = svcGetSystemTick();
                }
            }
            else if (state == SW_LEAVE && now == 10)
            {
                *(float *)(mgr + 0x20) = 0.2f;      // its step 1 waits 0.2 s, for a fade that is already over
                if (*(u8 *)(mgr + 0x1d) > 1) state = SW_LOAD;
            }
            else if (now == 10)
            {
                u32 glass = Word(mgr + 0x2c), frames = (svcGetSystemTick() - since) / (268111856 / 30);
                // the hourglass comes after 150 frames of loading: keep that at 5 seconds
                if (glass && Word(glass) == 0x7654c4) *(s32 *)(glass + 8) = frames < 150 ? 150 - frames : 0;
                svcSleepThread(1000000);            // leave the time to the loading thread
            }
            else if (state != SW_ARRIVE && now != 10 && (state == SW_LOAD || wait > 30))
            {
                Hurry(false);
                state = SW_ARRIVE; wait = 0;
                // the game doesn't set the camera's angle after such a jump: what is left of the last view was turned round every other time
                u32 cam = aim ? FreeCamera(mgr) : 0;
                if (cam && aim == 2) GAME(0x442cd0, void (*)(u32, u32, float))(cam, 1, angle);
                else if (cam) GAME(0x4424c0, void (*)(u32, u32))(cam, 1);
            }
            if (state == SW_ARRIVE && (!FadeDone() || wait > 3))
            {
                if (!FadeDone()) Fade(false, 5);        // the game's own takes 10 frames; without one (a scene starts dark) leave it alone
                state = SW_IDLE;
            }
            return;
        }
        u32 pad = Word(0x7be370);
        bool now = pad && (Word(pad + 0xc) & 0x10000), pressed = now && !held;
        held = now;
        static u64 firstTap = 0;        // 0 = none
        if (!enabled || !Walking(mgr)) { firstTap = 0; return; }
        if (!pressed) return;
        u64 tap = svcGetSystemTick();
        if (!firstTap || tap - firstTap > 268111856u / 100 * 45) { firstTap = tap; return; }    // the second press within 0.45 s of the first
        firstTap = 0;
        u32 world = Word(mgr + 0x48), mode = GAME(0x14db64, u32 (*)(void))();
        if (mode > 1) { gSwapMessage = MSG_DUAL; return; }
        u8 vehicle = *(u8 *)(world + 0x281);
        if (vehicle && vehicle != 0xff) { gSwapMessage = MSG_VEHICLE; return; }
        u32 actor = Actor(Word(world + (mode ? 0x14 : 0x18)));
        if (!actor) return;
        Place p;
        memset(&p, 0, sizeof(p));
        p.map = GAME(0x14c25c, u32 (*)(void))(); p.mode = mode;
        memset(&req, 0, sizeof(req));
        if (mode)
        {
            const float *v = (const float *)(actor + 0x9c);
            p.x = v[0]; p.y = v[1]; p.z = v[2];
            float d[3];
            GAME(0x634418, void (*)(float *, u32))(d, world);
            req.dir2D = fabsf(d[0]) > fabsf(d[2]) ? (d[0] > 0 ? 2 : 6) : d[2] > 0 ? 4 : 0;
            req.dir[2] = 1;
            u32 cam = FreeCamera(mgr);
            memcpy(facing, d, sizeof(d)); facing2D = req.dir2D;
            hadAngle = cam != 0;
            if (cam) angle = *(float *)(cam + 0x118);
        }
        else
        {
            p.cx = Word(actor + 0x78); p.cy = Word(actor + 0x7c); p.height = Word(actor + 0xac); p.floor = Word(actor + 0xb0); p.layer = Word(actor + 0xb4);
            static const s8 kSin[8] = {0, 1, 1, 1, 0, -1, -1, -1};      // 0 = away from the viewer, then clockwise
            int d = *(u8 *)(actor + 0x80) & 7;
            req.dir2D = d;
            req.dir[0] = kSin[d]; req.dir[2] = -kSin[(d + 2) & 7];
        }
        // straight back after a switch: to the very place it was made from
        static Place from, there;       // where the last switch was made, and where it led
        bool back = there.map == p.map && there.mode == p.mode && from.mode != p.mode && there.locator == 1 &&
            (p.mode ? Away3D(p, there.x, there.y, there.z) < 4.0f : there.layer == p.layer && there.floor == p.floor && (there.cx - p.cx) * (there.cx - p.cx) + (there.cy - p.cy) * (there.cy - p.cy) <= 9);
        if (back) { to = from; to.locator = 255; }
        else if (!FindPlace(kSpots, p, to)) { gSwapMessage = MSG_NO_PLACE; return; }
        aim = to.mode ? (back && hadAngle ? 2 : 1) : 0;
        if (to.mode && back && req.dir2D == facing2D) memcpy(req.dir, facing, sizeof(facing));     // he hasn't turned in 2D: exactly as he stood
        from = p; there = to;
        there.locator = 1;                      // 1 = a switch was made (for a numbered entrance the table has its position too)
        req.one = 1; req.map = to.map; req.locator = to.locator; req.type = 255; req.all = 0x0fffffff;
        req.pos[0] = to.x; req.pos[1] = to.y; req.pos[2] = to.z;
        req.cx = to.cx; req.cy = to.cy; req.layer = to.layer; req.height = to.height; req.floor = to.floor;
        req.mode = 0xff; req.fade = 0.8f;
    #ifdef SWAP_TIMING
        LogStart();
    #endif
        Fade(true, 4);
        u32 sound = 0;
        GAME(0x6f1df8, void (*)(u32 *))(&sound);
        GAME(0x1ee7ec, void (*)(u32, u32, float))(sound, 0, 0.1f);      // sound effects: the game lets them fade for 0.2 s before it frees them
        wait = 0; state = SW_FADE;
    }

    static void SwapMessages(void)      // on the menu's thread
    {
        static const char *const kText[] = {"", "This place has no counterpart in the other mode.", "", "Here the game shows both modes already.", "Not while riding."};
        u8 m = gSwapMessage;
        if (!m) return;
        gSwapMessage = MSG_NONE;
        OSD::Notify(kText[m]);
    }
