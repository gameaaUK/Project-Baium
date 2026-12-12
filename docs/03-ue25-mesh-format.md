# 03 — UE2.5 / Lineage 2 mesh format (reference knowledge)

All of this was decoded from the UE Viewer source (gildor2/UEViewer, `gildor2` game code) and is **SOLID** — backed by the C++ implementation, not guesswork. Copies of the relevant sources live in `lineage/tools/ukx-skeletal-inspector/ue2-reference/` (`UnMesh2.h/.cpp`, `SkeletalMesh.h/.cpp`, `MeshCommon.h`).

## Struct table (sizes pinned)

| Struct | Layout | Size |
|---|---|---|
| `FMeshFace` | `u16 iWedge[3]; u16 MaterialIndex` | 8 B — **faces hold WEDGE indices, not point indices** |
| `FMeshWedge` | `u16 iVertex; FMeshUVFloat TexUV` (+2 B align pad) | 12 B |
| `FLineageWedge` | `FVector Point; FVector Normal(len=512); FMeshUVFloat Tex; byte Bones[4]; float Weights[4]` | 52 B |
| `FSkinPoint` | `FVector Point; FMeshNorm Normal` | 16 B |
| `FMeshNorm` | packed DWORD: 10-bit X/Y/Z, `(v-512)/512`, top 2 bits clear (< 2³⁰) | 4 B |
| `FAnimMeshVertex` | `Pos; Norm; Tex` | 32 B |

## Serialization order (FStaticLODModel)

```
SkinningData → SkinPoints → NumSoftWedges → SoftSections → RigidSections
→ SoftIndices → RigidIndices → VertexStream → VertInfluences → Wedges → Faces → Points
→ [Lineage2: UseNewWedges + LineageWedges + RestoreLineageMesh()]
```

`RestoreLineageMesh()` (the critical Lineage 2 branch):
- faces are built from SoftIndices/RigidIndices (which carry **wedge** indices),
- each `LineageWedge.Point` is deduped into `Points` via `FindItem`,
- `Wedge[i].iVertex = PointIndex`.

**Consequence:** face-ordered positions live in `LineageWedge.Point` (stride 52) or `VertexStream.Verts.Pos` (stride 32) — NOT in the stride-12 deduped `Points` array. The deduped Points array is smaller than the triangle index count (4309 verts vs 20028 indices here) because faces index wedges.

## Compact integer format (UE2 varint)

Signed varint: `b0 & 0x80` = negative flag, `b0 & 0x3F` = low 6 bits, `b0 & 0x40` = more-bytes follow (7-bit chunks). Confirmed against real serialized data.

## Mesh header (measured)

- 28-byte package header (XOR, see `02`).
- Mesh body: tag (u32, `0x08`) at start; bounding box 6×f32; **V−1 as u16 at 0x2E** (baium = 3473, manadragora = 543); scale 3×f32 at 0x38.
- Header V−1 is the deduped point count — useful as a sanity anchor, nothing more.

## The trap (read before writing any scanner)

The early strategy was *geometric scoring*: scan the de-XORed bytes for stride-12/16/24/32/52 float arrays whose bounding box "fits" the header bbox, score candidates by fit ratio. It produced confident wrong answers:

1. **baium "faces@0x5E" is not a face stream.** `find_face_region` returns `run_u16=13372` (≠ 2228×3 = 6684); the bytes there (`40 01 D0 04 D1 04 99 0C AE 09…` = u16 320, 1232, 1233, 3225, 2470, 3436…) run far past 0x5E as one long small-u16 region — an index/wedge structure. The old "2228 faces" was a parser stopping early; the F count itself was unverified.
2. **manadragora control invalidated**: `points@0x1D061` is u16 index data, not f32 positions — the famous "ratio 4.3" was reading denormalized garbage. `faces@0xA7D0` unverified. A clean sequential u16 ramp actually begins at 0x5E12.
3. **r3sym@0xBD851** is a clean 3474-point stride-12 array — but it is the **deduped Points**, not face-ordered geometry. Its bbox matched the header only under anisotropic scale (X→1.55, Y/Z→2.0) — coincidence, not proof.
4. Stride scanners (12/16/24/32/52), aniso/uniform bbox transforms, axis permutations: **none** beat the baseline noise for baium. Anisotropic bbox-fit improved 19.20 → 18.11 only.
5. Count-prefix search (u32/u16/compact-int) in the pre-index region found only V−1@0x2E for both meshes → **arrays are not plainly count-prefixed there**; TLazyArray/lazy framing was the real missing structure.

**Lesson (the rule that fixed the project):** when a format has a reference implementation, port/reproduce the reference — do not scan bytes heuristically. Different vertex representations (deduped Points vs wedges vs VertexStream) are NOT interchangeable, and a geometric fit cannot tell them apart.

## What to use instead

- **umodel** (source-built, `04`) for extraction — it implements the Lineage2 branches natively.
- `ukx-skeletal-inspector` (Python) for byte-offset cross-checks and package-level audits.
- The UE Viewer sources in `ue2-reference/` as the structural reference for any field you need to understand.
