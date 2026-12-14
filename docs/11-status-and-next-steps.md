# 11 — Status, acceptance scoreboard, and next steps

Snapshot: **2026-12-13, static stone CONFIRMED working (Phase 14).** The dormant-stone
form (NPC 8000014, PrefabModel) renders in the real client with NO CRASH — full
record in `13-static-stone-prefabmodel.md`. The `.chr` statue test (8000013) is
superseded as the delivery vehicle: its crash plausibly shares the MeshSubsets
defect the static stone exposed (13 §7) — the skeleton/anim-graph hypothesis is
superseded. Patcher v1.5.4, repo head fc63139.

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
| **Renders as stone Baium in the actual client** | **SUPERSEDED — the STATIC stone renders (Phase 14)** | the `.chr` (8000013) still crashes, but the static PrefabModel form (8000014) is CONFIRMED rendering 2026-12-13 — see the Phase-14 scoreboard below + `13` |
| Awakened asset (stage 2) | **STATIC TWIN CONFIRMED WORKING (v1.5.9, 2026-12-13)** — NPC 8000015 'BaiumAwakenedStatic' (awakened `_sp`-RGB skin, same geometry, own PrefabModel chain) renders brown/bronze beside the grey stone 8000014, no crash (`13` §11). The animated `.chr` (8000013) remains PARKED (deeper .cdf/anim/skeleton fault). NEXT: NPC 8000016 — interactive stone → awakened level-60 epic (3-star) boss with an HP bar. |
| Animations (wait-only for statue) | NOT TESTED | `.cal` currently points at juggernaut's anim assets (test shim) |

## Phase-14 scoreboard — static stone (NPC 8000014, PrefabModel), confirmed 2026-12-13

| Criterion | Status | Evidence |
|---|---|---|
| Isolated registration chain, unique unused ids (npcs 8000014 / models 8000011 / prefab 8000011) | **PASS** | join check resolves to the `cgf://…baium_stone.cgf` path; 8000012/13 + all juggernaut records verified untouched; id maxima checked against both DBs |
| No animation graph in the path (PrefabModel: no actor_models row) | **PASS** | chain verified: models.sub_type='PrefabModel' -> prefab_elements -> cgf:// ; 0 of 755 actor_models have a null graph, which is exactly why this path was chosen |
| Static `.cgf` geometry (skeleton/skinning/BoneMap stripped) | **PASS** | `tools/make_baium_stone_cgf.py` + `cgf_probe.py`: 13 chunks tile, 13/13 embedded headers, Mesh pointer table consistent; converter GLB re-parse rc=0; md5 pins in `artifacts/static_stone_verification.md` |
| Client render — no crash | **PASS** | 2026-12-13 ~15:4x UTC: `/spawn npc 8000014` renders; user: "YES FINALLY i see it and NO CRASH". (First test on the v1.5.2 `.cgf` crashed: 0xC0000005 page-aligned over-read — root cause = MeshSubsets hybrid chunk, fixed v1.5.3/6964adb; delivery blocked by the stale-manifest abort, fixed v1.5.4/fc63139 — see `13` §7-§8) |
| No missing-asset errors | **PASS** | client Game.log silent on all 10 baium pak entries |
| NPC remains motionless (inert AI) | **LIVE, user re-confirmation pending** | server DB: ai_file_id 25 'dummy' + aggression 'f' (backup `.bak-stone-ai-fix-20261213`); game restarted 14:30 UTC with the fix (start > DB mtime verified). The pacing bug was the cloned 'roaming' AI + the 1.0 m/s fallback — fixed v1.5.2/8db9c1a |
| Correct statue geometry + grey-stone textures | **PASS (user: "i see it")**; fine-detail check pending | grey petrified look is intentional (L2 baium_npc_t00/t01) |
| "BaiumStone" name tag renders | **PENDING** | an earlier "text didn't render" remark was never resolved; if the tag is missing it is a separate localized_texts/name issue |
| Rollback reversible | **PASS** | `BaiumRestore.cmd` (pak tail + all rows) exercised live 2026-12-13 -> clean no-model baseline; `register_baium_stone.py --rollback` removes just the 4 stone rows; named DB backups on both fixes |

## Immediate next action (2026-12-13, updated after the v1.5.9 confirmation)

BOTH static forms are CONFIRMED WORKING in the real client (2026-12-13): the
grey stone (8000014) and the brown/bronze awakened static (8000015) render
side by side, no crash — see `13` §11. The Live-Client repo (patch_4) now
carries the identical state (canonical 17-entry pak asset set + both DB
chains), so launcher-sync players get the same working client. What remains:

1. Decide the permanent world position for the stone (and the future
   interactive Baium), then add its `main_world/npc_spawns.json` entry — it is
   `/spawn`-only until then (the 8000013 entry sits commented out at
   X 9615 Y 10358; north = +Y).
2. **NPC 8000016 — interactive stone → awakened boss**: the design of record is
   `14-interactive-stone-awakening.md`. **A0 CONFIRMED** ("8000016 spawns
   correctly", 2026-12-13). **A1+A2 BUILT (2026-12-14, patcher v1.5.11 +
   server binary)**: the "Awaken Baium" interaction chain (skill 29025 →
   effect chain → special type 900 `npc_transform_swap` in the server:
   despawn the stone, spawn the boss at its transform) + NPC 8000017
   'BaiumAwakenedBoss' (8000012's combat profile + its own baium_awake.cgf
   chain, grade 8 = the Q1 proposal). Client test pending: `/spawn npc
   8000017` (boss standalone) then interact with a spawned 8000016 → choose
   "Awaken Baium". A3 (combat with the static model) + Q2–Q4 (world position,
   loot, disposition tweaks) remain open.
3. Animated awakened (8000013 `.chr`): PARKED per the user ("come back
   later") — deeper fault (.cdf/anim/skeleton layer). When revisited, the gate
   B procedure in `14` §4 applies (repoint 8000017's model chain at the fixed
   `.chr` once it renders).

<details>Historical — the 8000013 `.chr` round (superseded by the stone):

**On any NEW machine, start with `12-fresh-install-runbook.md`** — it supersedes the manual steps below for fresh installs (client = double-click patcher; fresh server = migrate + `artifacts/canonical_baium_rows.sql`; re-derivation uses the shipped `data/baium_statue.glb`).

1. Client machine: `restore_baium_statue.cmd` → `install_baium_statue.cmd` → expect `VERIFY_OK` + `INSTALL OK`, `.chr` md5 `ac5dd7a9…`.
2. Restart client.
3. `/spawn npc 8000013` (or walk to X 9615 Y 10358).
4. Control: `/spawn npc 8000012`.

Interpretation:
- Statue renders → **DONE for stage 1 visuals**; proceed to animations + stage-2 planning; then (only after that) consider live-NPC integration per `00` rules.
- Control renders, statue balls → fault isolated to our assets; next suspects in order: `.cdf` specifics (empty `AttachmentList`), client cache (F), then Event Viewer/log evidence.
- Neither renders → client pipeline/DB issue (A/F): re-check client DB rows with the one-liner in `09`, verify the client is reading this `game_pak`, collect Event Viewer faulting module + exception code.

(Outcome of that round: the `.chr` crashed in every variant — the fault was later traced to the MeshSubsets chunk hybrid, 13 §7.)
</details>

## Stage 2 plan (after the statue renders)

1. **Animations for the statue**: replace the juggernaut-anim `.cal` shim with a dedicated `baium_statue` animation set (source: `Baium_npc_anim`, ~10 KB wait-only, from `LineageNpcs.ukx`); requires exporting/importing L2 MeshAnimation → ArcheAge `.dbh`/`.animevents` (new sub-project; nothing built yet).
2. **Awakened asset**: same geometry (already proven identical), awakened materials (`baium_t00/t01` + `_sp` masks used correctly this time), `Baium_anim` 19 combat animations, original boss appearance. Separate `models`/`actor_models` rows; NPC 8000012 integration only after both assets pass client tests. FIRST LEAD (13 §7): apply the MeshSubsets crash fix to the `.chr` FIRST — match the juggernaut convention exactly (Flags=2 + bone array + 72B tail) or the stock Flags=0 layout; the Dec-12 "skeleton/anim-graph binding" hypothesis is superseded — do NOT rebuild the skeleton first.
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
