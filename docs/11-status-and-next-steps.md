# 11 — Status, acceptance scoreboard, and next steps

Snapshot: **2026-12-12, end of Phase 13b.**

## Acceptance scoreboard (Phase 13 criteria)

| Criterion | Status | Evidence |
|---|---|---|
| Geometry reconstructed from actual serialized relationships (umodel `RestoreLineageMesh()`, not heuristics) | **PASS** | `05` exports; byte-identical statue/awakened bins md5 `7f3bd0c1…`; `03` trap closed |
| All face references valid | **PASS** | audit: subsets cover all 20028 indices; converter round-trip 0 mismatches |
| Correct wedge→point mapping | **PASS** | umodel native; independent round-trip vs source geometry |
| Correct material sections (2 subsets, MatIDs 0/1 → SubMtl1/2) | **PASS** | audit; `.mtl` mirrors reference convention |
| Valid UV coordinates | **PASS** | Phase-11 checks (27/27); UV layout render |
| Plausible normals | **PASS** | audit + Blender renders (stone shading correct) |
| Correct skeleton associations (205 bones, CRC-linked) | **PASS** | audit 205/205 CRC valid, hierarchy single-root, weights sum 1 |
| No unexplained vertex loss | **PASS** | 4309/4309 verts, 6676/6676 tris through the whole chain |
| PhysicalProxies + reference file set present | **PASS** | 21-chunk `.chr` md5 `ac5dd7a9…`; audit 23 PASS / 0 FAIL |
| Pak install reversible + verified | **PASS** | add 8 → VERIFY_OK → restore byte-identical (md5 `7f77c6a8…`) |
| DB migration both sides, idempotent, reversible | **PASS** | server applied (+backup); client applied by user; script idempotent |
| Test NPC spawns server-side | **PASS** | `npc_missing_templates: 0`; user sees it in-world |
| **Renders as stone Baium in the actual client** | **NOT TESTED** | awaiting: restore→install→client restart→`/spawn npc 8000013` |
| Awakened asset (stage 2) | NOT TESTED | not started |
| Animations (wait-only for statue) | NOT TESTED | `.cal` currently points at juggernaut's anim assets (test shim) |

## Immediate next action (one round-trip, one question)

**On any NEW machine, start with `12-fresh-install-runbook.md`** — it supersedes the manual steps below for fresh installs (client = double-click patcher; fresh server = migrate + `artifacts/canonical_baium_rows.sql`; re-derivation uses the shipped `data/baium_statue.glb`).

1. Client machine: `restore_baium_statue.cmd` → `install_baium_statue.cmd` → expect `VERIFY_OK` + `INSTALL OK`, `.chr` md5 `ac5dd7a9…`.
2. Restart client.
3. `/spawn npc 8000013` (or walk to X 9615 Y 10358).
4. Control: `/spawn npc 8000012`.

Interpretation:
- Statue renders → **DONE for stage 1 visuals**; proceed to animations + stage-2 planning; then (only after that) consider live-NPC integration per `00` rules.
- Control renders, statue balls → fault isolated to our assets; next suspects in order: `.cdf` specifics (empty `AttachmentList`), client cache (F), then Event Viewer/log evidence.
- Neither renders → client pipeline/DB issue (A/F): re-check client DB rows with the one-liner in `09`, verify the client is reading this `game_pak`, collect Event Viewer faulting module + exception code.

## Stage 2 plan (after the statue renders)

1. **Animations for the statue**: replace the juggernaut-anim `.cal` shim with a dedicated `baium_statue` animation set (source: `Baium_npc_anim`, ~10 KB wait-only, from `LineageNpcs.ukx`); requires exporting/importing L2 MeshAnimation → ArcheAge `.dbh`/`.animevents` (new sub-project; nothing built yet).
2. **Awakened asset**: same geometry (already proven identical), awakened materials (`baium_t00/t01` + `_sp` masks used correctly this time), `Baium_anim` 19 combat animations, original boss appearance. Separate `models`/`actor_models` rows; NPC 8000012 integration only after both assets pass client tests.
3. **Awakening sequence**: the reason for the two-assets-one-geometry architecture (`00`) — script the transition without duplicating reconstruction.
4. **Live NPC integration** (final): point 8000012 (or a new NPC) at the awakened model; preserve boss AI (ai_file 13, aggression t, return_distance 50), spawn, aggro; reversible migration.

## Rollback map

See `09` §Rollback map — every layer (pak, DB, spawn, scales) has a named backup and a one-command restore.

## Artifacts index

| Artifact | Location |
|---|---|
| glTF exports + umodel logs | `lineage/baium/umodel_export/` |
| Blender GLB/BLEND + validation JSON + previews | `lineage/baium/statue/` |
| `.chr` writer + output + reports | `lineage/baium/chr_test/` |
| Client test package + installers + audit | `lineage/baium/statue/windows_install/` (+ `test_package/`) |
| Reference character | `lineage/baium/original/` |
| UE Viewer build + sources | `lineage/tools/ueviewer-build/`, `lineage/tools/ukx-skeletal-inspector/ue2-reference/` |
| Phase-13 audit (23 checks) | `artifacts/PHASE13_AUDIT.md/.json` (this repo) |
| Package manifest + writer report + GLB validation | `artifacts/*.json` (this repo) |
| Big-binary md5 pins | `artifacts/BINARY_MD5_MANIFEST.txt` (this repo) |

## Standing rules (unchanged)

NPC 8000012 + boss AI + spawn config untouched until standalone render passes · preserve all artifacts · no visual judgments before structural proof · reusable tooling over per-mesh scripts · PASS/FAIL/NOT TESTED reporting · Pipeline A stays separate.
