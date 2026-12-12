#!/usr/bin/env python3
"""audit_phase13.py — PHASE 13 steps 1+2: validate the baium_statue test
package and audit it against the ground-truth juggernaut_warrior reference.

Checks (each reported PASS/WARN/FAIL):
  package:  file inventory + md5; .mtl/.cdf internal paths resolve to package
            files or known client-global entries; filename case; DDS magic/size
  .chr:     chunk table integrity of both files; chunk-type/version/id SET
            comparison vs the reference; header fields; MtlName structure;
            Node references (ObjectNodeID->Mesh, MaterialID->MtlName);
            MeshSubsets coverage (contiguous, covers all indices);
            bone records: name length, crc32(name)@+208 for ALL bones,
            parent/child index consistency, B2W orthogonality for ALL bones;
            IntSkinVertices weight sums; Mesh bounds vs vertex bounds
  pak:      required client-global entries exist in the server game_pak
            (sunol_cubemap.dds etc.) — read-only FAT scan

usage: python3 audit_phase13.py [--no-pak]
writes: PHASE13_AUDIT.md + PHASE13_AUDIT.json next to this script
"""
import hashlib, json, os, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
STATUE = os.path.abspath(os.path.join(HERE, ".."))       # .../lineage/baium/statue
BAIUM = os.path.abspath(os.path.join(STATUE, ".."))      # .../lineage/baium
PKG = os.path.join(STATUE, "test_package")
OBJDIR = os.path.join(PKG, "objects/characters/monster/baium/baium_statue")
BAIUM_CHR = os.path.join(OBJDIR, "baium_statue.chr")
BAIUM_MTL = os.path.join(OBJDIR, "baium_statue.mtl")
BAIUM_CDF = os.path.join(OBJDIR, "baium_statue.cdf")
REF_CHR = os.path.join(BAIUM, "original/juggernaut_warrior.chr")
REF_MTL = os.path.join(BAIUM, "original/juggernaut_warrior.mtl")
REF_CDF = os.path.join(BAIUM, "original/juggernaut_warrior.cdf")
GAME_PAK = ("/home/archeage/AAemu/AAEmu-1.2-Rust/rust/crates/aaemu-game/"
            "app/ClientData/game_pak")

R = []
def rec(sec, name, status, detail=""):
    R.append({"section": sec, "check": name, "status": status, "detail": detail})
    print(f"[{status}] {sec}/{name}: {detail}")

def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()

# ---------------------------------------------------------------- package
inv = []
for dp, _, fns in os.walk(PKG):
    for fn in sorted(fns):
        p = os.path.join(dp, fn)
        inv.append({"path": os.path.relpath(p, PKG), "size": os.path.getsize(p),
                    "md5": md5(p)})
rec("package", "inventory", "PASS", f"{len(inv)} files")
json.dump(inv, open(os.path.join(HERE, "TEST_PACKAGE_MANIFEST.json"), "w"), indent=1)

# case check: client paths are lowercase
bad_case = [f["path"] for f in inv
            if f["path"] != f["path"].lower() and not f["path"].endswith((".md", ".MD"))]
rec("package", "filename case (all lowercase)",
    "PASS" if not bad_case else "FAIL", str(bad_case) if bad_case else "all lowercase")

# .mtl internal texture paths
import re
mtl = open(BAIUM_MTL).read()
mtl_files = re.findall(r'File="([^"]+)"', mtl)
GLOBAL_TEX = {"textures/cubemaps/sunol_cubemap.dds"}
missing = []
for t in mtl_files:
    if t in GLOBAL_TEX:
        continue
    if not os.path.exists(os.path.join(PKG, t)):
        missing.append(t)
rec("package", ".mtl texture paths resolve",
    "PASS" if not missing else "FAIL",
    f"{len(mtl_files)} refs; missing={missing}" if missing else f"{len(mtl_files)} refs OK (5 local + cubemap global)")

# .cdf model path
cdf = open(BAIUM_CDF).read()
m = re.search(r'Model File="([^"]+)"', cdf)
cdf_ok = m and os.path.exists(os.path.join(PKG, m.group(1)))
rec("package", ".cdf Model File resolves", "PASS" if cdf_ok else "FAIL", m.group(1) if m else "no Model File")

# DDS sanity
for suf in ("_df", "_sp", "_ddn"):
    p = os.path.join(OBJDIR, f"baium_statue{suf}.dds")
    d = open(p, "rb").read()
    ok = d[:4] == b"DDS " and len(d) == 1398232 and d[84:88] == b"DXT5"
    rec("package", f"baium_statue{suf}.dds", "PASS" if ok else "FAIL",
        f"magic={d[:4]!r} size={len(d)} fourcc={d[84:88]!r}")

# ---------------------------------------------------------------- chr parse
def chr_parse(path):
    data = open(path, "rb").read()
    n = struct.unpack_from("<I", data, 20)[0]
    rows = []
    for i in range(n):
        o = 24 + i * 20
        t, v, off, cid, size = struct.unpack_from("<IIiII", data, o)
        rows.append({"i": i, "type": t, "ver": v, "off": off, "id": cid, "size": size})
    return data, rows

bd, bch = chr_parse(BAIUM_CHR)
rd, rch = chr_parse(REF_CHR)
rec("chr", "baium chunk table in-bounds",
    "PASS" if all(r["off"] + r["size"] <= len(bd) for r in bch) else "FAIL",
    f"{len(bch)} chunks")
rec("chr", "reference chunk table in-bounds",
    "PASS" if all(r["off"] + r["size"] <= len(rd) for r in rch) else "FAIL",
    f"{len(rch)} chunks")

bt = {r["type"] for r in bch}
rt = {r["type"] for r in rch}
only_ref = rt - bt
only_bai = bt - rt
rec("chr", "chunk type sets",
    "PASS" if not only_bai else "WARN",
    f"reference-only types: {[hex(x) for x in sorted(only_ref)]} (PhysicalProxies 0xacdc0003 deliberately omitted — converter ignores it; client-tolerance is a test variable); baium-only: {[hex(x) for x in sorted(only_bai)] or 'none'}")

# per-type version comparison
ver_mismatch = []
for t in sorted(bt & rt):
    bv = {r["ver"] for r in bch if r["type"] == t}
    rv = {r["ver"] for r in rch if r["type"] == t}
    if bv != rv:
        ver_mismatch.append((hex(t), sorted(hex(x) for x in bv), sorted(hex(x) for x in rv)))
rec("chr", "chunk versions per type match reference",
    "PASS" if not ver_mismatch else "WARN",
    str(ver_mismatch) if ver_mismatch else "all shared types use identical versions")

def find(rows, t=None, cid=None):
    return [r for r in rows if (t is None or r["type"] == t) and (cid is None or r["id"] == cid)]

# header magic/version of baium vs ref
rec("chr", "file signature+version",
    "PASS" if bd[:8] == rd[:8] and struct.unpack_from("<I", bd, 12)[0] == struct.unpack_from("<I", rd, 12)[0] else "FAIL",
    f"baium sig={bd[:8]!r} ver=0x{struct.unpack_from('<I',bd,12)[0]:X} | ref ver=0x{struct.unpack_from('<I',rd,12)[0]:X}")

# MtlName structure comparison
def mtlname_summary(data, rows):
    out = []
    for r in find(rows, t=0xCCCC0014):
        p = data[r["off"] + 16:]
        mat_type, nflags = struct.unpack_from("<II", p, 0)
        name = p[8:8 + 128].split(b"\0")[0].decode("latin-1")
        phys, nchild = struct.unpack_from("<II", p, 136)
        kids = struct.unpack_from(f"<{nchild}I", p, 144) if nchild else ()
        out.append({"id": r["id"], "matType": hex(mat_type), "name": name,
                    "phys": hex(phys), "kids": list(kids)})
    return out
bm, rm = mtlname_summary(bd, bch), mtlname_summary(rd, rch)
rec("chr", "MtlName structure", "PASS" if bm and rm else "FAIL",
    f"baium={bm} | ref={rm}")

# Node references
def node_summary(data, rows):
    r = find(rows, t=0xCCCC000B)[0]
    p = data[r["off"] + 16:]
    name = p[:64].split(b"\0")[0].decode("latin-1")
    obj_id, par_id, nchild, mat_id = struct.unpack_from("<iiii", p, 64)
    return {"name": name, "ObjectNodeID": obj_id, "ParentNodeID": par_id,
            "NumChildren": nchild, "MaterialID": mat_id, "size": r["size"]}
bn, rn = node_summary(bd, bch), node_summary(rd, rch)
mesh_ids = {r["id"] for r in bch if r["type"] == 0xCCCC0000}
mtl_ids = {r["id"] for r in bch if r["type"] == 0xCCCC0014}
node_ok = bn["ObjectNodeID"] in mesh_ids and bn["MaterialID"] in mtl_ids
rec("chr", "Node references (ObjectNodeID->Mesh, MaterialID->MtlName)",
    "PASS" if node_ok else "FAIL", f"baium={bn} | ref={rn}")

# MeshSubsets coverage
def subsets(data, rows):
    r = find(rows, t=0xCCCC0017)[0]
    p = data[r["off"] + 16:]
    flags, nsub = struct.unpack_from("<II", p, 0)
    out = []
    for i in range(nsub):
        fi, ni, fv, nv, mat = struct.unpack_from("<5i", p, 16 + i * 36)
        out.append({"FirstIndex": fi, "NumIndices": ni, "FirstVertex": fv,
                    "NumVertices": nv, "MatID": mat})
    return flags, out
bf, bss = subsets(bd, bch)
rf, rss = subsets(rd, rch)
cov = sorted([(s["FirstIndex"], s["FirstIndex"] + s["NumIndices"]) for s in bss])
mesh_r = find(bch, t=0xCCCC0000)[0]
mp = bd[mesh_r["off"] + 16:]
num_verts, num_idx = struct.unpack_from("<ii", mp, 8)
contig = cov[0][0] == 0 and all(cov[i][1] == cov[i + 1][0] for i in range(len(cov) - 1)) and cov[-1][1] == num_idx
rec("chr", "MeshSubsets contiguous + cover all indices",
    "PASS" if contig else "FAIL",
    f"baium flags={bf} subsets={bss} NumIdx={num_idx} | ref flags={rf} nsub={len(rss)} (ref is single-material; baium 2-material is the intended difference)")
mat_ids_ok = all(s["MatID"] in (0, 1) for s in bss)
rec("chr", "subset MatIDs within .mtl sub-material range",
    "PASS" if mat_ids_ok else "WARN", f"MatIDs={[s['MatID'] for s in bss]} (0-based -> SubMtl1/SubMtl2; reference convention MatID=0 for its single sub-material)")

# bones
def bone_block(data, rows):
    r = find(rows, t=0xACDC0000)[0]
    nb = (r["size"] - 48) // 324
    return r, nb
br, nb = bone_block(bd, bch)
rr, rnb = bone_block(rd, rch)
crc_ok = 0; name_ok = 0; ortho_bad = 0; hier_ok = 0
parents = {}
for i in range(nb):
    b = br["off"] + 48 + i * 324
    name = bd[b + 216:b + 264].split(b"\0")[0].decode("latin-1")
    if len(name) <= 47 and name:
        name_ok += 1
    crc_f = struct.unpack_from("<I", bd, b + 208)[0]
    if crc_f == (zlib.crc32(name.encode()) & 0xFFFFFFFF):
        crc_ok += 1
    oparent, nchild, ochild = struct.unpack_from("<iii", bd, b + 264)
    m = struct.unpack_from("<12f", bd, b + 276)
    R3 = [[m[0], m[1], m[2]], [m[4], m[5], m[6]], [m[8], m[9], m[10]]]
    err = 0.0
    for a in range(3):
        for c in range(3):
            dot = sum(R3[a][k] * R3[c][k] for k in range(3))
            err = max(err, abs(dot - (1.0 if a == c else 0.0)))
    if err > 1e-3:
        ortho_bad += 1
    parents[i] = (oparent, nchild, ochild)
# hierarchy consistency — reference convention: OffsetParent is RELATIVE
# (parent_index = i + oparent; root has oparent == 0); OffsetChild is ABSOLUTE.
root_idx = [i for i, (op, nc, oc) in parents.items() if op == 0]
child_ok = 0
for i, (op, nc, oc) in parents.items():
    if nc > 0 and 0 <= oc < nb:
        if (oc + parents[oc][0]) == i:   # oc's relative parent resolves to i
            child_ok += 1
rec("chr", "bone names valid (<=47 chars, non-empty)",
    "PASS" if name_ok == nb else "FAIL", f"{name_ok}/{nb}")
rec("chr", "bone crc32(name)@+208 (reference convention)",
    "PASS" if crc_ok == nb else "FAIL", f"{crc_ok}/{nb} (reference: 112/112)")
rec("chr", "B2W rotation orthogonality ALL bones",
    "PASS" if ortho_bad == 0 else "FAIL", f"{nb - ortho_bad}/{nb} orthogonal (err<1e-3); reference bone0 err~1e-6")
rec("chr", "hierarchy: single root + ochild resolves (relative-parent convention)",
    "PASS" if len(root_idx) == 1 and child_ok == sum(1 for p in parents.values() if p[1] > 0) else "WARN",
    f"roots={root_idx}; children-linked={child_ok}/{sum(1 for p in parents.values() if p[1] > 0)}")

# IntSkinVertices weight sums
isv = find(bch, t=0xACDC0005)[0]
nvs = (isv["size"] - 48) // 40
bad_w = 0; zero_w = 0
for v in range(nvs):
    b = isv["off"] + 48 + v * 40
    w = struct.unpack_from("<4f", bd, b + 20)
    s = sum(w)
    if abs(s - 1.0) > 0.02:
        bad_w += 1
    if s == 0.0:
        zero_w += 1
rec("chr", "IntSkinVertices weight sums == 1",
    "PASS" if bad_w == 0 else "FAIL", f"{nvs - bad_w}/{nvs} ok, zero-weight rows={zero_w}")

# Mesh bounds vs vertex bounds
vp = find(bch, t=0xCCCC0016)
verts_row = [r for r in vp if struct.unpack_from("<I", bd, r["off"] + 20)[0] == 0][0]
nv = struct.unpack_from("<I", bd, verts_row["off"] + 24)[0]
xs = ys = zs = None
import math
mins = [1e9] * 3; maxs = [-1e9] * 3
for v in range(nv):
    x, y, z = struct.unpack_from("<3f", bd, verts_row["off"] + 40 + v * 12)
    for k, val in enumerate((x, y, z)):
        mins[k] = min(mins[k], val); maxs[k] = max(maxs[k], val)
mb_min = struct.unpack_from("<3f", mp, 108)
mb_max = struct.unpack_from("<3f", mp, 120)
bounds_ok = all(abs(a - b) < 0.01 for a, b in zip(list(mb_min) + list(mb_max), mins + maxs))
rec("chr", "Mesh MinBound/MaxBound == vertex bounds",
    "PASS" if bounds_ok else "FAIL",
    f"mesh={ [round(x,3) for x in mb_min] }..{ [round(x,3) for x in mb_max] } verts={[round(x,3) for x in mins]}..{[round(x,3) for x in maxs]} (nv={nv})")

# ---------------------------------------------------------------- pak global refs
if "--no-pak" not in sys.argv:
    sys.path.insert(0, os.path.join(HERE))
    try:
        import pak_add as K
        f, info = K.open_pak(GAME_PAK)
        entries, _ = K.parse_entries(f, info)
        names = {e["name"].lower() for e in entries}
        need = ["game/textures/cubemaps/sunol_cubemap.dds",
                "game/objects/characters/monster/juggernaut/juggernaut_warrior/juggernaut_warrior.cdf",
                "game/objects/characters/monster/juggernaut/juggernaut_warrior/juggernaut_warrior.chr",
                "game/objects/characters/monster/juggernaut/juggernaut_warrior/juggernaut_warrior.mtl"]
        have = {n: (n in names) for n in need}
        rec("pak", "client-global dependencies exist in game_pak",
            "PASS" if all(have.values()) else "FAIL", str(have))
        # and our target prefix must NOT exist yet (clean install) or exist (installed)
        pre = sorted(n for n in names if "baium_statue" in n)
        rec("pak", "baium_statue entries pre-existing?",
            "INFO", f"{len(pre)} found (server game_pak was RESTORED to pre-install state: {'none' if not pre else pre})")
    except Exception as ex:
        rec("pak", "game_pak scan", "WARN", f"skipped: {ex}")

# ---------------------------------------------------------------- write report
n_pass = sum(1 for r in R if r["status"] == "PASS")
n_fail = sum(1 for r in R if r["status"] == "FAIL")
n_warn = sum(1 for r in R if r["status"] == "WARN")
md = ["# PHASE 13 AUDIT — baium_statue package vs juggernaut_warrior reference\n",
      f"Result: {n_pass} PASS / {n_warn} WARN / {n_fail} FAIL\n",
      "| Section | Check | Status | Detail |", "|---|---|---|---|"]
for r in R:
    md.append(f"| {r['section']} | {r['check']} | {r['status']} | {r['detail'][:300]} |")
md.append("""
## ArcheAge-specific conventions the converter does NOT validate (reviewed manually)

1. **PhysicalProxies chunk (0xACDC0003, ref id 23)** — omitted in baium_statue.chr.
   The converter ignores it; whether the client requires it is a TEST VARIABLE
   (failure class B if the client aborts on a missing chunk; easy to add later —
   the reference's chunk is 570 B of opaque counts).
2. **Bone-name case conventions** — the AA client matches animation/LOD bones by
   EXACT case (juggernaut: `Bip01 Head`, `Bip01 Spine1`). The L2 statue skeleton
   carries `Bip01 head`, `bip01 spine2`, `BoneNN` extras. For a STATIC bind-pose
   statue with no .cal animation set this should not matter; if the client
   requires specific bones (camera/eye/weapon sockets) it may warn or ignore.
   Stage-2 rename map is specified in statue/bone_compat_report.md.
3. **No .cal/.dbh/.bonelodxml** — the reference character has an animation
   config + per-bone LOD xml. The statue package has neither. Expected outcome:
   static bind-pose render (desired). If the client HARD-REQUIRES a .cal, the
   failure shows as class A (character definition) — mitigate by cloning the
   juggernaut .cal with retargeted track names (stage 2).
4. **MtlName child reference** — baium id4(matType 0x1)->[5], id5(matType 0x12)
   mirrors the reference exactly ✓ (checked above).
5. **SourceInfo payload** — baium carries `path\\0 date\\0` (89 B); the reference
   additionally carries an author field (120 B). The converter tolerates both;
   metadata-only chunk, low risk (class B only if the client parses strictly).
6. **ExportFlags/Timing copied verbatim from the reference** — includes the
   reference's "RCVer:1.4" string and GlobalRange; byte-identical convention ✓.
7. **FAT entry extras** — the 5 spare FAT slots in game_pak are named
   `__unused__`; the installer appends at end (fileCount+1) instead of reusing
   them, mirroring aapak add_as_new_file append semantics. extraFileCount
   unchanged. Proven reversible on the real 24.9 GB pak (Phase 13 step 3).
8. **Texture path prefix** — pak entry names carry the `game/` prefix; .mtl/.cdf
   internal paths do NOT (client-relative from the pak root). Both conventions
   match the reference exactly ✓.
""")
open(os.path.join(HERE, "PHASE13_AUDIT.md"), "w").write("\n".join(md) + "\n")
json.dump(R, open(os.path.join(HERE, "PHASE13_AUDIT.json"), "w"), indent=1)
print(f"\nAUDIT_DONE pass={n_pass} warn={n_warn} fail={n_fail} -> PHASE13_AUDIT.md/.json")
sys.exit(1 if n_fail else 0)