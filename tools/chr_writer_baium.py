#!/usr/bin/env python3
"""chr_writer.py — PHASE 12D: minimal CryEngine .chr writer (CryTek v0x745).

Builds baium_statue.chr for the dormant stone Baium from the umodel-exported
Lineage 2 glTF (baium_npc_m00.gltf/.bin). Every chunk layout was empirically
validated against the ground-truth reference juggernaut_warrior.chr (see
PHASE12_FINDINGS.md); nothing is invented — opaque metadata payloads
(Timing, ExportFlags) are copied verbatim from the reference.

Coordinate conversion (verified on the reference via bounds + bone0 matrix):
  glb(Y-up,RH) -> chr(Z-up):  chr_v = (x, -z, y)   [S^T with S=[[1,0,0],[0,0,1],[0,-1,0]]]
  bone B2W:  chr_B2W = S^T · W_glb · S   (row-major 3x4, translation in col 4)

Chunk set (ids mirror the reference; PhysicalProxies omitted, documented):
  0 SourceInfo | 2 Timing(copy) | 4,5 MtlName | 21 CompiledBones(324B recs)
  22 CompiledPhysicalBones(152B recs) | 24 MorphTargets(empty)
  25 CompiledIntSkinVertices(40B recs) | 26 CompiledIntFaces(u16x3)
  27 CompiledExt2IntMap(identity) | 28 ExportFlags(copy)
  29 MeshSubsets(2 materials) | 30-35 DataStreams VERT/NORM/UV/IDX/TAN/BONEMAP
  36 Mesh | 37 Node

usage: python3 chr_writer.py [--selftest]
"""
import json, struct, zlib, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))


def _first_existing(cands):
    for c in cands:
        if os.path.exists(c):
            return c
    return cands[0]


# assets moved between working dirs over the phases; resolve to whichever exists
# GATE B2 / Phase 3A: build baium_awake.chr from the Stonegolem-retargeted
# Baium glTF. REF = the STOCK STONEGOLEM donor .chr (its PhysicalProxies,
# Timing and ExportFlags are preserved verbatim, per the brief), NOT the
# juggernaut. Source = the Blender retarget (baium_retarget.glb).
REF = _first_existing([
    os.path.join(ROOT, "..", "lineage/baium/donor/stonegolem.chr"),
    os.path.join(ROOT, "..", "lineage/baium/original/juggernaut_warrior.chr"),
])
SRC_GLTF = os.path.join(ROOT, "..", "lineage/baium/donor/baium_retarget.glb")
SRC_BIN = SRC_GLTF.replace(".glb", ".bin")
OUT = os.path.join(ROOT, "..", "lineage/baium/donor/baium_awake.chr")
REPORT = os.path.join(HERE, "chr_writer_baium_report.json")

# ---------------------------------------------------------------- reference
def ref_chunks(path):
    data = open(path, "rb").read()
    rows = []
    n = struct.unpack_from("<I", data, 20)[0]
    for i in range(n):
        o = 24 + i * 20
        t, v, off, cid, size = struct.unpack_from("<IIiII", data, o)
        rows.append({"type": t, "ver": v, "off": off, "id": cid, "size": size})
    return data, rows

REF_DATA, REF_ROWS = ref_chunks(REF)

def ref_payload(ctype):
    # Look up the REF chunk by TYPE (stable across .chr files). The cid field
    # is per-file and differs between juggernaut and the stonegolem donor, so
    # keying on it broke once REF switched to stonegolem.
    r = [x for x in REF_ROWS if x["type"] == ctype][0]
    return REF_DATA[r["off"]:r["off"] + r["size"]]

def selftest():
    """Validate writer assumptions against the reference before writing."""
    ok = True
    # render bones: name@216, crc32(name)@208, oparent/nchild/ochild@264/268/272
    r = [x for x in REF_ROWS if x["type"] == 0xACDC0000][0]
    nb = (r["size"] - 48) // 324
    crc_ok = 0
    for i in range(nb):
        b = r["off"] + 48 + i * 324
        name = REF_DATA[b + 216:b + 264].split(b"\0")[0].decode()
        f208 = struct.unpack_from("<I", REF_DATA, b + 208)[0]
        if f208 == (zlib.crc32(name.encode()) & 0xFFFFFFFF):
            crc_ok += 1
    print(f"[selftest] render-bone crc32(name)@+208: {crc_ok}/{nb}")
    ok &= (crc_ok == nb)
    # physical bones: every ControllerID must be a member of the render-bone
    # crc32(name) set (the stable link is the CRC, NOT positional index — the
    # reference orders phys bones differently from render bones). Also verify
    # each ParentOffset is a valid absolute index or 0xFFFFFFFF (root sentinel).
    r = [x for x in REF_ROWS if x["type"] == 0xACDC0001][0]
    nph = (r["size"] - 48) // 152
    rr = [x for x in REF_ROWS if x["type"] == 0xACDC0000][0]
    nmb = (rr["size"] - 48) // 324
    rcrc = set()
    for i in range(nmb):
        nb2 = rr["off"] + 48 + i * 324
        nm = REF_DATA[nb2 + 216:nb2 + 264].split(b"\0")[0].decode()
        rcrc.add(zlib.crc32(nm.encode()) & 0xFFFFFFFF)
    pcr = 0; badparent = 0
    for i in range(nph):
        b = r["off"] + 48 + i * 152
        pidx, poff, nchild, ctrl = struct.unpack_from("<IIII", REF_DATA, b)
        if ctrl in rcrc:
            pcr += 1
        if poff != 0xFFFFFFFF and not (0 <= poff < nph):
            badparent += 1
    print(f"[selftest] phys-bone ControllerID in render-crc set: {pcr}/{nph}; bad ParentOffset: {badparent}")
    ok &= (pcr == nph and badparent == 0)
    # tangents: T·N ≈ 0 for first 50 vertices (validates T/B+sign decoding)
    rn = [x for x in REF_ROWS if x["type"] == 0xCCCC0016 and
          struct.unpack_from("<I", REF_DATA, x["off"] + 20)[0] == 1][0]
    rt = [x for x in REF_ROWS if x["type"] == 0xCCCC0016 and
          struct.unpack_from("<I", REF_DATA, x["off"] + 20)[0] == 6][0]
    dots = []
    for v in range(50):
        n3 = struct.unpack_from("<3f", REF_DATA, rn["off"] + 40 + v * 12)
        t8 = struct.unpack_from("<8h", REF_DATA, rt["off"] + 40 + v * 16)
        T = [t8[0] / 32767, t8[1] / 32767, t8[2] / 32767]
        dots.append(abs(sum(T[k] * n3[k] for k in range(3))))
    print(f"[selftest] tangent·normal |dot| max over 50: {max(dots):.4f}")
    ok &= (max(dots) < 0.05)
    print(f"[selftest] {'PASS' if ok else 'FAIL'}")
    return ok

# ---------------------------------------------------------------- glTF load
def load_gltf():
    if SRC_GLTF.endswith(".glb"):
        d = open(SRC_GLTF, "rb").read()
        clen = struct.unpack_from("<I", d, 12)[0]
        g = json.loads(d[20:20 + clen])
        boff = 20 + clen + 8                 # BIN chunk header
        blen = struct.unpack_from("<I", d, boff)[0]
        return g, d[boff + 8: boff + 8 + blen]
    g = json.load(open(SRC_GLTF))
    buf = open(SRC_BIN, "rb").read()
    return g, buf

def acc_read(g, buf, i):
    a = g["accessors"][i]
    bv = g["bufferViews"][a["bufferView"]]
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    nc = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    fmt = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}[a["componentType"]]
    esz = struct.calcsize("<" + fmt)
    stride = bv.get("byteStride", esz * nc)
    norm = a.get("normalized", False)
    div = 255.0 if (norm and a["componentType"] in (5121, 5123)) else 1.0
    out = []
    for r in range(a["count"]):
        row = struct.unpack_from("<" + fmt * nc, buf, off + r * stride)
        if div != 1.0:
            row = tuple(v / div for v in row)
        out.append(row)
    return out

# ---------------------------------------------------------------- math
def qmul(a, b):  # quaternion (x,y,z,w)
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return (aw*bx + ax*bw + ay*bz - az*by,
            aw*by - ax*bz + ay*bw + az*bx,
            aw*bz + ax*by - ay*bx + az*bw,
            aw*bw - ax*bx - ay*by - az*bz)

def qmat(q):  # quaternion -> 3x3 rotation (row-major list of 9)
    x, y, z, w = q
    return (1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w),
            2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w),
            2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y))

def matmul34(A, B):
    """A,B: BLOCK-layout flat 12 [R(9 row-major) | t(3)]. Returns BLOCK flat 12.
    (Must match mat4_from_gltf_node + b2w_to_chr; the .chr Matrix3x4 is
    interleaved but that interleave happens only at pack time.)"""
    ra = (A[0:3], A[3:6], A[6:9]); ta = (A[9], A[10], A[11])
    rb = (B[0:3], B[3:6], B[6:9]); tb = (B[9], B[10], B[11])
    out = []
    for i in range(3):
        for j in range(3):
            out.append(sum(ra[i][k] * rb[k][j] for k in range(3)))
    for i in range(3):
        out.append(sum(ra[i][k] * tb[k] for k in range(3)) + ta[i])
    return out

def mat4_from_gltf_node(n):
    """glTF node local transform -> flat 12-float row-major 3x4 [R(9) | t(3)]."""
    if "matrix" in n:
        m = n["matrix"]  # column-major 4x4: element[col*4+row]
        rot = [m[0], m[4], m[8], m[1], m[5], m[9], m[2], m[6], m[10]]
        t = [m[12], m[13], m[14]]
        return rot + t
    t = n.get("translation", [0.0, 0.0, 0.0])
    q = n.get("rotation", [0.0, 0.0, 0.0, 1.0])
    s = n.get("scale", [1.0, 1.0, 1.0])
    R = qmat(q)
    rot = [R[0]*s[0], R[1]*s[1], R[2]*s[2],
           R[3]*s[0], R[4]*s[1], R[5]*s[2],
           R[6]*s[0], R[7]*s[1], R[8]*s[2]]
    return rot + [t[0], t[1], t[2]]

# S maps chr->glb: S=[[1,0,0],[0,0,1],[0,-1,0]]  (chr (x,y,z) -> glb (x,z,-y))
# S^T = S^-1 = [[1,0,0],[0,0,-1],[0,1,0]]
_ST = ((1, 0, 0), (0, 0, -1), (0, 1, 0))
_S = ((1, 0, 0), (0, 0, 1), (0, -1, 0))

def b2w_to_chr(W):
    """W: flat 12-float glb-space B2W [R(9)|t(3)] -> flat 12 chr-space via S^T·W·S."""
    Rm = (W[0:3], W[3:6], W[6:9]); t = (W[9], W[10], W[11])
    RS = [[sum(_ST[i][a] * sum(Rm[a][b] * _S[b][j] for b in range(3))
               for a in range(3)) for j in range(3)] for i in range(3)]
    tS = [sum(_ST[i][k] * t[k] for k in range(3)) for i in range(3)]
    flat = []
    for r in RS:
        flat += r
    return flat + tS

def v_to_chr(v):
    return (v[0], -v[2], v[1])

def _gen_tangents(pos, uv, nrm, idx, nv):
    """UV-aligned tangents (glb space) for a source glb with no TANGENT.
    Per-triangle tangent from UV/pos deltas, accumulated per vertex, then
    Gram-Schmidt orthogonalised against N. Returns [(tx,ty,tz,w)] per vertex;
    w = handedness sign (matches the glTF TANGENT.w convention)."""
    T = [[0.0, 0.0, 0.0] for _ in range(nv)]
    Bt = [[0.0, 0.0, 0.0] for _ in range(nv)]
    for t in range(0, len(idx) - 2, 3):
        i0, i1, i2 = idx[t], idx[t + 1], idx[t + 2]
        p0, p1, p2 = pos[i0], pos[i1], pos[i2]
        w0, w1, w2 = uv[i0], uv[i1], uv[i2]
        dp1 = (p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2])
        dp2 = (p2[0]-p0[0], p2[1]-p0[1], p2[2]-p0[2])
        du1 = (w1[0]-w0[0], w1[1]-w0[1])
        du2 = (w2[0]-w0[0], w2[1]-w0[1])
        r = du1[0]*du2[1] - du2[0]*du1[1]
        if abs(r) < 1e-12:
            continue
        r = 1.0 / r
        tx = (dp1[0]*du2[1] - dp2[0]*du1[1]) * r
        ty = (dp1[1]*du2[1] - dp2[1]*du1[1]) * r
        tz = (dp1[2]*du2[1] - dp2[2]*du1[1]) * r
        bx = (dp1[0]*du2[0] - dp2[0]*du1[0]) * r
        by = (dp1[1]*du2[0] - dp2[1]*du1[0]) * r
        bz = (dp1[2]*du2[0] - dp2[2]*du1[0]) * r
        for i in (i0, i1, i2):
            T[i][0] += tx; T[i][1] += ty; T[i][2] += tz
            Bt[i][0] += bx; Bt[i][1] += by; Bt[i][2] += bz
    out = []
    for v in range(nv):
        n = nrm[v]; t = T[v]
        dot = t[0]*n[0] + t[1]*n[1] + t[2]*n[2]
        tx, ty, tz = t[0]-n[0]*dot, t[1]-n[1]*dot, t[2]-n[2]*dot
        l = (tx*tx + ty*ty + tz*tz) ** 0.5
        if l < 1e-8:
            tx, ty, tz = (-n[1], n[0], 0.0) if abs(n[2]) < 0.9 else (0.0, -n[2], n[1])
            l = (tx*tx + ty*ty + tz*tz) ** 0.5 or 1.0
        tx, ty, tz = tx/l, ty/l, tz/l
        cx, cy, cz = n[1]*tz - n[2]*ty, n[2]*tx - n[0]*tz, n[0]*ty - n[1]*tx
        b = Bt[v]
        w = 1.0 if (cx*b[0] + cy*b[1] + cz*b[2]) >= 0 else -1.0
        out.append((tx, ty, tz, w))
    return out

# ---------------------------------------------------------------- writers
def fstr(s, n):
    b = s.encode("ascii")[:n-1]
    return b + b"\0" * (n - len(b))

def i16s(v):
    return max(-32767, min(32767, int(round(v * 32767))))

def u8q(w):
    return max(0, min(255, int(round(w * 255))))

def emb(cid, ctype, ver, off):
    return struct.pack("<IIiI", ctype, ver, off, cid)

def build():
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest() else 1)
    g, buf = load_gltf()
    nodes = g["nodes"]
    skin = g["skins"][0]
    joints = skin["joints"]                 # node indices, skin order
    # drop the USD/Blender "neutral bone" artifact so the skeleton matches the
    # 94-bone stock donor exactly; remap old joint position -> new bone index
    _keep = [k for k in range(len(joints))
             if "neutral" not in nodes[joints[k]].get("name", "").lower()]
    _remap = {oldk: newk for newk, oldk in enumerate(_keep)}
    joints = [joints[k] for k in _keep]
    jset = set(joints)
    jidx = {j: k for k, j in enumerate(joints)}   # node -> bone index

    # ---- world transforms over the node tree (glb space, 3x4) ----
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    root = g["scenes"][0]["nodes"][0]
    W = {}
    order = []
    stack = [(root, None)]
    # BFS to keep parents before children
    from collections import deque
    q = deque([root])
    seen = {root}
    while q:
        i = q.popleft()
        order.append(i)
        loc = mat4_from_gltf_node(nodes[i])
        W[i] = loc if W.get(parent.get(i, -1)) is None else matmul34(W[parent[i]], loc)
        for c in nodes[i].get("children", []):
            if c not in seen:
                seen.add(c); q.append(c)
    # any joint not reached (shouldn't happen) -> identity
    for j in joints:
        if j not in W:
            W[j] = mat4_from_gltf_node(nodes[j])

    # ---- bone hierarchy (nearest joint ancestor) ----
    bone_parent = [-1] * len(joints)
    children = [[] for _ in joints]
    for j in joints:
        k = jidx[j]
        p = parent.get(j)
        while p is not None and p not in jset:
            p = parent.get(p)
        if p is not None:
            bone_parent[k] = jidx[p]
            children[jidx[p]].append(k)
    roots = [k for k in range(len(joints)) if bone_parent[k] == -1]

    # ---- vertices: concatenate primitives into external space ----
    POS, NRM, TAN, UV, BND, WHT, IDX = [], [], [], [], [], [], []
    prim_ranges = []   # (first_idx, num_indices, first_vert, num_verts, mat)
    for mi, m in enumerate(g["meshes"]):
        for p in m["primitives"]:
            at = p["attributes"]
            pos = acc_read(g, buf, at["POSITION"])
            nrm = acc_read(g, buf, at["NORMAL"])
            uv  = acc_read(g, buf, at["TEXCOORD_0"])
            jts = acc_read(g, buf, at["JOINTS_0"])
            wts = acc_read(g, buf, at["WEIGHTS_0"])
            idx = [r[0] for r in acc_read(g, buf, p["indices"])]
            # sanitize: clamp stray out-of-range indices (artifacts in the
            # Blender retarget export) to the last valid vertex so faces and
            # generated tangents stay in-bounds.
            _nv = len(pos)
            idx = [x if x < _nv else _nv - 1 for x in idx]
            # tangents: use the glb's TANGENT when present, otherwise generate
            # UV-aligned tangents (the L2 source carries none).
            tan = (acc_read(g, buf, at["TANGENT"]) if "TANGENT" in at
                   else _gen_tangents(pos, uv, nrm, idx, len(pos)))
            fv = len(POS)
            for v in range(len(pos)):
                POS.append(v_to_chr(pos[v]))
                NRM.append(v_to_chr(nrm[v]))
                t = tan[v]
                T = v_to_chr((t[0], t[1], t[2], 0))[:3]
                # normalize T (quantization drift)
                tl = math.sqrt(T[0]**2 + T[1]**2 + T[2]**2) or 1.0
                T = (T[0]/tl, T[1]/tl, T[2]/tl)
                N = v_to_chr(nrm[v])
                nl = math.sqrt(N[0]**2 + N[1]**2 + N[2]**2) or 1.0
                N = (N[0]/nl, N[1]/nl, N[2]/nl)
                w_sign = 1.0 if t[3] >= 0 else -1.0
                B = (N[1]*T[2]-N[2]*T[1], N[2]*T[0]-N[0]*T[2], N[0]*T[1]-N[1]*T[0])
                B = tuple(x*w_sign for x in B)
                TAN.append((T, w_sign, B, w_sign))
                UV.append((uv[v][0], uv[v][1]))
                b = [_remap.get(int(x), 0) for x in jts[v]]
                w = [float(x) for x in wts[v]]
                s = sum(w)
                if s > 0: w = [x/s for x in w]
                BND.append((b, w))
            for x in idx:
                IDX.append(x + fv)
            prim_ranges.append((len(IDX)-len(idx), len(idx), fv, len(pos), p.get("material", 0)))
    NV = len(POS); NI = len(IDX)

    # chr-space bounds
    xs = [v[0] for v in POS]; ys = [v[1] for v in POS]; zs = [v[2] for v in POS]
    MINB = (min(xs), min(ys), min(zs)); MAXB = (max(xs), max(ys), max(zs))

    # ---- used-bone list (for MeshSubsets trailing) ----
    used = sorted({b for (bj, bw) in BND for k, b in enumerate(bj) if bw[k] > 0.001})

    # ---- chunk payload builders ----
    # ids: SourceInfo=0 Timing=2 MtlName=4,5 CBones=21 PBones=22 Morph=24
    #      ISkinV=25 IFaces=26 E2I=27 ExpFlags=28 MSubs=29 Streams=30..35 Mesh=36 Node=37
    NAME = "baium_awake"
    payloads = {}   # cid -> bytes (SourceInfo has NO embedded header; others get one)

    # SourceInfo (no embedded header; path\0 date\0 like the reference)
    payloads[0] = (b"objects\\characters\\monster\\baium\\baium_statue\\" + NAME.encode() +
                   b".chr\0Thu Jan 01 09:00:00 1970\n\0")

    # Timing: copy reference payload verbatim
    payloads[2] = ref_payload(0xCCCC000E)[16:]   # Timing (stock donor)

    # MtlName id4 (matType 0x1 library, child->5) and id5 (matType 0x12 name)
    def mtlname(mat_type, name, phys, kids):
        p = struct.pack("<II", mat_type, 0) + fstr(name, 128) + struct.pack("<II", phys, len(kids))
        p += b"".join(struct.pack("<I", k) for k in kids)
        p += b"\0" * (424 - 16 - len(p) + 16)   # pad to reference size 424
        return p[:424 - 16]
    payloads[4] = mtlname(0x1, NAME, 0x1000, [5])
    payloads[5] = mtlname(0x12, NAME, 0xFFFFFFFF, [])

    # CompiledBones (ver 0x801): 32B zero pad + 324B records
    nb = len(joints)
    cb = b"\0" * 32
    for k in range(nb):
        j = joints[k]
        name = nodes[j].get("name", "")
        rec = bytearray()
        rec += struct.pack("<II", 0xFFFFFFFF, 0xFFFFFFFF)          # ControllerID, LimbId
        rec += b"\0" * 200                                          # PhysGeom[0]+[1] (104+104-8)
        # PhysGeom[1] tail: crc32(name) at +208, zero at +212
        rec += struct.pack("<I", zlib.crc32(name.encode()) & 0xFFFFFFFF)
        rec += struct.pack("<I", 0)
        assert len(rec) == 216, len(rec)
        rec += fstr(name, 48)
        bp = bone_parent[k]
        rec += struct.pack("<i", (bp - k) if bp >= 0 else 0)        # OffsetParent (relative; root 0)
        ch = children[k]
        rec += struct.pack("<i", len(ch))                           # NumberOfChildren
        rec += struct.pack("<i", min(ch) if ch else 0)              # OffsetChild
        Wc = b2w_to_chr(W[j])
        # Matrix3x4 row-major, translation in col 4:
        # row0: R0 R1 R2 t0 | row1: R3 R4 R5 t1 | row2: R6 R7 R8 t2
        rec += struct.pack("<3ff", Wc[0], Wc[1], Wc[2], Wc[9])
        rec += struct.pack("<3ff", Wc[3], Wc[4], Wc[5], Wc[10])
        rec += struct.pack("<3ff", Wc[6], Wc[7], Wc[8], Wc[11])
        assert len(rec) == 324, len(rec)
        cb += bytes(rec)
    payloads[21] = cb

    # CompiledPhysicalBones (ver 0x800): 32B pad + 152B records
    pb = b"\0" * 32
    for k in range(nb):
        j = joints[k]
        name = nodes[j].get("name", "")
        rec = bytearray()
        bp = bone_parent[k]
        rec += struct.pack("<III", k, (bp if bp >= 0 else 0xFFFFFFFF), len(children[k]))
        rec += struct.pack("<I", zlib.crc32(name.encode()) & 0xFFFFFFFF)
        rec += b"box" + b"\0" * 29
        if bp < 0:  # root: null sentinel box (pg=flags=0xFFFFFFFF, all-zero geometry)
            rec += struct.pack("<II", 0xFFFFFFFF, 0xFFFFFFFF)
            rec += struct.pack("<24f", *([0.0] * 24))   # min..damping(15f)+framemtx(9f)=24f=96B
        else:
            rec += struct.pack("<II", 0xA, 0)
            big = 1e10
            rec += struct.pack("<3f", -big,-big,-big) + struct.pack("<3f", big,big,big)
            rec += b"\0" * (12*3 + 36)   # springs/damping/framemtx zeros
        assert len(rec) == 152, (k, len(rec))
        pb += bytes(rec)
    payloads[22] = pb
    # PhysicalProxies (id 23): verbatim copy of the reference chunk payload
    # (embedded header is rewritten by the assembler). Present in 392/500
    # sampled monster .chr files — every absence is an _lod1/_lod2 file, so
    # main skeletal .chr files effectively always carry it. Prime suspect for
    # the client's yellow-ball placeholder (model chain soft-fails without it).
    payloads[23] = ref_payload(0xACDC0003)[16:]  # PhysicalProxies (stock donor)

    # MorphTargets: empty (count 0)
    payloads[24] = struct.pack("<I", 0)

    # CompiledIntSkinVertices (ver 0x801): 32B pad + 40B records
    isv = b"\0" * 32
    for v in range(NV):
        (x, y, z) = POS[v]
        isv += struct.pack("<3f", x, y, z)
        bj, bw = BND[v]
        isv += struct.pack("<4H", *[bj[k] if k < len(bj) else 0 for k in range(4)])
        isv += struct.pack("<4f", *[bw[k] if k < len(bw) else 0.0 for k in range(4)])
        isv += b"\xff\xff\xff\xff"
    assert len(isv) == 32 + NV*40
    payloads[25] = isv

    # CompiledIntFaces (ver 0x800): u16 x3
    ifc = struct.pack("<%dH" % NI, *IDX)
    payloads[26] = ifc

    # CompiledExt2IntMap (ver 0x800): identity external->internal
    payloads[27] = struct.pack("<%dH" % NV, *range(NV))

    # ExportFlags: copy reference payload verbatim (metadata "RCVer:1.4")
    payloads[28] = ref_payload(0xCCCC0015)[16:]  # ExportFlags (stock donor)

    # MeshSubsets (ver 0x800): flags=2, nsub, 8B zero, records, trailing used-bone list
    ms = struct.pack("<II", 2, len(prim_ranges)) + b"\0" * 8
    INF = struct.unpack("<f", struct.pack("<I", 0x7F800000))[0]
    for (fi, ni, fv, nv, mat) in prim_ranges:
        cx = sum(POS[fv+i][0] for i in range(0, nv, max(1, nv//64))) / max(1, len(range(0, nv, max(1, nv//64))))
        cy = sum(POS[fv+i][1] for i in range(0, nv, max(1, nv//64))) / max(1, len(range(0, nv, max(1, nv//64))))
        cz = sum(POS[fv+i][2] for i in range(0, nv, max(1, nv//64))) / max(1, len(range(0, nv, max(1, nv//64))))
        ms += struct.pack("<5i", fi, ni, fv, nv, mat)
        ms += struct.pack("<f", INF)
        ms += struct.pack("<3f", cx, cy, cz)
    ms += struct.pack("<I", len(used)) + struct.pack("<%dH" % len(used), *used)
    payloads[29] = ms

    # DataStreams (ver 0x800): 40B header + payload. type: 0 VERT 1 NORM 2 UV 5 IDX 6 TAN 9 BONEMAP
    def stream(stype, bpe, data):
        h = struct.pack("<II", 0, stype) + struct.pack("<I", len(data) // bpe if bpe else 0)
        h += struct.pack("<HH", bpe, 0) + b"\0" * 8
        return h + data
    # fix: header layout = flags2 u32, type u32, numElem u32, bpe u16, sc u16, reserved 8
    def stream2(stype, numelem, bpe, data):
        # payload after the 16B embedded header: flags2(4) type(4) numElem(4) bpe(2) sc(2) reserved(8) = 24B
        h = struct.pack("<III", 0, stype, numelem) + struct.pack("<HH", bpe, 0) + b"\0" * 8
        assert len(h) == 24, len(h)
        return h + data
    payloads[30] = stream2(0, NV, 12, b"".join(struct.pack("<3f", *v) for v in POS))
    payloads[31] = stream2(1, NV, 12, b"".join(struct.pack("<3f", *v) for v in NRM))
    payloads[32] = stream2(2, NV, 8, b"".join(struct.pack("<2f", *u_) for u_ in UV))
    payloads[33] = stream2(5, NI, 2, struct.pack("<%dH" % NI, *IDX))
    tan_b = bytearray()
    for (T, tw, B, bw_) in TAN:
        tan_b += struct.pack("<3h", i16s(T[0]), i16s(T[1]), i16s(T[2]))
        tan_b += struct.pack("<h", i16s(tw))
        tan_b += struct.pack("<3h", i16s(B[0]), i16s(B[1]), i16s(B[2]))
        tan_b += struct.pack("<h", i16s(bw_))
    payloads[34] = stream2(6, NV, 16, bytes(tan_b))
    bm = bytearray()
    for (bj, bw) in BND:
        for k in range(4):
            bm.append(bj[k] if k < len(bj) else 0)
        for k in range(4):
            bm.append(u8q(bw[k] if k < len(bw) else 0.0))
    payloads[35] = stream2(9, NV, 8, bytes(bm))

    # Mesh (ver 0x800): 132B fields + 128B zero tail
    me = struct.pack("<II", 0, 0)                       # Flags1, Flags2
    me += struct.pack("<II", NV, NI)                    # NumVerts, NumIdx
    me += struct.pack("<I", len(prim_ranges))           # NumVertSubsets
    ptrs = {29: "MeshSubsetsData", 30: "Vert", 31: "Norm", 32: "UV", 33: "Idx", 34: "Tan", 35: "BoneMap"}
    order_ids = [29, 0, 30, 31, 32, 0, 0, 33, 34, 0, 0, 35, 0, 0, 0, 0, 0, 0]
    # field order per ChunkMesh_800: MeshSubsetsData, VertsAnimID, VerticesData, NormalsData,
    # UVsData, ColorsData, Colors2Data, IndicesData, TangentsData, ShCoeffsData,
    # ShapeDeformationData, BoneMapData, FaceMapData, VertMatsData, QTangentsData,
    # SkinData, Dummy2Data, VertsUVsData  (18 ints) + PhysicsData[4]
    mesh_ptrs = [29, 0, 30, 31, 32, 0, 0, 33, 34, 0, 0, 35, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    assert len(mesh_ptrs) == 22
    for pid in mesh_ptrs:
        me += struct.pack("<i", pid)
    me += struct.pack("<3f", *MINB) + struct.pack("<3f", *MAXB)
    me += b"\0" * 128
    assert len(me) == 260, len(me)
    payloads[36] = me

    # Node (ver 0x823): 220B
    nd = fstr(NAME, 64)
    nd += struct.pack("<iiii", 36, -1, 0, 4)            # ObjectNodeID=Mesh, Parent=-1, NumChildren=0, MaterialID=MtlName4
    nd += struct.pack("<i", 0)                           # pad
    ident = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]
    nd += struct.pack("<16f", *ident)
    nd += struct.pack("<3f", 0, 0, 0)                    # Pos
    nd += struct.pack("<4f", 0, 0, 0, 1)                 # Rot identity
    nd += struct.pack("<3f", 1, 1, 1)                    # Scale
    nd += struct.pack("<iii", -1, -1, -1)                # ctrl ids
    nd += struct.pack("<i", 0)                           # PropertyStringLength
    assert len(nd) == 204, len(nd)
    payloads[37] = nd

    # ---- assemble file ----
    # order: id ascending; SourceInfo has NO embedded header, others DO.
    ids = [0, 2, 4, 5, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37]
    VERS = {0: 0x000, 2: 0x918, 4: 0x800, 5: 0x800, 21: 0x801, 22: 0x800, 23: 0x801, 24: 0x801,
            25: 0x801, 26: 0x800, 27: 0x800, 28: 0x001, 29: 0x800, 30: 0x800,
            31: 0x800, 32: 0x800, 33: 0x800, 34: 0x800, 35: 0x800, 36: 0x800, 37: 0x823}
    TYPES = {0: 0xCCCC0013, 2: 0xCCCC000E, 4: 0xCCCC0014, 5: 0xCCCC0014,
             21: 0xACDC0000, 22: 0xACDC0001, 23: 0xACDC0003, 24: 0xACDC0002, 25: 0xACDC0005,
             26: 0xACDC0004, 27: 0xACDC0006, 28: 0xCCCC0015, 29: 0xCCCC0017,
             30: 0xCCCC0016, 31: 0xCCCC0016, 32: 0xCCCC0016, 33: 0xCCCC0016,
             34: 0xCCCC0016, 35: 0xCCCC0016, 36: 0xCCCC0000, 37: 0xCCCC000B}
    table_off = 24
    nchunks = len(ids)
    cur = table_off + nchunks * 20
    offsets = {}
    sizes = {}
    for cid in ids:
        plen = len(payloads[cid])
        total = plen + (0 if cid == 0 else 16)
        offsets[cid] = cur
        sizes[cid] = total
        cur += total
    out = bytearray()
    out += b"CryTek\0\0"
    out += struct.pack("<I", 0xFFFF0000)          # FileType Geometry
    out += struct.pack("<I", 0x745)               # FileVersion
    out += struct.pack("<i", table_off - 4)       # ChunkTableRaw (+4 => 24)
    out += struct.pack("<I", nchunks)
    for cid in ids:
        out += struct.pack("<IIiII", TYPES[cid], VERS[cid], offsets[cid], cid, sizes[cid])
    for cid in ids:
        if cid != 0:
            out += emb(cid, TYPES[cid], VERS[cid], offsets[cid])
        out += payloads[cid]
    open(OUT, "wb").write(bytes(out))

    rep = {
        "out": OUT, "size": len(out), "nv": NV, "ni": NI,
        "tris": NI // 3, "bones": nb, "bone_roots": [nodes[joints[k]].get("name") for k in roots],
        "materials": len(prim_ranges), "used_bones": len(used),
        "bounds_chr": {"min": [round(x, 3) for x in MINB], "max": [round(x, 3) for x in MAXB]},
        "chunks": [{"id": c, "type": hex(TYPES[c]), "ver": hex(VERS[c]),
                    "off": offsets[c], "size": sizes[c]} for c in ids],
        "omitted": ["PhysicalProxies (id23, opaque, converter ignores)"],
    }
    json.dump(rep, open(REPORT, "w"), indent=1)
    print(json.dumps({k: rep[k] for k in ("out","size","nv","ni","tris","bones","materials","used_bones","bounds_chr")}, indent=1))
    print("WROTE", OUT, "report", REPORT)

if __name__ == "__main__":
    build()