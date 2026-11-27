using MediEvil;
using RecompOne.Runtime.Config;
using RecompOne.Runtime.Events;

namespace Recompiled;

public static class CheatOptions
{
    // game's own debug CHEATS page
    public static readonly Option<bool> UnlockMenu = Options.Bool("cheats.unlock_menu");

    public static readonly Option<bool> InfiniteHealth = Options.Bool("cheats.infinite_health");

    public static IEnumerable<Option<bool>> All => [UnlockMenu, InfiniteHealth];
}

// pause menu hides items flagged 0x100 unless bit 0 of u16 0x800EEE3E is set (func_80061D88)
// infinite health just puts dan's energy back when it drops
public static class CheatsPatch
{
    const uint MenuUnlockFlags = 0x800EEE3Eu;
    const ushort CheatsVisible = 0x0001;

    static bool _unlock;
    static bool _health;
    static uint _player;
    static int _energy = -1;

    public static void Register()
    {
        Load();
        Event.AddListener<RuntimeReadyEvent>(_ => Load());
        Event.AddListener<OverlayLoadedEvent>(_ => _energy = -1);
        foreach (var option in CheatOptions.All) option.Changed += _ => Load();
        Event.AddListener<VSyncEvent>(_ => Tick());
    }

    static void Load()
    {
        _unlock = CheatOptions.UnlockMenu;
        _health = CheatOptions.InfiniteHealth;
        _energy = -1;
    }

    static void Tick()
    {
        if (!Game.Available) return;
        var m = Game.M;

        if (_unlock)
        {
            var flags = m.ReadU16(MenuUnlockFlags);
            if ((flags & CheatsVisible) == 0) m.WriteU16(MenuUnlockFlags, (ushort)(flags | CheatsVisible));
        }

        if (_health && Player.Available)
        {
            var player = Game.PlayerAddr;
            if (player != _player)
            {
                _player = player;
                _energy = -1;
            }

            var energy = Player.EnergyValue;
            if (energy < 0 || energy > 0x10000) return; // not a live player state
            if (_energy >= 0 && energy < _energy) Player.EnergyValue = _energy;
            else _energy = energy;
        }
    }
}
