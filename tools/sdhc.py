"""SDHC card support: Bero's SDHC Extension, ported to Ranch's RVL-SDK sdi_api.o / sd_drv.o.

It is applied as `b` trampolines into free space in Text 0 and converts the SD driver's byte addressing to
the block addressing an SDHC card needs.  This is only half of SDHC: the card is initialised by IOS, and
Ranch's stock IOS35 has no SDHC support, so the title's TMD is also pointed at IOS58 (see patcher.py).

Offsets are into the decompressed main DOL (the WAD's content 1).  The codecave, 0x80004DF4-0x80004F78,
holds the SDHC flag at 0x80004F04, the guard at 0x80004F78 and helpers at 0x80004F08 / 0x80004F28 /
0x80004F50.  It must still be zero (otherwise the DOL is already patched, or another mod uses the gap),
and every hook site must still hold the original instruction.
"""

import struct

IOS = 58

CAVE_OFFSET = 0x000EF4
CAVE = bytes.fromhex(
    "546302D741820014386000013C80800060844F04906400002C1D00004849EF30"
    "806100145463025341820028380000098061000C5463C2BE386300011CC30400"
    "3C60804A60631B407C6903A64E80042080A1000C4849CCBC3D608000616B4F78"
    "816B00002C0B0000418200242C0400404182001C39600001916100083D60804A"
    "616B3D747D6903A64E8004209421FFC0600000004849F10038C000002C160000"
    "4182000838C00001600000004849EF74807C001C2C030001806DEFF441820034"
    "8003000090190000800300049019000480030008901900088003000C9019000C"
    "3C60804A60633F447C6903A64E800420600000004849F054380000003C608000"
    "60634F78900300003C60806D4849BE3C000000003EC0800062D64F0482D60000"
    "2C160000418200087C8023787C0400404E8000203F00800063184F0483180000"
    "2C1800004182000C7CB92B78480000087F2531D6548006FF4E8000203C608000"
    "60634F04806300002C0300004182000C3B390001480000087F39BA144E800020"
)

# (file offset, new word, original word); the original is the instruction at 0x804xxxxx noted beside it.
SITES = [
    (0x3E42F8, 0x4BB641B4, 0x3C60806D),  # 804a0d38
    (0x3E4CC8, 0x4BB63821, 0x7F2531D6),  # 804a1708
    (0x3E4E14, 0x4BB636FD, 0x7F39BA14),  # 804a1854
    (0x3E4EC4, 0x4BB63625, 0x7F2531D6),  # 804a1904
    (0x3E5010, 0x4BB63501, 0x7F39BA14),  # 804a1a50
    (0x3E50C0, 0x4BB63314, 0x80A1000C),  # 804a1b00
    (0x3E72FC, 0x4BB610B8, 0x2C1D0000),  # 804a3d3c
    (0x3E73D0, 0x4BB6107C, 0x38C00001),  # 804a3e10
    (0x3E74F8, 0x4BB60F6C, 0x806DEFF4),  # 804a3f38
    (0x3E7544, 0x4BB60EC8, 0x9421FFC0),  # 804a3f84
    (0x3E7948, 0x4BB60B81, 0x7C040040),  # 804a4388
    (0x3E7C84, 0x4BB60845, 0x7C040040),  # 804a46c4
]


def apply(dol):
    """Patch the decompressed DOL (a bytearray) in place."""
    if len(dol) < SITES[-1][0] + 4:
        raise ValueError("main.dol is too short to be the game")
    if dol[CAVE_OFFSET : CAVE_OFFSET + len(CAVE)] == CAVE:
        raise ValueError("SDHC support is already patched in")
    if any(dol[CAVE_OFFSET : CAVE_OFFSET + len(CAVE)]):
        raise ValueError("the SDHC codecave is not empty: this is not the stock main.dol")
    for off, _new, old in SITES:
        if struct.unpack_from(">I", dol, off)[0] != old:
            raise ValueError("unexpected instruction at 0x%X: this is not the stock main.dol" % off)
    dol[CAVE_OFFSET : CAVE_OFFSET + len(CAVE)] = CAVE
    for off, new, _old in SITES:
        struct.pack_into(">I", dol, off, new)
