#!/usr/bin/env python3
"""make_baium_stone_cgf.py -- convert baium_statue.chr (skeletal) to
baium_stone.cgf (static geometry) for the isolated PrefabModel "Baium Stone" NPC.

.cgf format (verified against live client .cgf files, e.g. ndeco_handcase_a.cgf):
  - CryTek header, FileType 0xFFFF0000, FileVersion 0x744
  - chunk table: 16-byte entries (type u32, ver u32, offset i32, id i32); chunk
    sizes are IMPLICIT (contiguous offsets), chunks stored in offset order
  - EVERY chunk -- including id=0 SourceInfo -- is preceded by a 16-byte
    embedded header (type, ver, offset, id) identical to its table entry

Kept from the .chr: SourceInfo(0), Timing(2), MtlName(4,5), ExportFlags(28),
MeshSubsets(29), the Vert/Norm/UV/Idx/Tan streams(30-34), Mesh(36), Node(37).
Dropped: every 0xACDC* skeleton/skinning chunk (21-27) + the BoneMap stream(35).
The Mesh chunk's BoneMap pointer (index 11) is zeroed -- a .cgf has no skinning.
Geometry chunk payloads are byte-identical in format between .chr and .cgf
(same chunk types), so this is a re-package, not a re-mesh: same silhouette,
same materials/textures, zero animation machinery.
"""
import struct, os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "baium_statue.chr")
OUT = os.path.join(HERE, "baium_stone.cgf")

SKELETON = {0xACDC0000, 0xACDC0001, 0xACDC0002, 0xACDC0003,
            0xACDC0004, 0xACDC0005, 0xACDC0006}
BONEMAP_STREAM_TYPE = 9


def main():
    b = open(SRC, "rb").read()
    n, = struct.unpack_from("<I", b, 20)
    to = struct.unpack_from("<i", b, 16)[0] + 4
    chunks = []
    for i in range(n):
        t, v, off, cid, sz = struct.unpack_from("<IIiII", b, to + i * 20)
        chunks.append((cid, t, v, off, sz))

    kept = []
    dropped = []
    for (cid, t, v, off, sz) in sorted(chunks):
        pay = b[off:off + sz] if cid == 0 else b[off + 16:off + sz]
        if t in SKELETON:
            dropped.append((cid, hex(t)))
            continue
        if t == 0xCCCC0016:                      # DataStream: read its type
            stype, = struct.unpack_from("<I", pay, 4)
            if stype == BONEMAP_STREAM_TYPE:     # BoneMap -> skinning only
                dropped.append((cid, f"stream type {stype}"))
                continue
        if t == 0xCCCC0000 and cid != 0:         # Mesh: zero the BoneMap pointer
            ba = bytearray(pay)
            # payload: Flags(8) + NumVerts/NumIdx(8) + NumVertSubsets(4) => ptrs @20
            struct.pack_into("<i", ba, 20 + 11 * 4, 0)
            pay = bytes(ba)
        if t == 0xCCCC0017:                      # MeshSubsets: stock .cgf layout
            # v1.5.3 CRASH FIX. The .chr-style payload (Flags=2 + records +
            # [count][weighted-bone u16 array], no tail) is a hybrid no shipped
            # file uses: stock .cgf PrefabModels (bomb/housing_sign/giantstone/
            # towerrock) are Flags=0 + records only; the juggernaut .chr is
            # Flags=2 + records + array + 72B tail. The client crashed reading
            # past the chunk (0xC0000005 at a page boundary) -- consistent with
            # it branching on Flags=2 and expecting the tail we never wrote.
            # Rewrite to the stock .cgf convention: zero Flags, keep Num + the
            # 36B subset records (FirstIndex/NumIndices/FirstVertex/NumVertices/
            # MatID/Radius/Center) verbatim, drop the bone-index array.
            # Payload layout: [Flags u32][Num u32][8 skip][Num*36 records][tail]
            num, = struct.unpack_from("<I", pay, 4)
            if num and len(pay) >= 16 + num * 36:
                pay = b"\x00\x00\x00\x00" + pay[4:16 + num * 36]
                print(f"  MeshSubsets: Flags 2->0, dropped tail "
                      f"({len(pay) - (16 + num * 36)} B before, stock layout now)")
        if cid == 0:                             # SourceInfo: point at the .cgf
            pay = pay.replace(b"baium_statue.chr", b"baium_stone.cgf")
        kept.append((cid, t, v, pay))

    # ---- assemble the .cgf ----
    table_off = 24
    cur = table_off + len(kept) * 16
    entries = []
    for (cid, t, v, pay) in kept:                # cid order == offset order
        off = cur
        cur += 16 + len(pay)
        entries.append((cid, t, v, off, pay))

    out = bytearray()
    out += b"CryTek\0\0"
    out += struct.pack("<I", 0xFFFF0000)         # FileType geometry
    out += struct.pack("<I", 0x744)              # FileVersion (.cgf)
    out += struct.pack("<i", table_off - 4)      # ChunkTableRaw (=20)
    out += struct.pack("<I", len(entries))
    for (cid, t, v, off, pay) in entries:
        out += struct.pack("<IIiI", t, v, off, cid)      # 16B table entry
    for (cid, t, v, off, pay) in entries:
        out += struct.pack("<IIiI", t, v, off, cid)      # 16B embedded header
        out += pay
    open(OUT, "wb").write(bytes(out))

    print(f"wrote {OUT}  {len(out)}B  from {len(kept)} chunks")
    print(f"  kept ids: {[c[0] for c in kept]}")
    print(f"  dropped : {dropped}")


if __name__ == "__main__":
    main()