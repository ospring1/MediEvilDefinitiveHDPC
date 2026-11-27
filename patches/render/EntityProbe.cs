using MediEvil;
using RecompOne.Runtime.Config;
using RecompOne.Runtime.Events;

namespace Recompiled;

// debug only (debug.entity_probe): logs the SZ where each mesh shows up / disappears to entity_probe.log
// used it to find the entity activation radius
public static class EntityProbe
{
    public static readonly Option<bool> Enabled = Options.Bool("debug.entity_probe");

    sealed class Seen
    {
        public long FirstFrame, LastFrame;
        public uint FirstSz, LastSz, Clip, Kind, MinSz = uint.MaxValue, MaxSz;
    }

    static bool _on;
    static uint _current;
    static uint _kind;
    static long _frame;
    static readonly Dictionary<uint, Seen> _live = [];
    static readonly List<uint> _gone = [];
    static StreamWriter? _log;
    static readonly int[] _appearHist = new int[64];
    static readonly int[] _clipHist = new int[64];

    public static void Register()
    {
        _on = Enabled;
        ApplyTracking();
        Enabled.Changed += v => { _on = v; ApplyTracking(); if (!v) Close(); };
        Event.AddListener<VSyncEvent>(_ => Frame());
        Event.AddListener<OverlayLoadedEvent>(_ => { _live.Clear(); _hidden.Clear(); Write("--- overlay loaded / level change ---"); });
    }

    static void ApplyTracking()
    {
        RecompOne.Runtime.Memory.RamLogger.TrackWrites = _on;
        RecompOne.Runtime.Memory.RamLogger.WriteObserver = _on ? OnWrite : null;
    }

    // entry of the MR mesh display funcs, a0 = instance
    public static void Enter(uint instance, uint kind)
    {
        if (!_on) return;
        _current = instance;
        _kind = kind;
    }

    // after the ref point projection (SZ3 is valid here)
    public static void Depth(uint clip)
    {
        if (!_on || _current == 0) return;
        uint sz = RecompOne.Runtime.Gte.Read(19) & 0xFFFF;
        if (!_live.TryGetValue(_current, out var s))
        {
            s = new Seen { FirstFrame = _frame, FirstSz = sz, Clip = clip, Kind = _kind };
            _live[_current] = s;
            if (_frame > 2) // skip level-start bulk creation
            {
                _appearHist[Math.Min(63, (int)(sz / 256))]++;
                _clipHist[Math.Min(63, (int)(clip / 256))]++;
                Write($"APPEAR f={_frame} inst={_current:X8} kind={s.Kind} sz={sz} clip={clip} {(sz + 256 < clip ? "<< antes do limite de corte" : "")}");
            }
        }
        s.LastFrame = _frame;
        s.LastSz = sz;
        s.MinSz = Math.Min(s.MinSz, sz);
        s.MaxSz = Math.Max(s.MaxSz, sz);
        _current = 0;
    }

    // ---- v2: watch the MR object NO_DISPLAY bit (object+0xA & 0x40) of every mesh instance in the main viewport
    const uint VpMeshInstRoot = 0x104u;
    const uint VpCamera = 0x7Cu;
    const uint FramePos = 0x20u;
    static readonly Dictionary<uint, bool> _hidden = [];

    // ---- v3: attribute NO_DISPLAY toggles to the recompiled function (managed stack) that wrote the flags
    static readonly Dictionary<uint, uint> _watchedFlags = []; // ram offset of obj+0xA -> obj
    static readonly Dictionary<uint, string> _lastWriter = [];  // obj -> stack signature
    static readonly Dictionary<string, (int Hide, int Show)> _toggleBy = [];
    static long _hits;

    static void OnWrite(uint off, int size)
    {
        // a write covering obj+0xA or obj+0xB
        uint obj;
        if (!_watchedFlags.TryGetValue(off, out obj) && !(size > 1 && _watchedFlags.TryGetValue(off + 1, out obj))
            && !(size == 4 && (_watchedFlags.TryGetValue(off + 2, out obj) || _watchedFlags.TryGetValue(off + 3, out obj)))
            && !_watchedFlags.TryGetValue(off - 1, out obj))
            return;
        _hits++;
        var frames = new System.Diagnostics.StackTrace(1, false).GetFrames();
        var sig = new System.Text.StringBuilder();
        int n = 0;
        foreach (var f in frames)
        {
            var name = f.GetMethod()?.Name;
            if (name == null || !name.StartsWith("func_")) continue;
            if (sig.Length > 0) sig.Append(" <- ");
            sig.Append(name.Replace("_Impl", ""));
            if (++n == 4) break;
        }
        _lastWriter[obj] = sig.Length > 0 ? sig.ToString() : "(sem func_ na pilha)";
    }
    static readonly int[] _showHist = new int[64];
    static readonly int[] _hideHist = new int[64];

    static void WatchFlags()
    {
        var m = Game.M;
        var vp = Game.MainViewportAddr;
        if (!Game.IsRam(vp)) return;
        var camFrame = m.ReadU32(vp + VpCamera);
        if (!Game.IsRam(camFrame)) return;
        int cx = (int)m.ReadU32(camFrame + FramePos), cy = (int)m.ReadU32(camFrame + FramePos + 4), cz = (int)m.ReadU32(camFrame + FramePos + 8);

        var node = m.ReadU32(vp + VpMeshInstRoot);
        for (int guard = 0; Game.IsRam(node) && guard < 4096; guard++)
        {
            node = m.ReadU32(node);
            if (!Game.IsRam(node)) break;
            var obj = m.ReadU32(node + 0x8u);
            if (!Game.IsRam(obj)) continue;
            var flags = m.ReadU16(obj + 0xAu);
            var frame = m.ReadU32(obj + 0xCu);
            if (!Game.IsRam(frame)) continue;
            var mat = (flags & 0x80) != 0 ? frame : frame + 0x60u;
            int ox = (int)m.ReadU32(mat + 0x14), oy = (int)m.ReadU32(mat + 0x18), oz = (int)m.ReadU32(mat + 0x1C);
            long dx = ox - cx, dy = oy - cy, dz = oz - cz;
            var dist = (int)Math.Sqrt(dx * dx + dy * dy + dz * dz);
            var flat = (int)Math.Sqrt(dx * dx + dz * dz);
            bool hidden = (flags & 0x40) != 0;
            _watchedFlags[(obj + 0xAu) & 0x1FFFFFu] = obj;
            if (_hidden.TryGetValue(node, out var was) && was != hidden)
            {
                (hidden ? _hideHist : _showHist)[Math.Min(63, dist / 256)]++;
                var who = _lastWriter.TryGetValue(obj, out var w) ? w : "?";
                (int Hide, int Show) t = _toggleBy.TryGetValue(who, out var cnt) ? cnt : (0, 0);
                _toggleBy[who] = hidden ? (t.Hide + 1, t.Show) : (t.Hide, t.Show + 1);
                Write($"{(hidden ? "HIDE" : "SHOW")}   f={_frame} inst={node:X8} obj={obj:X8} flags={flags:X4} dist3d={dist} distXZ={flat} por={who}");
            }
            _hidden[node] = hidden;
        }
    }

    static void Frame()
    {
        if (!_on) return;
        _frame++;
        if (Game.Available) WatchFlags();
        _gone.Clear();
        foreach (var (inst, s) in _live)
            if (_frame - s.LastFrame > 30) _gone.Add(inst);
        foreach (var inst in _gone)
        {
            var s = _live[inst];
            Write($"GONE   f={_frame} inst={inst:X8} kind={s.Kind} lastSz={s.LastSz} clip={s.Clip} viu={s.FirstFrame}-{s.LastFrame}");
            _live.Remove(inst);
        }

        if (_frame % 1800 == 0) Summary();
    }

    static void Summary()
    {
        Write("=== histograma (SZ/256) de onde objetos APARECEM vs limite de corte ===");
        for (int i = 0; i < 64; i++)
            if (_appearHist[i] > 0 || _clipHist[i] > 0)
                Write($"  sz {i * 256,6}-{i * 256 + 255,6}: aparecem={_appearHist[i],5}  clip={_clipHist[i],5}");
        Write("=== histograma (dist3d/256) da flag NO_DISPLAY ===");
        for (int i = 0; i < 64; i++)
            if (_showHist[i] > 0 || _hideHist[i] > 0)
                Write($"  dist {i * 256,6}-{i * 256 + 255,6}: SHOW={_showHist[i],5}  HIDE={_hideHist[i],5}");
        Write($"=== quem liga/desliga NO_DISPLAY (pilha de funcoes do jogo) === escritas observadas={_hits} trackWrites={RecompOne.Runtime.Memory.RamLogger.TrackWrites}");
        foreach (var (who, t) in _toggleBy.OrderByDescending(kv => kv.Value.Hide + kv.Value.Show))
            Write($"  HIDE={t.Hide,4} SHOW={t.Show,4}  {who}");
        Write($"  distancia de desenho={TerrainPatch.DrawDistanceScale:F2}x level={(Game.Available ? Game.CurrentLevel : -1)}");
    }

    static void Write(string line)
    {
        try
        {
            _log ??= new StreamWriter(Path.Combine(AppContext.BaseDirectory, "entity_probe.log"), append: true) { AutoFlush = true };
            _log.WriteLine(line);
        }
        catch (IOException) { }
    }

    static void Close()
    {
        if (_log == null) return;
        Summary();
        _log.Dispose();
        _log = null;
    }
}
