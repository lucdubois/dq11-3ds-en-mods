// The options and the code that writes the patch pieces into the game's memory. Shared by the plugin (main.cpp) and by
// the test on a computer (test/host.cpp), which is why memory is reached through MEM(address).
#include <cstring>
#include "patches.inc"

    static const u32 kMagic = 0x31315144;       // "DQ11", then the version of this structure
    static const u32 kVersion = 6;     // 5: the byte "swap" was another option (ZL drew every NPC)
    enum { ZR_HOLD, ZR_TOGGLE, ZR_OFF };

    struct Options
    {
        u32 magic, version;
        u8 tilt, nudge, unused, invert;        // unused: until 1.4 the intro skip, which the translation does itself since v1.1
        u8 fast;                                // 0 = off, else the speed while ZR is held
        u8 catchup, s3d, cull, fade, swap, bars;       // swap: ZL twice switches between 2D and 3D (until 1.2: ZL drew every NPC)
        u8 ff;                                  // fast-forward outside battles while ZR is held, at v[S_FF_SPEED]
        u8 orbit;                               // battles: the C-stick turns the camera, the circle pad zooms
        u8 areas;                               // 3D: draw only the parts of the map in view (areas.hpp, not one of the patch pieces)
        u8 zr;                                  // ZR for the speed-up: ZR_HOLD, ZR_TOGGLE (a press switches it), ZR_OFF (sits in what was padding: version 5 files read 0)
        float v[N_SETTINGS];
    };

    // ---- what is currently written into the game, to take it out again ----
    struct Undo { u32 addr; u16 off, len; };
    static Undo gUndo[160];
    static u8 gSaved[0x4000];
    static u32 gNUndo = 0, gSavedLen = 0;

    static void SetDefaults(Options &o)
    {
        memset(&o, 0, sizeof(o));
        o.magic = kMagic; o.version = kVersion;
        o.tilt = o.nudge = 1;
        o.fast = DEFAULT_SPEED;
        o.catchup = o.s3d = o.cull = o.fade = o.swap = o.areas = 1;
        o.ff = 1;                                   // the battle camera (orbit) is off unless chosen
        for (int i = 0; i < N_SETTINGS; i++) o.v[i] = kSettings[i].def;
    }

    static float Formula(int f, const Options &o)   // the same as FORMULAS in mod/mkweb.py and docs/builder.js
    {
        const float *v = o.v;
        double inv = o.invert ? -1.0 : 1.0, dist = v[S_CULL_DIST];
        double fade = (o.fade && v[S_CULL_FADE] < dist) ? v[S_CULL_FADE] : dist;    // equal = no fade
        switch (f)
        {
        case F_DEAD:  return v[S_DEADZONE];
        case F_SPEED: return (float)(inv * v[S_SPEED] / (1.0 - v[S_DEADZONE]));
        case F_UP:    return v[S_LOOK_UP];
        case F_DOWN:  return -v[S_LOOK_DOWN];
        case F_EX:    return v[S_CS_AMOUNT];
        case F_EY:    return (float)(inv * v[S_CS_AMOUNT]);
        case F_ORBX:  return (float)(-(double)v[S_ORBIT_SPEED] * 65536 / 360 / 30);
        case F_ORBY:  return (float)(-inv * 0.6 * v[S_ORBIT_SPEED] * 65536 / 360 / 30);
        case F_ZOOM:  return (float)(-(double)v[S_ORBIT_ZOOM] / 262144);
        case F_DEPTH: return v[S_DEPTH];
        case F_FF:    return v[S_FF_SPEED];
        case F_LIM:   return (float)(dist * dist);
        case F_FADE:  return (float)(fade * fade);
        case F_K:     return fade < dist ? (float)(255.0 / (dist * dist - fade * fade)) : 0.0f;
        }
        return 0.0f;
    }

    static void TakeOut(void)
    {
        while (gNUndo)
        {
            const Undo &u = gUndo[--gNUndo];
            memcpy(MEM(u.addr), gSaved + u.off, u.len);
        }
        gSavedLen = 0;
    }

    static void PutIn(int piece, const Options &o)
    {
        const Piece &pc = kPieces[piece];
        for (u32 i = 0; i < pc.count; i++)
        {
            const Rec &r = kRecs[kRecList[pc.first + i]];
            if (gNUndo >= sizeof(gUndo) / sizeof(gUndo[0]) || gSavedLen + r.len > sizeof(gSaved)) return;   // cannot happen with the tables as made
            memcpy(gSaved + gSavedLen, MEM(r.addr), r.len);
            gUndo[gNUndo].addr = r.addr; gUndo[gNUndo].off = gSavedLen; gUndo[gNUndo].len = r.len; gNUndo++;
            gSavedLen += (r.len + 3) & ~3;
            memcpy(MEM(r.addr), kBlob + r.off, r.len);
            for (u32 h = 0; h < r.nholes; h++)
            {
                float f = Formula(kHoles[r.hole + h].formula, o);
                memcpy(MEM(r.addr + kHoles[r.hole + h].off), &f, 4);
            }
        }
    }

    static int S3dPiece(const Options &o)
    {
        int kind = !o.s3d ? K_NONE : !o.cull ? K_BOTH : K_CULL;
        return kS3d[kind][o.s3d && o.bars][o.catchup ? 1 : 0][o.ff && o.zr != ZR_OFF ? 1 : 0];
    }

    static void PutAllIn(const Options &o)      // takes out what was there, puts in what the options ask for
    {
        int fast = 0;
        for (int i = 0; i < N_SPEEDS; i++) if (o.fast == kSpeeds[i]) fast = i + 1;
        TakeOut();
        PutIn(kStd[(o.tilt ? 2 : 0) | (o.nudge ? 1 : 0)], o);
        PutIn(kFast[o.zr == ZR_OFF ? 0 : fast], o);
        PutIn(kOrbit[o.orbit ? 1 : 0], o);
        PutIn(kToggle[o.zr == ZR_TOGGLE ? 1 : 0], o);
        PutIn(S3dPiece(o), o);
    }
