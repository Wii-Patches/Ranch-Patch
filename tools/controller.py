"""Classic Controller / GameCube controller support.

src/classic_pad/classic_pad.c, built into prebuilt/classic_pad.bin by src/classic_pad/build.sh (devkitPPC;
the .bin is committed).  The game's 30 Hz pad sampler calls `bl KPADRead` once per channel; that call is
redirected to a wrapper that makes a Classic Controller, or a GameCube controller in the same port, look
like a Wii Remote + Nunchuk: left stick / control stick = pointer, right stick / C-stick = Nunchuk stick.

The code is split over several zero-filled gaps in Text 0 (see classic_pad.ld).  Each piece is refused if
it would overwrite anything that is not zero, and the original `bl KPADRead` must still be at the hook site.
Offsets are into the decompressed main DOL (the WAD's content 1).
"""

import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

TEXT0_ADDR, TEXT0_OFF, TEXT0_SIZE = 0x80004000, 0x100, 0x24E0
TEXT1_ADDR, TEXT1_OFF = 0x800BF020, 0x25E0
KPAD_CALL = 0x8038C434  # bl KPADRead
KPAD_READ = 0x80586910


def blob_path():
    if getattr(sys, "frozen", False):
        return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)), "prebuilt", "classic_pad.bin")
    return os.path.join(HERE, "prebuilt", "classic_pad.bin")


def make_branch(src, dst):
    off = dst - src
    if off < 0:
        off += 1 << 26
    return 0x48000000 | (off & 0x03FFFFFC)


KPAD_CALL_OFF = TEXT1_OFF + KPAD_CALL - TEXT1_ADDR
KPAD_ORIGINAL = make_branch(KPAD_CALL, KPAD_READ) | 1  # bl


def apply(dol, blob=None):
    """Patch the decompressed DOL (a bytearray) in place."""
    if blob is None:
        with open(blob_path(), "rb") as f:
            blob = f.read()
    cp = blob
    if cp[:4] != b"CPAD":
        raise ValueError("classic_pad.bin is damaged")
    if len(dol) < KPAD_CALL_OFF + 4:
        raise ValueError("main.dol is too short to be the game")
    if struct.unpack_from(">I", dol, KPAD_CALL_OFF)[0] != KPAD_ORIGINAL:
        raise ValueError("unexpected instruction at the KPADRead call: already patched, or not the stock main.dol")
    entry, count = struct.unpack_from(">II", cp, 4)
    pieces, pos = [], 12
    for _ in range(count):
        addr, size = struct.unpack_from(">II", cp, pos)
        pos += 8
        data = cp[pos : pos + size]
        pos += size + (-size % 4)
        if not (TEXT0_ADDR <= addr and addr + size <= TEXT0_ADDR + TEXT0_SIZE):
            raise ValueError("classic_pad piece 0x%X is outside Text 0" % addr)
        off = TEXT0_OFF + addr - TEXT0_ADDR
        if any(dol[off : off + size]):
            raise ValueError(
                "classic_pad piece 0x%X would overwrite non-zero bytes: another patch uses this gap" % addr
            )
        pieces.append((off, data))
    for off, data in pieces:  # nothing is written unless every piece fits
        dol[off : off + len(data)] = data
    struct.pack_into(">I", dol, KPAD_CALL_OFF, make_branch(KPAD_CALL, entry) | 1)
    return count
