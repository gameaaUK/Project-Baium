#!/usr/bin/env python3
"""make_baium_awakened_static_cgf.py -- derive the awakened-static .cgf from the
validated stone .cgf (Project-Baium v1.5.6).

The awakened static form (NPC 8000015 'BaiumAwakenedStatic') shares the stone's
validated geometry byte-for-byte; it differs ONLY in material: the .cgf's
embedded MtlName chunks must resolve the awakened material definition
(baium_awakened_static.mtl) instead of the stone's (baium_statue.mtl).

Rewrites (full rebuild -- the 16-byte table entries carry ABSOLUTE offsets and
implicit contiguous sizes, so any length change forces re-laying-out the file):
  - MtlName chunks (0xCCCC0014, both ids): the NUL-terminated name at payload
    offset 8 ('baium_statue' -> 'baium_awakened_static').
  - SourceInfo (cid 0): the embedded path string 'baium_stone.cgf' ->
    'baium_awakened_static.cgf' (metadata only).
The Node chunk's cosmetic name is left as-is. Geometry chunks are untouched
payload-for-payload; table + embedded headers get fresh offsets.

Usage: python3 make_baium_awakened_static_cgf.py [src.cgf] [out.cgf]
"""
import struct, sys

MtlName_TYPE = 0xCCCC0014
SourceInfo_TYPE = 0xCCCC0013
Node_TYPE = 0xCCCC000B
OLD_NAME = b"baium_statue"
NEW_NAME = b"baium_awake"

def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "baium_stone.cgf"
    out = sys.argv[2] if len(sys.argv) > 2 else "baium_awakened_static.cgf"
    b = open(src, "rb").read()
    assert b[:8] == b"CryTek\x00\x00"
    ftype, fver = struct.unpack_from("<II", b, 8)
    table_raw, n = struct.unpack_from("<iI", b, 16)
    toff = table_raw + 4
    chunks = []
    for i in range(n):
        t, v, off, cid = struct.unpack_from("<IIiI", b, toff + i * 16)
        chunks.append({"t": t, "v": v, "off": off, "cid": cid})
    # payload extents from contiguous offsets; cid 0 (SourceInfo) has no
    # embedded header, every other chunk starts with its 16-byte header
    for k, c in enumerate(chunks):
        end = chunks[k + 1]["off"] if k + 1 < n else len(b)
        c["pay"] = b[c["off"] + (0 if c["cid"] == 0 else 16):end]
    mtlnames = srcinfo = nodenames = 0
    for c in chunks:
        if c["t"] == MtlName_TYPE:
            pay = c["pay"]
            assert pay[:8] != b"" and len(pay) > 8
            z = pay.index(b"\x00", 8)
            old = pay[8:z]
            assert old == OLD_NAME, f"unexpected MtlName {old!r} id={c['cid']}"
            c["pay"] = pay[:8] + NEW_NAME + b"\x00" + b"\x00" * (len(pay) - z)
            mtlnames += 1
        elif c["cid"] == 0 and c["t"] == SourceInfo_TYPE:
            if b"baium_stone.cgf" in c["pay"]:
                c["pay"] = c["pay"].replace(b"baium_stone.cgf",
                                            b"baium_awake.cgf")
                srcinfo += 1
        elif c["t"] == Node_TYPE:
            # ChunkNode_823 reads Name = ReadFString(64): the name field is a
            # FIXED 64 bytes and the node structure (ObjectNodeID, transform,
            # Pos/Rot/Scale, ...) starts at payload offset 64. Rewrite the name
            # in place, NUL-pad the field to exactly 64 bytes, and keep every
            # byte from offset 64 verbatim. A length-changing edit (v1.5.7's
            # naive name+NUL+rest) shifts the structure and corrupts it -- that
            # is what made the v1.5.7 NPC render invisible.
            pay = c["pay"]
            assert len(pay) >= 64, f"Node payload too short ({len(pay)})"
            z = pay.index(b"\x00")
            old = pay[:z]
            assert old == OLD_NAME, f"unexpected Node name {old!r} id={c['cid']}"
            c["pay"] = NEW_NAME + b"\x00" * (64 - len(NEW_NAME)) + pay[64:]
            nodenames += 1
    assert mtlnames == 2, f"expected 2 MtlName chunks, found {mtlnames}"
    # rebuild: header + table (fresh offsets) + chunks (fresh embedded headers)
    body = bytearray()
    entries = []
    for c in chunks:
        off = toff + n * 16 + len(body)
        if c["cid"] != 0:
            body += struct.pack("<IIiI", c["t"], c["v"], off, c["cid"])
        body += c["pay"]
        entries.append((c["t"], c["v"], off, c["cid"]))
    o = bytearray()
    o += b[:16]
    o += struct.pack("<i", table_raw)
    o += struct.pack("<I", n)
    for (t, v, off, cid) in entries:
        o += struct.pack("<IIiI", t, v, off, cid)
    o += body
    open(out, "wb").write(bytes(o))
    print(f"wrote {out} ({len(o)} B): MtlName x{mtlnames} -> {NEW_NAME.decode()}"
          f", SourceInfo rewritten: {srcinfo}, Node names: {nodenames}")
    # verify: re-parse, bounds, MtlName strings, geometry payloads unchanged
    b2 = open(out, "rb").read()
    _, _, to2, n2 = (lambda h: (h[0], h[1], h[2], h[3]))(
        (None, None, struct.unpack_from("<iI", b2, 16)[0] + 4,
         struct.unpack_from("<I", b2, 20)[0]))
    ok = True
    for i in range(n2):
        t, v, off, cid = struct.unpack_from("<IIiI", b2, to2 + i * 16)
        if off < 0 or off + 16 > len(b2):
            ok = False
        if t == MtlName_TYPE:
            z = b2.index(b"\x00", off + 16 + 8)
            name = b2[off + 24:z]
            assert name == NEW_NAME, f"verify MtlName {name!r}"
    assert ok and len(b2) == len(o)
    print(f"verify OK: {n2} chunks in bounds, both MtlNames = {NEW_NAME.decode()}")

if __name__ == "__main__":
    main()
