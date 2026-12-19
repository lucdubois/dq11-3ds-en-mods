# Dragon Quest XI (3DS) mods

Code patches for the Nintendo 3DS version of *Dragon Quest XI: Sugisarishi Toki o Motomete*, built against the
English fan translation by World Tree Translation (v1). They run on a New 3DS with Luma3DS and in the Azahar emulator.

There are two ways to get them:

| | What you get | What you need |
|---|---|---|
| [Plugin](#plugin-with-an-in-game-menu) | A `.3gx` plugin with a menu to switch features and change settings while playing | Luma3DS with its plugin loader, or Azahar |
| [Web builder](#web-builder) | A `code.ips` with the features you tick | A browser |

This repository also holds the tools that make both (see [Building from source](#building-from-source)). It contains no game data.

## What the mods do

**Standard features**

- **Camera tilt.** The C-stick moves the camera up and down as well as left and right.
- **Springy nudge.** In cutscenes, battles and fixed-camera rooms the C-stick nudges the view, and it springs back when released.
- **Skippable intro.** Hold Y to skip the opening movie of a new game.
- **Fast battles.** Hold ZR in battle for double speed.

**Stereoscopic 3D (New 3DS only, experimental)**

The game's 3D mode never uses the stereoscopic screen. With this the game draws a second picture for the right
eye, so the 3D slider works.

- Text, menus and icons sit at screen depth, and nothing in the scene comes out in front of them.
- Drawing two pictures is too much for the console in busy towns, which drop from 30 to 20 frames per second.
  Two options deal with that:
  - Catch-up (`--catchup`) keeps the game at normal speed when frames are slow. Without it a town at 20 fps plays at two thirds speed.
  - Far NPCs left out (`--cull`), but only in scenes that are heavy and actually running slowly.
    They fade out between 12 and 15 units from the camera. Holding ZL can show them all (`--zl`).
- With the slider at zero the game is drawn once, as usual.

## Plugin with an in-game menu

`plugin/` is the same set of patches as a 3GX plugin, made with
[CTRPluginFramework](https://gitlab.com/thepixellizeross/ctrpluginframework). It writes the patches into the
running game, so nothing has to be rebuilt to change an option:

- Press Select in the game to open the menu. Every feature is an on/off entry and every setting a number entry,
  in three folders (Camera, Speed, Stereoscopic 3D). "Back to normal settings" resets them all.
- A change takes effect when the menu is closed. The choices are kept in `dq11mods.cfg` next to the plugin.
- The button combination that opens the menu can be changed in the menu's Tools > Settings.

**Installing the plugin**

1. Copy `dq11mods.3gx` to `/luma/plugins/0004000000199200/` on the SD card (Azahar: the same path inside its
   `sdmc` folder).
2. Luma3DS: open the Rosalina menu (L + Down + Select by default) and turn on "Plugin Loader".
   Azahar: turn on "Enable 3GX plugin loader" in the system settings.
3. Remove any `code.ips` of these mods. The plugin checks the game's code before touching it, and does nothing
   (with a red message) if a patch is already applied or the game is another version.

**Building the plugin**

It needs devkitARM with libctru, plus CTRPluginFramework's library and
[3gxtool](https://gitlab.com/thepixellizeross/3gxtool), both built from source.

```
python3 mod/mkweb.py <game.3ds or game.cia>      # docs/data.js, as for the web builder
python3 mod/mkplugin.py <game.3ds or game.cia>   # plugin/Sources/patches.inc from docs/data.js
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

`plugin/Sources/patches.inc` and `docs/data.js` are generated and committed, like the web builder's data.

## Web builder

`docs/` is a page that makes the patch in the browser, with a checkbox per feature and inputs for the settings.
It needs neither Python nor clang nor the game. To publish it, turn on GitHub Pages for the repository with
"Deploy from a branch", folder `/docs`.

A browser cannot assemble code, so `docs/data.js` holds every piece of the patch already assembled. It is
made on a computer that has the game, and committed. After any change to `mod/build.py`:

```
python3 mod/mkweb.py <game.3ds or game.cia>     # writes docs/data.js
node docs/test.mjs <game.3ds or game.cia>       # every combination of options, compared with build.py
```

To try the page locally, open `docs/index.html` in a browser.

## Building from source

Both the web builder's data and the plugin are made from `mod/build.py`, which needs:

- Python 3
- `clang` with ARM support (the patch code is assembled with `clang -target armv6k-none-eabi`)
- A decrypted `.3ds` or `.cia` of the game with v1 of the World Tree Translation English patch applied

The build checks the bytes it replaces and stops if they don't match, so it will not silently produce a broken
patch for another version of the game. Only the ROM with v1 of the translation has been tried.

It can also make a `code.ips` directly:

```
python3 mod/build.py <game.3ds or game.cia> code.ips [options]
```

| Options | Result |
|---|---|
| none | Standard build: tilt, nudge, intro skip, fast battles |
| `--no-tilt` `--no-nudge` `--no-skip-intro` `--no-fast-battles` | Leave a feature out |
| `--invert` | Tilt and nudge up/down swapped |
| `--catchup` | Normal game speed when frames are slow (with or without 3D) |
| `--cull --catchup` | 3D build, recommended |
| `--cull --catchup --zl` | The same, and holding ZL draws every character anyway |
| `--stereo --both` | 3D build, both eyes always drawn, nothing left out |
| `--stereo` | 3D build that draws one eye per frame in busy scenes (kept for reference; it flickers) |
| add `--profile` | 3D build with frame-time bars on the bottom screen (includes `--zl`) |
| `NAME=value` | Change a setting, for example `BATTLE_SPEED=3 DEPTH=0.07 CULL_DIST=18 CULL_FADE=14` |

The settings are the constants at the top of `mod/build.py` (tilt range and speed, nudge strength, depth,
distances, battle speed). `CULL_FADE` equal to `CULL_DIST` means no fade.

With `--profile`, three bars show CPU time, GPU time and the whole frame, at 4 pixels per millisecond with a
yellow line every 1/60 s.

`--reproj` is a failed experiment (the right eye made from the left picture) and is kept only for reference.

## Installing a code.ips

The game's title ID is `0004000000199200`.

**New 3DS with Luma3DS**

1. Copy `code.ips` to `/luma/titles/0004000000199200/code.ips` on the SD card.
2. Hold Select while booting and turn on "Enable game patching".

**Azahar**

Copy `code.ips` to `load/mods/0004000000199200/exefs/code.ips` in Azahar's user folder
(`/storage/emulated/0/Azahar` on Android).

A save state brings back the code it was saved with. After installing a new build, start the game and load a
normal save.

## What has been tested

- The standard build is used on a real New 3DS and in Azahar.
- The 3D build has been used on one New 3DS. Catch-up and the far-character rule were mostly tried in one busy
  town; battles and cutscenes at low frame rates are untested.
- Fast battles work on a real New 3DS. The automated check covers one ordinary battle only: no boss, no battle played to its end.
- The plugin: in Azahar every option was switched on and off through the menu with the game running. On a real
  New 3DS (Luma3DS v13.3) it loads and its menu works; the first version blocked the C-stick, ZL and ZR in the
  game, and the fix for that has not been confirmed on the console yet.

## Tests and tools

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
