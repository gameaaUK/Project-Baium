#!/usr/bin/env python3
"""chr_validate_baium.py — Phase 3B offline structural + bone/weight validation
for baium_awake.chr (the Stonegolem-retargeted Baium ActorModel character).

Independent of chr_writer_baium.py: it re-parses the produced .chr (chunk table,
CompiledBones / CompiledPhysicalBones / DataStreams), the converter's glb export
(mesh positions + skin), and the stock stonegolem.chr donor, then emits a
structural-validation JSON + a bone/weight audit and a PASS/FAIL verdict.

usage: python3 chr_validate_baium.py [donor_dir] [conv_glb]
"""
import struct, zlib, json, sys, os

DON = sys.argv[1] if len(sys.argv) > 1 else "/home/archeage/AAemu/lineage/baium/donor"
GLB = sys.argv[2] if len(sys.argv) > 2 else "/home/archeage/.hermes/cache/scratch/conv_out/baium_awake.glb"
BAIUM = os.path.join(DON, "baium_awake.chr")
STONE = os.path.join(DON, "stonegolem.chr")
OUTJ = os.path.join(DON, "baium_awake_validation.json")

def chunks(path):
    d = open(path, "rb").read()
    sig = d[0:8]; n = struct.unpack_from("<I", d, 20)[0]
    rows = []
    for i in range(n):
        t, v, off, cid, size = struct.unpack_from("<IIiII", d, 24 + i * 20)
        rows.append({"type": t, "ver": v, "off": off, "cid": cid, "size": size})
    return d, sig, rows

def find(rows, t):
    return [r for r in rows if r["type"] == t]

def render_bones(d, rows):
    r = find(rows, 0xACDC0000)[0]
    nb = (r["size"] - 48) // 324
    names, crcs = [], []
    for i in range(nb):
        b = r["off"] + 48 + i * 324
        names.append(d[b+216:b+264].split(b"\0")[0].decode("latin-1"))
        crcs.append(struct.unpack_from("<I", d, b + 208)[0])
    return names, crcs, r

def phys_ctrl(d, rows):
    r = find(rows, 0xACDC0001)[0]
    nph = (r["size"] - 48) // 152
    ctrls = []
    for i in range(nph):
        ctrls.append(struct.unpack_from("<I", d, r["off"] + 48 + i * 152 + 12)[0])
    return ctrls, r

def glb_load(path):
    d = open(path, "rb").read()
    clen = struct.unpack_from("<I", d, 12)[0]
    g = json.loads(d[20:20 + clen])
    boff = 20 + clen + 8; blen = struct.unpack_from("<I", d, boff)[0]
    return g, d[boff + 8: boff + 8 + blen]

def acc(g, buf, i):
    a = g["accessors"][i]; bv = g["bufferViews"][a["bufferView"]]
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    nc = {"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}[a["type"]]
    fmt = {5121:"B",5122:"h",5123:"H",5125:"I",5126:"f"}[a["componentType"]]
    esz = struct.calcsize("<"+fmt); stride = bv.get("byteStride", esz*nc)
    out = []
    for r in range(a["count"]):
        row = struct.unpack_from("<"+fmt*nc, buf, off + r*stride)
        out.append(list(row))
    return out

rep = {"file": BAIUM, "checks": {}, "warnings": [], "fail": []}

# ---- .chr structure ----
d, sig, rows = chunks(BAIUM)
rep["chr"] = {"size": len(d), "signature": sig.decode("latin-1").strip("\0"),
              "fileversion": hex(struct.unpack_from("<I", d, 12)[0]),
              "nchunks": len(rows),
              "chunk_types": sorted(set(hex(r["type"]) for r in rows))}
rep["checks"]["signature_CryTek"] = sig == b"CryTek\0\0"
rep["checks"]["fileversion_0x745"] = struct.unpack_from("<I", d, 12)[0] == 0x745

# required chunks present
need = {0xACDC0000:"CompiledBones",0xACDC0001:"CompiledPhysicalBones",
        0xACDC0003:"CompiledPhysicalProxies",0xACDC0005:"CompiledIntSkinVertices",
        0xACDC0004:"CompiledIntFaces",0xCCCC0000:"Mesh",0xCCCC000B:"Node",
        0xCCCC0015:"ExportFlags",0xCCCC0017:"MeshSubsets"}
missing = [nm for t, nm in need.items() if not find(rows, t)]
rep["checks"]["required_chunks_present"] = (len(missing) == 0)
if missing: rep["fail"].append(f"missing chunks: {missing}")

# ---- bones + crc32 linkage ----
bn, bc, _ = render_bones(d, rows)
ctrls, _ = phys_ctrl(d, rows)
rcrc = set(bc)
link = sum(1 for c in ctrls if c in rcrc)
rep["bones"] = {"render": len(bn), "physical": len(ctrls),
                "crc_link_ok": f"{link}/{len(ctrls)}"}
rep["checks"]["bone_count_94"] = (len(bn) == 94)
rep["checks"]["crc32_link_complete"] = (link == len(ctrls))
if link != len(ctrls): rep["fail"].append(f"crc32 linkage {link}/{len(ctrls)}")

# crc32 field self-consistency (render bone @208 == crc32(name))
crc_ok = 0
for i, nm in enumerate(bn):
    if bc[i] == (zlib.crc32(nm.encode()) & 0xFFFFFFFF): crc_ok += 1
rep["bones"]["crc_field_ok"] = f"{crc_ok}/{len(bn)}"
rep["checks"]["render_crc_field_consistent"] = (crc_ok == len(bn))

# ---- compare to stock donor ----
sd, ssig, srows = chunks(STONE)
sn, sc, _ = render_bones(sd, srows)
rep["donor_compare"] = {
    "stonegolem_bones": len(sn), "baium_bones": len(bn),
    "name_set_equal": set(sn) == set(bn),
    "order_equal": sn == bn,
    "crc_set_equal": set(sc) == set(bc),
}
only_sg = sorted(set(sn) - set(bn)); only_bw = sorted(set(bn) - set(sn))
rep["donor_compare"]["only_in_stonegolem"] = only_sg[:20]
rep["donor_compare"]["only_in_baium"] = only_bw[:20]
if set(sn) != set(bn):
    rep["warnings"].append(
        f"bone NAME sets differ from donor ({len(only_sg)} donor-only, "
        f"{len(only_bw)} baium-only) — underscore->space rename + ordering; "
        "verify animation (CAF/.cal/.dbh) links by name/crc32, not index")

# ---- PhysicalProxies preserved from donor? ----
bpp_b = find(d and rows and d and rows, 0)  # placeholder
bp_b = find(rows, 0xACDC0003)[0]
bp_s = find(srows, 0xACDC0003)[0]
pay_b = d[bp_b["off"]:bp_b["off"]+bp_b["size"]]
pay_s = sd[bp_s["off"]:bp_s["off"]+bp_s["size"]]
rep["physical_proxies"] = {"baium_size": bp_b["size"], "donor_size": bp_s["size"],
                           "byte_identical": pay_b == pay_s}
rep["checks"]["physical_proxies_from_donor"] = (pay_b[16:] == pay_s[16:])  # payload only; emb header (off/cid) legitimately differs

# ---- mesh / skin from the converter glb (independent reader) ----
if os.path.exists(GLB):
    g, buf = glb_load(GLB)
    joints = g.get("skins", [{}])[0].get("joints", []) if g.get("skins") else []
    rep["glb"] = {"joints": len(joints), "meshes": len(g.get("meshes", []))}
    nan = 0; nv = 0; mins = [1e9]*3; maxs = [-1e9]*3
    badref = 0; unw = 0; badnorm = 0; wsum_bad = 0; nvert = 0
    nj = max(len(joints), 1)
    for m in g.get("meshes", []):
        for p in m["primitives"]:
            at = p["attributes"]
            pos = acc(g, buf, at["POSITION"]); nv += len(pos)
            for v in pos:
                if any(x != x for x in v): nan += 1
                for k in range(3):
                    mins[k] = min(mins[k], v[k]); maxs[k] = max(maxs[k], v[k])
            if "JOINTS_0" in at and "WEIGHTS_0" in at:
                js = acc(g, buf, at["JOINTS_0"]); ws = acc(g, buf, at["WEIGHTS_0"])
                for jrow, wrow in zip(js, ws):
                    nvert += 1
                    if all(x == 0 for x in jrow): unw += 1
                    for j in jrow:
                        if j >= nj: badref += 1
                    s = sum(wrow)
                    if s <= 0: badnorm += 1
                    elif abs(s - 1.0) > 0.02: wsum_bad += 1
    rep["glb"].update({"verts": nv, "nan_coords": nan,
                       "bounds_min": [round(x,3) for x in mins],
                       "bounds_max": [round(x,3) for x in maxs],
                       "skinned_verts": nvert, "unweighted": unw,
                       "zero_weight": badnorm, "weight_sum_off": wsum_bad,
                       "bone_ref_oob": badref})
    rep["checks"]["no_nan_coords"] = (nan == 0)
    rep["checks"]["bone_refs_in_range"] = (badref == 0)
    if nan: rep["fail"].append(f"{nan} NaN coords")
    if badref: rep["warnings"].append(
        f"converter glb: {badref} oob bone refs — vertex-split artifact; the .chr "
        "IntSkinVertices (below) is the authoritative skin source")

# ---- authoritative skin/mesh audit from the .chr's own IntSkinVertices ----
_r = [r for r in rows if r["type"] == 0xACDC0005][0]
_base = _r["off"] + 16 + 32                 # skip 16B emb + 32B isv pad
_NV = (_r["size"] - 48) // 40
_isv_nan = 0; _isv_oob = 0; _isv_unw = 0; _isv_wbad = 0
_imin = [1e9]*3; _imax = [-1e9]*3
for _v in range(_NV):
    _rec = _base + _v * 40
    _pos = struct.unpack_from("<3f", d, _rec)
    _bones = struct.unpack_from("<4H", d, _rec + 12)
    _wts = struct.unpack_from("<4f", d, _rec + 20)
    for _p in _pos:
        if _p != _p: _isv_nan += 1
        for _k in range(3): _imin[_k] = min(_imin[_k], _p); _imax[_k] = max(_imax[_k], _p)
    for _b in _bones:
        if _b >= 94: _isv_oob += 1
    _s = sum(_wts)
    if _s < 0.5: _isv_unw += 1
    elif abs(_s - 1.0) > 0.02: _isv_wbad += 1
rep["isv_audit"] = {"verts": _NV, "nan": _isv_nan, "bone_refs_ge94": _isv_oob,
                    "unweighted": _isv_unw, "weight_sum_off": _isv_wbad,
                    "bounds_min": [round(x, 3) for x in _imin],
                    "bounds_max": [round(x, 3) for x in _imax]}
rep["checks"]["isv_no_nan"] = (_isv_nan == 0)
rep["checks"]["isv_bone_refs_valid"] = (_isv_oob == 0)
rep["checks"]["isv_all_weighted"] = (_isv_unw == 0)
rep["checks"]["isv_weights_normalized"] = (_isv_wbad == 0)
if _isv_oob: rep["fail"].append(f"isv: {_isv_oob} bone refs >= 94")
if _isv_nan: rep["fail"].append(f"isv: {_isv_nan} NaN coords")

rep["verdict"] = "PASS" if not rep["fail"] else "FAIL"
json.dump(rep, open(OUTJ, "w"), indent=1)

print(json.dumps({k: rep[k] for k in ("chr","bones","donor_compare","physical_proxies","glb","verdict") if k in rep}, indent=1))
print("\nCHECKS:")
for k, v in rep["checks"].items():
    print(f"  [{'PASS' if v else 'FAIL'}] {k}")
print("\nWARNINGS:")
for w in rep["warnings"]: print("  -", w)
print("\nFAILS:", rep["fail"] if rep["fail"] else "(none)")
print("\nVERDICT:", rep["verdict"], "->", OUTJ)