#!/usr/bin/env python3
"""chr_writer_aa.py — GATE B rebuild: the baium statue on the AA skeleton.

Why: the L2-derived baium_statue.chr carries a 205-bone L2 skeleton, but every
stock ArcheAge ActorModel animation graph is a full-body biped
(monster_full_body.xml — 108-bone juggernaut convention) and the .cal sim
references those same bones. The client crashes evaluating animations against
the L2 skeleton (8000013 crashed; the v1.5.15 ActorModel test of 8000016
crashed too). The bone-compat report shows only a partial L2->AA mapping
(68 AA-only bones), so a clean per-bone weight remap is not available.

Rebuild strategy (this tool): keep the baium statue MESH (geometry + 2
materials, from the umodel glTF, chr-space via chr_writer's verified
conversion) but give it the AA JUGGERNAUT SKELETON by copying the reference
.chr's CompiledBones / CompiledPhysicalBones / PhysicalProxies chunks VERBATIM
(already chr-space, already the convention the anim graph + .cal expect), and
RIGID-BIND the skin: every vertex -> the root bone (Bip01), weight 1.0. The
anim graph and .cal then find every bone they reference (no crash) and the
statue renders rigid — which is correct for a stone statue. Proper per-bone
skinning + the L2 animation backport are the gate-B follow-up.

Output: data/baium_statue_actor.chr — a NEW name, so 8000013's
baium_statue.chr is untouched. The companion .cdf/.cal (baium_statue_actor.*)
point at it; the ActorModel chain (actor_models 8000011/8000012 ->
baium_statue_actor.cdf) already resolves.

usage: python3 chr_writer_aa.py
"""
import json, struct, math, os, sys
import chr_writer as K   # reuse helpers + the already-loaded reference .chr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.join(ROOT, "data", "baium_statue_actor.chr")
REPORT = OUT.replace(".chr", "_report.json")
NAME = "baium_statue_actor"


def parse_ref_bones():
    """(count, root_index, names) from the reference CompiledBones (id 21)."""
    payload = K.ref_payload(21)[16:]          # strip the 16B embedded header
    body = payload[32:]                       # skip the 32B zero pad
    n = len(body) // 324
    names = []
    for k in range(n):
        rec = body[k * 324:(k + 1) * 324]
        names.append(rec[216:264].split(b"\0")[0].decode("latin-1"))
    root = names.index("Bip01") if "Bip01" in names else 0
    return n, root, names


def build():
    g, buf = K.load_gltf()

    # ---- statue mesh (same extraction + chr conversion as chr_writer) ----
    POS, NRM, TAN, UV, IDX = [], [], [], [], []
    prim_ranges = []
    for m in g["meshes"]:
        for p in m["primitives"]:
            at = p["attributes"]
            pos = K.acc_read(g, buf, at["POSITION"])
            nrm = K.acc_read(g, buf, at["NORMAL"])
            tan = K.acc_read(g, buf, at["TANGENT"])
            uv = K.acc_read(g, buf, at["TEXCOORD_0"])
            idx = [r[0] for r in K.acc_read(g, buf, p["indices"])]
            fv = len(POS)
            for v in range(len(pos)):
                POS.append(K.v_to_chr(pos[v]))
                N = K.v_to_chr(nrm[v])
                nl = math.sqrt(N[0] ** 2 + N[1] ** 2 + N[2] ** 2) or 1.0
                N = (N[0] / nl, N[1] / nl, N[2] / nl)
                NRM.append(N)
                t = tan[v]
                T = K.v_to_chr((t[0], t[1], t[2], 0))[:3]
                tl = math.sqrt(T[0] ** 2 + T[1] ** 2 + T[2] ** 2) or 1.0
                T = (T[0] / tl, T[1] / tl, T[2] / tl)
                w_sign = 1.0 if t[3] >= 0 else -1.0
                B = (N[1] * T[2] - N[2] * T[1], N[2] * T[0] - N[0] * T[2],
                     N[0] * T[1] - N[1] * T[0])
                B = tuple(x * w_sign for x in B)
                TAN.append((T, w_sign, B, w_sign))
                UV.append((uv[v][0], uv[v][1]))
            for x in idx:
                IDX.append(x + fv)
            prim_ranges.append((len(IDX) - len(idx), len(idx), fv, len(pos),
                                p.get("material", 0)))
    NV = len(POS); NI = len(IDX)
    xs = [v[0] for v in POS]; ys = [v[1] for v in POS]; zs = [v[2] for v in POS]
    MINB = (min(xs), min(ys), min(zs)); MAXB = (max(xs), max(ys), max(zs))

    nb, root, names = parse_ref_bones()
    used = [root]                             # rigid bind: only root deforms

    payloads = {}
    payloads[0] = (b"objects\\characters\\monster\\baium\\baium_statue\\"
                   + NAME.encode() + b".chr\0Thu Jan 01 09:00:00 1970\n\0")
    payloads[2] = K.ref_payload(2)[16:]       # Timing (copy)

    def mtlname(mat_type, name, phys, kids):
        p = struct.pack("<II", mat_type, 0) + K.fstr(name, 128) \
            + struct.pack("<II", phys, len(kids))
        p += b"".join(struct.pack("<I", k) for k in kids)
        p += b"\0" * (424 - 16 - len(p) + 16)
        return p[:424 - 16]
    payloads[4] = mtlname(0x1, NAME, 0x1000, [5])
    payloads[5] = mtlname(0x12, NAME, 0xFFFFFFFF, [])

    # skeleton + physical bones + proxies: copy the reference AA chunks verbatim
    payloads[21] = K.ref_payload(21)[16:]
    payloads[22] = K.ref_payload(22)[16:]
    payloads[23] = K.ref_payload(23)[16:]
    payloads[24] = struct.pack("<I", 0)       # MorphTargets: empty (statue)

    # CompiledIntSkinVertices: rigid bind every vertex -> root, weight 1.0
    isv = b"\0" * 32
    for v in range(NV):
        x, y, z = POS[v]
        isv += struct.pack("<3f", x, y, z)
        isv += struct.pack("<4H", root, 0, 0, 0)
        isv += struct.pack("<4f", 1.0, 0.0, 0.0, 0.0)
        isv += b"\xff\xff\xff\xff"
    payloads[25] = isv

    payloads[26] = struct.pack("<%dH" % NI, *IDX)
    payloads[27] = struct.pack("<%dH" % NV, *range(NV))
    payloads[28] = K.ref_payload(28)[16:]     # ExportFlags (copy)

    # MeshSubsets: flags=2 + subset records + trailing used-bone list [root]
    ms = struct.pack("<II", 2, len(prim_ranges)) + b"\0" * 8
    INF = struct.unpack("<f", struct.pack("<I", 0x7F800000))[0]
    for (fi, ni, fv, nv, mat) in prim_ranges:
        rng = range(0, nv, max(1, nv // 64))
        cnt = len(rng)
        cx = sum(POS[fv + i][0] for i in rng) / cnt
        cy = sum(POS[fv + i][1] for i in rng) / cnt
        cz = sum(POS[fv + i][2] for i in rng) / cnt
        ms += struct.pack("<5i", fi, ni, fv, nv, mat)
        ms += struct.pack("<f", INF)
        ms += struct.pack("<3f", cx, cy, cz)
    ms += struct.pack("<I", len(used)) + struct.pack("<%dH" % len(used), *used)
    payloads[29] = ms

    def stream2(stype, numelem, bpe, data):
        h = struct.pack("<III", 0, stype, numelem) + struct.pack("<HH", bpe, 0) \
            + b"\0" * 8
        assert len(h) == 24
        return h + data
    payloads[30] = stream2(0, NV, 12, b"".join(struct.pack("<3f", *v) for v in POS))
    payloads[31] = stream2(1, NV, 12, b"".join(struct.pack("<3f", *v) for v in NRM))
    payloads[32] = stream2(2, NV, 8, b"".join(struct.pack("<2f", *u_) for u_ in UV))
    payloads[33] = stream2(5, NI, 2, struct.pack("<%dH" % NI, *IDX))
    tan_b = bytearray()
    for (T, tw, B, bw_) in TAN:
        tan_b += struct.pack("<3h", K.i16s(T[0]), K.i16s(T[1]), K.i16s(T[2]))
        tan_b += struct.pack("<h", K.i16s(tw))
        tan_b += struct.pack("<3h", K.i16s(B[0]), K.i16s(B[1]), K.i16s(B[2]))
        tan_b += struct.pack("<h", K.i16s(bw_))
    payloads[34] = stream2(6, NV, 16, bytes(tan_b))
    bm = bytearray()
    for v in range(NV):
        for k in range(4):
            bm.append(root if k == 0 else 0)
        for k in range(4):
            bm.append(K.u8q(1.0 if k == 0 else 0.0))
    payloads[35] = stream2(9, NV, 8, bytes(bm))

    # Mesh (ver 0x800): 132B fields + 128B zero tail
    me = struct.pack("<II", 0, 0) + struct.pack("<II", NV, NI) \
        + struct.pack("<I", len(prim_ranges))
    mesh_ptrs = [29, 0, 30, 31, 32, 0, 0, 33, 34, 0, 0, 35, 0, 0, 0, 0, 0, 0,
                 0, 0, 0, 0]
    assert len(mesh_ptrs) == 22
    for pid in mesh_ptrs:
        me += struct.pack("<i", pid)
    me += struct.pack("<3f", *MINB) + struct.pack("<3f", *MAXB) + b"\0" * 128
    assert len(me) == 260
    payloads[36] = me

    # Node (ver 0x823): 204B
    nd = K.fstr(NAME, 64)
    nd += struct.pack("<iiii", 36, -1, 0, 4)
    nd += struct.pack("<i", 0)
    nd += struct.pack("<16f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
    nd += struct.pack("<3f", 0, 0, 0)
    nd += struct.pack("<4f", 0, 0, 0, 1)
    nd += struct.pack("<3f", 1, 1, 1)
    nd += struct.pack("<iii", -1, -1, -1)
    nd += struct.pack("<i", 0)
    assert len(nd) == 204
    payloads[37] = nd

    # ---- assemble (identical scheme to chr_writer) ----
    ids = [0, 2, 4, 5, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34,
           35, 36, 37]
    VERS = {0: 0x000, 2: 0x918, 4: 0x800, 5: 0x800, 21: 0x801, 22: 0x800,
            23: 0x801, 24: 0x801, 25: 0x801, 26: 0x800, 27: 0x800, 28: 0x001,
            29: 0x800, 30: 0x800, 31: 0x800, 32: 0x800, 33: 0x800, 34: 0x800,
            35: 0x800, 36: 0x800, 37: 0x823}
    TYPES = {0: 0xCCCC0013, 2: 0xCCCC000E, 4: 0xCCCC0014, 5: 0xCCCC0014,
             21: 0xACDC0000, 22: 0xACDC0001, 23: 0xACDC0003, 24: 0xACDC0002,
             25: 0xACDC0005, 26: 0xACDC0004, 27: 0xACDC0006, 28: 0xCCCC0015,
             29: 0xCCCC0017, 30: 0xCCCC0016, 31: 0xCCCC0016, 32: 0xCCCC0016,
             33: 0xCCCC0016, 34: 0xCCCC0016, 35: 0xCCCC0016, 36: 0xCCCC0000,
             37: 0xCCCC000B}
    table_off = 24
    nchunks = len(ids)
    cur = table_off + nchunks * 20
    offsets = {}; sizes = {}
    for cid in ids:
        plen = len(payloads[cid])
        total = plen + (0 if cid == 0 else 16)
        offsets[cid] = cur; sizes[cid] = total; cur += total
    out = bytearray()
    out += b"CryTek\0\0"
    out += struct.pack("<I", 0xFFFF0000)
    out += struct.pack("<I", 0x745)
    out += struct.pack("<i", table_off - 4)
    out += struct.pack("<I", nchunks)
    for cid in ids:
        out += struct.pack("<IIiII", TYPES[cid], VERS[cid], offsets[cid], cid,
                           sizes[cid])
    for cid in ids:
        if cid != 0:
            out += K.emb(cid, TYPES[cid], VERS[cid], offsets[cid])
        out += payloads[cid]
    open(OUT, "wb").write(bytes(out))

    rep = {"out": OUT, "size": len(out), "nv": NV, "ni": NI, "tris": NI // 3,
           "skeleton_bones": nb, "root_index": root, "root_name": names[root],
           "root_b2w_identity_check": None,
           "materials": len(prim_ranges),
           "bounds_chr": {"min": [round(x, 3) for x in MINB],
                          "max": [round(x, 3) for x in MAXB]}}
    # root B2W sanity (should be ~identity for a rigid bind to render in place)
    body = K.ref_payload(21)[16:][32:]
    rec = body[root * 324:(root + 1) * 324]
    m = struct.unpack_from("<9f", rec, 276)
    rep["root_b2w"] = [round(x, 4) for x in m]
    json.dump(rep, open(REPORT, "w"), indent=1)
    print(json.dumps(rep, indent=1))
    print("WROTE", OUT)


if __name__ == "__main__":
    build()
