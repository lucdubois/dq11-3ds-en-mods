// Test on a computer of the part of the plugin that writes the patches (Sources/patch.hpp): see test/run.py.
// usage: host <code.bin> <out.bin> <options>...   options = 14 digits (tilt nudge skip invert fast catchup s3d cull fade swap bars fast-forward orbit zr: 0 hold, 1 toggle, 2 off)
//        then the numbers; every set is applied in turn to the same memory, as the plugin does when options change.
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <vector>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32;
static std::vector<u8> gMem;
#define MEM(a) ((void *)(gMem.data() + ((a) - 0x100000)))
#include "../Sources/patch.hpp"
int main(int argc, char **argv)
{
    FILE *f = fopen(argv[1], "rb"); if (!f) return 1;
    fseek(f, 0, SEEK_END); gMem.resize(ftell(f)); fseek(f, 0, SEEK_SET);
    if (fread(gMem.data(), 1, gMem.size(), f) != gMem.size()) return 1;
    fclose(f);
    for (int a = 3; a + N_SETTINGS < argc; a += 1 + N_SETTINGS)
    {
        Options o; SetDefaults(o);
        const char *d = argv[a];
        u8 *fld[] = {&o.tilt, &o.nudge, &o.skipIntro, &o.invert, &o.fast, &o.catchup, &o.s3d, &o.cull, &o.fade, &o.swap, &o.bars, &o.ff, &o.orbit, &o.zr};
        for (int i = 0; i < 14; i++) *fld[i] = d[i] - '0';
        for (int i = 0; i < N_SETTINGS; i++) o.v[i] = (float)atof(argv[a + 1 + i]);
        PutAllIn(o);
    }
    f = fopen(argv[2], "wb"); fwrite(gMem.data(), 1, gMem.size(), f); fclose(f);
    return 0;
}
