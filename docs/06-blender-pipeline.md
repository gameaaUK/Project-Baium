# 06 — Phase 11: Blender pipeline (validation, materials, previews)

Goal of this phase: prove the exported glTF is a complete, correctly-materialized character in Blender, and produce inspection artifacts (GLB, BLEND, previews) — before any CryEngine work.

## Scripts

- `tools/statue_blender.py` — the reproducible pipeline: import glTF → structural checks → restore stone materials → export `baium_statue.glb` + `baium_statue.blend` → write `baium_statue_validation.json` → render previews.
- `tools/uv_layout_render.py` — PIL-based UV layout renderer (see pitfall 2).

Run: `/home/archeage/blender/blender -b -P statue_blender.py` (Blender 4.4.3).

## What gets validated (27/27 PASS at time of writing)

1. Import the original GLTF (never modify extracted files in place).
2. Mesh count and primitive count (1 mesh, 2 primitives: 4238 + 2438 faces).
3. Vertex/triangle counts (4309 verts source; 6676 tris).
4. All UV channels present and in range.
5. Material slots (2).
6. Skeleton + bone count (205, Bip01 hierarchy intact).
7. Skin weights (all vertices weighted, sums = 1).
8. Bounding box + orientation.
9. Missing textures / invalid references.

## The Icosphere artifact (do not panic)

Blender's glTF importer can add an **Icosphere** node/artifact: the imported scene shows 6756 tris vs the source's 6676. This is an *importer* artifact, not file content — positions match within 1.4e-6 and the triangle count of the real mesh is identical. The +11 verts elsewhere are attribute-seam splits. **Judge the GLB file, not the importer's scene graph.** (The same artifact appears in `render_chr_validation.py` output — documented there too.)

## Stone material restoration

The NPC glTF ships `dummy_material_0/1` (see `05`). The pipeline rebinds them to the actual extracted stone textures `baium_npc_t00` / `baium_npc_t01` (DXT1 1024², dark grey RGB ≈ (60,58,51)), preserving DXT source images and creating compatible Blender materials. Do not colourize the stone; do not use `_sp` masks as diffuse.

## Previews produced

`baium_statue_front/back/left/right.png`, `baium_statue_wireframe.png`, `baium_statue_uv.png`, `baium_statue_skeleton.png`, plus `baium_statue.glb`, `baium_statue.blend`, `baium_statue_validation.json`. Renders were verified via PIL pixel statistics (statue in dark-grey stone tones RGB 50–120 on 197-grey background → geometry + textures functioning).

## Pitfalls (all cost real time — read before re-running)

1. **Background-mode Blender renders armatures blank.** Workbench skips armature objects in `-b` renders. Workaround shipped in the scripts: build an edge-mesh ("SkelViz") from bone connections + a Wireframe modifier, plus small icosphere copies at bone heads ("SkelMarks"). The `.glb` itself always contains the real armature.
2. **`uv.export_layout` renders blank too.** Workaround: dump UV data to JSON and rasterize with PIL (`uv_layout_render.py`), including grid + 4% margin.
3. **`vision_analyze` on renders can 400** (`invalid_request_err…`). For automated QA prefer PIL pixel statistics over vision calls; use vision only as a human-facing check.
4. **Reopen-validate everything.** The phase rule: do not stop after generating files — re-import the GLB/BLEND and re-run the checks. A file that writes but doesn't reopen is a FAIL.
5. Original extracted files are read-only inputs; all modifications happen on copies inside the Blender session.

## Output contract

`baium_statue_validation.json` must contain the check list with PASS/FAIL per item and the final counts. This file (shipped in `artifacts/`) is the evidence base for Phase 12 — if a downstream phase regresses, diff against it.
