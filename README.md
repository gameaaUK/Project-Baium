# Project Baium — Lineage 2 → ArcheAge character reconstruction

**Status: Phase 14b** (2026-12-13). The **STATIC stone is CONFIRMED WORKING**: NPC 8000014 (PrefabModel — no actor_models, no animation graph) renders in the real client with NO CRASH ("YES FINALLY i see it and NO CRASH", 2026-12-13 ~15:4x UTC). Full record + get-it-working guide: `docs/13`. **v1.5.6 adds the coloured static twin: NPC 8000015 'BaiumAwakenedStatic'** — the awakened L2 skin (the `_sp` textures' RGB — proven via umodel shader-props: the boss shaders use `baium_t00_sp` as Diffuse + SpecularityMask, alpha = mask, no separate `_t00` diffuse exists) on the same validated geometry, own material + own PrefabModel chain. **CONFIRMED WORKING in-client (v1.5.9, 2026-12-13):** the grey stone (8000014) and the brown/bronze awakened static (8000015) both render beside each other, no crash ("I LOVE YOU IT WORKED"). The decisive chain was v1.5.7→v1.5.9: the Node-chunk structure fix (ChunkNode_823's name is a FIXED 64-byte field — a length-changing rename shifted the transform and made the NPC invisible), the short material name (`baium_awake`, 11 chars — the 21-char name failed the client's material lookup), and the manifest md5 ordering fix. The animated `.chr` (8000013 'BaiumAwakened') crashed even with the v1.5.5 MeshSubsets fix and is PARKED per the user (deeper fault: .cdf/anim/skeleton layer). Patcher v1.5.9 carries all assets + tooling. **Next: NPC 8000016 — an interactive stone that awakens into a level-60 epic boss (3-star) with an HP bar** (design + evidence + open questions: `docs/14`).

This repo is the complete, tutorial-style record of reconstructing the original **dormant stone Baium** (Lineage 2 NPC 29025) from UE2.5 Lineage 2 `.ukx` packages and installing it into the **ArcheAge 1.2 (CryEngine)** client as a testable character.

Written **AI-to-AI**: every step carries the exact command, the expected output, and the pitfall that cost us time. If you are an agent resuming this work, read `docs/00` then jump by the navigation table below. Do not re-derive what a doc marks **SOLID** — those claims are backed by tool output recorded in `artifacts/`.

## Repo map

```
docs/            the tutorial, phases 00–13 (12 = fresh-install runbook; 13 = static-stone get-it-working; 10 = diagnosis playbook)
tools/           every script used in the pipeline, verbatim copies (see each doc for usage)
patcher/         the double-click auto-patcher + restore (BaiumPatcher.cmd / BaiumRestore.cmd, assets, self-update)
data/            baium_statue.glb (chr_writer input) + umodel_export/ gltf+bin (baium, baium_npc, manadragora)
artifacts/       validation reports (JSON/MD), canonical_baium_rows.sql (fresh-server canonical rows), BINARY_MD5_MANIFEST.txt
```

Big binaries (BLEND, umodel logs, ~20 MB) are NOT shipped — regenerate per the docs; `data/` + `patcher/assets/` carry everything needed to install and re-derive without the L2 files. **Client-side deployment = double-click `patcher/BaiumPatcher.cmd`**; undo = `patcher/BaiumRestore.cmd`; fresh-machine guide = `docs/12`.

## Navigation

| Doc | Covers | Read it when |
|---|---|---|
| `00-project-overview.md` | Goal, milestones, phase timeline, acceptance criteria, standing rules | First, always |
| `01-environment-and-tools.md` | Hosts, tool versions, no-sudo build patterns, directory layout | Setting up a new machine |
| `02-l2-packages-and-xor.md` | Where L2 assets live, the `.ukx/.usx/.utx` XOR crack, texture extraction | Touching raw L2 packages |
| `03-ue25-mesh-format.md` | UE2.5/Lineage2 mesh structs, serialization order, `RestoreLineageMesh()`, the geometric-scoring trap | Parsing mesh bytes yourself |
| `04-ueviewer-build-linux.md` | Building UE Viewer (gildor2) from source on a no-sudo Linux box | umodel is missing/broken |
| `05-export-and-validation.md` | Export commands, glTF decode, differential validation (statue ≡ awakened) | Verifying extracted geometry |
| `06-blender-pipeline.md` | Phase 11: Blender validation, material restore, previews, render pitfalls | Producing/inspecting previews |
| `07-cryengine-research.md` | Phase 12: `.chr` ground-truth anatomy, converter/reimporter survey, bone-link discovery | Writing/repairing a `.chr` |
| `08-chr-writer.md` | `chr_writer.py` in depth: records, matrices, coordinate transform, PhysicalProxies | Rebuilding `baium_statue.chr` |
| `09-client-integration.md` | Phase 13: game_pak tooling, install/restore, DB migration, spawn swap, GM commands | Deploying to client/server |
| `10-diagnosis-playbook.md` | Failure classes A–F; the yellow-ball and crash-when-inside case studies | Something renders wrong |
| `11-status-and-next-steps.md` | PASS/FAIL/NOT TESTED table, open items, stage 2 plan, rollbacks | Resuming work |
| `12-fresh-install-runbook.md` | New machine / fresh server / fresh client install; shipped-vs-missing matrix; verification checklist | First thing on any NEW machine |
| `13-static-stone-prefabmodel.md` | The CONFIRMED-WORKING static stone: NPC 8000014 PrefabModel chain, assets + md5 pins, install (run the patcher TWICE), the MeshSubsets crash root cause + fix, AI/pacing fix, rollback map, troubleshooting | Getting/verifying the stone; planning the awakened boss |

## Standing rules (do not break)

1. **NPC 8000012 + boss AI + spawn config**: untouched until the standalone character renders correctly in-client. The test NPC is **8000013**.
2. **Preserve all artifacts**: every probe, dump, backup, and script stays. Nothing gets overwritten; new findings go to new files.
3. **No visual judgments before structural proof.** A matching bounding box or vertex count proves nothing (see the trap in `03`).
4. **Reusable tooling over per-mesh scripts.** Fix `ukx-skeletal-inspector` / `chr_writer.py` / `pak_add.py`, don't fork them per asset.
5. **Report every test PASS / FAIL / NOT TESTED.** Never claim client compatibility without the actual Windows client.
6. **Pipeline A (CryEngine-side work) is a separate track** — do not let Baium changes leak into it.

## Key numbers (quick reference)

| Thing | Value |
|---|---|
| Geometry | 4309 verts, 20028 indices, 6676 tris, 2 primitives (4238 + 2438 faces) |
| Skeleton | 205 bones, Bip01 hierarchy, socket `e_bone` on head |
| Statue ≡ awakened geometry | byte-identical export bins, md5 `7f3bd0c1258a56fa4c9b36294acc99ab` |
| `baium_statue.chr` (current, w/ PhysicalProxies) | 603,511 B, md5 `ac5dd7a9ae71608628ceab8d4cb38a5c`, 21 chunks |
| Stone textures | `baium_npc_t00` / `baium_npc_t01` (DXT1 1024², RGB ≈ (60,58,51)) — `_sp` masks are NOT diffuse |
| Awakened boss | 8000013 `BaiumAwakened` → model 8000010 → `baium_statue.cdf`, scale 2.0 (v1.5.5: renamed from `BaiumStatueTest`; the static stone is npc 8000014 — `13`) |
| Live NPC | 8000012 `Baium` (model 586 juggernaut placeholder, scale 2.0) — boss AI intact |
| game_pak | WIBO format, 218,068 entries at rest; +8 entries = +4,810,752 B (fileCount → 218,076) |
