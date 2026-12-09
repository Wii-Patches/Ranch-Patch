"""Tests that need no game data: a synthetic DOL that holds exactly the bytes the patches expect to find,
inside a synthetic WAD encrypted with a made-up common key."""
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from Crypto.Cipher import AES

import controller
import lz11
import patcher
import sdhc
import wad

KEY = bytes(range(16))                                   # not the real common key
TITLE_KEY = bytes(range(100, 116))
TITLE_ID = b'\0\1\0\1WBME'


def stock_dol():
    d = bytearray(0x400000)
    for off, _new, old in sdhc.SITES:
        struct.pack_into('>I', d, off, old)
    struct.pack_into('>I', d, controller.KPAD_CALL_OFF, controller.KPAD_ORIGINAL)
    return bytes(d)


def make_wad(dol, title_id=TITLE_ID):
    w = wad.Wad.__new__(wad.Wad)
    w.type, w.version, w.certs, w.footer = b'Is', 0, bytes(0x40), b''
    w.title_id, w.title_key, w.boot_index = title_id, TITLE_KEY, 0
    tik = bytearray(0x2A4)
    tik[0x1DC:0x1E4] = title_id
    tik[0x1BF:0x1CF] = AES.new(KEY, AES.MODE_CBC, title_id + bytes(8)).encrypt(TITLE_KEY)
    tmd = bytearray(0x1E4 + 36 * 2)
    struct.pack_into('>I', tmd, 0, 0x00010001)
    struct.pack_into('>H', tmd, 0x1DE, 2)
    tmd[0x18C:0x194] = title_id
    struct.pack_into('>H', tmd, wad.TMD_REGION, 2)       # deliberately wrong for a USA title
    struct.pack_into('>Q', tmd, wad.TMD_IOS, 0x0000000100000023)
    w.tik, w.tmd = tik, tmd
    w.contents = [[18, 0, 1, b'other content'], [14, 1, 1, lz11.compress(dol)]]
    return w.build()


class Patches(unittest.TestCase):
    def test_each_patch_changes_only_its_own_bytes(self):
        base = stock_dol()
        s = patcher.apply(base, {'sdhc'}, log=lambda _: None)
        c = patcher.apply(base, {'controller'}, log=lambda _: None)
        both = patcher.apply(base, {'sdhc', 'controller'}, log=lambda _: None)
        self.assertNotEqual(s, base)
        self.assertNotEqual(c, base)
        diff = lambda a, b: {i for i in range(len(a)) if a[i] != b[i]}
        self.assertFalse(diff(base, s) & diff(base, c))
        self.assertEqual(diff(base, both), diff(base, s) | diff(base, c))

    def test_sdhc_hooks(self):
        out = patcher.apply(stock_dol(), {'sdhc'}, log=lambda _: None)
        self.assertEqual(out[sdhc.CAVE_OFFSET:sdhc.CAVE_OFFSET + len(sdhc.CAVE)], sdhc.CAVE)
        for off, new, _old in sdhc.SITES:
            self.assertEqual(struct.unpack_from('>I', out, off)[0], new)

    def test_controller_redirects_kpadread(self):
        out = patcher.apply(stock_dol(), {'controller'}, log=lambda _: None)
        word = struct.unpack_from('>I', out, controller.KPAD_CALL_OFF)[0]
        self.assertEqual(word & 0xFC000003, 0x48000001)          # still a bl
        self.assertNotEqual(word, controller.KPAD_ORIGINAL)

    def test_refuses_already_patched(self):
        for which in ({'sdhc'}, {'controller'}):
            out = patcher.apply(stock_dol(), which, log=lambda _: None)
            with self.assertRaises(ValueError):
                patcher.apply(out, which, log=lambda _: None)

    def test_refuses_foreign_dol(self):
        with self.assertRaises(ValueError):
            patcher.apply(bytes(0x400000), {'sdhc'}, log=lambda _: None)
        with self.assertRaises(ValueError):
            patcher.apply(bytes(0x400000), {'controller'}, log=lambda _: None)

    def test_controller_refuses_a_used_gap(self):
        with open(controller.blob_path(), 'rb') as f:
            blob = f.read()
        addr, _size = struct.unpack_from('>II', blob, 12)              # the first piece
        d = bytearray(stock_dol())
        d[controller.TEXT0_OFF + addr - controller.TEXT0_ADDR] = 1     # something else already lives there
        with self.assertRaises(ValueError):
            controller.apply(d)
        self.assertEqual(struct.unpack_from('>I', d, controller.KPAD_CALL_OFF)[0], controller.KPAD_ORIGINAL)


class WadRoundTrip(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.key = os.path.join(self.tmp.name, 'common-key.bin')
        self.write(self.key, KEY)
        self.src = os.path.join(self.tmp.name, 'in.wad')
        self.write(self.src, make_wad(stock_dol()))

    @staticmethod
    def write(path, data):
        with open(path, 'wb') as f:
            f.write(data)

    def patch(self, which):
        dst = os.path.join(self.tmp.name, 'out.wad')
        patcher.patch_wad(self.src, dst, self.key, which, log=lambda _: None)
        return wad.Wad.load(dst, self.key)

    def test_both(self):
        w = self.patch(['sdhc', 'controller'])
        self.assertEqual(w.ios, 58)
        self.assertEqual(lz11.decompress(w.content(1)[3]), patcher.apply(stock_dol(), {'sdhc', 'controller'}, lambda _: None))
        self.assertEqual(w.content(0)[3], b'other content')

    def test_region_free_and_title_id_untouched(self):
        for which in (['sdhc'], ['controller']):
            w = self.patch(which)
            self.assertEqual(w.region, 3)
            self.assertEqual(w.title_id, TITLE_ID)
            self.assertEqual(bytes(w.tmd[0x18C:0x194]), TITLE_ID)

    def test_toggles(self):
        w = self.patch(['controller'])
        self.assertEqual(w.ios, 35)                               # IOS only moves with SDHC
        self.assertEqual(lz11.decompress(w.content(1)[3]), patcher.apply(stock_dol(), {'controller'}, lambda _: None))
        w = self.patch(['sdhc'])
        self.assertEqual(w.ios, 58)
        self.assertEqual(lz11.decompress(w.content(1)[3]), patcher.apply(stock_dol(), {'sdhc'}, lambda _: None))

    def test_nothing_selected(self):
        with self.assertRaises(ValueError):
            self.patch([])

    def test_wrong_key(self):
        self.write(self.key, bytes(16))
        with self.assertRaises(ValueError):
            self.patch(['sdhc'])

    def test_not_ranch(self):
        self.write(self.src, make_wad(stock_dol(), b'\0\1\0\1WFLE'))
        with self.assertRaises(ValueError):
            self.patch(['sdhc'])

    def test_output_must_differ_from_input(self):
        with self.assertRaises(ValueError):
            patcher.patch_wad(self.src, self.src, self.key, ['sdhc'], log=lambda _: None)


if __name__ == '__main__':
    unittest.main()
