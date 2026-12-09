# How the patches work

The game's code is content index 1 of the WAD, an LZ11-compressed DOL (`tools/lz11.py`). The patcher
decrypts the WAD (`tools/wad.py`), decompresses that DOL, writes the selected patches at fixed file
offsets, recompresses it, and rebuilds and fake-signs the WAD. All addresses below are the same in the
USA, Europe and Japan builds. A patch is refused (nothing is written) unless the bytes it replaces are
exactly the stock ones, so a different version, a different game or an already-patched DOL is caught.

## SDHC (`tools/sdhc.py`)

Bero's SDHC Extension as `b` trampolines into free space in Text 0: 6 hook sites and 6 `bl` redirects
call helpers in a 384-byte codecave that turn byte addressing into 512-byte block addressing.

| | |
|---|---|
| codecave | `0x80004DF4` – `0x80004F78` (file offset `0xEF4`) |
| SDHC flag | `0x80004F04` |
| guard flag | `0x80004F78` |
| helpers | `0x80004F08`, `0x80004F28`, `0x80004F50` |
| hooked | `0x804A3D3C`, `0x804A1B00`, `0x804A3F84`, `0x804A3E10`, `0x804A3F38`, `0x804A0D38` |
| bl-redirected | `0x804A4388`, `0x804A46C4`, `0x804A1708`, `0x804A1904`, `0x804A1854`, `0x804A1A50` |

The card itself is initialised by IOS. Stock Ranch requires IOS35, which has no SDHC (SDv2)
support, so the TMD's required-IOS field (`0x184`) is changed to IOS58, one of the SDHC-capable
IOS (48, 56–62, 70, 80).

## Controller (`tools/controller.py`, `src/classic_pad/`)

The game's 30 Hz pad sampler (`0x8038C3E0`) calls `KPADRead` once per channel at `0x8038C434`.
That `bl` is redirected to a wrapper (`classic_pad.c`) which calls the real `KPADRead` and then
rewrites the `KPADStatus` to look like a Wii Remote + Nunchuk: buttons are remapped, one stick drives a
virtual pointer (clamped to the game's own ±0.889/±0.929 range, only valid while the game has the
pointer enabled), and the other is reported as the Nunchuk stick. The GameCube data comes from the PADRead
ring the same sampler already fills (pad manager `r13-0x1280`, ring at `+0x86C8`). So that Dolphin's
default "Standard Controller in port 1" can't take over a Wii Remote player, a GameCube controller only
joins in once it has been used.

The button maps are `k_map_classic` and `k_map_gamecube` in `classic_pad.c`.

`classic_pad.bin` is the C compiled by `src/classic_pad/build.sh` (devkitPPC) and committed. It is split
across zero-filled gaps between the unused MetroTRK exception stubs in Text 0:

| | |
|---|---|
| wrapper + GameCube poll | `0x80005BF4` – `0x80006098` |
| pointer | `0x800058F4` – `0x80005AA4` |
| helpers | `0x80004F80` – `0x800050A8` (after the SDHC guard word) |
| helpers + libgcc FPR save/restore | `0x800045C4` – `0x800046A4` |
| tuning constants | `0x8000470C` – `0x80004794` |
| button maps | `0x800047F4` – `0x80004860` |
| per-channel state (written at run time) | `0x800048F4` – `0x80004954` |

The patcher refuses to write a piece over anything that is not still zero, and checks the original
`bl 0x80586910` at the hook site. The two patches and the Europe dialog payload (`0x800044F0`) occupy
different gaps, so they combine in any order.

## Region

The patcher never touches the title ID. Some Ranch WADs carry a TMD whose region field (`0x19C`) disagrees
with the title ID (for example a European title marked USA), which a console only runs with a
"region free everything" hack. Every patched WAD has the TMD region set to 3 (region-free).
