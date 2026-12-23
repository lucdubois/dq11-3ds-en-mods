// A copy in memory of the files the game has read, so that a switch need not read them from the card again.
// On a New 3DS the game takes 109 MB of linear memory and lays its own heaps out in the first 68 (fixed places, 0x102ef8); the rest is
// never used. The game's own memory stays exactly as it is without the plugin: it asks its allocator for the same room at the same moment,
// only the contents come from the copy (made right after reading and unpacking, before the game works on them) instead of the card.
// All of this runs on the game's one loading thread.
    struct GameFile { u32 handle, links[8], hash, pad[3]; char path[0x40]; int users; u8 state, pad2[3]; u32 rest[4], group; u8 *data; u32 size; };
    static_assert(sizeof(GameFile) == 0x98, "the game's structure");
    struct GameHeap;
    struct GameSlot { u8 head[0x44]; u8 *data; u32 size; };
    struct GameHeapCalls { void *a, *b; u8 *(*alloc)(GameHeap *, u32 size, u32 align, const char *path, u32 group); void *free; GameSlot *(*find)(GameHeap *, const char *path, u32 group); };
    struct GameHeap { const GameHeapCalls *calls; };
    struct FileGroup { GameHeap *heap; u32 bytes, count, more[7]; };       // of the loader, from +0x34
    static int (*const DQ_Flush)(const void *at, u32 size) = (int (*)(const void *, u32))0x1193ac;     // the game's own
    extern "C" int DQ_ReadFile(u32 loader, GameFile *file);     // the game's own function (hook.s)

    struct Copy { u32 hash, size; u8 *at; };        // at: the path (0x40), then the file
    static Copy gCopies[512];
    static u32 gCopyCount = 0;
    static u8 *gKeepAt = nullptr, *gRing = nullptr, *gRingAt, *gRingEnd;    // files of a whole mode stay, the others make room for newer ones
    static volatile bool gCacheOn = false;

    static bool CacheRoom(void)
    {
        if (gRing) return true;
        u32 base = *(u32 *)0x7aea7c, size = *(u32 *)0x7aea80;
        if (!base || size < 0x6000000) return false;            // an Old 3DS has nothing to spare
        gKeepAt = (u8 *)base + 0x4400000;
        gRingAt = gRing = gKeepAt + 0xc00000;
        gRingEnd = (u8 *)base + size - 0x100000;
        return true;
    }

    static const Copy *FindCopy(const GameFile *f)
    {
        for (u32 i = 0; i < gCopyCount; i++)
            if (gCopies[i].hash == f->hash && !strcmp((const char *)gCopies[i].at, f->path)) return &gCopies[i];
        return nullptr;
    }

    static bool WholeMode(const char *path)
    {
        static const char *const kStart[] = {"ui/common_", "font/", "effect/common_", "effect/field_", "effect2d/common_", "2dcmn", "fieldcmn", "sound/usr/Group_SE_"};
        for (u32 i = 0; i < sizeof(kStart) / sizeof(kStart[0]); i++) if (!strncmp(path, kStart[i], strlen(kStart[i]))) return true;
        return false;
    }

    static void MakeCopy(const GameFile *f)
    {
        u32 n = (f->size + 0x40 + 0x1f) & ~0x1f;
        u8 *at;
        if (!f->data || f->size > 0x800000 || !strncmp(f->path, "3d/cs/", 6)) return;
        if (WholeMode(f->path) && gKeepAt + n <= gRing && gCopyCount < 512) { at = gKeepAt; gKeepAt += n; }
        else
        {
            if (gRingAt + n > gRingEnd) gRingAt = gRing;
            at = gRingAt;
            gRingAt += n;
            u32 k = 0;
            for (u32 i = 0; i < gCopyCount; i++)
                if (gCopies[i].at < gRing || gCopies[i].at >= at + n || gCopies[i].at + 0x40 + gCopies[i].size <= at) gCopies[k++] = gCopies[i];
            gCopyCount = k;
            if (k == 512) return;
        }
        strcpy((char *)at, f->path);
        memcpy(at + 0x40, f->data, f->size);
        Copy &c = gCopies[gCopyCount++];
        c.hash = f->hash; c.size = f->size; c.at = at;
    }

    extern "C" int DQ_LoadFile(u32 loader, GameFile *file)      // instead of 0x56faac
    {
        if (!gCacheOn || !CacheRoom()) return DQ_ReadFile(loader, file);
        FileGroup &g = ((FileGroup *)(loader + 0x34))[file->group];
        const Copy *c = FindCopy(file);
        GameSlot *slot = *(u8 *)0x7ae5f6 ? g.heap->calls->find(g.heap, file->path, file->group) : nullptr;     // still in the game's own memory
        u8 *data;
        u32 size;
        // (the flush: the graphics and sound chips read memory, not the processor's cache. It is the game's own, through the graphics
        // service; Luma3DS's svcFlushDataCacheRange crashes the console when another core has another program's memory in place)
        if (slot) { data = slot->data; size = slot->size; }
        else if (c && (data = g.heap->calls->alloc(g.heap, c->size, 0x80, file->path, file->group))) { size = c->size; memcpy(data, c->at + 0x40, size); DQ_Flush(data, size); }
        else
        {
            int ok = DQ_ReadFile(loader, file);
            if (ok && !c) MakeCopy(file);
            return ok;
        }
        file->data = data;
        file->size = size;
        g.bytes += size;
        g.count++;
        return 1;
    }
