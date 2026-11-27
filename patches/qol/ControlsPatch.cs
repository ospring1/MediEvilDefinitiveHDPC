using MediEvil;
using RecompOne.Runtime.Config;
using RecompOne.Runtime.Events;

namespace Recompiled;

public static class ControlOptions
{
    // cross jumps, square attacks (menus still confirm with cross)
    public static readonly Option<bool> ModernLayout = Options.Bool("controls.modern_layout");
}

// 0x800CDF5C = 3 layouts x 4 descriptor ptrs (desc+2 = pad mask: 0x10 tri 0x20 circle 0x40 cross 0x80 square)
// slots: jump, attack, 3rd, 4th. func_80022B5C copies the chosen layout to 0x800EE020
// we rewrite layout 0 and keep the active copy in sync
public static class ControlsPatch
{
    const uint Layout0 = 0x800CDF2Cu;
    const uint ActiveMap = 0x800EE020u;

    const uint Triangle = 0x800CDDECu, Circle = 0x800CDE0Cu, Cross = 0x800CDE2Cu, Square = 0x800CDE4Cu;
    static readonly uint[] Original = [Circle, Cross, Square, Triangle];
    static readonly uint[] Modern = [Cross, Square, Circle, Triangle];

    static bool _modern;

    public static void Register()
    {
        _modern = ControlOptions.ModernLayout;
        ControlOptions.ModernLayout.Changed += v => _modern = v;
        Event.AddListener<VSyncEvent>(_ => Tick());
    }

    static bool Matches(uint address, uint[] layout)
    {
        var m = Game.M;
        for (int i = 0; i < 4; i++)
            if (m.ReadU32(address + (uint)i * 4u) != layout[i]) return false;
        return true;
    }

    static void Store(uint address, uint[] layout)
    {
        var m = Game.M;
        for (int i = 0; i < 4; i++) m.WriteU32(address + (uint)i * 4u, layout[i]);
    }

    static void Tick()
    {
        if (!Game.Available) return;
        var want = _modern ? Modern : Original;
        var other = _modern ? Original : Modern;

        // only touch the table when it holds one of the two known layouts (EXE loaded and untouched by anything else)
        if (!Matches(Layout0, want))
        {
            if (!Matches(Layout0, other)) return;
            Store(Layout0, want);
        }

        // the active map is a copy of the chosen layout; follow layout 0 only
        if (Matches(ActiveMap, other)) Store(ActiveMap, want);
    }
}
