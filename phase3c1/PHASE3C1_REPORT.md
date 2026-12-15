# PROJECT BAIUM — PHASE 3C.1 — AWAKENED TEXTURE CORRECTION
Date: 2026-12-15 · Status: COMPLETE — awaiting visual approval (STOP gate)

## 0. Summary

The awakened Baium's side/rear warm-grey appearance is caused by NEUTRAL GREY
REGIONS inherited from the L2 `_sp` source atlases, which the opaque-diffuse
construction (Phase 15b) exposed, and which real UV islands sample. Both
diffuse textures were corrected at DXT-block granularity with a
luminance-preserving mapping onto each texture's own brown/bronze palette.
Geometry, UVs, skeleton, skin weights, material slot mapping, spec masks and
the normal map are byte-identical (md5-proven). All four render views are now
warm-dominant.

Deliverables (all under `/home/archeage/AAemu/lineage/baium/awakened_boss/phase3c1/`):
- Corrected textures (isolated copies, original filenames):
  - `baium_awake_t00_df.dds` (1,398,232 B, md5 58a4973b17190588bc1d3bf7bdb9d673)
  - `baium_awake_t01_df.dds` (1,398,232 B, md5 938723d20a63d2971b5e429a8b22dc1c)
  - sources: `baium_awake_t00_df.png`, `baium_awake_t01_df.png`
- Four renders (after): `render_front.png`, `render_side.png`, `render_rear.png`,
  `render_threequarter.png`
- Before/after comparisons: `compare_textures.png`, `compare_renders.png`,
  `compare_band_zoom_t00.png`; change masks: `mask_overlay_t00.png`,
  `mask_overlay_t01.png`; UV map: `uvlayout_grey_islands.png`
- Reproducibility: `scripts/` (analysis, correction, render, stats, comparison)

## 1. STEP 1 — INVESTIGATION

### 1.1 Originals read
- `baium_awake.mtl` (md5 84bf7a88a02d613f628675d52083d187): HumanSkin shader,
  SubMtl1 -> t00_df + t00_spec + ddn (+SubSurface reuses t00_df); SubMtl2 ->
  t01_df + t01_spec + ddn. Both share `baium_awake_ddn.dds`.
- `baium_awake_t00_df.dds` / `t01_df.dds`: DXT5 1024², 9 mips, 1,398,232 B,
  alpha 255 everywhere. t00 mean RGB (79.5,64.2,55.7) chroma 24.3; t01 mean
  (41.1,34.6,30.2) chroma 11.3.
- `baium_awake_t00_spec.dds` / `t01_spec.dds`: pure grayscale masks (mean
  chroma 0.0; t00 mean RGB 23.8, t01 10.6) — grey BY DESIGN (specularity
  masks). No separate problem -> untouched per brief.
- `baium_awake_ddn.dds`: flat normal (128,128,255), chroma 127 — untouched.

### 1.2 The grey edge band — located and source-identified
- t00_df right edge band x[936..1023] (u >= 0.914), FULL HEIGHT: mean
  (145.7,141.1,139.2), chroma p50=4 — bright neutral grey.
- SOURCE PROOF: the L2 original `baium_t00_sp.png` carries the IDENTICAL band
  (mean (144.5,140.2,138.3)). The band is the L2 `_sp` atlas backing/border
  region; Phase 15b made the `_sp` RGB opaque for the awakened diffuse, which
  exposed it. (The `_sp` is 98.9% low-alpha mask; its high-alpha RGB is
  near-white (230,230,231).) The band was NOT introduced by our pipeline.
- Additional grey regions in t00_df: top-left quadrant patches (mean
  (112.4,107.1,103.3)), row bands y[43..238] / y[268..386], centre column
  bands x[589..606] / x[644..660].
- t01_df: no single band — UNIFORMLY desaturated (85.8% of pixels chroma<24).

### 1.3 UV coordinates of both mesh subsets (baium_retarget.glb, Y-up)
- Primitive 0 `baium_statue_t00`: 2643 verts / 12714 indices (= MeshSubsets
  MatID0 FirstIndex0 NumVert2643). Primitive 1 `baium_statue_t01`: 1678 verts
  / 7314 indices (= MatID1 FirstIndex12714 NumVert1678). Totals 4321 verts /
  20028 indices — matches the .chr.
- V-convention resolved NOFLIP (glTF top-left origin = PIL row order): the
  combined front/rear warm ordering of the two materials matches the observed
  Phase 3C renders (front brown, rear grey) only under NOFLIP.
- Grey-sampling islands (connected components, >=40% grey triangles):
  - t00: SEVEN components x 92 tris, 85–89% grey, ALL sampling u[0.928..0.998]
    v[0.001..0.996] — the right edge band. Centroids form a radial ring at the
    statue's lower body (y 0.8–1.5 of a -2.9..5.9 range): the base/lower ring
    segments. FOUR components x 40 tris, 68% grey, sampling the centre band
    u[0.513..0.674] v[0.129..0.465] at head/shoulder height (y 4.9–5.4).
    Plus the large 694-tri upper component carrying 180 grey tris (26%)
    sampling the top-left quadrant patches u[0.011..0.393] v[0.001..0.524].
  - t01: TWO components x 245 tris at 45% grey sampling u[0.444..0.998]
    v[0.562..0.998] (lower front/rear structures), plus smaller clusters.
- Per-view grey fraction of visible triangles (t00 / t01):
  front 21%/25% · side 25%/26% · REAR 29–31%/27% · 3Q 22%/26%.

### 1.4 Scope answer
BOTH materials are affected:
- t00 — the identified grey edge band (concentrated; worst on rear-facing
  surface) + top-left patches (upper components) + centre band (head/shoulder
  components).
- t01 — uniform desaturation (no band); contributes the dark warm-grey cast
  over side/rear together with t00's bands.
The side/rear "warm grey" = t00 band sampling + t01 desaturation combined.
Spec/normal maps: no separate problem (design greys / flat).

## 2. STEP 2 — CORRECTION

Method — targeted, block-granular, luminance-preserving:
- Mask: a 4x4 DXT block with >=4 core-neutral pixels (lum >= 40 AND
  r-b < 15 — the valley between the grey cluster and warm cluster in the
  r-b histogram; t00 dip at r-b 10–14 = 1.8%) is corrected WHOLE; every pixel
  mapped onto the texture's own warm palette preserving per-pixel luminance:
  target = palette * (pixel_lum / palette_lum), alpha preserved.
- Palettes measured from each texture's own warm pixels (chroma>=40, r>b,
  r>60): t00 (136.3, 99.8, 84.1) PL 108.9; t01 (127.9, 96.1, 77.3) PL 103.5.
  Block granularity avoids mixed-block DXT endpoint drift (fringe).
- Blocks below threshold stay byte-identical — proven: re-encoding the
  ORIGINAL png reproduces the shipped DDS md5-exactly (ac2d07aa... round trip),
  and the corrected DDS shows 0 drifted pixels in unmasked blocks.

Result:
- t00: 9,263/65,536 blocks (14.1%), 148,208 px (14.13%). Sampled neutral px
  13.06% -> 0.10%. Right band mean -> (173.7,130.4,109.5) warm bronze.
- t01: 10,683/65,536 blocks (16.3%), 170,928 px (16.30%). Sampled neutral px
  10.90% -> 0.77%. Right band mean -> (41.7,32.2,26.1) warm dark.
- Preserved: 1024², DXT5 fourcc, 9 mips, 1,398,232 B, CExtCEnd trailer,
  128-byte header, alpha 255, per-pixel luminance (all texture detail),
  UV alignment (texture-space-only edits). Not blind: warm pixels, dark
  shadow pixels (<40 lum), spec masks, ddn all untouched.

## 3. STEP 3 — VALIDATION

Vision encoder still down on the serving instance (400 "started without the
vision encoder"; /v1/models input_modalities ["text"]) — statistical
background-subtracted validation, same method as Phase 3C. Render script,
lighting, cameras, resolution identical to Phase 3C (only the baseColor images
changed), so before/after differs by texture alone.

| view        | warm% before -> after | mean r-b before -> after | mean RGB before -> after       |
|-------------|----------------------|--------------------------|--------------------------------|
| front       | 44.6% -> 56.4%       | 15.6 -> 20.4             | (73,62,58) -> (76,61,55)       |
| side        | 23.1% -> 79.4%       |  7.5 -> 31.9             | (114,109,107) -> (125,103,93)  |
| rear        | 18.2% -> 83.7%       |  5.1 -> 32.0             | (124,120,119) -> (135,113,103) |
| threequarter| 36.6% -> 64.9%       | 12.7 -> 25.1             | (85,76,72) -> (91,73,66)       |

(warm criterion: content pixel with r-b >= 15 and r >= g; content = bg
distance > 40, sampled every 2nd px.)

- All four views: warm-dominant, positive mean r-b, neutral->bronze shift.
- Content bounding boxes IDENTICAL before/after per view — silhouette and
  framing unchanged (geometry/skin untouched).
- Side/rear rose ABOVE front (79–84% vs 56%): the front view retains dark
  shadow + dark t01 lower-body regions (by design, lum<40 untouched); the
  corrected bands are bright bronze. Consistency across views = hue family;
  brightness variation = shading/material distribution, not grey.
- Visual approval: renders at phase3c1/render_*.png (+ compare_renders.png) —
  USER EYEBALL GATE (vision encoder down host-side).

## 4. STEP 4 — INTEGRITY

Byte-identical (md5 verified AFTER all work):
- CHR `donor/baium_awake.chr`: 4e0541fa1bc92e9d541a58ec65f7ef25 (unchanged,
  matches Phase 3A record) — covers vertex/index counts, UV stream, bone
  hierarchy, skin weights, MeshSubsets MatID mapping.
- GLB `donor/baium_retarget.glb`: a6bbec8b59e04d2520d4f21aa9911752 — covers
  UV coordinates (TEXCOORD_0), positions, normals, JOINTS/WEIGHTS.
- MTL `awakened_boss/baium_awake.mtl`: 84bf7a88a02d613f628675d52083d187 —
  material slot mapping unchanged (SubMtl1=t00, SubMtl2=t01). Corrected DDS
  copies keep the SAME filenames, so a later swap-in needs no .mtl change.
- Stonegolem originals (donor/stonegolem.chr 31f6036f..., .glb
  3a031df2...), awakened_static source PNGs, awakened_boss original DDS set,
  patcher/assets copies, server DB, game_pak, NPCs 8000014–8000018: untouched.

Counts (from unchanged files):
- Vertices 4321 (2643 t00 + 1678 t01); indices 20028 (12714 + 7314).
- Validator re-run 2026-12-15: VERDICT PASS — 94 render + 94 physical bones,
  crc32 linkage 94/94, PhysicalProxies from donor, IntSkinVertices audit:
  4321 verts, 0 NaN, 0 unweighted, 0 bone-refs >= 94, all weights normalized.
  (Known warning-level converter-glb artifact: 4 oob bone refs from
  vertex-split; the .chr's own IntSkinVertices is authoritative.)
- Corrected DDS structural verify: 1,398,232 B, header/trailer identical to
  template, dwMipMapCount 9, fourcc DXT5, alpha 255, 0 drifted pixels outside
  corrected blocks.

## 5. STOP GATE — pending user approval

NOT done (per brief): no ActorModel registration, no DB change, no game_pak
change, no patcher-asset swap, no version bump. After visual approval the
follow-up is: copy the two corrected DDS over the patcher/assets copies
(same filenames), regenerate MANIFEST, bump patcher version, client test.