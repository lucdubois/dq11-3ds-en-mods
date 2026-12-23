// Test on a computer of the 2D/3D place finder (Sources/switch.hpp, spots.dat).
// usage: spots <spots.dat> <map> 3 <x> <y> <z>   |   spots <spots.dat> <map> 2 <cx> <cy> <layer> <floor>
//        spots <spots.dat>                       = there and back from every spot: the way back must end close to the start
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <vector>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64; typedef int8_t s8; typedef int16_t s16; typedef int32_t s32;
#include "../Sources/switch.hpp"
int main(int argc, char **argv)
{
    FILE *f = fopen(argv[1], "rb"); if (!f) return 1;
    std::vector<u64> d(1 << 18); size_t n = fread(d.data(), 1, d.size() * 8, f); fclose(f);
    const u8 *data = (const u8 *)d.data(); const SpotsHead &h = *(const SpotsHead *)data;
    printf("%zu bytes, %u map ids, %u groups, %u spots, %u links\n", n, h.ids, h.groups, h.spots, h.links);
    Place p, q, b; memset(&p, 0, sizeof(p));
    if (argc > 5)
    {
        p.map = atoi(argv[2]); p.mode = argv[3][0] == '3';
        if (p.mode) { p.x = atof(argv[4]); p.y = atof(argv[5]); p.z = atof(argv[6]); }
        else { p.cx = atoi(argv[4]); p.cy = atoi(argv[5]); p.layer = atoi(argv[6]); p.floor = atoi(argv[7]); }
        if (!FindPlace(data, p, q)) { puts("none"); return 0; }
        printf("map %d mode %d locator %d: 3D %g %g %g  2D %d %d layer %d floor %d height %d\n", q.map, q.mode, q.locator, q.x, q.y, q.z, q.cx, q.cy, q.layer, q.floor, q.height);
        return 0;
    }
    const u16 *group = (const u16 *)(data + sizeof(h)); u32 maps = 0, none = 0, trips = 0, far = 0; double worst = 0;
    for (u32 m = 0; m < h.ids; m++)
    {
        if (group[m] >= 0xc000) continue;       // (variants of a map without spots use its links: tested there)
        maps++;
        for (int i = 0; i < 40; i++)
        {
            memset(&p, 0, sizeof(p)); p.map = m; p.mode = 1; p.x = (i * 37) % 80 - 40; p.y = 0; p.z = (i * 53) % 80 - 40;
            if (!FindPlace(data, p, q)) { none++; continue; }
            Place t = q; t.mode = 0; if (!FindPlace(data, t, b)) { none++; continue; }        // from the 2D cell back to 3D...
            Place s = b; s.mode = 1; if (!FindPlace(data, s, q)) { none++; continue; }         // ...and to 2D again: the same cell
            double e = hypot(q.cx - t.cx, q.cy - t.cy); trips++; if (e > 6) far++; if (e > worst) worst = e;
        }
    }
    printf("%u maps, %u trips, %u without an answer, %u came back more than 6 cells away (worst %.0f)\n", maps, trips, none, far, worst);
    return none != 0;
}
