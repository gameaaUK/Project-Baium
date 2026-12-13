# 09 — Phase 13: Windows client integration

Everything needed to take the reconstructed character into the actual ArcheAge 1.2 client and server — reversibly.

## Auto-Patcher (the double-click path — preferred)

`patcher/BaiumPatcher.cmd` (also distributed via this repo's `patcher/` folder — it self-updates from `raw.githubusercontent.com/gameaaUK/Project-Baium/main/patcher/`) does everything in one run, idempotently:

1. self-updates its own files from the repo (skip with `--offline`; graceful when offline),
2. verifies the 8 bundled assets against `MANIFEST.txt`,
3. syncs the 8 files into `<client>\game_pak` via a unified tail rebuild — handles pristine, an old 6-file install, and any previous patcher version (stale `baium_statue` entries are dropped from the FAT, their data orphaned harmlessly); pre-patch tail snapshot kept in `state\` for `--rollback`,
4. applies the DB migration (v2, idempotent) to `<client>\game\db\compact.sqlite3`,
5. prints a PASS/FAIL report and logs to `patch_log.txt`.

Client dir: `--client` > `client_path.txt` > `$BAUM_CLIENT` > `D:\SSH Archeage\AA1.2_client\ArcheAge_1.2` (prompted + saved once if missing). Modes: `--status` (inspect, change nothing), `--rollback` (undo last pak change), `--full-restore` (pak + DB rows), `--offline`, `--assets <dir>` (crash-bisect variants under `variants/`: `no_cal`, `no_pp`, `legacy6`).

**Restore = double-click `patcher/BaiumRestore.cmd`** (v1.2.0): full undo — pak tail rollback (byte-identical, verified) + removal of the 4 DB rows; idempotent; re-run the patcher to re-apply. Tested: patch → full-restore → status shows fileCount 218068 / 0 entries / rows ABSENT; second full-restore is a no-op PASS.

Tested end-to-end (2026-12-12, real server game_pak + pristine official client DB): pristine patch (8 entries, fileCount 218068→218076, verify 8/8), idempotent re-run (UP-TO-DATE fast path), rollback (tail_identical), **old-6-file state → dropped 6 + added 8** (fileCount 218074→218076, verify 8/8), self-update download path (file:// fake repo, VERSION refreshed), full-restore (pak+DB, idempotent). Requires Python 3 + `cryptography`/`pycryptodome` on the client machine.

The manual path below remains valid and is what the patcher automates.

## The test package (8 files, client-relevant)

```
objects/characters/monster/baium/baium_statue/
├── baium_statue.chr        603,511 B  md5 ac5dd7a9ae71608628ceab8d4cb38a5c  (w/ PhysicalProxies)
├── baium_statue.cdf            255 B  md5 a42180ba921bb255bde9743d766b3d4e
├── baium_statue.mtl           2,530 B  md5 c7673bcfd3805600a09f37819305654b
├── baium_statue.cal            428 B  md5 af66033e8bd7108418fc594f379db346  (clone; points at juggernaut's anim assets — verified present in pak)
├── baium_statue.bonelodxml   6,037 B  md5 dd9276c20a34b5b2302fb7faa1af71f1  (reference clone)
├── baium_statue_df.dds    1,398,232 B  md5 2b2018130b8bc15efccbcbab98f8076c  (grey stone diffuse, DXT5)
├── baium_statue_sp.dds    1,398,232 B  md5 de3e50576c84507e2904b583982a3fad  (flat matte specular)
└── baium_statue_ddn.dds  1,398,232 B  md5 ec33cd991ab5ab1bd5635b40ce6a96b7  (flat normal)
```

Path conventions: **game_pak entry names carry the `game/` prefix; internal `.mtl`/`.cdf` paths do NOT.** Both mirror the juggernaut reference exactly. Reference-only files (GLB/BLEND/previews) stay out of the package.

## game_pak (WIBO format) — `tools/pak_add.py`

The client pak is a WIBO archive (~24.9 GB, 218,068 entries at rest). `pak_add.py` subcommands:

```bash
python pak_add.py manifest <pak> <srcdir> <entry-prefix> <out.json>   # md5 manifest of what will be added
python pak_add.py add      <pak> <srcdir> <entry-prefix> <backupdir>  # append entries (tail-append; data region untouched)
python pak_add.py verify   <pak> <srcdir> <entry-prefix>              # re-read + md5-compare every added entry
python pak_add.py restore  <pak> <backupdir>                          # remove added entries, restore original tail
```

Mechanics: entries are appended after the original data; the directory tail (fileCount at +8, entries) is rewritten. Backup = original tail bytes + `added.json`. **Restore is byte-exact** (verified: pak md5 returns to `7f77c6a8f4d116ff0f49dd558c2b1323`).

Expected numbers for the 8-file package: pak grows **4,810,752 B**, fileCount **218,068 → 218,076**.

Proven cycle on the server's real game_pak (`rust/crates/aaemu-game/app/ClientData/game_pak`): add 8 → `VERIFY_OK` → restore → tail identical. Re-run this cycle after ANY package change, on the real pak, before telling the user it's ready.

## Windows install / rollback

```bat
install_baium_statue.cmd "D:\SSH Archeage\AA1.2_client\ArcheAge_1.2\game_pak"
:: runs: manifest → add 8 entries → verify; ends with VERIFY_OK + INSTALL OK
restore_baium_statue.cmd "…\game_pak"
:: removes the added entries, restores the original tail byte-exact
```

**If an older install (e.g. the 6-file package) is already in the pak, run `restore` FIRST** — `add` refuses on name collision. **Restart the client after install** — it holds the pak open.

## DB migration — `tools/migrate_baium_statue_db.py` (v2)

Idempotent (every insert guarded by an existence check; re-running is a safe no-op). Adds:

| Table | Row |
|---|---|
| `actor_models` | 8000009 → `model_file = objects/characters/monster/baium/baium_statue/baium_statue.cdf` |
| `models` | 8000010 `baium_statue` (sub_id → 8000009) |
| `npcs` | 8000012 `Baium` (model 586) — **bootstrapped from shipped npc 1310 if absent** |
| `npcs` | 8000013 `BaiumAwakened` — clone of 8000012, `model_id` 8000010 (v1.5.5 rename; was `BaiumStatueTest` — the awakened boss; the static stone is npc 8000014, `13`) |

**v2 (2026-12-12) — client-DB-safe.** Verified against the pristine official client DB (`AAemu_client_official_2026-11-21.2` → `game/db/compact.sqlite3`):
- v1 cloned 8000013 **from 8000012** and silently skipped when 8000012 was absent (pristine client DBs have no 8000012) → NPCs vanished after a client-DB restore. v2 bootstraps 8000012 from `--source-npc` (default **1310**, a shipped juggernaut NPC that renders in-client), overriding only identity fields (name, level, scale 2.0, model_id, equips→NULL, crowd_effect→f, comments); structural render-relevant fields (grade/kind/template/tendency/milestone/translate) keep the shipped row's known-good values.
- Client schema uses lowercase `level`/`comment` (server: `LEVEL`/`COMMENT`) → v2 matches override keys case-insensitively.
- `localized_texts` real layout is `(id, tbl_name, tbl_column_name, idx, ko, en_us, …)` — NOT `(id, language, text)`. Shipped precedent: npcs 1310/10124 have no `tbl_name='npcs'` row and still render → name falls back to `npcs.name`; `--with-name-text` adds them best-effort.
- `--apply` prints a join check resolving both NPCs to their `.cdf` paths; `--rollback` removes all four rows; server DB is a no-op (rows already present).

Apply to **both** DBs: client `game\db\compact.sqlite3` (the patcher does this) and server `Data\compact.sqlite3`. NPC 8000012's boss AI lives in the SERVER DB — client rows are display/resolution only.

**Fresh-server caveat (tested 2026-12-12):** the v2 bootstrap clones 8000012 from shipped npc 1310 → ai_file_id 15 / faction 164 / grade 1 (display-correct, boss-AI-wrong). After `--apply` on a fresh server, run **`artifacts/canonical_baium_rows.sql`** to restore the canonical server values (8000012: ai 13, faction 115, grade 5, tendency 2). Trap: these tables have **no primary key on `id`** — the canonical SQL uses DELETE+INSERT (INSERT OR REPLACE would duplicate). Verified idempotent by double-apply. See `12` Path 2.

## Spawn swap + axis convention

`main_world/npc_spawns.json` is **lenient JSON** (BOM + comments + trailing commas) — parse with the lenient reader, never `json.load` raw (it throws `Unexpected UTF-8 BOM`). Backup: `npc_spawns.json.bak-baium-statue-20261212`. The test NPC was moved **10 m south** of the player start: Y 10368 → 10358.

**Axis convention (verified from source, SOLID):** +Y = north. Evidence: `item_effects_tests.rs` ("yaw 0: one metre north" (100,100)→(100,101)) and `quest_map.rs` ("800 m north" = Y+800). So south = −Y.

Scales: both 8000012 and 8000013 set to **2.0** (were 4.0) via `UPDATE npcs SET scale=2.0 WHERE id IN (8000012,8000013)`.

## Server restart + GM commands

Restart the game server after spawn/DB changes (watchdog restores it; verify new pid + ports 1237/1250/1280 + `main_world LoadStats { npc_entries: 26464, npc_missing_templates: 0 }` in `/home/archeage/AAemu/logs/game.log`).

GM commands (chat messages starting with `/` route to the server CommandManager — `world/session.rs` strips the prefix; implementation in `systems/services/commands/scripts/spawn.rs`):

```
/spawn npc 8000013     ← spawns the test NPC 3 m in front of you, facing you (resolved from npcs table; needs GM access)
/spawn npc 8000012     ← CONTROL: the juggernaut-model Baium (proves client pipeline + DB chain independently of our assets)
```

## Full client test procedure (current state)

1. Copy updated `windows_install/` to the client machine.
2. `restore_baium_statue.cmd` (clears any old entries).
3. `install_baium_statue.cmd` → expect `VERIFY_OK` + `INSTALL OK`; confirm printed `.chr` md5 = `ac5dd7a9…`.
4. Restart the client (reloads pak + DB).
5. `/spawn npc 8000013` or walk to X 9615 Y 10358 (SE of player start).
6. Control: `/spawn npc 8000012` — if the juggernaut renders, client pipeline is proven; any remaining fault is in the Baium assets.

## Rollback map (everything is reversible)

| What | Rollback |
|---|---|
| client/server pak | `restore_baium_statue.cmd` / `pak_add.py restore` (byte-exact) |
| DB rows | `migrate_baium_statue_db.py --rollback` (or restore `compact.sqlite3.bak-baium-statue`) |
| spawn | restore `npc_spawns.json.bak-baium-statue-20261212` (puts 8000012 back at Y 10368) |
| scales | `UPDATE npcs SET scale=4.0 WHERE id IN (8000012,8000013)` |
