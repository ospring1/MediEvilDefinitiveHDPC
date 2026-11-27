<p align="center"><img src="assets/icon.png" alt="MediEvil PC" width="175"></p>

# MediEvilDefinitiveHDPC

**MediEvilDefinitiveHDPC** by **Spring — Spring Code**

Unofficial native Windows port of MediEvil (PlayStation, NTSC-U): HD rendering, high frame rates, widescreen
cutscenes, free camera with collision, modern controller layout, HD texture packs, PT-BR dub and PC settings menus.
Version **2.0**.

Built on the MediEvil Recomp static recompilation by BlackLabelHQ and the RecompOne framework, keeping the original
game logic intact.

**Requires your own copy of the game; no game data included.**

## What MediEvilDefinitiveHDPC adds

| Area | Improvement |
|---|---|
| HD textures | Loads **DuckStation-format texture packs** (`texpage-*.png`) from the `replacements` folder next to the executable. Textures are matched by the same XXH3 VRAM and palette hashes DuckStation uses (including partial palette ranges), decoded on a worker thread and capped at 1.5 GB in memory. Textures without a replacement keep the original look. |
| Texture filtering | Bilinear filtering of the original textures with resolved palettes, no dark outlines on transparency and no seams between polygons. **3D only** keeps text and HUD sharp. |
| Resolution | Internal resolution up to **8x** with optional 24-bit true color. |
| Frame rate | Frame interpolation up to **240 fps**, with a new **low-latency** mode that waits only as long as each game frame actually takes. |
| Field of view | FOV slider (`render.fov`, 0.8–1.6) applied to the GTE projection, with a widened terrain frustum. |
| Draw distance | Terrain draw distance up to 3x and **object distance** up to 3x: pickups and enemies appear from much farther away. Extra activations are guarded by the game's free heap memory, so crowded areas never run out of memory. |
| Widescreen cutscenes | FMVs fill a 16:9 screen without stretching, sized from the STR header and positioned from the game's own movie table. |
| Free camera | Right analog stick camera with 4-ray wall collision and a floor limit measured from Dan's feet (no clipping, no flicker). |
| Controls | **Modern layout**: Cross jumps and Square attacks, rewritten through the game's own button layout data. Cross still confirms in menus. |
| Cheats | Unlocks the game's original **CHEATS** page in the pause menu, plus an infinite health option. |
| Fullscreen | Borderless fullscreen; the menu bar hides itself (move the mouse to the top or press **F1**). |
| Portable | Put your disc image in the `game` folder; any `.cue` or `.chd` name works and the folder can be moved to another PC. |
| PT-BR | Tools in `tools/ptbr` build a hybrid disc from your USA copy plus the romsportugues fan translation: dubbed voices, videos, music and all text (menus, items, levels, memory card), with voice line durations adjusted. No game code is changed. |
| Stability | Fixed a crash (`unmapped address` in the active object list) caused by running out of game heap with a long object distance. |

## Requirements

- Windows 10/11 64-bit and a GPU with OpenGL 3.3 or newer
- [.NET 10 Runtime](https://dotnet.microsoft.com/download/dotnet/10.0)
- Your own copy of **MediEvil (USA)**, serial **SCUS-94227**, dumped as `.bin` + `.cue` (2 tracks) or `.chd`
- Only the USA release works: the recompiled code comes from the USA executable

## Installing

1. Install the .NET 10 Runtime.
2. Extract the release and create a `game` folder next to `medievil.exe`, then copy your disc image into it:
   ```
   MediEvilDefinitiveHDPC\
   ├── medievil.exe
   ├── replacements\          (optional HD texture pack)
   └── game\
       ├── AnyName.cue
       ├── AnyName (Track 1).bin
       └── AnyName (Track 2).bin
   ```
3. Run `medievil.exe`.

### Optional: HD texture pack

Copy a MediEvil texture pack made for DuckStation (files named `texpage-*.png`) into the `replacements` folder next
to `medievil.exe`. Subfolders are fine. Turn it on or off in **SETTINGS > VIDEO > HD TEXTURES**. Texture packs are
the work of their authors and are not included in this repository.

### Optional: Brazilian Portuguese

You need your USA copy and the romsportugues "Medievil (Dublado Remake)" image, plus Python 3:

```
powershell -ExecutionPolicy Bypass -File tools\ptbr\build_all.ps1 `
  -UsaTrack1 "...\MediEvil (USA) (Track 1).bin" -UsaTrack2 "...\MediEvil (USA) (Track 2).bin" `
  -PtBrBin "...\Medievil (Dublado Remake) (www.romsportugues.com).bin" -OutDir "...\output"
```

Copy the contents of `output\gameptbr` (or `gameptbr_semacento`, without accents) into the `game` folder.
Full guide in Portuguese: [INSTALACAO.md](INSTALACAO.md).

## Settings

| Page | Settings |
|---|---|
| VIDEO | Fullscreen, VSync, render scale (1–8x), renderer, true color, dithering, texture filtering, HD textures, widescreen FMVs, widescreen, field of view, terrain draw distance, object distance, frame rate (up to 240 fps), interpolation latency |
| MISC > QUALITY OF LIFE (menu bar) | Free camera, camera collision, camera inversion, modern button layout, unlock cheat menu, infinite health |

### Also in settings.json

| Key | Meaning |
|---|---|
| `display.hd_textures = true` | HD texture pack from the `replacements` folder |
| `display.texture_filter = 0` | 0 original, 1 bilinear on 3D only, 2 bilinear everywhere |
| `display.render_scale = 4` | Internal resolution multiplier (1–8) |
| `display.true_color = false` | 24-bit color instead of the PS1's 15-bit |
| `display.fmv_fill = true` | Cutscene videos fill a 16:9 screen |
| `display.interp_latency = 1` | 0 smooth, 1 low latency |
| `render.fov = 1.0` | Field of view (0.8–1.6) |
| `render.draw_distance = 1.0` | Terrain draw distance (1–3) |
| `render.object_distance = 2.0` | Pickup and enemy distance (1–3) |
| `controls.modern_layout = false` | Cross jumps, Square attacks |
| `qol.camera_control = false` | Free camera on the right stick |
| `qol.no_camera_collision = false` | Lets the free camera pass through walls |
| `cheats.unlock_menu = false` | Shows the game's CHEATS page in the pause menu |
| `cheats.infinite_health = false` | Dan's energy never goes down |

### Performance notes

- If 240 fps stutters, set **interpolation latency** to **Smooth**.
- HD textures load in the background: the original texture can show for a moment when a new area appears.
- A long object distance keeps more enemies and pickups active; the game falls back to the original distance by
  itself when its memory gets low.

## Building from source

Requires the .NET 10 SDK and your USA disc in `disc\` named exactly `MediEvil (USA).cue`,
`MediEvil (USA) (Track 1).bin` and `MediEvil (USA) (Track 2).bin`. The recompiler reads the game code from your
disc; generated code is never committed.

```
dotnet build RecompOne\RecompOne.sln -c Release
dotnet run -c Release --project RecompOne\RecompOne.Recompiler config\MediEvil.json
dotnet build RecompOne.MediEvil.csproj -c Release
```

The game is built to `bin\Release\net10.0\`. Create a `game` folder there with your disc image.

## Credits

**MediEvilDefinitiveHDPC** — **Gustavo "Spring" Melo** (Spring Code).
**PT-BR translation** — **romsportugues**, "Medievil (Dublado Remake)" fan dub and translation.

### Projects studied

- MediEvilRecomp by BlackLabelHQ — native Windows port of MediEvil, the base of this project and compared for features.
- RecompOne by flaffy — PlayStation static recompilation framework and runtime, included and extended (MIT).
- DuckStation by Stenzek — PlayStation emulator, texture replacement pack format (`texpage` names, XXH3 hashing).

### Tools used

- .NET 10, Silk.NET, StbImageSharp, System.IO.Hashing.

## License

RecompOne is licensed under the MIT License (see `RecompOne/LICENSE`). The upstream MediEvil Recomp repository does
not include a license file, so its code remains under its authors' rights; this fork is shared for personal and
educational use. The changes made in MediEvilDefinitiveHDPC are provided under the MIT License.

### Attribution

If you use, share, modify or build upon MediEvilDefinitiveHDPC (code, builds, videos, mods or other derived work),
you must give proper credit to **Gustavo "Spring" Melo (Spring Code)** and link to this repository, and keep the
credits listed above.

## Legal

This project is not affiliated with or endorsed by Sony Interactive Entertainment or BlackLabelHQ. MediEvil and
PlayStation are trademarks of Sony Interactive Entertainment. This repository contains no code or data from the game:
the game code is recompiled locally from your own disc. Release builds contain the recompiled program code only, like
the upstream MediEvil Recomp releases; all game data (graphics, audio, video, levels) is read from your disc. You need
your own legally obtained copy of the game.
