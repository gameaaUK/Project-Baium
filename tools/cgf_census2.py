#!/usr/bin/env python3
"""cgf_census2.py -- classify EVERY .cgf in the server game_pak by
(FileVersion, chunk-table layout) and print aggregates + example names.

Layout detection per file: try 20-byte explicit-size entries first (the .chr
style: monotone offsets, in-bounds, size>=16); if that fails try 16-byte
implicit-size entries. Reports which class dominates and whether any 0x744
file uses the 16B style (the style our baium_stone.cgf was written with).
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cgf_probe import crypt, PAK, parse_header

def layout_class(b, n, toff):
    for esz, has_sz in ((20, True), (16, False)):
        if toff + n * esz > len(b):
            continue
        chunks = []
        for i in range(n):
            if has_sz:
                t, v, off, cid, sz = struct.unpack_from("<IIiII", b, toff + i * esz)
            else:
                t, v, off, cid = struct.unpack_from("<IIiI", b, toff + i * esz)
                nxt = None
                sz = 0
                chunks.append([t, v, off, cid, 0])
            if has_sz:
                chunks.append([t, v, off, cid, sz])
        if not has_sz:
            for k in range(n):
                nxt = chunks[k + 1][2] if k + 1 < n else len(b)
                chunks[k][4] = nxt - chunks[k][2]
        ok, last = True, -1
        for (t, v, off, cid, sz) in chunks:
            if off < last or off < 0 or sz < 16 or off + sz > len(b) + 4096:
                ok = False; break
            last = off
        if ok:
            return f"{esz}B"
    return "OTHER"

def main():
    size = os.path.getsize(PAK)
    with open(PAK, "rb") as f:
        f.seek(size - 0x200)
        header = crypt(f.read(0x200), True)
        assert header[:4] == b"WIBO"
        file_count, extra_count = struct.unpack_from("<II", header, 8)
        total = file_count + extra_count
        fat_off = (size - 0x200 - total * 0x150) & ~0x1FF
        f.seek(fat_off)
        fat = f.read(total * 0x150)
        classes = {}
        examples = {}
        noncgf = 0
        for i in range(total):
            e = crypt(fat[i * 0x150:(i + 1) * 0x150], True)
            name = e[:0x108].split(b"\x00")[0].decode("latin-1")
            if not name.lower().endswith(".cgf"):
                continue
            off, sz = struct.unpack_from("<qq", e, 0x108)
            f.seek(off)
            hb = f.read(min(sz, 24 + 40 * 400))
            h = parse_header(hb[:24])
            if h is None:
                key = ("NOTCRYTEK", "-", 0)
            else:
                ftype, fver, toff, n = h
                key = (f"0x{fver:X}", layout_class(hb, n, toff), n)
            cls = (key[0], key[1])
            classes[cls] = classes.get(cls, 0) + 1
            examples.setdefault(cls, name)
    print(f"total .cgf entries classified: {sum(classes.values())}")
    print(f"{'FileVersion':>12} {'layout':>8} {'count':>7}  example")
    for (fv, lay), cnt in sorted(classes.items(), key=lambda x: -x[1]):
        print(f"{fv:>12} {lay:>8} {cnt:>7}  {examples[(fv, lay)][:80]}")

if __name__ == "__main__":
    main()
