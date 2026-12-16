# 10 — Diagnosis playbook (failure classes + two real case studies)

## The rule

**Do not respond to every failure by rebuilding the `.chr`.** Classify first, then act. Every client-side test is reported as PASS / FAIL / NOT TESTED with a class letter:

| Class | Meaning | First checks |
|---|---|---|
| **A** | character definition failure | DB rows (both DBs), `.cdf` Model File path (no `game/` prefix), model_id chain npc→models→actor_models |
| **B** | `.chr` parsing failure | chunk table in bounds, embedded headers, version `0x745`, PhysicalProxies present, converter round-trip |
| **C** | material/shader failure | `.mtl` sub-material names/indices, MatIDs within range, shader registry expectations |
| **D** | texture path failure | internal texture paths (no `game/` prefix), entry names (with prefix), md5s, DXT format |
| **E** | skeleton/skinning failure | bone CRC links (not indices!), weight sums, B2W matrices, hierarchy roots |
| **F** | client PAK/cache issue | pak entry actually present (re-verify), client restarted (it holds the pak open), stale cache |

## Server-side vs client-side split (do this first, always)

The server log answers "is the world side fine?" in one grep:

```bash
grep -E "LoadStats|missing_templates|ERROR" /home/archeage/AAemu/logs/game.log | tail
# healthy: main_world LoadStats { npc_entries: 26464, npc_missing_templates: 0 }
```

If `npc_missing_templates: 0` and no errors during the client's session window, **the server did its job** — the fault is client-side (A–F above). Known harmless noise: `OnSpawn skill 15533 has no template`, item-container errors. Session windows are identifiable by connect/disconnect pairs from the client IP (e.g. 192.168.8.x).

## Case study 1 — "client crashes when Selmo is inside the ball" (RESOLVED)

Symptoms: three short client sessions (connect→disconnect ~20–50 s), zero server-side errors.
Diagnosis: crash correlated **positionally** — the scale-4.0 model volume engulfed the player's position. Not an asset-chain crash.
Fix: moved the test NPC 10 m south (Y 10368→10358, south=−Y per the verified axis convention) and dropped both NPCs' scale 4.0→2.0. Result: **no crash** — confirming the positional diagnosis.
Lesson: before blaming the asset, check whether the failure correlates with *where the player stands*.

## Case study 2 — "big yellow ball, no crash" (fix built, client test pending)

Symptoms: NPC spawns (server proves it), renders as a yellow placeholder ball = **model chain soft-fail** (client could not resolve/load `.cdf→.chr→.mtl→.dds`).

Elimination chain (each step backed by evidence):
1. Server side clean (`npc_missing_templates: 0`, no errors) → not A-server.
2. Client DB migration applied by user (`--apply` run Windows-side) → rows exist.
3. Client confirmed reading the **raw `game_pak`** (not a compressed `game.aacm` distribution) → pak entries visible → not F-visibility.
4. `.cal`/`.bonelodxml` universality check: 292/349 and 229/349 monster dirs — NOT universal; the `.cal`-less monsters (starfish, flamingo) have **no `.chr` at all** → demoted to secondary suspects.
5. **PhysicalProxies scan (the finding):** 392/500 monster `.chr` files carry `0xACDC0003`; *every* absence is an `_lod1/_lod2` file → main skeletal `.chr` files effectively always carry it. Our package omitted it → **prime suspect (class B).**

Fix shipped (package v2, 8 files): `.chr` rebuilt with the reference PhysicalProxies chunk verbatim + `.cal`/`.bonelodxml` clones added to mirror the reference file set. Server-verified: audit 23 PASS, pak cycle add→VERIFY_OK→restore byte-identical.

**Control test design:** `/spawn npc 8000012` (juggernaut model, same DB-chain structure, known-rendering asset). If it renders → client pipeline + DB proven good → fault isolated to our assets. If it also balls → deeper client-side issue (then collect: Event Viewer "Application Error" faulting module + exception code, any `*.log`/`*.dmp` under the client folder).

## Evidence to collect from the Windows client (next failure round)

- Event Viewer → Windows Logs → Application: faulting module name + exception code at crash time.
- Any `*.log`, `Logs\`, `*.dmp`, `error*` files under `D:\SSH Archeage\AA1.2_client\ArcheAge_1.2\`.
- The exact `install_baium_statue.cmd` output (VERIFY_OK line + printed md5s).
- Whether `/spawn npc 8000012` (control) renders.

## Case study 3 — "both NPCs gone after client-DB restore" (RESOLVED server-side)

Symptoms: user replaced the client `compact.sqlite3` with the pristine official backup (`AAemu_client_official_2026-11-21.2`); BOTH 8000012 and 8000013 vanished entirely — not even yellow balls.
Diagnosis (verified by extracting the backup's DB): the official client DB predates ALL custom rows (npcs 8000012/8000013, models 8000010, actor_models 8000009 absent). Row present → client attempts render (ball on failure); row absent → client never attempts. **The client reads these DB rows to decide rendering** — useful proof of the resolution path.
Compounding bug: migration v1 cloned 8000013 from 8000012 and silently skipped when 8000012 was absent; pristine client DBs have no 8000012. Fixed in v2 (bootstrap 8000012 from shipped npc 1310; case-insensitive `level`/`comment` overrides; `localized_texts` multi-language layout handled — see `09`).
Lesson: a client-DB restore is a full reset of client-side resolution — re-run the migration (v2, idempotent) after ANY client DB swap. And: if the client re-replaces its DB on launch, custom rows will keep vanishing → re-apply per session or find the client's DB-update mechanism.

## General debugging rules that emerged

1. **Invalidate your own landmarks.** Two "known-good" offsets survived for sessions before byte-level inspection killed them (`03`). Re-verify anchors after any toolchain change.
2. **One variable per test cycle** when possible; ship reference-mirroring fixes together only when the user's cycle cost (re-login + reinstall) dominates attribution value — and say so in the report.
3. **A verbatim-copy shim is a hypothesis, not a solution.** The PhysicalProxies chunk counts reference the juggernaut's geometry; if physics misbehaves later, that's the first suspect.
4. **Noise ≠ signal.** Pre-existing log errors (skill 15533, item containers) appear in every session; only deltas during the test window matter.
5. **The user is the only Windows client.** Every client-side claim is NOT TESTED until they report. Prepare install/rollback/verify steps so one round-trip answers one clean question.

## Phase 3C.1 awakened-.chr bisect series — RESULTS (2026-12-15, v1.5.19→v1.5.24)

Three client tests of the awakened Baium .chr, each varying the DB chain while
keeping the same .chr (baium_awake.chr):

| Test | Design | Result |
|---|---|---|
| v1.5.19 | full custom chain: .cdf → .chr → .cal → .mtl, actor cloned from 46 | CRASH |
| v1.5.21 T1 | stock-46 profile (9 stances, monster graph), .chr-DIRECT (no .cdf/.cal) | CRASH |
| v1.5.23 T2 | anthalon-467 profile (player graph) + 9 cloned stances + baium_awake.cal + MeshSubsets-FIXED .chr (b162cfea) | CRASH ("it didnt work") |

**The only constant across all three is the .chr content (+ its .mtl/Illum
path) — not the DB chain.** Ruled out as sole cause: chain shape
(PrefabModel/ActorModel/.cdf/.cal), stance rows (cloned 9/9, still crashed),
animation binding (.cal present, still crashed), MeshSubsets chunk shape
(fixed to stock Flags=0+records layout in v1.5.22, still crashed).

NOT yet ruled out — the next variables, cheapest first:
1. **The .chr content itself**: run the SAME chain with a known-good .chr
   (anthalon's own, still in the pak). If it renders through the 8000019
   chain, the chain is proven good and the .chr is the culprit; if it also
   crashes, the chain/registration is still implicated.
2. The custom .mtl / Illum shader path (the stone .cgf proves stock Illum
   works, but baium_awake.mtl is custom-authored).
3. Mesh scale: 4321 verts / 20028 indices / 94 bones — within the stock
   giant's envelope (3640/12798/205) but never tested at this size; a
   decimated re-export bisects it.
4. Root bone named 'Baium' (not 'Bip01') — skeleton/anim binding may expect
   a conventional root name.

v1.5.24: 8000019 RETIRED — migrate wiring calls rollback() so client DBs
converge to the operator's end state (custom rows 8000012/8000014/8000015
only). Assets kept for re-test: fixed .chr (b162cfea), baium_awake.cal,
corrected diffuses, and the working animated HTML preview (Pages:
preview/baium_awake_animated.html — the .chr renders fine in three.js, so
the fault is client-parser-specific, not geometry-corrupt).
