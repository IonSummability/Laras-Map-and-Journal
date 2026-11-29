<p align="center"><img src="assets/banner.webp" alt="Lara’s Map and Journal" width="100%"></p>

# Lara’s Map and Journal

*Every adventure deserves to be remembered.*

[![Version](https://img.shields.io/badge/version-1.0-b18b53)](https://www.nexusmods.com/tombraidertrilogyremastered/mods/1145) [![License](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE) ![Platform](https://img.shields.io/badge/platform-Windows%20x64-444444) ![Python](https://img.shields.io/badge/build-Python%203.14-3776AB)

An immersive exploration companion for **Tomb Raider I–III Remastered**. Discover the world room by room, mark mysteries on your own map and record your adventures in a personal field journal. The application is standalone and reads game memory without modifying game files or saves.

**[Download on Nexus Mods](https://www.nexusmods.com/tombraidertrilogyremastered/mods/1145)** · [Source code](source_code/) · [Build guide](source_code/BUILD.txt) · [Report an issue](../../issues)

## Explore, discover, remember

![Interactive survey map](assets/survey.webp)

- **Dynamic minimap:** square or circular layouts, custom position, camera-relative orientation and level-specific themes.
- **Interactive survey:** pan, zoom and browse discovered floors; choose Detailed (up to 10), Balanced (6) or Broad (3) floor grouping.
- **Personal cartography:** six field note symbols, handwritten labels, persistent discoveries and expedition trails.
- **Field journal:** write chapter entries, revisit recorded surveys and export maps.
- **Your controls, your way:** keyboard and mouse, XInput controllers, configurable survey shortcuts and adjustable virtual keyboard.
- **Immersive presentation:** parchment maps, procedural journal sounds and optional locally sourced original voice cues.

| In-game minimap | Field journal |
| --- | --- |
| ![Minimap](assets/minimap.webp) | ![Journal](assets/journal.webp) |

<details>
<summary>Control panel preview</summary>

![Settings](assets/settings.webp)

</details>

## Installation

1. Download the Windows release from [Nexus Mods](https://www.nexusmods.com/tombraidertrilogyremastered/mods/1145), when available.
2. Extract the entire archive to a writable folder. Keep `Laras_Map_and_Journal.exe` beside `_internal/`.
3. Launch Tomb Raider I–III Remastered (windowed or borderless mode recommended).
4. Launch the journal executable and return to the game.

No Python installation is needed for the packaged Windows release. Press **Insert** to open the interactive map. Configure controller shortcuts in the Journal settings page. Pause the game before using the survey. See the [complete controls and instructions](source_code/README.txt).

## Compatibility

Targets Tomb Raider I, II and III Remastered on Windows x64, Steam Challenge Mode Update 4 (build 25209630). Legacy profiles are included for Gold Edition. Compatibility depends on the game build and installed modifications; see [compatibility notes](source_code/COMPATIBILITY.txt). TR IV–VI Remastered is not supported by this edition.

## Building from source

For developers and security reviewers: the corresponding application source and build scripts are in [`source_code/`](source_code/).

Install official 64-bit Python 3.14 with Tkinter and the Python launcher. In PowerShell, from a writable checkout:

```powershell
cd source_code
& ".\Build Windows EXE.bat"
```

The builder creates an isolated environment, installs the pinned build dependencies, runs regression tests, packages the Windows executable and assembles release archives under `release/`. Internet access is needed for initial dependency installation. If Tcl/Tk license notices are missing, follow the version-matching instructions in [BUILD.txt](source_code/BUILD.txt); do not bypass the licensing checks.

The [build guide](source_code/BUILD.txt), [test report](source_code/TEST_REPORT.txt) and [attribution notices](source_code/NOTICE.txt) provide more detail. The application is intended for offline single-player use; online challenge or anti-cheat compatibility is not guaranteed.

## Credits and license

Thanks to [Burn and Tomb Raider Remastered Multiplayer](https://github.com/burn-sours/tomb-raider-remastered-multiplayer) for the upstream memory-layout work, and [TRJTA](https://www.nexusmods.com/tombraidertrilogyremastered/mods/945) for Gold Edition. No original game binaries or Gold Edition assets are included in the application distribution. See [NOTICE.txt](source_code/NOTICE.txt) for attribution and [LICENSE](LICENSE) for GPL-3.0 terms.

This is an unofficial fan project, developed in part with AI assistance, and is not affiliated with the game’s developers or publishers.

*Happy raiding!*
