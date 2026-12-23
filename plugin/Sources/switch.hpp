// Switching between 2D and 3D anywhere, not only at churches: finds the place in the other mode that matches the hero's.
// spots.dat holds, for every map that exists in both modes, pairs of places (about one every 3 steps), and for places that
// exist in one mode only (the fields in 3D, the world map in 2D) the nearest way in and out. Layout: see mod/dev/spots/emit.py.
// Shared with the test on a computer (test/spots.cpp).
    struct Place                    // where the hero is or will be
    {
        u16 map; u8 mode, locator;  // mode 0 = 2D, 1 = 3D (the game's numbers); locator 255 = use the position
        float x, y, z;              // 3D
        s32 cx, cy, layer, floor, height;   // 2D: cells of 8 pixels
    };
    struct SpotsHead { char magic[4]; u32 ids, groups, floors, spots, links; };
    struct SpotsGroup { s16 x, z, y, cx, cy; u16 floor; u32 first; u16 count, pad; };
    struct SpotsFloor { s8 layer; u8 floor; s16 height; };
    struct SpotsLink { u16 from; u8 from3D, locator; s16 a[3]; u16 to; s16 b[3]; };

    static void SetFloor(Place &p, const SpotsFloor &f) { p.layer = f.layer; p.floor = f.floor; p.height = f.height; }

    static float Away2D(const Place &p, s32 cx, s32 cy, const SpotsFloor &f)
    {
        float dx = (float)(cx - p.cx), dy = (float)(cy - p.cy);
        return dx * dx + dy * dy + (f.layer != p.layer ? 1e6f : 0.0f) + (f.floor != p.floor ? 400.0f : 0.0f);
    }

    static float Away3D(const Place &p, float x, float y, float z)
    {
        float dx = x - p.x, dy = (y - p.y) * 3.0f, dz = z - p.z;     // another storey is far
        return dx * dx + dy * dy + dz * dz;
    }

    static bool FindPlace(const u8 *data, const Place &p, Place &to)
    {
        const SpotsHead &h = *(const SpotsHead *)data;
        const u16 *group = (const u16 *)(data + sizeof(h));
        const SpotsGroup *groups = (const SpotsGroup *)(data + ((sizeof(h) + h.ids * 2 + 3) & ~3u));
        const SpotsFloor *floors = (const SpotsFloor *)(groups + h.groups);
        const u64 *spots = (const u64 *)(data + (((u32)((const u8 *)(floors + h.floors) - data) + 7) & ~7u));
        const SpotsLink *links = (const SpotsLink *)(spots + h.spots);
        float best = 1e30f;
        memset(&to, 0, sizeof(to));
        to.map = p.map; to.mode = p.mode ? 0 : 1; to.locator = 255;
        if (p.map >= h.ids) return false;
        // the 2D world map and the 3D fields: places set close together, so far from all of them there is no counterpart (small islands)
        const u32 same = group[p.map] >= 0xc000 && group[p.map] != 0xffff ? group[p.map] - 0xc000u : p.map;     // a story variant of that map
        bool close = false;
        for (u32 i = 0; i < h.links; i++)
        {
            const SpotsLink &l = links[i];
            if (l.from != same || l.from3D != p.mode) continue;
            if (l.locator == 254 && !close) { close = true; best = 1e30f; }
            if (close && l.locator != 254) continue;
            float d = p.mode ? Away3D(p, l.a[0] * 0.125f, l.a[1] * 0.125f, l.a[2] * 0.125f) : Away2D(p, l.a[0], l.a[1], floors[l.a[2]]);
            if (d >= best) continue;
            best = d; to.map = l.to;
            if (p.mode) { to.cx = l.b[0]; to.cy = l.b[1]; SetFloor(to, floors[l.b[2]]); }
            else { to.x = l.b[0] * 0.125f; to.y = l.b[1] * 0.125f; to.z = l.b[2] * 0.125f; }
        }
        if (best < 1e30f) return !close || p.mode || best < 64.0f;
        if (group[p.map] < 0xc000)
        {
            const SpotsGroup &g = groups[group[p.map]];
            for (u32 i = 0; i < g.count; i++)
            {
                u64 v = spots[g.first + i];
                u32 way = (u32)(v >> 60) & 3;                                // 0 = both ways, 1 = only from 3D, 2 = only from 2D
                if (way == (p.mode ? 2u : 1u)) continue;
                float x = (g.x + (s32)(v & 2047)) * 0.5f, z = (g.z + (s32)((v >> 11) & 2047)) * 0.5f, y = (g.y + (s32)((v >> 22) & 2047)) * 0.125f;
                s32 cx = g.cx + (s32)((v >> 33) & 1023), cy = g.cy + (s32)((v >> 43) & 1023);
                const SpotsFloor &f = floors[g.floor + ((u32)(v >> 53) & 63)];
                float d = p.mode ? Away3D(p, x, y, z) : Away2D(p, cx, cy, f) + ((v >> 59) & 1 ? 0.0f : 0.5f);     // several 3D places can share a cell: one is marked
                if (d < best) { best = d; to.x = x; to.y = y; to.z = z; to.cx = cx; to.cy = cy; SetFloor(to, f); }
            }
            return best < 1e6f;
        }
        return false;
    }
