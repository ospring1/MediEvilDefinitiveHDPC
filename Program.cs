using RecompOne.Runtime.Memory;
using RecompOne.Runtime.Updates;
using Recompiled;
using RecompOne.Runtime.Dispatch;

if (AutoUpdater.HandleRelaunch(args)) return 0;
args = AutoUpdater.ConsumeArguments(args);

var title = "MediEvilDefinitiveHDPC 2.0";

RecompOne.Runtime.Runtime.UserInterface = RecompOne.UI.BigPicture.UserInterfaces.Create();

var asm = System.Reflection.Assembly.GetExecutingAssembly();

if (Array.Find(asm.GetManifestResourceNames(), n => n.EndsWith(".languages.json", StringComparison.OrdinalIgnoreCase)) is { } languagesRes)
    RecompOne.UI.Localization.MergeEmbedded(asm, languagesRes);

if (Array.Find(asm.GetManifestResourceNames(), n => n.EndsWith(".MediEvilRecomp.ico", StringComparison.OrdinalIgnoreCase)) is { } iconRes)
{
    using var iconStream = asm.GetManifestResourceStream(iconRes)!;
    using var iconMem = new MemoryStream();
    iconStream.CopyTo(iconMem);
    RecompOne.Runtime.Runtime.SetIcon(iconMem.ToArray());
}


RecompOne.Runtime.Hle.NativeGeometry.Enabled = false;

Dispatcher.Tolerant = true;

TerrainPatch.Register();
WaterMaterialPatch.Register();
WidescreenPatch.Register();
QualityOfLifeMenu.Register();
CheatsPatch.Register();
ControlsPatch.Register();
EntityRangePatch.Register();
// MediEvil's movie table entry for the playing STR (gp+0x774): +4 x, +6 y, +8 width, +0xA height
RecompOne.Runtime.Hle.FmvDisplay.RowOffset = static () =>
{
    if (!MediEvil.Game.Available) return -1;
    var entry = MediEvil.Game.GpWord(0x774u);
    return MediEvil.Game.IsRam(entry) ? MediEvil.Game.M.ReadU16(entry + 6u) : -1;
};
EntityProbe.Register();
// enhanced fork: never self-update to the upstream release (it would replace these changes)
AutoUpdater.Enabled = false;
RecompOne.Runtime.Hub.ModHub.Configure("BlackLabelHQ/MediEvilRecompModHub");

RecompOne.Runtime.Runtime.Run(() => Entry.Run(new PSMemory(0x00400000), args.Length > 0 ? args[0] : null, title));
return 0;
