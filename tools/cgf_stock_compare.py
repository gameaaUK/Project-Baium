#!/usr/bin/env python3
"""cgf_stock_compare.py -- structural comparison: our baium_stone.cgf vs
stock cgf:// PrefabModel .cgf files extracted from the server game_pak.

Paks the stock .cgf entries out of the WIBO game_pak (per-entry AES-128-CBC
zero-IV FAT decryption, file data plaintext), then dumps the chunk table of
each file (.cgf: 16-byte table entries, implicit sizes; .chr: 20-byte entries
with explicit sizes) and verifies table-entry == embedded-header for every
chunk. Read-only; writes only the extracted stock files under stock/.
"""
import os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PAK = "/home/archeage/AAemu/AAEmu-1.2-Rust/rust/crates/aaemu-game/app/ClientData/game_pak"
OUTDIR = os.path.join(HERE, "stock")

XL_KEY = bytes([0x32, 0x1F, 0x2A, 0xEE, 0xAA, 0x58, 0x4A, 0xB4,
                0x9A, 0x6C, 0x9E, 0x09, 0xD5, 0x9E, 0x9C, 0x6F])
HEADER_SIZE = 0x200
ENTRY_SIZE = 0x150

def get_cipher():
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    def crypt(data: bytes, decrypt: bool) -> bytes:
        c = Cipher(algorithms.AES(XL_KEY), modes.CBC(b"\x00" * 16))
        d = c.decryptor() if decrypt else c.encryptor()
        return d.update(data) + d.finalize()
    return crypt

crypt = get_cipher()

def fat_entries(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        f.seek(size - HEADER_SIZE)
        header = crypt(f.read(HEADER_SIZE), True)
        assert header[:4] == b"WIBO", header[:8]
        file_count, extra_count = struct.unpack_from("<II", header, 8)
        total = file_count + extra_count
        fat_off = (size - HEADER_SIZE - total * ENTRY_SIZE) & ~0x1FF
        f.seek(fat_off)
        fat = f.read(total * ENTRY_SIZE)
        entries = []
        for i in range(total):
            e = crypt(fat[i * ENTRY_SIZE:(i + 1) * ENTRY_SIZE], True)
            name = e[:0x108].split(b"\x00")[0].decode("latin-1")
            off, sz = struct.unpack_from("<qq", e, 0x108)
            entries.append((name, off, sz))
        return entries

def find(entries, sub):
    return [e for e in entries if sub.lower() in e[0].lower()]

def dump_chunks(path, label):
    b = open(path, "rb").read()
    print(f"\n===== {label}: {os.path.basename(path)} ({len(b)} B) =====")
    assert b[:8] == b"CryTek\x00\x00", b[:8]
    ftype, fver = struct.unpack_from("<II", b, 8)
    table_raw, n = struct.unpack_from("<iI", b, 16)
    toff = table_raw + 4
    print(f"  FileType=0x{ftype:08X} FileVersion=0x{fver:X} table@{toff} chunks={n}")
    # detect entry size: try 16 then 20; correct one has entry.offset pointing
    # at a 16-byte embedded header equal to the entry itself
    for esz in (16, 20):
        ok = True
        for i in range(n):
            t, v, off, cid = struct.unpack_from("<IIiI", b, toff + i * esz)
            if off < 0 or off + 16 > len(b):
                ok = False; break
            if struct.unpack_from("<IIiI", b, off) != (t, v, off, cid):
                ok = False; break
        if ok:
            print(f"  table entry size = {esz} (verified: every table entry == embedded header)")
            break
    else:
        esz = 16
        print(f"  WARNING: no entry size verified; assuming {esz}")
    chunks = []
    for i in range(n):
        if esz == 16:
            t, v, off, cid = struct.unpack_from("<IIiI", b, toff + i * esz)
            sz = None
        else:
            t, v, off, cid, sz = struct.unpack_from("<IIiII", b, toff + i * esz)
        chunks.append((i, t, v, off, cid, sz))
    # implicit sizes from contiguous offsets
    for k, (i, t, v, off, cid, sz) in enumerate(chunks):
        if sz is None:
            nxt = chunks[k + 1][3] if k + 1 < len(chunks) else len(b)
            sz = nxt - off
        emb = struct.unpack_from("<IIiI", b, off) if off + 16 <= len(b) else None
        match = "HDR=OK" if emb == (t, v, off, cid) else f"HDR=MISMATCH{emb}"
        print(f"  [{i:2d}] type=0x{t:08X} ver=0x{v:X} off=0x{off:06X} id={cid:<3d} size={sz:<8d} {match}")
    # strings in MtlName-ish chunks: print printable runs of every chunk (short ones)
    for (i, t, v, off, cid, sz) in chunks:
        pay = b[off + 16:off + sz]
        runs = []
        cur = bytearray()
        for byte in pay:
            if 32 <= byte < 127:
                cur.append(byte)
            else:
                if len(cur) >= 4:
                    runs.append(cur.decode())
                cur = bytearray()
        if len(cur) >= 4:
            runs.append(cur.decode())
        if runs and sz < 2000:
            print(f"       chunk[{i}] strings: {runs[:6]}")
    return chunks

def main():
    ents = fat_entries(PAK)
    print(f"pak FAT: {len(ents)} entries")
    os.makedirs(OUTDIR, exist_ok=True)
    targets = ["ga_giantstone_01.cgf", "case_a.cgf"]
    extracted = {}
    for t in targets:
        hits = find(ents, t)
        print(f"  search {t}: {[h[0] for h in hits][:4]}")
        if hits:
            name, off, sz = hits[0]
            with open(PAK, "rb") as f:
                f.seek(off)
                data = f.read(sz)
            dest = os.path.join(OUTDIR, t)
            open(dest, "wb").write(data)
            extracted[t] = dest
    for t, dest in extracted.items():
        dump_chunks(dest, "STOCK")
    dump_chunks(os.path.join(HERE, "baium_stone.cgf"), "OURS")
    dump_chunks(os.path.join(HERE, "baium_statue.chr"), "SOURCE .chr")

if __name__ == "__main__":
    main()
