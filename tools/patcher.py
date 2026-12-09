"""Add SDHC and / or Classic + GameCube controller support to a My Pokemon Ranch WAD.

  patcher.py <in.wad> <out.wad> [--key common-key.bin] [--no-sdhc] [--no-controller]

Both patches are on by default; each can be switched off.  The game is content 1 of the WAD, an
LZ11-compressed DOL.  It is unpacked, the selected patches are written into it, and the WAD is rebuilt and
fake-signed.  --sdhc also points the title at IOS58 (the stock IOS35 cannot initialise an SDHC card).
Nothing of the game is stored here: prebuilt/classic_pad.bin holds only this project's code.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import controller
import lz11
import sdhc
import wad

# the four-character title ID (ID4) names the region
TITLES = {
    'WBME': 'My Pokemon Ranch (USA)',
    'WBMP': 'My Pokemon Ranch (Europe)',
    'WBMJ': 'Minna no Pokemon Bokujou (Japan)',
}
REGION_FREE = 3
GAME_CONTENT = 1             # 00000001.app, the LZ11-compressed main DOL
FEATURES = ('sdhc', 'controller')


def region_of_title(title_id):
    return title_id[4:8].decode('ascii', 'replace') if title_id[:4] == b'\0\1\0\1' else None


def apply(dol, which, log=print):
    """Patch a decompressed DOL (returns new bytes). `which` is any of FEATURES."""
    dol = bytearray(dol)
    if 'sdhc' in which:
        sdhc.apply(dol)
        log('SDHC: addressing patch written (%d hook sites)' % len(sdhc.SITES))
    if 'controller' in which:
        n = controller.apply(dol)
        log('Controller: Classic / GameCube pad support written (%d pieces)' % n)
    return bytes(dol)


def patch_wad(src, dst, key, which, log=print):
    which = set(which)
    if not which or not which <= set(FEATURES):
        raise ValueError('choose at least one of: %s' % ', '.join(FEATURES))
    if os.path.abspath(src) == os.path.abspath(dst):
        raise ValueError('the output must be a different file from the input')
    w = wad.Wad.load(src, key)
    region = region_of_title(w.title_id)
    if region not in TITLES:
        raise ValueError('not My Pokemon Ranch (title %s)' % w.title_id.hex())
    log('%s: %s' % (region, TITLES[region]))
    dol = lz11.decompress(w.content(GAME_CONTENT)[3])
    out = apply(dol, which, log)
    log('compressing main.dol (%d bytes)...' % len(out))
    w.set_content(GAME_CONTENT, lz11.compress(out))
    if 'sdhc' in which:
        was = w.ios
        w.set_ios(sdhc.IOS)
        log('SDHC: title now requires IOS%d (was IOS%d)' % (sdhc.IOS, was))
    # Some Ranch WADs ship a TMD whose region disagrees with the title ID (e.g. a European title marked USA),
    # which a console refuses without a "region free everything" hack.  Mark the TMD region-free.
    was = w.region
    w.set_region(REGION_FREE)
    log('TMD region: %d -> %d (region-free); title ID unchanged' % (was, REGION_FREE))
    log('writing %s' % dst)
    with open(dst, 'wb') as f:
        f.write(w.build())
    return region


def find_key(explicit=None):
    cands = [explicit] if explicit else []
    here = os.path.dirname(HERE)
    for d in (os.getcwd(), HERE, os.path.join(HERE, 'prebuilt'), here, os.path.expanduser('~'),
              os.path.dirname(os.path.abspath(sys.argv[0])),
              os.path.join(getattr(sys, '_MEIPASS', HERE), 'prebuilt')):
        cands.append(os.path.join(d, 'common-key.bin'))
    for c in cands:
        if c and os.path.isfile(c) and os.path.getsize(c) == 16:
            return c
    return None


def tag(which):
    return '+'.join({'sdhc': 'SDHC', 'controller': 'Controller'}[f] for f in FEATURES if f in which)


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('src')
    ap.add_argument('dst')
    ap.add_argument('--key')
    ap.add_argument('--no-sdhc', action='store_true', help='skip SDHC card support (and the IOS58 change)')
    ap.add_argument('--no-controller', action='store_true', help='skip Classic / GameCube controller support')
    a = ap.parse_args()
    key = find_key(a.key)                              # None: use the built-in key
    sel = [f for f, off in (('sdhc', a.no_sdhc), ('controller', a.no_controller)) if not off]
    if not sel:
        sys.exit('nothing to do: both patches are switched off')
    patch_wad(a.src, a.dst, key, sel)
