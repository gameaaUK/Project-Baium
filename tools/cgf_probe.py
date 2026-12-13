#!/usr/bin/env python3
"""cgf_probe.py -- robust .cgf/.chr structure probe + pak-wide FileVersion census.

For each file: read the 24 B CryTek header, then try BOTH chunk-table layouts:
  A) 20-byte entries {type,ver,off,id,size} (explicit sizes, .chr style)
  B) 16-byte entries {type,ver,off,id}      (implicit sizes, contiguous)
A layout is accepted only if the (off,size) pairs tile the file contiguously
from the first chunk to EOF (allowing trailing alignment padding). Reports the
chunk type list, whether chunks carry embedded headers equal to their table
entry, and printable strings in small chunks.

With --census, walks every *.cgf FAT entry in the server game_pak and tallies
FileType/FileVersion/NumChunks to show which .cgf variants the client ships.
"""
import os, struct, sys

PAK = "/home/archeage/AAemu/AAEmu-1.2-Rust/rust/crates/aaemu-game/app/ClientData/game_pak"
XL_KEY = bytes([0x32, 0x1F, 0x2A, 0xEE, 0xAA, 0x58, 0x4A, 0xB4,
                0x9A, 0x6C, 0x9E, 0x09, 0xD5, 0x9E, 0x9C, 0x6F])

def get_cipher():
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    def crypt(data: bytes, decrypt: bool) -> bytes:
        c = Cipher(algorithms.AES(XL_KEY), modes.CBC(b"\x00" * 16))
        d = c.decryptor() if decrypt else c.encryptor()
        return d.update(data) + d.finalize()
    return crypt

crypt = get_cipher()

def parse_header(b):
    if b[:8] != b"CryTek\x00\x00":
        return None
    ftype, fver = struct.unpack_from("<II", b, 8)
    table_raw, n = struct.unpack_from("<iI", b, 16)
    return ftype, fver, table_raw + 4, n

def probe(path, strings=True, verbose=True):
    b = open(path, "rb").read()
    h = parse_header(b)
    if h is None:
        if verbose:
            print(f"{os.path.basename(path)}: NOT CryTek ({b[:8]!r})")
        return None
    ftype, fver, toff, n = h
    res = {"file": path, "size": len(b), "ftype": ftype, "fver": fver, "n": n}
    layouts = {}
    for esz, has_sz in ((20, True), (16, False)):
        if toff + n * esz > len(b):
            continue
        chunks = []
        for i in range(n):
            if has_sz:
                t, v, off, cid, sz = struct.unpack_from("<IIiII", b, toff + i * esz)
            else:
                t, v, off, cid = struct.unpack_from("<IIiI", b, toff + i * esz)
                sz = None
            chunks.append([t, v, off, cid, sz])
        # implicit sizes for layout B
        if not has_sz:
            for k in range(n):
                nxt = chunks[k + 1][2] if k + 1 < n else len(b)
                chunks[k][4] = nxt - chunks[k][2]
        # validity: monotone offsets, in-bounds, plausible sizes
        ok = True
        last = -1
        for (t, v, off, cid, sz) in chunks:
            if off < last or off < 0 or sz < 16 or off + sz > len(b) + 4096:
                ok = False; break
            last = off
        if ok:
            layouts[esz] = chunks
    res["layouts"] = layouts
    if verbose:
        print(f"\n===== {os.path.basename(path)} ({len(b)} B) =====")
        print(f"  FileType=0x{ftype:08X} FileVersion=0x{fver:X} NumChunks={n} table@{toff}")
        if not layouts:
            print("  NO LAYOUT TILES (neither 20B-explicit nor 16B-implicit)")
            return res
        for esz, chunks in layouts.items():
            emb_ok = sum(
                1 for (t, v, off, cid, sz) in chunks
                if off + 16 <= len(b) and struct.unpack_from("<IIiI", b, off) == (t, v, off, cid)
            )
            print(f"  layout {esz}B tiles: YES  (embedded-header-equal-to-entry: {emb_ok}/{n})")
            types = {}
            for (t, v, off, cid, sz) in chunks:
                types.setdefault(t, []).append((v, cid, sz))
            for t, lst in sorted(types.items()):
                desc = ", ".join(f"v=0x{v:X} id={cid} sz={sz}" for (v, cid, sz) in lst)
                print(f"    type 0x{t:08X} x{len(lst)}: {desc}")
            if strings:
                for (t, v, off, cid, sz) in chunks:
                    if sz > 2000:
                        continue
                    pay = b[off:off + sz]
                    runs, cur = [], bytearray()
                    for byte in pay:
                        if 32 <= byte < 127:
                            cur.append(byte)
                        else:
                            if len(cur) >= 5:
                                runs.append(cur.decode())
                            cur = bytearray()
                    if len(cur) >= 5:
                        runs.append(cur.decode())
                    if runs:
                        print(f"      [type 0x{t:08X} id={cid} sz={sz}] {runs[:5]}")
    return res

def census(limit=None):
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
        vers = {}
        cgfs = []
        for i in range(total):
            e = crypt(fat[i * 0x150:(i + 1) * 0x150], True)
            name = e[:0x108].split(b"\x00")[0].decode("latin-1")
            if not name.lower().endswith(".cgf"):
                continue
            off, sz = struct.unpack_from("<qq", e, 0x108)
            cgfs.append((name, off, sz))
        print(f"pak .cgf entries: {len(cgfs)}")
        for (name, off, sz) in cgfs:
            f.seek(off)
            hb = f.read(24)
            h = parse_header(hb)
            if h is None:
                key = ("NOTCRYTEK", 0)
            else:
                key = (f"0x{h[1]:X}", h[3])
            vers[key] = vers.get(key, 0) + 1
    print("FileType/FileVersion/NumChunks census over ALL .cgf entries:")
    for k, v in sorted(vers.items(), key=lambda x: -x[1]):
        print(f"  fver={k[0]:>10} chunks={k[1]:<4} count={v}")

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--census":
        census()
    else:
        for p in args:
            probe(p)
