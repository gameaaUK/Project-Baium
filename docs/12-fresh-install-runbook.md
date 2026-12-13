# 12 — Fresh-install runbook (new machine, new server, new client)

This doc answers: *"fresh Ubuntu + fresh agent + fresh default AAEmu server + fresh default client — can the repo alone install the Baium NPCs?"* Mostly yes; the gaps found in that audit are fixed here and in `data/` + `artifacts/canonical_baium_rows.sql`. Read this first on any new machine. **The confirmed-working static stone (NPC 8000014, PrefabModel) is documented in `13-static-stone-prefabmodel.md`** — install it with the patcher (run it TWICE: first run self-updates the files, second applies them), then test with `/spawn npc 8000014`.

## What the repo ships (self-contained) vs what it doesn't

| Shipped (in-repo) | NOT shipped (must exist on the machine or be regenerated) |
|---|---|
| `patcher/` — all 10 client files (the `.chr` test chain + the confirmed-working `baium_stone.cgf`/`baium_stone.mtl`) + tooling + crash-bisect variants (incl. `stone_f2_flags2`) | L2 game files (`.ukx/.utx` — the `l2-kamael` tree) |
| `data/baium_statue.glb` (2.5 MB — chr_writer input) + `data/umodel_export/*` (gltf+bin for baium_m00, baium_npc_m00, manadragora_m00) | umodel binary (rebuild per `04` if you need re-exports) |
| `tools/` — every script (chr_writer, pak_add, migrate v2, audit, …) | Blender (only for re-derivation/preview work) |
| `artifacts/canonical_baium_rows.sql` — canonical SERVER rows for 8000012/8000013 + model chain | the 24.9 GB `game_pak` itself (comes with the client) |
| `artifacts/` — audit, manifests, md5 pins | Windows client + Python environment |

**Key consequence:** the client install path needs NO L2 files, NO umodel, NO Blender — the patcher carries the finished assets. Re-derivation (stage 2, asset changes) needs the left column's missing pieces; `data/baium_statue.glb` removes the L2/umodel dependency for anything downstream of the GLB.

## Path 1 — client install (most common; ~2 minutes)

Prereqs: ArcheAge 1.2 Windows client (official build ≈ 2026-11-21), Python 3 + `cryptography` or `pycryptodome`.

1. Get the `patcher/` folder onto the client machine (repo ZIP → extract, or copy from the server).
2. **Double-click `BaiumPatcher.cmd`.** It self-updates, verifies its 8 assets, syncs `game_pak` (idempotent; handles pristine / old-install / previous-patcher states), applies the DB migration, prints PASS/FAIL, logs `patch_log.txt`.
3. If the client dir isn't the default (`D:\SSH Archeage\AA1.2_client\ArcheAge_1.2`), it prompts once and saves `client_path.txt`.
4. Restart the client. Test: `/spawn npc 8000013` (statue) and `/spawn npc 8000012` (juggernaut control).
5. Undo anything: **double-click `BaiumRestore.cmd`** (pak tail rollback + 4 DB rows removed; idempotent).

Expected: fileCount 218068 → 218076 (+8 entries), `VERIFY`-style 8/8 md5 PASS in the report.
**Baseline caveat:** those numbers (and the DB max-id values in `09`) are pinned to the **2026-11-21.2 official client**. A different client build shifts them — re-derive with `pak_add.py manifest` and the migrate `--status` output; the patcher does not hard-code them (it diffs actual entries).

## Path 2 — fresh default AAEmu server

Prereqs: AAEmu-1.2-Rust server built and its DB initialized (that bootstrap is AAEmu's own docs, outside this repo).

1. Copy `tools/migrate_baium_statue_db.py`; run against the **server** `compact.sqlite3`:
   ```
   python migrate_baium_statue_db.py --db <server>/compact.sqlite3 --apply
   ```
   Creates the model chain (actor_models 8000009 → baium_statue.cdf, models 8000010) and bootstraps npcs 8000012/8000013. Bootstrap sources that must exist in official data: npc **1310**, model **586**, actor_model **294** (script exits with a clear message if any is missing).
2. **Run `artifacts/canonical_baium_rows.sql`** on the same DB. Why: the migration bootstraps 8000012 from 1310 (ai_file_id 15, faction 164, grade 1 — display-correct, boss-AI-wrong). The canonical SQL restores the server-truth values: **8000012 = ai_file_id 13, faction_id 115, npc_grade_id 5, npc_tendency_id 2**, model 586; 8000013 same AI profile, model 8000010.
   **Trap (learned the hard way):** these AAEmu tables have **NO primary key on `id`** — `INSERT OR REPLACE` *duplicates* instead of replacing. The canonical SQL uses `DELETE` + `INSERT` per id and is idempotent (verified by double-apply: exactly 2 npc rows, clean joins).
3. Spawn: add a `main_world/npc_spawns.json` entry (lenient JSON — BOM + comments + trailing commas; **north = +Y**) or simply use the GM command `/spawn npc 8000013` in-game.
4. Restart the server; confirm `main_world LoadStats { …, npc_missing_templates: 0 }` in the game log.
5. The **client** DB needs the same rows — Path 1's patcher applies them (or run the migrate script + canonical SQL against the client DB manually). Both DBs must agree or the client can't resolve the model.

Verified end-to-end on a pristine official DB (2026-12-12): migrate → canonical SQL → rows canonical, joins resolve to the correct `.cdf` paths, double-apply idempotent.

## Path 3 — re-derivation (stage 2 or asset changes)

Only when you must change geometry/materials/skeleton:

1. L2 game files present → build/run umodel (`04`) → export (`05`) → or skip straight to the shipped `data/baium_statue.glb`.
2. `chr_writer.py` (08) GLB → `.chr`; re-run the 3-leg validation (audit / converter round-trip / Blender render).
3. Drop new files into `patcher/assets/…`, regenerate `MANIFEST.txt`, bump `patcher/VERSION`, push to the repo → every client machine self-updates on its next `BaiumPatcher.cmd` run.
4. Full texture/animation re-derivation (stage 2) additionally needs the `.utx` textures and `Baium_anim`/`Baium_npc_anim` from the L2 packages (`02`, `06`).

## Verification checklist (fresh install)

| Step | Check | Expected |
|---|---|---|
| patcher run | report line | `RESULT: N PASS / 0 FAIL` |
| pak state | `BaiumPatcher.cmd --status` | 10 entries under `…/baium/baium_statue/` |
| client DB | `--status` | 8000012/8000013/8000014 rows PRESENT + joins print the `.cdf` paths + the stone `cgf://…baium_stone.cgf` |
| server DB | migrate `--status` + canonical SQL | 8000012 ai 13/faction 115/grade 5; 8000013 model 8000010; 8000014 ai 25 'dummy'/aggression f (inert — see `13` §6) |
| server log | grep LoadStats | `npc_missing_templates: 0` |
| in-game | `/spawn npc 8000012` (control), `8000014` (static stone), `8000013` (`.chr` test) | control renders; **STONE RENDERS — confirmed 2026-12-13 (`13`)**; `.chr` crashes — but read `13` §7 (MeshSubsets) before bisecting per `10` |

## Known residual risks (honest list)

1. **Client build drift** — baselines pinned to 2026-11-21.2; a different build shifts fileCount/max-ids (the patcher diffs actual state, so it still works; the docs' expected *numbers* would mislead).
2. **AAEmu server bootstrap** — building/initializing a fresh AAEmu server is outside this repo; if their DB lacks npc 1310 / model 586 / actor 294, the migration exits loudly (by design).
3. **Windows Python env** — needs Python 3 + an AES lib; the `.cmd` files fail with a clear message otherwise.
4. **In-client render** — still NOT TESTED on any machine (the whole point of the bisect variants in `10`).
