# Ranch Patch

Add **SDHC card support** and **Classic Controller / GameCube controller support** to
**My Pokémon Ranch** (WiiWare: USA `WBME`, Europe `WBMP`, Japan `WBMJ`). Each patch is a
checkbox (or a flag): use either one, or both.

It takes a Ranch WAD you already have — the translated build from
the Ranch translation build (`mpr-pt-translation`, `61.sh`), or an
untouched official WAD — and writes a patched copy next to it. Nothing from the game is
included in this repository.

![My Pokémon Ranch](assets/logo.png)

## Status

The patch bytes are identical to what `mpr-pt-translation`'s `appl.py` writes (checked on the
USA and Japan WADs), and each patch refuses a `main.dol` that is not the stock one. The unit
tests build a synthetic WAD and run on every push. The controller and SDHC patches were tested
in Dolphin when they were written for `mpr-pt-translation`; **not yet tested on a real Wii**.

**Known limits:**

- a GameCube controller plays in the port with the same number as the player; it works with no Wii Remote connected
- the SDHC patch is only half of SDHC: the title is also moved to IOS58 (see [SDHC](#sdhc-card-support)),
  so IOS58 must be installed on the Wii
- the output is fake-signed, like any patched WAD

## Patches

### SDHC card support

SDHC needs **two** things, and only works when both are present, so ticking this does both:

1. **Addressing.** Bero's SDHC Extension, ported to Ranch's copies of the RVL-SDK `sdi_api.o` /
   `sd_drv.o`: the SD driver's byte addressing becomes the block addressing an SDHC card expects.
2. **IOS.** Ranch ships requiring IOS35, which cannot initialise an SDHC card, so the game would say
   "the card inserted in the SD card slot is not recognized" however correct the addressing is.
   The patcher points the title at **IOS58**.

Leave it off and the WAD keeps IOS35 and the original SD driver.

### Classic Controller and GameCube controller

Play with a **Classic Controller** (on any Wii Remote) or a **GameCube controller**. A real Wii
Remote keeps working as before, and pointing it takes the cursor back from the stick. Each input is
fed to the game as the Wii Remote / Nunchuk input in the first column:

| Wii Remote + Nunchuk | Classic Controller | GameCube controller |
|---|---|---|
| pointer | left stick | control stick |
| Nunchuk stick | right stick | C-stick |
| A / B | A / B | A / B |
| D-pad | D-pad | D-pad |
| + | + or R | R (click, or analog past 2/3) |
| – | – or L | L (click, or analog past 2/3) |
| 1 | Y | Y |
| 2 | X | X |
| Z | ZR | Z |
| C | ZL | — |
| HOME | HOME | START |

## Installing

### Patch your WAD

You need a `.wad` of the game. The Wii **common key** is built in; to use a different one,
put a 16-byte `common-key.bin` next to the patcher, choose it in the app, or pass `--key`. Download the patcher for your system from the releases
page or the latest CI run, or run it from source (Python 3 with tkinter and `pycryptodome`):

```bash
pip install pycryptodome tkinterdnd2
python3 tools/gui.py
```

Command line (both patches by default):

```bash
python3 tools/patcher.py "Ranch (USA).wad" "Ranch (USA) patched.wad" [--key common-key.bin] [--no-sdhc] [--no-controller]
```

The patcher recognises Ranch by its title ID and the stock `main.dol` by its bytes; other games, other
versions and WADs that already have a patch are refused. The original is never modified.

## Building from source

```bash
pip install pycryptodome
python3 tools/check.py          # consistency checks + unit tests (no game files needed)
pip install pyinstaller tkinterdnd2 && tools/build_gui.sh    # the standalone app
```

CI (`.github/workflows/build-gui.yml`) runs the checks and builds the app for macOS (universal),
Linux and Windows on every push; tagged pushes attach the apps to a release. To bundle the common key
into CI builds, add its base64 as the `COMMON_KEY_B64` repository secret.

The controller code is `src/classic_pad/classic_pad.c`; `src/classic_pad/build.sh` (devkitPPC)
rebuilds `tools/prebuilt/classic_pad.bin`, which is committed.

How the patches work is in [docs/TECHNICAL.md](docs/TECHNICAL.md).

## Credits

- **Bero** — the SDHC Extension the addressing patch is ported from.
- The GameCube-as-Classic-Controller approach is shared with
  [ACCF-Patch](https://github.com/Wii-Patches/ACCF-Patch) and
  [Fluidity-Patch](https://github.com/Wii-Patches/Fluidity-Patch), whose patcher and GUI this repo follows.
- My Pokémon Ranch is © Nintendo / The Pokémon Company. The logo is from the Pokémon Wiki.

No support will be provided for this tool.

## License

MIT — see [LICENSE](LICENSE).

Copyright (c) 2026-2027 quatric

Copyright (c) 2026-2027 quatric


---

## Contact

- Discord: https://discord.gg/GDsUqK498S

## Crash reports

If the patcher crashes or shows an error message, an anonymous report goes to the developer's [Sentry](https://sentry.io) so the problem can be fixed: what went wrong and where in the program, this build's name, the operating system and Python versions, and the last lines of the window's log. Disc image names are kept; folders, user names, addresses and anything you typed are not. Sentry's servers note the country and city a report comes from; the address itself is not stored. Nothing is sent while everything works.

It uses only Python's standard library, runs in the background and gives up after a few seconds, so it can't get in the way of patching. To switch it off, set the environment variable `DO_NOT_TRACK=1` (or `NO_CRASH_REPORT=1`) before opening the patcher, or create an empty file called `.wii-patches-no-crash-report` in your home folder. The code is `tools/crash_report.py`.
