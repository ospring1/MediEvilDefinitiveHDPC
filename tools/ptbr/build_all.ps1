# Rebuilds the PT-BR hybrid discs (USA base + PT-BR dub/text) from scratch.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File tools\ptbr\build_all.ps1 `
#       -UsaTrack1 "C:\...\MediEvil (USA) (Track 1).bin" -UsaTrack2 "C:\...\MediEvil (USA) (Track 2).bin" `
#       -PtBrBin "C:\...\Medievil (Dublado Remake).bin" -OutDir "C:\...\saida"
#
# Produces <OutDir>\gameptbr (with accents) and <OutDir>\gameptbr_semacento (ASCII), each with "MediEvil PT-BR.cue".
param(
    [Parameter(Mandatory)] [string]$UsaTrack1,
    [Parameter(Mandatory)] [string]$UsaTrack2,
    [Parameter(Mandatory)] [string]$PtBrBin,
    [Parameter(Mandatory)] [string]$OutDir
)
$ErrorActionPreference = "Stop"
$tools = $PSScriptRoot
$work  = Join-Path $OutDir "ptbr_work"
New-Item -ItemType Directory -Force $work | Out-Null

python -I "$tools\extract.py" $UsaTrack1 "$work\usa"
python -I "$tools\extract.py" $PtBrBin   "$work\ptbr"
python -I "$tools\exe_match.py" "$work\usa" "$work\ptbr" "$work\exe_pairs.json" | Out-File -Encoding utf8 "$work\exe_match.txt"
python -I "$tools\patch_durations.py" "$work\usa\MEDIEVIL.EXE" "$work\dur\MEDIEVIL.EXE" "$work\ptbr\MEDIEVIL.EXE"

foreach ($v in @(@{name="gameptbr"; flag=""}, @{name="gameptbr_semacento"; flag="--ascii"})) {
    $out = Join-Path $work ("txt_" + $v.name)
    if (Test-Path $out) { Remove-Item -Recurse -Force $out }
    $a = @("$work\usa", "$work\ptbr", "$work\exe_pairs.json", "$work\dur\MEDIEVIL.EXE", $out)
    if ($v.flag) { $a += $v.flag }
    python -I "$tools\patch_text.py" @a
    if ($LASTEXITCODE) { throw "patch_text falhou" }
    $files = @()
    foreach ($f in Get-ChildItem $out) {
        $disc = $f.Name -replace '^OVERLAYS_', 'OVERLAYS\'
        $files += @("--file", "$disc=$($f.FullName)")
    }
    python -I "$tools\build.py" $UsaTrack1 $UsaTrack2 $PtBrBin (Join-Path $OutDir $v.name) @files
    if ($LASTEXITCODE) { throw "build falhou" }
}
