#!/usr/bin/env python3
"""Consistency checks that need no game files: the patch data is complete and well-formed, and the unit tests pass."""

import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import controller
import sdhc

bad = []
if len(sdhc.CAVE) != 384:
    bad.append("SDHC codecave is %d bytes, expected 384" % len(sdhc.CAVE))
if len(sdhc.SITES) != 12:
    bad.append("expected 12 SDHC hook sites, found %d" % len(sdhc.SITES))
if len({s[0] for s in sdhc.SITES}) != len(sdhc.SITES):
    bad.append("duplicate SDHC hook site")

try:
    with open(controller.blob_path(), "rb") as f:
        cp = f.read()
    if cp[:4] != b"CPAD":
        bad.append("prebuilt/classic_pad.bin is not a classic_pad blob")
    else:
        entry, count = struct.unpack_from(">II", cp, 4)
        pos = 12
        for _ in range(count):
            addr, size = struct.unpack_from(">II", cp, pos)
            pos += 8 + size + (-size % 4)
            if not (controller.TEXT0_ADDR <= addr and addr + size <= controller.TEXT0_ADDR + controller.TEXT0_SIZE):
                bad.append("classic_pad piece 0x%X is outside Text 0" % addr)
        if pos != len(cp):
            bad.append("classic_pad.bin has %d stray bytes" % (len(cp) - pos))
except OSError as e:
    bad.append("cannot read classic_pad.bin: %s" % e)

for p in bad:
    print(p)
if bad:
    sys.exit(1)

r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", os.path.join(HERE, "..", "tests")])
print("ok" if r.returncode == 0 else "tests failed")
sys.exit(r.returncode)
