// Dragon Quest XI (3DS) mods as a Luma3DS / Azahar 3GX plugin: the same patches as build.py and the web builder,
// written into the running game, with a menu (Select) to switch them and change their numbers while playing.
// The patch bytes come from patches.inc (python3 mod/mkplugin.py <game>).
#include <3ds.h>
#include "csvc.h"
#include <CTRPluginFramework.hpp>
#include <algorithm>
#include <cmath>
#include <string>
#include <vector>

extern "C" void DQ_FrameHook(void);
extern "C" void DQ_OnFrame(void);

namespace CTRPluginFramework
{
    static const char *kConfigFile = "dq11mods.cfg";

#define MEM(a) ((void *)(a))
#include "patch.hpp"

    static Options gOpt;
    static volatile bool gPending = false;      // options changed: the game applies them at its next frame
    static bool gGameOk = false;

#include "areas.hpp"
#include "title.hpp"
#include "switch.hpp"
#include "swap.hpp"
#include "cache.hpp"

    static void Apply(void)     // only between two frames of the game, or before it starts
    {
        static int last = -1;
        int s3d = S3dPiece(gOpt);
        if (s3d != last) memset((void *)0x839fc8, 0, 0x18);     // the 3D and catch-up code's own memory, as at game start
        last = s3d;
        static int lastToggle = -1;
        if (gOpt.zr != lastToggle) *(u8 *)0x839fc6 = 0;   // the ZR switch's own byte: starts off
        lastToggle = gOpt.zr;
        PutAllIn(gOpt);
        if (gOpt.s3d && gOpt.areas) AreasPatch();
        if (gOpt.s3d) TitlePatch();
        svcFlushEntireDataCache();
        svcInvalidateEntireInstructionCache();
    }

    // ---- the game side ----
    static u32 Crc32(const u8 *p, u32 n)
    {
        static u32 table[256];
        if (!table[1])
            for (u32 i = 0; i < 256; i++)
            {
                u32 c = i;
                for (int k = 0; k < 8; k++) c = (c >> 1) ^ (c & 1 ? 0xedb88320u : 0);
                table[i] = c;
            }
        u32 c = 0xffffffffu;
        while (n--) c = table[(c ^ *p++) & 0xff] ^ (c >> 8);
        return ~c;
    }

    static u32 Branch(u32 from, u32 to, bool link) { return (link ? 0xeb000000u : 0xea000000u) | (((to - from - 8) >> 2) & 0xffffffu); }

    static void InstallFrameHook(void)
    {
        // 0x5b1d40 is a second, identical copy of the function at 0x5b0430: send it there, which frees its body.
        // The 3D and catch-up pieces do the same and live in that body; its last words hold our jump to the plugin.
        const u32 kCopy = 0x5b1d40, kFirst = 0x5b0430, kVeneer = 0x5b22cc, kCall = 0x1021e8, kTarget = 0x10490c;
        if (*(u32 *)kCall != Branch(kCall, kTarget, true)) return;
        *(u32 *)kCopy = Branch(kCopy, kFirst, false);
        ((u32 *)kVeneer)[0] = 0xe51ff004;           // ldr pc, [pc, #-4]
        ((u32 *)kVeneer)[1] = (u32)&DQ_FrameHook;
        *(u32 *)kCall = Branch(kCall, kVeneer, true);
        u32 *load = (u32 *)0x56faac;                // the loading thread's 'read this file': see cache.hpp
        if (load[0] != 0xe92d4ff0 || load[1] != 0xe24dd064) return;
        load[0] = 0xe51ff004;
        load[1] = (u32)&DQ_LoadFile;
    }

    static bool LoadOptions(void)
    {
        File f;
        Options o;
        if (File::Open(f, kConfigFile, File::READ) != 0) return false;
        bool ok = f.Read(&o, sizeof(o)) == 0 && o.magic == kMagic && (o.version == kVersion || o.version == 5);
        f.Close();
        if (!ok) return false;
        if (o.version == 5) { o.version = kVersion; o.swap = 1; }
        for (int i = 0; i < N_SETTINGS; i++)
            if (!(o.v[i] >= kSettings[i].min && o.v[i] <= kSettings[i].max)) o.v[i] = kSettings[i].def;
        gOpt = o;
        return true;
    }

    static void SaveOptions(void)
    {
        File f;
        if (File::Open(f, kConfigFile, File::RWC) != 0) return;
        f.Write(&gOpt, sizeof(gOpt));
        f.Close();
    }

    // Called before the game starts
    void    PatchProcess(FwkSettings &settings)
    {
        // The C-stick, ZL and ZR come from a service (ir:rst) that takes one client only. Left to itself the framework opens
        // it before the game can, and the game then never sees them. This makes the framework read the game's input instead.
        settings.UseGameHidMemory = true;
        settings.AreN3DSButtonsAvailable = false;
        SetDefaults(gOpt);
        if ((u32)Process::GetTitleID() != 0x00199200) return;
        Process::ProtectMemory(0x100000, 0x1000);       // makes the whole game writable
        u32 fits = (1u << N_VERSIONS) - 1;              // the versions of the translation this game can still be
        for (u32 i = 0; i < sizeof(kCheck) / sizeof(kCheck[0]); i++)
        {
            const u32 crc = Crc32((const u8 *)kCheck[i][0], kCheck[i][1]);
            for (u32 n = 0; n < N_VERSIONS; n++) if (crc != kCheck[i][2 + n]) fits &= ~(1u << n);
        }
        if (!fits) return;
        gGameOk = true;
        LoadOptions();
        InstallFrameHook();
        Apply();
    }

    void    OnProcessExit(void) {}

    // ---- the menu ----
    struct Toggle { const char *label; u8 Options::*field; const char *note; };
    static const Toggle kToggles[] =
    {
        {"Camera tilt", &Options::tilt, "The C-stick also moves the camera up and down."},
        {"Springy nudge", &Options::nudge, "Where the camera is fixed (cutscenes, some rooms, battles if the battle camera is off), the C-stick nudges the view and it springs back."},
        {"Invert up and down", &Options::invert, "For the tilt, the nudge and the battle camera."},
        {"Battle camera", &Options::orbit, "In battle the C-stick turns the camera around the enemies, and the circle pad up and down zooms in and out on a spring. Battle menus are then used with the d-pad only."},
        {"Maintain game speed on slowdowns", &Options::catchup, "The game slows down when it cannot keep 30 frames per second. With this it stays at normal speed, with less smooth motion."},
        {"3D slider works", &Options::s3d, "New 3DS only. Draws a second picture for the right eye. Busy towns drop to 20 frames per second."},
        {"Draw only the map in view", &Options::areas, "With 3D: skips the parts of the map outside the picture, so busy towns run faster. Looks the same. Takes a few seconds to start working in a new place."},
        {"Leave out far NPCs", &Options::cull, "With 3D, only in towns and dungeons that are busy and actually running slowly. Never in cutscenes, battles or out in the fields."},
        {"Fade far NPCs", &Options::fade, "Instead of popping in and out."},
        {"Timing bars", &Options::bars, "With 3D: CPU, GPU and frame time on the bottom screen, 4 pixels per millisecond."},
        {"Switch 2D/3D: tap ZL twice", &Options::swap, "Tap ZL twice quickly while walking around to go from 3D to 2D or back, anywhere, not only at churches. You arrive at the matching spot, or the nearest one there is."},
    };
    enum { T_TILT, T_NUDGE, T_INVERT, T_ORBIT, T_CATCHUP, T_S3D, T_AREAS, T_CULL, T_FADE, T_BARS, T_SWAP, N_TOGGLES };
    static MenuEntry *gToggle[N_TOGGLES], *gNumber[N_SETTINGS], *gFast, *gForward, *gZr;

    static void RefreshNames(void)
    {
        for (int i = 0; i < N_TOGGLES; i++)
            gToggle[i]->Name() = std::string(kToggles[i].label) + (gOpt.*kToggles[i].field ? ": ON" : ": off");
        for (int i = 0; i < N_SETTINGS; i++)
            if (gNumber[i]) gNumber[i]->Name() = std::string(kSettings[i].name) + ": " + Utils::Format("%g", gOpt.v[i]);
        static const char *const kZr[] = {"hold", "toggle", "off"};
        gZr->Name() = std::string("Fast forward (ZR): ") + kZr[gOpt.zr <= ZR_OFF ? gOpt.zr : 0];
        gFast->Name() = "Fast-forward in battles: " + (gOpt.fast ? Utils::Format("%dx", gOpt.fast) : std::string("off"));
        gForward->Name() = "Fast-forward elsewhere: " + (gOpt.ff ? Utils::Format("%dx", (int)gOpt.v[S_FF_SPEED]) : std::string("off"));
    }

    static void Changed(void)
    {
        SaveOptions();
        RefreshNames();
        gPending = true;
    }

    static void OnToggle(MenuEntry *entry)
    {
        const Toggle &t = kToggles[(int)(intptr_t)entry->GetArg()];
        gOpt.*t.field = !(gOpt.*t.field);
        Changed();
    }

    static void OnFast(MenuEntry *entry)
    {
        int i = 0;
        while (i < N_SPEEDS && kSpeeds[i] != gOpt.fast) i++;
        gOpt.fast = i >= N_SPEEDS ? kSpeeds[0] : i + 1 < N_SPEEDS ? kSpeeds[i + 1] : 0;    // off, 2, 3, 4, off...
        Changed();
    }

    static void OnZr(MenuEntry *entry)
    {
        gOpt.zr = gOpt.zr == ZR_OFF ? ZR_HOLD : gOpt.zr == ZR_HOLD ? ZR_TOGGLE : ZR_OFF;     // off, hold, toggle, off...
        Changed();
    }

    static void OnForward(MenuEntry *entry)
    {
        const Setting &s = kSettings[S_FF_SPEED];
        if (!gOpt.ff) { gOpt.ff = 1; gOpt.v[S_FF_SPEED] = s.min; }                 // off, 2, 3, 4, off...
        else if (gOpt.v[S_FF_SPEED] + 1 <= s.max) gOpt.v[S_FF_SPEED] += 1;
        else gOpt.ff = 0;
        Changed();
    }

    static void OnNumber(MenuEntry *entry)
    {
        int i = (int)(intptr_t)entry->GetArg();
        const Setting &s = kSettings[i];
        Keyboard kb(std::string(s.name) + Utils::Format("\n%g to %g (normally %g)", s.min, s.max, s.def));
        float f = gOpt.v[i];
        if (kb.Open(f, f) < 0) return;
        gOpt.v[i] = f < s.min ? s.min : f > s.max ? s.max : f;
        Changed();
    }

    static void OnDefaults(MenuEntry *entry)
    {
        if (!MessageBox("Put every option back to normal?", DialogType::DialogYesNo)()) return;
        SetDefaults(gOpt);
        Changed();
    }

    static MenuEntry *NewToggle(int i)
    {
        gToggle[i] = new MenuEntry(kToggles[i].label, nullptr, OnToggle, kToggles[i].note);
        gToggle[i]->SetArg((void *)(intptr_t)i);
        return gToggle[i];
    }

    static MenuEntry *NewNumber(int i)
    {
        gNumber[i] = new MenuEntry(kSettings[i].name, nullptr, OnNumber);
        gNumber[i]->SetArg((void *)(intptr_t)i);
        return gNumber[i];
    }

    static void InitMenu(PluginMenu &menu)
    {
        MenuFolder *camera = new MenuFolder("Camera");
        *camera += NewToggle(T_TILT);
        *camera += NewNumber(S_LOOK_UP);
        *camera += NewNumber(S_LOOK_DOWN);
        *camera += NewNumber(S_SPEED);
        *camera += NewNumber(S_DEADZONE);
        *camera += NewToggle(T_NUDGE);
        *camera += NewNumber(S_CS_AMOUNT);
        *camera += NewToggle(T_ORBIT);
        *camera += NewNumber(S_ORBIT_SPEED);
        *camera += NewNumber(S_ORBIT_ZOOM);
        *camera += NewToggle(T_INVERT);
        menu += camera;

        MenuFolder *speed = new MenuFolder("Speed");
        gZr = new MenuEntry("Fast forward (ZR)", nullptr, OnZr, "How ZR speeds the game up. hold: while ZR is held. toggle: one press turns it on, the next press turns it off. off: ZR does nothing. Press A here to change.");
        *speed += gZr;
        gFast = new MenuEntry("Fast-forward in battles", nullptr, OnFast, "Speed in battle. Press A here to change the speed or turn it off.");
        *speed += gFast;
        gForward = new MenuEntry("Fast-forward elsewhere", nullptr, OnForward, "Speed outside battles: walking around, menus, conversations and cutscenes. Music and movies keep their speed. Press A here to change the speed or turn it off.");
        *speed += gForward;
        *speed += NewToggle(T_CATCHUP);
        menu += speed;

        MenuFolder *s3d = new MenuFolder("Stereoscopic 3D", "New 3DS only.");
        *s3d += NewToggle(T_S3D);
        *s3d += NewNumber(S_DEPTH);
        *s3d += NewToggle(T_AREAS);
        *s3d += NewToggle(T_CULL);
        *s3d += NewNumber(S_CULL_DIST);
        *s3d += NewToggle(T_FADE);
        *s3d += NewNumber(S_CULL_FADE);
        *s3d += NewToggle(T_BARS);
        menu += s3d;

        menu += NewToggle(T_SWAP);
        menu += new MenuEntry("Back to normal settings", nullptr, OnDefaults);
        RefreshNames();
    }

    int     main(void)
    {
        PluginMenu *menu = new PluginMenu("Dragon Quest XI mods", 1, 4, 1,
            "2D/3D switch, camera tilt, fast battles, stereoscopic 3D and more for Dragon Quest XI with the World Tree Translation patch (v1 or v1.1).\nChanges take effect as soon as the menu is closed.");
        menu->SynchronizeWithFrame(true);
        menu->ShowWelcomeMessage(false);
        if (gGameOk)
        {
            InitMenu(*menu);
            *menu += AreasBuild;
            *menu += SwapMessages;
#ifdef SWAP_TIMING
            *menu += LogWrite;
#endif
            OSD::Notify("DQ11 mods on. Select: menu");
        }
        else
            OSD::Notify("DQ11 mods: not the expected game version, or a code.ips is in use. Nothing changed.", Color::Red);
        menu->Run();
        delete menu;
        return (0);
    }
}

void DQ_OnFrame(void)       // on the game's own thread, once per frame
{
    using namespace CTRPluginFramework;
    if (gPending)
    {
        gPending = false;
        Apply();
    }
#ifdef SWAP_TIMING
    LogFrame();
#endif
    gCacheOn = gGameOk && gOpt.swap;
    SwapFrame(gGameOk && gOpt.swap);
}
