# 08 — `chr_writer.py`: GLB → CryEngine `.chr` (the core artifact)

`tools/chr_writer.py` (~530 lines) reads the validated GLB (`06`) and emits `baium_statue.chr` in CryTek v`0x745` format, chunk-for-chunk mirrored on the juggernaut reference (`07`). Current output: **603,511 B, 21 chunks, md5 `ac5dd7a9ae71608628ceab8d4cb38a5c`** (with PhysicalProxies — the Phase-13b fix).

## Coordinate transform (memorize)

```
chr(Z-up) = (x, −z, y)   of   glb(Y-up)
bone B2W:  chr = Sᵀ · W_glb · S        (S = axis-swap matrix)
```

Verified against the reference's bone0 translation `(0, −0.0282, 0.9002)` — round-trips exactly through `v_to_chr`.

## Record layouts

| Record | Size | Key fields |
|---|---|---|
| Compiled bone | 324 B | `crc32(name)` at **+208**; B2W matrix as **flat 12 floats** = `[R(9) row-major | t(3)]`; ParentOffset relative-parent; 32 B pad after the embedded chunk header |
| Physical bone | 152 B | ControllerID must be a **member of the render-bone CRC set** (not index-matched — `07`) |
| IntSkinVertex | 40 B | pos(12) + 4×u16 bones + 4×f32 weights + RGBA4; **weight sums == 1 for every vertex** (audited 4309/4309) |
| IntFaces | u16 tris | 20028 indices → 6676 tris |
| DataStreams | — | VERTICES/NORMALS 12 B, UVS 8 B, INDICES u16, TANGENTS 16 B (T+B+signs i16), BONEMAP 8 B |

## The IBM matrix bug (the expensive lesson)

Inverse-bind matrices initially came out with **max |elem| = 1,012,795**. Root cause: nested-vs-flat matrix helper mismatch (one helper returned column-major nested lists, the consumer expected flat row-major). Fix: uniform **flat 12-float row-major `[R(9)|t(3)]`** layout everywhere + correct 324-byte bone record packing. After the fix: **IBM max |elem| = 1.0000**, row magnitudes 1.0, B2W orthogonality error < 1e-6 (audited 205/205 orthogonal).

Rule: one matrix representation, defined once, asserted at every consumer.

## Chunk assembly rules

- Chunks in ascending id order: `[0, 2, 4, 5, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30…35, 36, 37]`.
- **SourceInfo (id 0) has NO embedded header**; every other chunk gets a 16 B embedded header `(type, ver, offset, id)` written by the assembler — offsets/ids rewritten automatically.
- Ver dict: most `0x800`, Timing `0x918`, SourceInfo `0x000`, MeshSubsets `0x001`, tail `0x823`, PhysicalProxies/MorphTargets/IntSkinVertices `0x801`.
- MeshSubsets: 2 subset records (FirstIndex 0 / 12714, MatID 0 / 1) + trailing u16 list (used-bone list, mirroring the reference's convention).
- Ext2IntMap: identity map (no dedup — our IntSkinVertices count == external vertex count, 4309).
- Mesh bounds must equal actual vertex bounds (audited: `[-0.913,-0.411,-0.609]..[0.913,2.669,3.472]`).

## PhysicalProxies (id 23) — the Phase-13b fix

The client rendered a **yellow ball** (model-chain soft-fail) with the original 20-chunk `.chr`. A scan of 500 monster `.chr` files in the real game_pak showed `0xACDC0003` present in **392** — every absence an `_lod1/_lod2` file. Main skeletal `.chr` files effectively always carry it. Fix: include the reference chunk **verbatim** (`payloads[23] = ref_payload(23)[16:]` — embedded header rewritten by the assembler). Caveat: the chunk's internal counts reference the *juggernaut's* geometry, so this is a format-compatibility shim, not semantically exact data — if the client ever misbehaves with physics on this character, this is the first place to look.

## Validation chain (all three, every rebuild)

1. **Self-audit** — `tools/audit_phase13.py`-style checks: 21 chunks in bounds, embedded headers agree, bone CRCs 205/205 valid, hierarchy single-root + 152/152 children linked, weights sum 1, bounds match. Current: **23 PASS / 0 WARN / 0 FAIL** (`artifacts/PHASE13_AUDIT.*`).
2. **Independent oracle** — round-trip the written `.chr` through Cryengine-Converter → GLB → compare against source umodel geometry: **0 mismatches over 20,028 indices**. (Converter's "unique joint nodes: 1" + ~204 self-reference warnings are its glTF node-collapse quirk — the reference shows them too. Ignore.)
3. **Blender render** — `tools/render_chr_validation.py`: re-import via converter round-trip → Z-up upright, dims [1.9, 2.0, 3.67], stone textures visible. Only known FAIL: the Icosphere artifact (6756 vs 6676 tris — importer, not file; `06` pitfall 1).

## Rebuild procedure

```bash
cd lineage/baium/chr_test
/home/archeage/miniconda3/bin/python chr_writer.py     # → baium_statue.chr + chr_writer_report.json
# then: copy to statue/test_package/.../baium_statue/ and statue/windows_install/objects/.../baium_statue/
# then: audit + pak cycle (09)
```

Never edit the `.chr` by hand. Never regenerate without re-running all three validation legs — the writer has silently regressed matrices before (the IBM bug) and only the oracle caught it.
