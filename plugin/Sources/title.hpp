// The title screen and its menus (Continue, New Game...): with the 3D slider up, the scenery stands behind the screen and the logo and the small
// print stay at it; so does the paper behind the menus, while windows and text stay.
// Every flat piece of the top screen is drawn with a matrix whose last number, its depth, is -1. The right eye's copy of a list ('eye' in
// build.py) shifts a piece by what its depth differs from -1, in pixels. Here the pieces behind get a depth further back. They are also
// drawn a little larger, or the shift would leave a bare strip at the edge: the picture is just as wide as the screen.
// The game's code makes a right picture only when there is a 3D scene, and the title has none: DQ_Title does that too.
extern "C" void DQ_DepthHook(void);
extern "C" { u32 DQ_DepthAt = 0; }
extern "C" void DQ_Title(u32 *list, u32 *manager, u8 *ready);

static const float TITLE_DEPTH = 12.f, PAPER_DEPTH = 6.f;       // pixels at full slider
static const u32 MENU_SCALE = 0xbba3d70a, ONE = 0x3f800000, MINUS_ONE = 0xbf800000;

// where the list of a job ends: at the next list, or at everything written so far (as in 'queue')
static u32 ListEnd(const u32 *list, u32 j, u32 jobs)
{
    const u32 *job = (const u32 *)list[6];
    for (u32 k = j + 1; k < jobs; k++) if ((job[7 * k] & 0xff) == 1) return job[7 * k + 1];
    return list[1] + list[5];
}

struct FlatDraw { float *row[24][3][4]; u32 matrices, texture; float wide, high; };

// goes through one list and calls f for every piece drawn with the menus' projection. Constants come as x, y, z, w: matrices from c32 on
// (three rows each), texture corners and sizes (width, height, x, y) in turn from c64 on
template <class F> static void FlatDraws(u32 *p, u32 *end, F f)
{
    static FlatDraw d; d.matrices = d.texture = 0; d.wide = d.high = 0;
    static u32 *vec[96][4]; bool flat = false; u32 con = 0x100, at = 0, from = 0;      // from: first constant of this command
    while (p + 1 < end)
    {
        const u32 h = p[1], n = (h >> 20) & 0xff, reg = h & 0xffff;
        if (reg == 0x2c0 || reg == 0x2c1)
        {
            u32 i = 0;
            if (reg == 0x2c0) { con = p[0] >> 31 ? p[0] & 0xff : 0x100; from = con; at = 0; i = 1; }
            for (; i <= n && con < 96; i++)
            {
                u32 **v = vec[con]; v[at++] = i ? p + 1 + i : p;
                if (at < 4) continue;
                at = 0;
                if (con == 0) flat = false;
                else if (con == 1) flat = *v[0] == MENU_SCALE;                      // x of the top screen's 400 pixels
                else if (con >= from + 2 && con >= 34 && con < 64 && *v[2] == ONE && *v[3] == MINUS_ONE && !(*v[0] << 1) && !(*v[1] << 1) && d.matrices < 24)
                {
                    for (int r = 0; r < 3; r++) for (int k = 0; k < 4; k++) d.row[d.matrices][r][k] = (float *)vec[con - 2 + r][k];
                    d.matrices++;
                }
                else if (con >= 65 && (con & 1) && fabsf(*(float *)v[0] * *(float *)v[1]) > d.wide * d.high) { d.wide = fabsf(*(float *)v[0]); d.high = fabsf(*(float *)v[1]); }
                con++;
            }
        }
        else if (reg == 0x85 || (h >> 31 && reg >= 0x80 && reg < 0x85 && reg + n >= 0x85)) d.texture = reg == 0x85 ? p[0] : p[1 + 0x85 - reg];
        else if (reg == 0x22e || reg == 0x22f)
        {
            if (flat) f(d);
            d.matrices = 0; d.wide = d.high = 0;
        }
        p += (n + 3) & ~1u;
    }
}

extern "C" void DQ_Title(u32 *list, u32 *manager, u8 *ready)    // 'queue' has found no camera: the title, its menus, movies
{
    const u32 v = *(vu32 *)0x1ff81080, jobs = list[8], base = list[1], used = list[5], buf = *((u8 *)manager + 0x1c);
    if (v <= 0x3c000000 || v > ONE) return;                     // the slider, 0 to 1
    if (jobs - 1 >= 80 || list[2] != 0x100000 || list[3] >= 0x70000 || list[13]) return;       // as in 'queue'
    const float slider = *(volatile float *)0x1ff81080;
    u32 *job = (u32 *)list[6], paper = 0; int logo = -1;
    for (int pass = 0; pass < 2; pass++)
    {
        int count = 0;
        const float back = slider * (logo >= 0 ? TITLE_DEPTH : PAPER_DEPTH), depth = back - 1.f, larger = 1.f + back / 200.f;
        for (u32 j = 0; j < jobs; j++)
        {
            const u32 *J = job + 7 * j;
            if ((J[0] & 0xff) != 1 || J[1] - base >= 0x80000) continue;
            FlatDraws((u32 *)J[1], (u32 *)ListEnd(list, j, jobs), [&](FlatDraw &d)
            {
                const int me = count++;
                if (pass == 0)
                {
                    if (d.wide == 512.f && d.high == 256.f) logo = me;
                    if (d.wide == 200.f && d.high == 240.f) paper = d.texture;      // half of the paper; its edges are cut from the same texture
                    return;
                }
                if (logo >= 0 ? me >= logo || (d.wide == 512.f && d.high == 32.f)   // the logo and what is over it; the small print
                              : d.texture != paper) return;
                for (u32 m = 0; m < d.matrices; m++)
                {
                    for (int r = 0; r < (logo >= 0 ? 2 : 1); r++) for (int k = 0; k < 4; k++) *d.row[m][r][k] *= larger;      // the paper only sideways: it keeps its border
                    *d.row[m][2][3] = depth;
                }
            });
        }
        if (logo < 0 && !paper) return;                         // something else: nothing touched, both eyes get the same picture
    }
    // the right eye's picture: 'queue' in build.py, less the 3D scene
    for (u32 j = 0; j < jobs; j++)
    {
        const u32 *J = job + 7 * j; u32 *C = job + 7 * (jobs + j);
        for (int i = 0; i < 7; i++) C[i] = J[i];
        if ((J[0] & 0xff) == 1 && J[1] - base < 0x80000)
        {
            ((u32 (*)(u32, u32, u32))0x577bdc)(J[1], ListEnd(list, j, jobs), 0x80000);
            C[1] = J[1] + 0x80000;
        }
        else if ((J[0] & 0xff) == 3 && J[2] == manager[1 + 3 * buf]) C[2] = manager[3 + 3 * buf];
    }
    ((void (*)(u32, u32))0x1193ac)(base + 0x80000, (used + 31) & ~31u);
    list[8] = 2 * jobs;
    *ready = 1;
}

static void TitlePatch(void)        // after Apply: 'queue' asks us instead of 'depth'
{
    for (u32 a = 0x57a37c; a < 0x57a508; a += 4)
        if (*(u32 *)a == 0x577bdc && *(u32 *)(a - 8) == 0x563244) { DQ_DepthAt = *(u32 *)(a - 4); *(u32 *)(a - 4) = (u32)&DQ_DepthHook; return; }
}
