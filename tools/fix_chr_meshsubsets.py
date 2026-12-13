#!/usr/bin/env python3
"""fix_chr_meshsubsets.py -- rewrite a .chr's MeshSubsets chunk (0xCCCC0017)
to the STOCK .cgf layout that stopped the client crash (Project-Baium v1.5.3
evidence: docs/13 §7).

Why: the .chr carried a hybrid MeshSubsets payload -- .chr-style Flags=2 +
records + a [count][weighted-bone u16 array] tail, but WITHOUT the 72-byte
tail the juggernaut .chr carries. The client branches on Flags=2 and reads
past the chunk end (0xC0000005 at a page-aligned address). The stock .cgf
convention -- Flags=0 + records only, nothing after -- is proven to render
(baium_stone.cgf, 2026-12-13) and matches 4/4 stock cgf:// PrefabModel
samples. The .chr's subset records are untouched; the bone-index array is
dropped (it is an authoring aid -- the runtime skinning data lives in the
0xACDC* chunks, and the converter's ChunkMeshSubsets_800 never reads the
array either).

The file is REBUILT (not patched in place): chunks are re-laid-out
contiguously in their original order, table entries (20-byte {type,ver,off,
id,size}) and embedded 16-byte headers get fresh offsets/sizes, the SourceInfo
exception (cid 0 carries NO embedded header) is preserved, and any trailing
alignment padding after the last chunk is kept.

Usage:
  python3 fix_chr_meshsubsets.py <file.chr>            # dry run: report only
  python3 fix_chr_meshsubsets.py <file.chr> --apply    # backup + rewrite
"""
import argparse, os, shutil, struct

MS_TYPE = 0xCCCC0017

def parse(b):
    assert b[:8] == b"CryTek\x00\x00", "not a CryTek file"
    ftype, fver = struct.unpack_from("<II", b, 8)
    table_raw, n = struct.unpack_from("<iI", b, 16)
    toff = table_raw + 4
    chunks = []
    for i in range(n):
        t, v, off, cid, sz = struct.unpack_from("<IIiII", b, toff + i * 20)
        chunks.append({"t": t, "v": v, "off": off, "cid": cid, "sz": sz})
    return ftype, fver, toff, n, chunks

def payload_of(b, c):
    # cid 0 (SourceInfo) carries no embedded header; others: 16B header + payload
    return b[c["off"] + (0 if c["cid"] == 0 else 16): c["off"] + c["sz"]]

def fix_payload(pay):
    """Return the stock-layout payload: Flags=0 + Num + 8 skip + Num*36 records."""
    num, = struct.unpack_from("<I", pay, 4)
    if num == 0 or len(pay) < 16 + num * 36:
        return None, num
    return b"\x00\x00\x00\x00" + pay[4:16 + num * 36], num

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    b = open(a.file, "rb").read()
    ftype, fver, toff, n, chunks = parse(b)
    ms = [c for c in chunks if c["t"] == MS_TYPE]
    if len(ms) != 1:
        raise SystemExit(f"expected exactly one MeshSubsets chunk, found {len(ms)}")
    c = ms[0]
    pay = payload_of(b, c)
    newpay, num = fix_payload(pay)
    if newpay is None:
        raise SystemExit("MeshSubsets payload too small / Num=0 -- nothing to do")
    old_flags, = struct.unpack_from("<I", pay, 0)
    print(f"{a.file}: {len(b)} B, {n} chunks, MeshSubsets cid={c['cid']} "
          f"sz={c['sz']} payload={len(pay)} Flags={old_flags} Num={num}")
    print(f"  -> stock layout: payload {len(newpay)} B (Flags=0 + {num} records), "
          f"chunk {16 + len(newpay)} B, bone-index array dropped "
          f"({len(pay) - len(newpay)} B)")
    if not a.apply:
        print("  dry run only (use --apply)")
        return
    bak = a.file + ".bak-meshsubsets-20261213"
    if not os.path.exists(bak):
        shutil.copy2(a.file, bak)
        print(f"  backup: {bak}")
    # rebuild: chunks in original offset order, contiguous after the table
    order = sorted(chunks, key=lambda c: c["off"])
    last_end = max(c["off"] + c["sz"] for c in chunks)
    trailing = b[last_end:]
    body = bytearray()
    new_chunks = []
    for c in order:
        if c["t"] == MS_TYPE:
            pay2 = newpay
        else:
            pay2 = payload_of(b, c)
        off = toff + n * 20 + len(body)
        sz = (0 if c["cid"] == 0 else 16) + len(pay2)
        new_chunks.append((c["t"], c["v"], off, c["cid"], sz))
        if c["cid"] != 0:
            body += struct.pack("<IIiI", c["t"], c["v"], off, c["cid"])
        body += pay2
    out = bytearray()
    out += b[:16]                                   # signature + FileType + FileVersion
    out += struct.pack("<i", toff - 4)              # ChunkTableRaw
    out += struct.pack("<I", n)                     # NumChunks
    for (t, v, off, cid, sz) in new_chunks:
        out += struct.pack("<IIiII", t, v, off, cid, sz)
    out += body
    out += trailing
    open(a.file, "wb").write(bytes(out))
    print(f"  wrote {a.file}: {len(out)} B (was {len(b)} B, delta {len(out) - len(b)})")
    # verify: re-parse and confirm the MeshSubsets chunk is stock + everything else identical
    b2 = open(a.file, "rb").read()
    _, _, toff2, n2, ch2 = parse(b2)
    ms2 = [c for c in ch2 if c["t"] == MS_TYPE][0]
    pay2 = payload_of(b2, ms2)
    flags2, num2 = struct.unpack_from("<II", pay2, 0)
    recs = [struct.unpack_from("<5i", pay2, 16 + k * 36) for k in range(num2)]
    print(f"  verify: {n2} chunks, MeshSubsets sz={ms2['sz']} Flags={flags2} "
          f"Num={num2} records={recs}")
    assert flags2 == 0 and num2 == 2
    assert all(c["off"] + c["sz"] <= len(b2) + 64 for c in ch2), "chunk out of bounds"
    # every non-MeshSubsets chunk payload must be byte-identical to before
    same = all(payload_of(b, c1) == payload_of(b2, c2)
               for c1, c2 in zip(sorted(chunks, key=lambda c: c["off"]),
                                  sorted(ch2, key=lambda c: c["off"]))
               if c1["t"] != MS_TYPE)
    print(f"  all other chunk payloads byte-identical: {same}")
    assert same
    print("  OK")

if __name__ == "__main__":
    main()
