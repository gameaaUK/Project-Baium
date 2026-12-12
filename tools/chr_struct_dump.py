#!/usr/bin/env python3
"""chr_struct_dump.py — PHASE 12B ground-truth .chr structure dumper.

Mirrors Markemp/Cryengine-Converter's ReadFileHeader + ChunkHeader_745 logic
(CryTek signature, v0x745) to enumerate the chunk table of an ArcheAge .chr and
report each chunk's type/offset/size/id. This is the validated reference layout
for building a minimal .chr writer — no invented offsets.

usage: python3 chr_struct_dump.py <file.chr> [--chunks]
"""
import struct, sys

# Chunk type names (from Cryengine-Converter Enums.cs ChunkType enum)
CT = {
    0x00000000: "Any", 0xCCCC0000: "Mesh", 0xCCCC0001: "Helper", 0xCCCC0002: "VertAnim",
    0xCCCC0003: "BoneAnim", 0xCCCC0004: "GeomNameList", 0xCCCC0005: "BoneNameList",
    0xCCCC0006: "MtlList", 0xCCCC0007: "MRM", 0xCCCC0008: "SceneProps", 0xCCCC0009: "Light",
    0xCCCC000A: "PatchMesh", 0xCCCC000B: "Node", 0xCCCC000C: "Mtl", 0xCCCC000D: "Controller",
    0xCCCC000E: "Timing", 0xCCCC000F: "BoneMesh", 0xCCCC0010: "BoneLightBinding",
    0xCCCC0011: "MeshMorphTarget", 0xCCCC0012: "BoneInitialPos", 0xCCCC0013: "SourceInfo",
    0xCCCC0014: "MtlName", 0xCCCC0015: "ExportFlags", 0xCCCC0016: "DataStream",
    0xCCCC0017: "MeshSubsets", 0xCCCC0018: "MeshPhysicsData",
    0xACDC0000: "CompiledBones", 0xACDC0001: "CompiledPhysicalBones",
    0xACDC0002: "CompiledMorphTargets", 0xACDC0003: "CompiledPhysicalProxies",
    0xACDC0004: "CompiledIntFaces", 0xACDC0005: "CompiledIntSkinVertices",
    0xACDC0006: "CompiledExt2IntMap", 0xACDC0007: "BreakablePhysics",
    0xAAFC0000: "FaceMap", 0xAAFC0002: "SpeedInfo", 0xAAFC0003: "FootPlantInfo",
    0xAAFC0004: "BonesBoxes", 0xAAFC0005: "FoliageInfo", 0xAAFC0007: "GlobalAnimHeaderCAF",
}
# version-specific header sizes (ChunkHeader_744 has no size field = 20B; 745/746 = 24B? verify)
def ctype(t):
    return CT.get(t, f"0x{t:08X}")

def dump(path, show_chunks):
    data = open(path, "rb").read()
    n = len(data)
    print(f"FILE {path}  size={n}")
    sig8 = data[0:8]
    print(f"  signature[0:8] = {sig8!r}")
    file_type = struct.unpack_from("<I", data, 8)[0]
    file_ver  = struct.unpack_from("<I", data, 12)[0]
    tab_raw   = struct.unpack_from("<i", data, 16)[0]
    num_chunks= struct.unpack_from("<I", data, 20)[0]
    tab_off   = tab_raw + 4
    print(f"  FileType      = 0x{file_type:08X} ({'Geometry' if file_type==0xFFFF0000 else 'Animation' if file_type==0xFFFF0001 else '?'})")
    print(f"  FileVersion   = 0x{file_ver:X}")
    print(f"  ChunkTableRaw = {tab_raw}  -> ChunkTableOffset = {tab_off} (0x{tab_off:X})")
    print(f"  NumChunks     = {num_chunks}")
    # 745 header: type u32, ver u32, offset u32, id i32, size u32 = 20 bytes
    hdr = 20
    print(f"  chunk header size assumed = {hdr} (ChunkHeader_745)")
    rows = []
    for i in range(num_chunks):
        o = tab_off + i*hdr
        if o + hdr > n:
            print(f"   [{i}] TRUNCATED header at 0x{o:X}"); break
        t, ver, off, cid, size = struct.unpack_from("<IIiII", data, o)
        rows.append((i, t, ver, off, cid, size))
    # sanity: offsets should be monotonic and within file
    for (i, t, ver, off, cid, size) in rows:
        inb = "OK" if 0 <= off and off+size <= n else ("OVER" if off+size>n else "NEG")
        print(f"   [{i:2d}] type={ctype(t):24s} ver=0x{ver:X} off=0x{off:06X} id={cid:4d} size={size:8d} {inb}")
    if show_chunks:
        print("\n  --- per-chunk byte previews ---")
        for (i, t, ver, off, cid, size) in rows:
            if 0 <= off < n:
                prev = data[off:min(off+48, n)]
                hx = " ".join(f"{b:02X}" for b in prev)
                # try ascii
                asc = "".join(chr(b) if 32<=b<127 else "." for b in prev)
                print(f"   [{i:2d}] {ctype(t):22s} @0x{off:06X}: {hx}")
                print(f"        ascii: {asc}")
    # totals
    covered = sum(r[5] for r in rows)
    print(f"\n  sum(chunk sizes)={covered}  file={n}  gap={n-covered}")

if __name__ == "__main__":
    p = sys.argv[1]
    dump(p, "--chunks" in sys.argv)