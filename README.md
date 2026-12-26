# Dragon Quest XI (3DS) mods

Code patches for the Nintendo 3DS version of *Dragon Quest XI: Sugisarishi Toki o Motomete*, built against the
[English fan translation by World Tree Translation](https://world-tree-translation.github.io/DragonQuestXI3DSTranslation/) (v1 and v1.1). They run on a New 3DS with Luma3DS and in the Azahar emulator.

## Two ways to install

The mods come in two forms. They are independent: neither needs the other, and you install only one of them.
Both have the same features, except two that are in the plugin only: switching between 2D and 3D anywhere, and drawing
only the map in view (for smoother 3D).

| | [Option 1: plugin](#option-1-plugin-with-an-in-game-menu) | [Option 2: patch from the web builder](#option-2-patch-from-the-web-builder) |
|---|---|---|
| What you install | `dq11mods.3gx`, downloaded ready to use | A `code.ips` you make in your browser |
| Choosing features | In a menu inside the game, at any time | In the web page, before downloading. To change something, make a new file |
| What you need | Luma3DS with its plugin loader, or Azahar | Luma3DS or Azahar |

Neither needs the game's files on a computer, and nothing has to be built. If both are installed, the plugin
notices that the game is already patched and does nothing.

## What the mods do

**Standard features**

- **Camera tilt.** The C-stick moves the camera up and down as well as left and right.
  Tilted low, the camera moves closer to the hero instead of going under the ground.
- **Springy nudge.** In cutscenes, battles and fixed-camera rooms the C-stick nudges the view, and it springs back when released.
- **Fast-forward in battles.** Hold ZR in battle for double speed (3x or 4x on request).
- **Fast-forward elsewhere.** Hold ZR outside battles to run the game 2x faster (3x or 4x on request):
  walking around, menus, conversations and cutscenes. Music and pre-rendered movies keep their speed.
- **Fast forward (ZR): hold, toggle or off.** Hold (the default) speeds the game up while ZR is held. Toggle: one
  press of ZR turns fast battles and fast-forward on, the next press turns them off. Off: ZR does nothing.

**Switch between 2D and 3D anywhere (plugin only)**

After the opening chapters the game only lets you change between its 2D and 3D modes at a church. With the plugin, tap ZL
twice quickly while walking around: the game changes mode and puts you at the matching spot of the other map.

- Tap ZL twice again without walking away and you are back exactly where you were.
- In Heliodor, Cobblestone and the fields around them the spot comes from the game's own table. Elsewhere it is worked out
  from the doors and people both maps share, so it can be a few steps off.
- The 2D world map and the 3D fields are drawn very differently. The spot is worked out from the towns, caves and camps around
  you, so it is the right area rather than the exact place.
- It does nothing in battles, menus, conversations and cutscenes, or while riding. A few places exist in one mode only,
  such as the past worlds of Tickington and small islands of the 2D world map; a message says so.

**Battle camera (off unless you turn it on)**

In battle the C-stick turns the camera around the enemies, and up and down lowers and raises it.
The circle pad up and down zooms in and out, and the view springs back when released. Battle menus are then used
with the d-pad only, and the nudge is not used in battles. The view of the party after a victory is not affected.

**Stereoscopic 3D (New 3DS only, experimental)**

The game's 3D mode never uses the stereoscopic screen. With this the game draws a second picture for the right
eye, so the 3D slider works.

- Drawing two pictures is too much for the console in busy maps, which drop from 30 to 20 frames per second.
  Three options help with that:
  - Only the map in view is drawn (plugin only, on by default). The game always draws the whole map, also what is behind
    the camera. The picture stays the same, and it takes a few seconds to start working in a new place.
  - Catch-up keeps the game at normal speed when frames are slow. Without it a town at 20 fps plays at two thirds speed.
  - Far NPCs left out, but only in towns and dungeons that are heavy and actually running slowly. Never in cutscenes,
    battles or out in the fields.
    They fade out between 26 and 30 units from the camera. In the web builder's patch, holding ZL can show them all.
    On by default in the plugin, off in the web builder.

  On a New 3DS, the first alone was enough to hold 30 frames per second in Heliodor. In Downtown Heliodor
  it took the first and the last together.
- On the title screen the scenery stands behind the logo, and the paper a little behind the menu (plugin only).
- With the slider at zero the game is drawn as usual.

## Option 1: plugin with an in-game menu

A 3GX plugin that writes the patches into the running game, so options can be changed while playing.

**Installing**

1. Download `dq11mods.3gx` from the [latest release](https://github.com/lucdubois/dq11-3ds-en-mods/releases/latest).
2. Copy it to `/luma/plugins/0004000000199200/` on the SD card (Azahar: the same path inside its `sdmc` folder).
3. Luma3DS: open the Rosalina menu (L + Down + Select by default) and turn on "Plugin Loader".
   Azahar: turn on "Enable 3GX plugin loader" in the system settings.
4. If you used option 2 before, remove its `code.ips`. The plugin checks the game's code before touching it, and
   does nothing if a patch is already applied or the game is another version. It works with v1 and v1.1 of the translation.

**Using the menu**

- Press Select in the game to open the menu. Every feature is an on/off entry and every setting a number entry,
  in three folders (Camera, Speed, Stereoscopic 3D). "Back to normal settings" resets them all.
- A change takes effect when the menu is closed. The choices are kept in `dq11mods.cfg` next to the plugin.
- The button combination that opens the menu can be changed in the menu's Tools > Settings.

## Option 2: patch from the web builder

A `code.ips` file holding the features you chose. The emulator or Luma3DS applies it when the game starts. There is no menu
in the game.

**Making the patch**

Open the [web builder](https://lucdubois.github.io/dq11-3ds-en-mods/), select the features you want and download
`code.ips`. Everything happens in the page: no game data is needed and nothing is uploaded.
The same `code.ips` works with v1 and v1.1 of the translation.

**Installing on a New 3DS with Luma3DS**

1. Copy `code.ips` to `/luma/titles/0004000000199200/code.ips` on the SD card.
2. Hold Select while booting and turn on "Enable game patching".

**Installing in Azahar**

Copy `code.ips` to `load/mods/0004000000199200/exefs/code.ips` in Azahar's user folder
(`/storage/emulated/0/Azahar` on Android).

A save state brings back the code it was saved with. After installing a new `code.ips`, start the game and load a
normal save.

## Building from source

Nobody needs this to install the mods. This repository holds the tools that make the plugin and the web
builder's data. It contains none of the game's files; `plugin/Sources/spots.dat` is a table of matching positions worked out from its maps.

### The patches

Both the plugin and the web builder's data are made from `mod/build.py`, which needs:

- Python 3
- `clang` with ARM support (the patch code is assembled with `clang -target armv6k-none-eabi`)
- A decrypted `.3ds` or `.cia` of the game with v1 or v1.1 of the World Tree Translation English patch applied

The build checks the bytes it replaces and stops if they don't match, so it will not silently produce a broken
patch for another version of the game. Only the ROMs with v1 and v1.1 of the translation have been tried.

It can also make a `code.ips` directly:

```
python3 mod/build.py <game.3ds or game.cia> code.ips [options]
```

| Options | Result |
|---|---|
| none | Standard build: tilt, nudge, fast battles, fast-forward |
| `--no-tilt` `--no-nudge` `--no-fast-battles` `--no-fast-forward` | Leave a feature out |
| `--invert` | Tilt, nudge and battle camera up/down swapped |
| `--orbit` | Battle camera: C-stick turns around the enemies, circle pad zooms |
| `--zr-toggle` | ZR switches the fast-forward on and off (one press each) instead of being held |
| `--catchup` | Normal game speed when frames are slow (with or without 3D) |
| `--stereo --both --catchup` | 3D build, recommended: both eyes always drawn, nothing left out |
| `--cull --catchup` | 3D build that leaves out far NPCs in slow, busy scenes |
| `--cull --catchup --zl` | The same, and holding ZL draws every NPC anyway |
| `--stereo` | 3D build that draws one eye per frame in busy scenes (kept for reference; it flickers) |
| add `--profile` | 3D build with frame-time bars on the bottom screen (includes `--zl`) |
| `NAME=value` | Change a setting, for example `BATTLE_SPEED=3 FF_SPEED=3 DEPTH=0.07 CULL_DIST=18 CULL_FADE=14` |

The settings are the constants at the top of `mod/build.py` (tilt range and speed, nudge strength, battle camera speed and zoom, depth,
distances, battle speed). `CULL_FADE` equal to `CULL_DIST` means no fade.

With `--profile`, three bars show CPU time, GPU time and the whole frame, at 4 pixels per millisecond with a
yellow line every 1/60 s.

`--reproj` is a failed experiment (the right eye made from the left picture) and is kept only for reference.

### The plugin

`plugin/` is the same set of patches as a 3GX plugin, made with
[CTRPluginFramework](https://gitlab.com/thepixellizeross/ctrpluginframework).

It needs devkitARM with libctru, plus CTRPluginFramework's library and
[3gxtool](https://gitlab.com/thepixellizeross/3gxtool), both built from source.

```
python3 mod/mkweb.py <game v1> <game v1.1>       # docs/data.js, as for the web builder (each a .3ds or .cia)
python3 mod/mkplugin.py <game v1> <game v1.1>    # plugin/Sources/patches.inc from docs/data.js
cd plugin && make CTRPFLIB=<ctrpluginframework>/Library    # with 3gxtool in the PATH
python3 plugin/test/run.py <game.3ds or game.cia>          # from the top folder: the patch writer, compared with build.py
```

- **Use the versions from before the "3GX$0003" format** (framework commit `49607a9`, 3gxtool `57e3160`).
  Luma3DS releases up to v13.5 only load "3GX$0002" and call a newer plugin outdated.
- At that commit the library stops on a compiler warning with a recent gcc: remove `-Werror` from
  `Library/Makefile`. `make lib/libctrpf.a` is enough; the Action Replay, search, hex editor, game guide and
  RAM dumper can be left out (`CTRPF_FEATURE_...=0`).
- On macOS, 3gxtool needs two changes to build (accept the OS in `extern/dynalo`'s `config.hpp`, and no
  `-static` in `CMakeLists.txt`).
- `plugin/Makefile` and `plugin/3gx.ld` come from the framework's blank template.

`plugin/Sources/areas.hpp` draws only the map in view. It is part of the plugin itself, not of the patches made by `mod/build.py`.

`plugin/Sources/patches.inc` and `docs/data.js` are generated and committed, like the web builder's data.
Give both scripts every version of the translation to support, in the same order: `mkweb.py` stops if the patch is not the same for all of them.

### Tests and tools

`mod/dev/` holds the tests and the tools used to study the game. The tests run the game's real code in the
Unicorn CPU emulator on memory taken from Azahar save states. They check code and GPU command lists, not
pictures or speed.

```
cd mod/dev
python3 -m venv venv && venv/bin/pip install capstone unicorn numpy
venv/bin/python setup.py <game.3ds or game.cia>
./runtests.sh
```

This also needs `zstd`. The save states are not in this repository, because they contain the game's memory.
`setup.py` expects them as `mod/dev/state/<name>.zst`; each test's first lines say which scene it needs.

## Credits

Built on the English fan translation of the game by World Tree Translation. The patch leaves the translation's own code and memory alone.

The plugin uses CTRPluginFramework by The Pixellizer Group (Nanquitas, PabloMK7 and contributors).
