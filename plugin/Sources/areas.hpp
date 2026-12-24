// Draw only the parts of the map that are in view (3D only, where the graphics chip has everything to draw twice).
// The game draws the whole map every frame: its parts are grouped by material, each one spread over the whole place. Here every part's
// triangles are sorted once by place (same triangles, other order, written back over the part's own index data in video memory), and from
// then on only the runs of triangles whose boxes touch the view are drawn.
// DQ_Areas runs on the game's thread, called by 'queue' with the finished 3D lists, before the right eye's copies are made from them.
// AreasBuild runs on the plugin's thread.
extern "C" void DQ_ListHook(void);
extern "C" u32 DQ_Areas(u32 *list, u32 jobs, float turn, float move);

struct Area { float c[3], h[3]; u32 first, count; };            // box (middle, half size), points
struct Part
{
    u32 block, index, points;                                   // the draw block's address and its words 4 and 6
    u32 idx, vtx, stride;                                       // where index and position data are, as the CPU sees them
    u32 at, was, now, vword;                                    // one word of the index data, before and after sorting; one word of a position
    u16 area, areas; u8 state, tries; u32 seen;
};
enum { P_NEW, P_BUILDING, P_SENDING, P_SENT, P_READY, P_WHOLE };
enum { N_PARTS = 512, N_AREAS = 8192, MAX_POINTS = 30000, AREA_TRIS = 32, UNIT_TRIS = 8 };
static Part gParts[N_PARTS]; static int gNParts = 0;
static Area gAreas[N_AREAS]; static int gNAreas = 0;
static u32 gTick = 1000, gSentAt = 0, gSent = 0, gResetAt = 0;
static volatile int gJob = 0;                                   // 0 free, 1 asked for, 2 done
static Part *gJobPart; static int gJobAreas;
static volatile bool gFull = false;                             // no room for another part or area
static u16 gIdx[MAX_POINTS], gOut[MAX_POINTS], gUnit[MAX_POINTS / 3 + 1], gTri[MAX_POINTS / 3];
static float gMid[MAX_POINTS / 3][3];

static inline u32 Virt(u32 phys) { return phys - 0x18000000u < 0x600000u ? phys + 0x07000000u : phys - 0x20000000u < 0x07000000u ? phys + 0x10000000u : 0; }

// ---- sorting (plugin's thread) ----
static void AreasBuild(void)
{
    if (gJob != 1) return;
    Part &p = *gJobPart;
    const u32 n = p.points, tris = n / 3; const bool wide = p.index >> 31;
    if (wide) for (u32 i = 0; i < n; i++) gIdx[i] = ((const vu16 *)p.idx)[i];
    else for (u32 i = 0; i < n; i++) gIdx[i] = ((const vu8 *)p.idx)[i];
    auto at = [&](u32 point, int a) { return ((const volatile float *)(p.vtx + gIdx[point] * p.stride))[a]; };
    gJobAreas = 0;
    const bool sort = wide && tris > AREA_TRIS;
    // units: up to 8 triangles in a row that hang together stay together, so the GPU can go on using their shared corners twice
    u32 units = 0;
    for (u32 t = 0; t < tris; t++)
    {
        bool joins = false;
        if (units && t - gUnit[units - 1] < UNIT_TRIS)
            for (u32 i = 3 * gUnit[units - 1]; i < 3 * t && !joins; i++) joins = gIdx[i] == gIdx[3 * t] || gIdx[i] == gIdx[3 * t + 1] || gIdx[i] == gIdx[3 * t + 2];
        if (!joins) { gTri[units] = units; gUnit[units++] = t; }
    }
    gUnit[units] = tris;
    for (u32 u = 0; u < units; u++)
        for (int a = 0; a < 3; a++)
        {
            float v = 0;
            for (u32 i = 3 * gUnit[u]; i < 3u * gUnit[u + 1]; i++) v += at(i, a);
            gMid[u][a] = v / (3 * (gUnit[u + 1] - gUnit[u]));
        }
    u32 done = 0;                                               // points written so far
    struct { u32 lo, hi; } stack[32]; int sp = 0;
    stack[sp].lo = 0; stack[sp++].hi = units;
    while (sp)
    {
        u32 lo = stack[--sp].lo, hi = stack[sp].hi;
        u32 size = 0; for (u32 i = lo; i < hi; i++) size += gUnit[gTri[i] + 1] - gUnit[gTri[i]];
        if (sort && size > AREA_TRIS && hi - lo > 1)            // halve along the longest side
        {
            float mn[3], mx[3]; int ax = 0;
            for (int a = 0; a < 3; a++)
            {
                mn[a] = mx[a] = gMid[gTri[lo]][a];
                for (u32 i = lo + 1; i < hi; i++) { float v = gMid[gTri[i]][a]; if (v < mn[a]) mn[a] = v; if (v > mx[a]) mx[a] = v; }
                if (mx[a] - mn[a] > mx[ax] - mn[ax]) ax = a;
            }
            u32 mid = (lo + hi) / 2;
            std::nth_element(gTri + lo, gTri + mid, gTri + hi, [ax](u16 x, u16 y) { return gMid[x][ax] < gMid[y][ax] || (gMid[x][ax] == gMid[y][ax] && x < y); });
            stack[sp].lo = mid; stack[sp++].hi = hi;            // lower half first, so areas come out in order
            stack[sp].lo = lo; stack[sp++].hi = mid;
            continue;
        }
        if (gNAreas + gJobAreas >= N_AREAS) { gJobAreas = 0; gFull = true; gJob = 2; return; }      // no room: the part stays whole for now
        std::sort(gTri + lo, gTri + hi);                        // the game's own order within an area
        Area &r = gAreas[gNAreas + gJobAreas++];
        float mn[3], mx[3];
        r.first = done;
        for (u32 i = lo; i < hi; i++)
            for (u32 q = 3 * gUnit[gTri[i]]; q < 3u * gUnit[gTri[i] + 1]; q++)
            {
                for (int a = 0; a < 3; a++)
                {
                    float v = at(q, a);
                    if (done == r.first) mn[a] = mx[a] = v; else if (v < mn[a]) mn[a] = v; else if (v > mx[a]) mx[a] = v;
                }
                gOut[done++] = gIdx[q];
            }
        for (int a = 0; a < 3; a++) { r.c[a] = (mn[a] + mx[a]) / 2; r.h[a] = (mx[a] - mn[a]) / 2; }
        r.count = done - r.first;
    }
    p.at = (p.idx + 3) & ~3u; p.was = p.now = *(vu32 *)p.at;    // a word that tells the sorted data from the game's own
    if (sort)
        for (u32 i = (p.at - p.idx) / 2; i + 1 < n; i += 2)
        {
            u32 a = gIdx[i] | gIdx[i + 1] << 16, b = gOut[i] | gOut[i + 1] << 16;
            if (a != b) { p.at = p.idx + 2 * i; p.was = a; p.now = b; break; }
        }
    p.vword = *(vu32 *)p.vtx;
    gJob = 2;
}

// ---- each frame (game's thread) ----
static float gCon[96][4];                                       // vertex shader constants, each as w, z, y, x
static Part *FindPart(u32 block, const u32 *b, const u32 (*calls)[2], int ncalls)
{
    for (int i = 0; i < gNParts; i++)
        if (gParts[i].block == block)
        {
            Part &p = gParts[i];
            if (p.index == b[4] && p.points == b[6]) return &p;
            if (gJob) return nullptr;                           // not while the other thread is at work
            gParts[i] = gParts[--gNParts];                      // another map
            if (gJobPart == &gParts[gNParts]) gJobPart = &gParts[i];
            break;
        }
    if (gNParts == N_PARTS) gFull = true;
    if (gNParts == N_PARTS || gJob == 1) return nullptr;
    // the vertex layout is set by one of the last blocks called before the draw
    for (int k = ncalls - 1; k >= 0 && k >= ncalls - 8; k--)
    {
        const u32 *q = (const u32 *)Virt(calls[k & 7][0]), *end = q + 2 * calls[k & 7][1];
        if (!q || calls[k & 7][1] > 256) continue;
        u32 r[16]; u32 have = 0;
        while (q < end)
        {
            u32 h = q[1], n = (h >> 20) & 0xff, reg = h & 0xffff;
            for (u32 j = 0; j <= n; j++) { u32 x = reg + (h >> 31 ? j : 0) - 0x200; if (x < 16) { r[x] = j ? q[1 + j] : q[0]; have |= 1u << x; } }
            q += (n + 3) & ~1u;
        }
        if ((have & 0x3b) != 0x3b) continue;                    // 0x200, 0x201, 0x203, 0x204, 0x205
        Part &p = gParts[gNParts++];
        memset(&p, 0, sizeof(p));
        p.block = block; p.index = b[4]; p.points = b[6]; p.stride = (r[5] >> 16) & 0xff;
        const u32 base = (r[0] >> 1) << 4;
        p.idx = Virt(base + (b[4] & 0x7fffffff)); p.vtx = Virt(base + r[3]);
        const bool ok = (r[1] & 15) == 11 && !(r[4] & 15) && !(p.vtx & 3) && !(p.stride & 3) && p.idx - 0x1f000000u < 0x600000u && p.vtx - 0x1f000000u < 0x600000u
            && p.points % 3 == 0 && p.points && p.points <= MAX_POINTS && !((b[4] >> 31) && (p.idx & 1));
        p.state = ok ? P_NEW : P_WHOLE;
        return &p;
    }
    return nullptr;
}

// How the triangles are given (register 0x25e, second byte) is set by the material's block, which is only called when the material changes:
// look at everything called before this draw. Only a plain list of triangles can be sorted, strips and fans can't.
static bool PlainTriangles(const u32 *list, u32 jobAt, const u32 *stop)
{
    const u32 base = list[1], *job = (const u32 *)list[6]; int mode = -1;
    for (u32 j = 0; j <= jobAt; j++)
    {
        const u32 *J = job + 7 * j;
        if ((J[0] & 0xff) != 1 || J[1] - base >= 0x80000 || !(J[3] & 4)) continue;
        const u32 *end = stop;
        for (u32 k = j + 1; k <= jobAt; k++) if ((job[7 * k] & 0xff) == 1) { end = (const u32 *)job[7 * k + 1]; break; }
        for (const u32 *p = (const u32 *)J[1]; p < end; p += (((p[1] >> 20) & 0xff) + 3) & ~1u)
        {
            if ((p[1] & 0xffff) == 0x25e && (p[1] >> 17 & 1)) mode = p[0] >> 8 & 3;
            if ((p[1] & 0xffff) != 0x238 || ((p[1] >> 20) & 0xff) != 4 || p[0] > 1024) continue;
            const u32 *q = (const u32 *)Virt(p[3] << 3), *qe = q + 2 * p[0];
            if (q) for (; q < qe; q += (((q[1] >> 20) & 0xff) + 3) & ~1u) if ((q[1] & 0xffff) == 0x25e && (q[1] >> 17 & 1)) mode = q[0] >> 8 & 3;
        }
    }
    return mode == 0 || mode == 3;
}

static u32 AreasSend(u32 *list, u32 jobs, u32 room, u32 space)                       // sorted index data -> video memory, by a copy job at the end of the left picture
{
    Part &p = *gJobPart;
    const u32 lo = p.idx & ~15u, hi = (p.idx + 2 * p.points + 15) & ~15u;
    const u32 from = lo + gSent, size = hi - from < space ? hi - from : space & ~15u;
    for (u32 i = 0; i < size; i += 2)
    {
        const u32 a = from + i;
        *(u16 *)(room + i) = a >= p.idx && a < p.idx + 2 * p.points ? gOut[(a - p.idx) / 2] : *(vu16 *)a;
    }
    ((void (*)(u32, u32))0x1193ac)(room, size);
    u32 *J = (u32 *)list[6] + 7 * jobs;
    J[0] = 4; J[1] = room; J[2] = from; J[3] = size; J[4] = J[5] = (size / 16) << 16; J[6] = 0;
    list[8]++;
    gSent += size; gSentAt = gTick;
    if (from + size >= hi) { p.state = P_SENT; p.seen = gTick; gJob = 0; }
    return 1;
}

__attribute__((optimize("O2")))
static u32 CutPart(const Part &p, const u32 *vb, u32 *out, u32 *end, u32 &drawn, float turn, float move)     // writes the block that draws what is in view -> words (0: no room)
{
    // the view's sides as planes in the map's own coordinates; a little wider than the picture, and on the sides wide enough for both eyes:
    // 'eye' adds turn * z + move to the sideways row
    const float *R0 = gCon[0], *R1 = gCon[1], *R2 = gCon[2], *U = gCon[86], *V = gCon[87], *W = gCon[89], *T = gCon[90];     // c0-c2 move to the camera, c90-c92 turn, c86-c89 = lens
    float pl[5][4], len[5][3];
    for (int k = 0; k < 5; k++)
    {
        const float *S = k < 2 ? V : U; const float s = k == 4 ? 0.f : k & 1 ? -1.f : 1.f;
        const float m = 1.02f + (k == 1 && turn > 0 ? turn : 0.f) + (k == 0 && turn < 0 ? -turn : 0.f);
        float v[4], l[4];                                       // w, z, y, x
        for (int i = 0; i < 4; i++) v[i] = W[i] * m + S[i] * s;
        for (int i = 0; i < 4; i++) l[i] = v[3] * T[i] + v[2] * T[4 + i] + v[1] * T[8 + i];
        l[0] += v[0];
        for (int i = 0; i < 4; i++) pl[k][i] = l[3] * R0[i] + l[2] * R1[i] + l[1] * R2[i];
        pl[k][0] += l[0] + 0.4f + (k == 0 && move > 0 ? move : 0.f) + (k == 1 && move < 0 ? -move : 0.f);
        pl[k][0] += pl[k][3] * gCon[25][0] + pl[k][2] * gCon[26][0] + pl[k][1] * gCon[27][0];      // where the map stands: Hotto's is 3 units down
        for (int i = 0; i < 3; i++) len[k][i] = fabsf(pl[k][3 - i]);
    }
    u32 *o = out; u32 last = ~0u; drawn = 0;
    u32 b[24]; for (int i = 0; i < 24; i++) b[i] = vb[i];       // video memory is slow to read
    const Area *r = gAreas + p.area, *re = r + p.areas;
    for (; r < re; r++)
    {
        bool in = true;
        for (int k = 0; k < 5 && in; k++)
            in = pl[k][3] * r->c[0] + pl[k][2] * r->c[1] + pl[k][1] * r->c[2] + pl[k][0] + len[k][0] * r->h[0] + len[k][1] * r->h[1] + len[k][2] * r->h[2] >= 0;
        if (!in) continue;
        drawn += r->count;
        if (r->first == last) { o[-10] += r->count; last += r->count; continue; }     // joins the run before it
        if (o + 24 > end) return 0;
        for (int i = 0; i < 16; i++) o[i] = b[i];
        o[4] = b[4] + (r->first << (b[4] >> 31)); o[6] = r->count; last = r->first + r->count;
        o += 16;
    }
    for (int i = 16; i < 24; i++) *o++ = b[i];
    return o - out;
}

extern "C" u32 DQ_Areas(u32 *list, u32 jobs, float turn, float move)                    // -> jobs added
{
    const u32 base = list[1], used = list[5];
    u32 *job = (u32 *)list[6];
    // free memory: the right eye's half of the buffer, past what 'queue' will copy there, before the blocks of the fading characters
    const u32 room0 = base + 0x80000 + ((used + 0x10f) & ~0xffu); u32 *room = (u32 *)room0, *roomEnd = (u32 *)(base + 0xf0000);
    if (used >= 0x6f000) return 0;
    gTick++;
    u32 added = 0;
    if (gJob == 2 && gJobPart->state == P_BUILDING)
    {
        Part &p = *gJobPart;
        if (!gJobAreas) { p.state = P_WHOLE; gJob = 0; }
        else
        {
            p.area = gNAreas; p.areas = gJobAreas; gNAreas += gJobAreas; gSent = 0;
            if (p.was == p.now) { p.state = P_READY; gJob = 0; } else p.state = P_SENDING;
        }
    }
    if (gJob == 2)                                              // the map may have been replaced since: then its data is not ours to write
    {
        Part &p = *gJobPart; const vu32 *b = (const vu32 *)(p.block + 0x07000000u); const u32 now = *(vu32 *)p.at;
        if (b[4] != p.index || b[6] != p.points || *(vu32 *)p.vtx != p.vword || (now != p.was && now != p.now)) { p.state = P_NEW; gJob = 0; }
    }
    u32 calls[8][2]; int ncalls = 0; u32 con = 0, conAt = 0, bones = 0;
    for (u32 j = 0; j < jobs; j++)
    {
        const u32 *J = job + 7 * j;
        if ((J[0] & 0xff) != 1 || J[1] - base >= 0x80000 || !(J[3] & 4)) continue;
        u32 *p = (u32 *)J[1], *end = (u32 *)(base + used);
        for (u32 k = j + 1; k < jobs; k++) if ((job[7 * k] & 0xff) == 1) { end = (u32 *)job[7 * k + 1]; break; }
        while (p < end)
        {
            const u32 h = p[1], n = (h >> 20) & 0xff, reg = h & 0xffff;
            if (reg == 0x2c0 || reg == 0x2c1)
            {
                u32 i = 0;
                if (reg == 0x2c0) { con = p[0] >> 31 ? p[0] & 0xff : 0x100; conAt = 0; if (con == 0) bones = 0; i = 1; }
                if (con < 0x100)
                    for (; i <= n; i++)
                    {
                        if (con < 96) ((u32 *)gCon[con])[conAt] = i ? p[1 + i] : p[0];
                        if (con >= 25 && con < 86) bones++;
                        if (++conAt == 4) { conAt = 0; con++; }
                    }
            }
            else if (reg == 0x238 && n == 4)
            {
                const u32 phys = p[3] << 3; const u32 *b = (const u32 *)(phys + 0x07000000u);
                if (p[0] == 12 && phys - 0x18000000u < 0x600000u && (b[1] & 0xffff) == 0x2b0 && (b[3] & 0xffff) == 0x25f && (b[7] & 0xffff) == 0x228)
                {
                    const float *B0 = gCon[25], *B1 = gCon[26], *B2 = gCon[27], *W = gCon[89];
                    // moved by any amount, but not turned or sized; not bent (c22) or blown up along its normals (c23)
                    const bool still = bones == 12 && B0[3] == 1.f && B1[2] == 1.f && B2[1] == 1.f && !B0[1] && !B0[2] && !B1[1] && !B1[3] && !B2[2] && !B2[3] && W[1] == -1.f
                        && !gCon[22][0] && !gCon[23][0];
                    if (still && b[6] % 3 == 0)                 // not a character, and no movement of its own
                    {
                        Part *q = FindPart(phys, b, calls, ncalls);
                        const u32 pts = b[6]; u32 drawn;
                        if (q)
                        {
                            q->seen = q->state == P_SENT ? q->seen : gTick;
                            if (q->state == P_SENT && *(vu32 *)q->at == q->now && gTick - q->seen >= 3) q->state = P_READY;
                            else if (q->state == P_SENT && gTick - q->seen > 60) q->state = ++q->tries < 4 ? P_NEW : P_WHOLE;       // the data never arrived
                            else if (q->state == P_READY && (*(vu32 *)q->at != q->now || *(vu32 *)q->vtx != q->vword)) q->state = P_NEW;     // loaded again
                            if (q->state == P_NEW && !gJob)
                            {
                                if (!PlainTriangles(list, j, p)) q->state = P_WHOLE;
                                else { q->state = P_BUILDING; gJobPart = q; gJob = 1; }
                            }
                            if (q->state == P_READY)
                            {
                                const u32 k = CutPart(*q, b, room, roomEnd, drawn, turn, move);
                                if (k && !drawn) { p[3] += 8; p[0] = 4; }          // the block's tail only: draws nothing, returns
                                else if (k && drawn < pts) { p[3] = ((u32)room - 0x10000000u) >> 3; p[0] = k / 2; room += k; }
                            }
                        }
                    }
                }
                else { calls[ncalls & 7][0] = phys; calls[ncalls & 7][1] = p[0]; ncalls++; }
            }
            p += (n + 3) & ~1u;
        }
    }
    if ((u32)room != room0) ((void (*)(u32, u32))0x1193ac)(room0, (u32)room - room0);
    if (gJob == 2 && gTick - gSentAt >= 3 && (u32)roomEnd - (u32)room >= 0x1000) added = AreasSend(list, jobs, ((u32)room + 15) & ~15u, (u32)roomEnd - (u32)room - 16);
    if (gFull && !gJob && gTick - gResetAt > 900) { gNParts = gNAreas = 0; gFull = false; gResetAt = gTick; }      // full of old maps: start over
    return added;
}

static void AreasPatch(void)        // after Apply: 'queue' calls us through its q_alt pointer
{
    for (u32 a = 0x57a374; a < 0x57a50c; a += 4)
        if (*(u32 *)a == 0x7208b8) *(u32 *)a = (u32)&DQ_ListHook;
}
