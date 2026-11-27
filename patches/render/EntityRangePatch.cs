using MediEvil;
using RecompOne.Runtime;
using RecompOne.Runtime.Context;
using RecompOne.Runtime.Events;
using RecompOne.Runtime.Memory;

namespace Recompiled;

// entity show/hide range (pickups, enemies)
// 41ADC/41BF8 compare dist^2 - type radius with *(0x800EE930): +0 show, +4 hide, +8 cell size
// 800420E4 rebuilds the active list into a 12 cell stack buffer -> never let it see the bigger values,
// scale only around 41ADC/41BF8 and do our own activation pass after the rebuild
//
// heap: activating mallocs (800424F8 -> 800A403C) and the game never checks for null.
// out of heap = object built at 0, active list (0x800EE884) trashed, crash in 8008534C.
// so only activate extra stuff while there's a reserve left, and go back to vanilla ranges when it gets low
public static class EntityRangePatch
{
    const uint TableSlot = 0x800EE930u;
    const uint FocusPoint = 0x800EE91Cu;   // x, y, z (int32), written by 41ADC before use
    const uint CurrentMap = 0x800EEE7Cu;
    const uint MapEntityGrid = 0x4Cu;
    const uint TypeTable = 0x800D76C8u;     // 8-byte entries, +0 pointer to type info, info+0x54 = radius term
    const int CellStride = 0x18;

    static float _scale = 1f;
    static int _depth;
    static uint _table;
    static uint _origShow, _origHide;
    static uint _scaledShow, _scaledHide;

    public static void Register()
    {
        Event.AddListener<RuntimeReadyEvent>(_ => _scale = RenderOptions.ObjectDistance);
        RenderOptions.ObjectDistance.Changed += v => _scale = v;
        Event.AddListener<OverlayLoadedEvent>(_ => { _depth = 0; _table = 0; });
    }

    static bool Active => _scale > 1.001f;

    static uint Scaled(uint squared) =>
        (uint)Math.Min(int.MaxValue, (long)Math.Round((int)squared * (double)_scale * _scale));

    // game heap (init 800A3FAC, malloc 800A403C): 12 free lists at 0x800F38A4, 0x14 each
    // block: +8 prev, +C next, +10 size
    const uint HeapBuckets = 0x800F38A4u;
    const int BucketCount = 12;
    const uint BucketStride = 0x14u;
    const uint GpHeapSize = 0x810u;          // gp+0x810 heap size
    const long MinReserve = 48 * 1024;
    const long MaxReserve = 160 * 1024;
    const long MinLargestBlock = 16 * 1024;

    static bool HeapStats(CpuContext c, IMemory m, out long free, out long largest)
    {
        free = 0; largest = 0;
        int guard = 0;
        for (int b = 0; b < BucketCount; b++)
        {
            var sentinel = HeapBuckets + (uint)b * BucketStride;
            var blk = m.ReadU32(sentinel + 0xCu);
            while (blk != sentinel)
            {
                if (!Game.IsRam(blk) || ++guard > 8192) return false;
                var size = (int)m.ReadU32(blk + 0x10u);
                if (size > 0 && size < 0x200000)
                {
                    free += size;
                    if (size > largest) largest = size;
                }
                blk = m.ReadU32(blk + 0xCu);
            }
        }
        return true;
    }

    static long Reserve(CpuContext c, IMemory m)
    {
        var heap = (long)m.ReadU32(c.GP + GpHeapSize);
        if (heap <= 0 || heap > 0x200000) return MinReserve;
        return Math.Clamp(heap / 8, MinReserve, MaxReserve);
    }

    static bool HeapHasRoom(CpuContext c, IMemory m, long reserve)
    {
        if (!HeapStats(c, m, out var free, out var largest)) return false;
        return free >= reserve && largest >= MinLargestBlock;
    }

    // ---- pre/post around 41ADC and 41BF8
    public static void Begin(CpuContext c, IMemory m)
    {
        if (!Active) return;
        if (_depth++ > 0) return;
        // low memory: behave like the original game so far entities get deactivated and freed
        if (!HeapStats(c, m, out var free, out var largest) || free < Reserve(c, m) / 2 || largest < MinLargestBlock / 2)
        {
            _table = 0;
            return;
        }
        var table = m.ReadU32(TableSlot);
        if (!Game.IsRam(table)) { _table = 0; return; }
        _table = table;
        _origShow = m.ReadU32(table);
        _origHide = m.ReadU32(table + 4u);
        if ((int)_origShow <= 0 || (int)_origHide <= 0) { _table = 0; return; }
        _scaledShow = Scaled(_origShow);
        _scaledHide = Math.Max(Scaled(_origHide), _scaledShow);
        m.WriteU32(table, _scaledShow);
        m.WriteU32(table + 4u, _scaledHide);
    }

    public static void End(CpuContext c, IMemory m)
    {
        if (_depth == 0) return;
        if (--_depth > 0) return;
        if (_table == 0) return;
        // restore unless the game replaced the values meanwhile
        if (m.ReadU32(_table) == _scaledShow) m.WriteU32(_table, _origShow);
        if (m.ReadU32(_table + 4u) == _scaledHide) m.WriteU32(_table + 4u, _origHide);
        _table = 0;
    }

    // ---- pre/post around 800420E4 (active list rebuild)
    public static void BeforeRebuild(CpuContext c, IMemory m)
    {
        if (_depth == 0 || _table == 0) return;
        m.WriteU32(_table, _origShow);
        m.WriteU32(_table + 4u, _origHide);
    }

    public static void AfterRebuild(CpuContext c, IMemory m)
    {
        if (_depth == 0 || _table == 0) return;
        try { ExtraPass(c, m); }
        finally
        {
            m.WriteU32(_table, _scaledShow);
            m.WriteU32(_table + 4u, _scaledHide);
        }
    }

    static void ExtraPass(CpuContext c, IMemory m)
    {
        var map = m.ReadU32(CurrentMap);
        if (!Game.IsRam(map)) return;
        var grid = m.ReadU32(map + MapEntityGrid);
        if (!Game.IsRam(grid)) return;

        int xcount = m.ReadU8(grid + 0x8u), zcount = m.ReadU8(grid + 0x9u), shift = m.ReadU8(grid + 0xCu);
        var indexTable = m.ReadU32(grid + 0x10u);
        var cells = m.ReadU32(grid + 0x14u);
        if (xcount == 0 || zcount == 0 || shift is 0 or > 20 || !Game.IsRam(indexTable) || !Game.IsRam(cells)) return;

        int fx = (int)m.ReadU32(FocusPoint), fy = (int)m.ReadU32(FocusPoint + 4u), fz = (int)m.ReadU32(FocusPoint + 8u);
        long show = (int)_scaledShow;
        var radius = Math.Sqrt(show);
        int span = (int)Math.Ceiling(radius / (1 << shift)) + 1;
        int ccx = (fx + 0x8000) >> shift, ccz = (fz + 0x8000) >> shift;
        var reserve = Reserve(c, m);
        if (!HeapHasRoom(c, m, reserve)) return;

        // the recompiled callee may use any register / GTE state: snapshot and restore like CameraControlPatch
        Span<uint> regs = stackalloc uint[32];
        for (int i = 0; i < 32; i++) regs[i] = c[i];
        uint hi = c.HI, lo = c.LO;
        Span<uint> gd = stackalloc uint[32];
        Span<uint> gc = stackalloc uint[32];
        for (int i = 0; i < 32; i++) { gd[i] = Gte.Read(i); gc[i] = Gte.ReadControl(i); }

        try
        {
            for (int z = Math.Max(0, ccz - span); z <= Math.Min(zcount - 1, ccz + span); z++)
            for (int x = Math.Max(0, ccx - span); x <= Math.Min(xcount - 1, ccx + span); x++)
            {
                var id = (short)m.ReadU16(indexTable + (uint)(z * xcount + x) * 2u);
                if (id < 0) continue;
                var cell = cells + (uint)(id * CellStride);
                var ent = m.ReadU32(cell + 0x10u);
                for (int guard = 0; ent != 0 && Game.IsRam(ent) && guard < 512; guard++)
                {
                    if ((m.ReadU32(ent + 0x28u) & 1u) == 0)
                    {
                        long dx = (short)m.ReadU16(ent + 0x1Cu) - fx;
                        long dy = (short)m.ReadU16(ent + 0x1Eu) - fy;
                        long dz = (short)m.ReadU16(ent + 0x20u) - fz;
                        var info = m.ReadU32(TypeTable + (uint)m.ReadU16(ent + 0x4u) * 8u);
                        long typeTerm = Game.IsRam(info) ? (int)m.ReadU32(info + 0x54u) : 0;
                        if (dx * dx + dy * dy + dz * dz - typeTerm < show)
                        {
                            if (!HeapHasRoom(c, m, reserve)) return; // finally restores the context
                            var next = m.ReadU32(ent + 0xCu);
                            c.A0 = ent;
                            c.A1 = cell;
                            c.SP = (regs[29] - 0x100u) & ~7u;
                            c.RA = 0;
                            MediEvil_game.func_80042358(c, m);
                            ent = next; // read before the call: activation unlinks ent from the cell list
                            continue;
                        }
                    }
                    ent = m.ReadU32(ent + 0xCu);
                }
            }
        }
        finally
        {
            for (int i = 1; i < 32; i++) c[i] = regs[i];
            c.HI = hi;
            c.LO = lo;
            for (int i = 0; i < 32; i++) Gte.WriteControl(i, gc[i]);
            Gte.Write(15, gd[15]);
            Gte.Write(28, gd[28]);
            Gte.Write(30, gd[30]);
            for (int i = 0; i < 32; i++)
                if (i is not (15 or 28 or 29 or 30 or 31)) Gte.Write(i, gd[i]);
        }
    }
}
