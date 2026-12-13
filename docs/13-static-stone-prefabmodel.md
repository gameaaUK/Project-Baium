# 13 — The static stone that WORKS: NPC 8000014 via PrefabModel (Phase 14)

Status: **CONFIRMED WORKING in the real client, 2026-12-13 ~15:4x UTC** — the user
spawned it and reported: *"YES FINALLY i see it and NO CRASH"*. This doc is the
complete get-it-working guide for the dormant-stone form: what it is, every record
and file behind it, how to install it on any machine, how it was tested, the crash
that blocked it and its exact root cause, how to roll it back, and what to try next
(the awakened boss).

Read `00` first for the project rules; `12` for fresh-machine setup; this doc for
the stone itself.

---

## 1. What this is, and why it exists

Baium is being split into two visual states (decision 2026-12-12/13):

- **Dormant stone statue** — the original L2 petrified form (L2 NPC 29025
  STONE_BAIUM; grey stone is intentional, NOT a texture failure). Ships FIRST.
- **Awakened boss** — the live raid form (L2 NPC 29020). NOT started yet.

Why the stone ships first: the animated `.chr` (205-bone L2 skeleton, NPC 8000013)
crashed the 1.2 client in EVERY bisect variant (Dec 12). The static form removes
skeleton, skinning, `.cal`, and the animation graph from the equation entirely —
if it renders, the crash is confined to the animation path; if it still crashes,
the fault is in the shared geometry/materials.

The static form is an **PrefabModel NPC**, not an ActorModel. That distinction is
the whole trick:

- Every one of the 755 `actor_models` rows in this client carries an animation
  graph (0 are null) — an ActorModel NPC ALWAYS runs the animation pipeline, and
  the foreign L2 skeleton is what died in it.
- A PrefabModel NPC (`models.sub_type = 'PrefabModel'`) points straight at static
  `.cgf` geometry via `prefab_elements.file_path` — NO actor_models row, NO
  animation graph. 46 stock NPCs already use this path (fences, lootboxes, siege
  props, giantstones), so it is proven in this exact client.

## 2. The registration chain (all NEW ids; nothing reused)

```
npcs 8000014 "BaiumStone"
  -> models 8000011  (sub_type='PrefabModel', sub_id=8000011, name/comment='baium_stone')
     -> prefab_models 8000011
        -> prefab_elements 8000011  (state_id=1)
           file_path = cgf://objects/characters/monster/baium/baium_statue/baium_stone.cgf
```

Verified untouched throughout: NPC 8000012 (model 586 juggernaut), NPC 8000013
(model 8000010 -> actor_models 8000009 -> baium_statue.cdf), and every juggernaut
record (npc 1310, model 586, actor_models 294). Id safety was checked against both
DBs before choosing ids (pristine official client maxima: npcs 8000010, models
8000009, actor_models 8000008 — see `12`; our ids sit above every existing one;
server maxima after registration: npcs 8000014, models 8000011, actor_models
8000009, prefab_models/prefab_elements 8000011).

Row construction (see `tools/register_baium_stone.py`, verbatim):

- `npcs 8000014` clones `npcs 8000013` (keeps Baium's grade 5 / kind 1 / LEVEL 60 /
  template 9 / faction 115 / scale 2.0 / tendency 2 / show_name_tag t) and then
  overrides: `name='BaiumStone'`, `model_id=8000011`, and — the v1.5.2 fix —
  `ai_file_id=25` ('dummy', the stock lootbox AI) + `aggression='f'`. See §6 for
  why the AI override exists.
- `models 8000011` clones the known-good stock PrefabModel `models 1416` (the
  instance lootbox) and overrides `sub_id=8000011`, `name`/`comment`/`COMMENT`
  (case differs between server and client schemas — the script matches columns
  case-insensitively).
- `prefab_models 8000011` = a bare id row (the table has one column).
- `prefab_elements 8000011` = (id, prefab_model_id, state_id=1, file_path).

The script is idempotent (existence-guarded; these tables have NO primary key on
id — `INSERT OR REPLACE` duplicates instead of replacing, the same trap as `12`)
and is wired into `migrate_baium_statue_db.py` apply()/rollback(), so an ordinary
`BaiumPatcher.cmd` run registers it and `BaiumRestore.cmd` removes it.

Join check (must print the cgf path):

```
SELECT n.id, n.name, n.model_id, m.sub_type, pe.file_path
FROM npcs n JOIN models m ON m.id=n.model_id
LEFT JOIN prefab_elements pe ON pe.prefab_model_id=m.sub_id
WHERE n.id=8000014;
-- expect: 8000014 | BaiumStone | 8000011 | PrefabModel |
--         cgf://objects/characters/monster/baium/baium_statue/baium_stone.cgf
```

## 3. Assets: paths, formats, md5 pins

All under `objects/characters/monster/baium/baium_statue/` in the client
`game_pak` (WIBO TypeA). Shipped by the patcher (10 files total; the stone adds
exactly two — `baium_stone.cgf` + `baium_stone.mtl`):

| File | Format | md5 (v1.5.4) | Role |
|---|---|---|---|
| `baium_stone.cgf` | CryTek geometry, FileType 0xFFFF0000, FileVersion 0x744, 16-byte chunk-table entries, 249,120 B, 13 chunks | `ebf15c46de181265858ec718c0ec37e6` | THE static geometry the stone loads |
| `baium_statue.mtl` | CryEngine material XML | `c7673bcfd3805600a09f37819305654b` | resolved via the .cgf's embedded MtlName "baium_statue" |
| `baium_stone.mtl` | same content, same-named copy | `c7673bcfd3805600a09f37819305654b` | belt-and-braces if the client ever keys materials off the .cgf name |
| `baium_statue_df.dds` | DDS DXT5 1024x1024, 9 mips, 1,398,232 B | `2b2018130b8bc15efccbcbab98f8076c` | grey-stone diffuse (from L2 baium_npc_t00/t01) |
| `baium_statue_sp.dds` | DDS DXT5 1024x1024, 9 mips | `de3e50576c84507e2904b583982a3fad` | specular |
| `baium_statue_ddn.dds` | DDS DXT5 1024x1024, 9 mips | `ec33cd991ab5ab1bd5635b40ce6a96b7` | normal |

Also in the directory but NOT referenced by the stone (they belong to the 8000013
`.chr` test chain): `baium_statue.chr`, `.cdf`, `.cal`, `.bonelodxml`. The stone's
path touches NONE of them — no `.cdf`, no `.cal`, no `.chr`, no animation graph.

Material: `HumanSkin` shader (the only shader evidenced in client samples — there
is no dedicated stone shader; stone look = HumanSkin + grey diffuse), 2 SubMaterials
matching the mesh's 2 texture sections (MatID 0/1), AlphaTest 0.208, Environment =
`textures/cubemaps/sunol_cubemap.dds` (client-global, present).

### What `baium_stone.cgf` actually is

`tools/make_baium_stone_cgf.py` (verbatim) converts `baium_statue.chr` — NOT a
re-mesh: same geometry chunks byte-for-byte, re-packaged:

- KEPT: SourceInfo, Timing, MtlName x2, ExportFlags, MeshSubsets, Mesh, Node, and
  the 5 geometry DataStreams (VERTICES/NORMALS/UVS/INDICES/TANGENTS — ids 30-34).
- DROPPED: every `0xACDC*` skeleton/skinning/PhysicalProxies chunk (ids 21-27) and
  the BoneMap DataStream (type 9).
- PATCHED: the Mesh chunk's BoneMap pointer (index 11) zeroed; SourceInfo's path
  rewritten to `baium_stone.cgf`; and (v1.5.3, THE crash fix) the MeshSubsets
  chunk rewritten to the stock `.cgf` layout — see §7.

Chunk inventory of the shipped file (probe-verified): SourceInfo id0; Timing id2
ver 0x918 "GlobalRange"; MtlName id4+id5 "baium_statue"; ExportFlags id28 " RCVer:1.4
"; MeshSubsets id29 (104 B, stock layout); Mesh id36 (276 B: NumVerts 4309,
NumIdx 20028, NumVertSubsets 2, pointer table -> MeshSubsets 29 + streams 30-34,
BoneMap 0, physics 0); DataStreams id30-34 (51748/51748/34512/40096/68984 B);
Node id37 (220 B, "baium_statue"). The Mesh pointer table references ONLY chunks
that exist — verified field-by-field against the converter's `ChunkMesh` layout.

## 4. Install on any machine (client side)

Prereqs: ArcheAge 1.2 Windows client, Python 3 + `cryptography` or `pycryptodome`.

1. Double-click `patcher/BaiumPatcher.cmd`.
2. **Run it TWICE.** The first run self-updates the tool files ("N file(s)
   refreshed (new code applies on next run)"); the second run applies the new code.
   This two-run pattern is inherent to the patcher — a first-run refresh of
   `patcher.py` itself cannot execute the new logic in the same run.
3. Expected second-run output (v1.5.4):
   - `self-update: up-to-date (v1.5.4) -> PASS`
   - `asset self-check: 10/10 ok -> PASS`
   - `pak: synced N entries ... -> PASS` (or `all 10 entries present and current
     — UP-TO-DATE` if already current) + `pak verify: 10/10 entries ok -> PASS`
   - DB lines: `npcs id 8000014: PRESENT name='BaiumStone' model_id=8000011` plus
     the join check printing the `cgf://...baium_stone.cgf` path.
   - `RESULT: 4 PASS / 0 FAIL` (or N PASS / 0 FAIL).
4. Restart the client (it holds `game_pak` open; a running client will not pick up
   pak changes).

Pitfalls (all hit live, all fixed in v1.5.4):

- **"md5 mismatch after download: README.txt" + "asset self-check: 8/8" + "pak:
  all 8 entries ... UP-TO-DATE" + "3 PASS / 1 FAIL"** = a STALE MANIFEST aborted
  the self-update at entry 6 of 45 (the refresh loop returns on the first mismatch;
  VERSION is only written on success), leaving old code + assets in place and the
  pak un-synced. Cause: the manifest was regenerated BEFORE a README edit, so its
  README md5 was stale. Rule: **regenerate `patcher/MANIFEST.txt` AFTER every file
  edit and verify 0 mismatches before committing.** Fixed in v1.5.4.
- An old patcher version's self-check can false-FAIL "asset broken" when assets
  changed between versions (the known v1.4.2 false-FAIL class) — harmless; the
  next run passes.
- `BaiumRestore.cmd` first, then re-install, if a previous partial install left
  name collisions (the patcher's unified tail-rebuild handles stale entries
  automatically since v1.3 — restore-first is belt-and-braces).

## 5. Test in game

```
/spawn npc 8000014
```

Success criteria (the Phase-3/4 contract):

| Criterion | Result (2026-12-13) |
|---|---|
| NPC spawns | PASS — user saw it in world |
| Correct Baium statue geometry appears | PASS — user: "i see it" (fine-detail confirmation pending, §9) |
| Correct material and textures (grey stone) | PASS — renders; grey petrified look is intentional |
| No animation graph required | PASS — PrefabModel path, none exists in the chain |
| No client crash | PASS — user: "NO CRASH" (was: instant crash on the v1.5.2 .cgf) |
| No missing-asset errors | PASS — Game.log silent on all baium assets |
| NPC remains motionless | inert AI live server-side (ai 25 'dummy' + aggression 'f'); user re-confirmation pending (§9) |

Control test (optional): `/spawn npc 8000012` (juggernaut model, same DB chain) —
must still render exactly as before; the stone work never touches it.

## 6. Server side + the movement bug (the AI fix)

Registering on a fresh server: the stone chain comes from
`migrate_baium_statue_db.py` (which calls `register_baium_stone.py`) or directly:

```
python tools/register_baium_stone.py --db <compact.sqlite3> --apply
python tools/register_baium_stone.py --db <compact.sqlite3> --status   # join check
```

Restart the game server afterwards (data loads at startup; the process start time
must be AFTER the DB mtime — the usual rule).

**The pacing bug (fixed v1.5.2):** the first live test showed the "stone" walking
back and forth. Root cause: the `npcs` clone took 8000013's row wholesale and
inherited `ai_file_id 13` ('roaming') + `aggression 't'`. A PrefabModel has no
actor_models/stance row, so the server's movement-speed chain (npc.model_id ->
actor_models -> game_stances.ai_move_speed_*) falls back to 1.0 m/s — and the
roaming AI paced it at that speed. Every stock PrefabModel NPC is inert: lootboxes
use ai 25 ('dummy'), fences/towers ai 18, all with `aggression 'f'`. The fix
overrides `ai_file_id=25` + `aggression='f'` at clone time (both DBs; AI is
server-side, but the rows never disagree). Live server fixed in place 2026-12-13
(backup `compact.sqlite3.bak-stone-ai-fix-20261213`).

## 7. The crash, and its exact root cause (the MeshSubsets story)

The first client test (v1.5.2 `.cgf`) crashed instantly on `/spawn`:

```
<CRITICAL EXCEPTION>  Exception Code: 0xC0000005  EXCEPTION_ACCESS_VIOLATION
Attempt to read from address 0x07a37000        <- PAGE-ALIGNED = read past a buffer end
stack: crysystem.dll frames only; registers all-zero (handler thread)
```

The client Game.log was SILENT about every baium asset — no missing-file or
material warnings — meaning all 10 pak entries were found and the client died
mid-parse. Diagnosis protocol that worked (read-only, no rebuilds):

1. Structural battery on the `.cgf` (tools `cgf_probe.py`): container valid —
   FileVersion 0x744, 16-byte table entries tiling contiguously, 13/13 embedded
   headers, Mesh pointer table consistent, DataStream sizes == 40 + n*elem. The
   independent reader (cgf-converter) parsed it to GLB, rc=0.
2. Census of the client's own files: the pak ships TWO valid `.cgf` container
   styles — 0x744 with 16-byte implicit-size entries + embedded headers on every
   chunk (e.g. `bomb.cgf`), and 0x745 with 20-byte explicit-size entries + headers
   except SourceInfo (e.g. `ga_giantstone_01.cgf`). Ours matched the bomb.cgf
   style — the container was NOT the anomaly.
3. Byte comparison of the one chunk we SYNTHESIZED (everything else was copied
   from the juggernaut template): the `MeshSubsets` chunk (0xCCCC0017, ver 0x800).
   Three conventions exist in the wild:
   - stock `.cgf` PrefabModels (bomb / housing_sign / ga_giantstone / towerrock —
     4 of 4): `[Flags=0][Num u32][8 skip][Num x 36-byte records]`, nothing after;
   - juggernaut `.chr` (renders fine): `Flags=2` + records + `[count][u16 array]`
     + a 72-byte tail;
   - OURS: `Flags=2` + records + `[149][149 u16s = the weighted-bone indices]` +
     NO tail — a hybrid no shipped file uses.
4. The converter's `ChunkMeshSubsets_800.cs` reads Flags/Num/skip/records and
     STOPS — it never consumes the tail. That is why every host-side check passed
     (converter round-trip, structural battery) while the client died.

Working theory, confirmed by the fix: the client branches on `Flags=2` and reads
the expected tail past our chunk end — the page-aligned 0xC0000005 over-read.

**Fix (v1.5.3, commit 6964adb):** rewrite the MeshSubsets payload to the stock
`.cgf` convention — `Flags=0`, the same two 36-byte subset records verbatim
(FirstIndex/NumIndices/FirstVertex/NumVertices/MatID/Radius/Center; ranges
verified against the umodel sections: subset0 idx 0..12714 / verts 0..2637 MatID 0,
subset1 idx 12714..20028 / verts 2637..4309 MatID 1; sums = NumIdx 20028 /
NumVerts 4309), bone-index array dropped. Everything else byte-identical;
249,422 -> 249,120 B; probe + converter re-validated. The pre-fix `.cgf` is kept
as `patcher/variants/stone_f2_flags2/` for the next bisect step if ever needed.

**Implication for the `.chr` era (important for the awakened boss):** the Dec-12
`.chr` crashed in every variant — and the `.chr` carries the IDENTICAL MeshSubsets
chunk (Flags=2 + array, no tail). One defect therefore plausibly explains BOTH
crash eras, and the old "skeleton/anim-graph binding" hypothesis is SUPERSEDED.
When the boss stage starts: give the `.chr` the same treatment first (match the
juggernaut convention exactly — Flags=2 + array + tail — or the stock Flags=0
layout), and do NOT rebuild the skeleton on the old assumption.

## 8. Rollback map (every layer, named)

| Layer | Undo | Notes |
|---|---|---|
| Client pak + ALL Baium DB rows | `patcher/BaiumRestore.cmd` (double-click) | rolls the pak tail back to the pre-patch snapshot in `state\`, removes npcs 8000012/8000013/8000014 + models 8000010/8000011 + actor_models 8000009 + prefab 8000011; exercised live 2026-12-13 (client returned to the clean no-model baseline) |
| Stone rows only | `python register_baium_stone.py --db <db> --rollback` | deletes exactly the 4 stone rows; 8000012/13 + juggernaut untouched |
| Server DB, pre-stone | `compact.sqlite3.bak-baium-statue` | backup taken by the migration on first apply |
| Server DB, pre-AI-fix | `compact.sqlite3.bak-stone-ai-fix-20261213` | backup before the ai_file_id/aggression fix |
| Code/tooling | git revert in this repo | v1.5.4 = fc63139; v1.5.3 = 6964adb; v1.5.2 = 8db9c1a |
| `.cgf` bisect variant | `patcher/variants/stone_f2_flags2/baium_stone.cgf` | the pre-fix (Flags=2 hybrid) file |

Post-restore semantics (don't misread them): rows absent -> the NPC is completely
invisible (not even a placeholder); rows present + assets missing -> yellow-ball
placeholder; rows present + assets present -> render or crash. "Invisible but
targetable" = the clean no-model baseline (server spawns it, client has no rows).

## 9. Remaining items (honest list)

1. Three visual confirmations pending from the user: (a) the stone stays COMPLETELY
   still (the inert AI is live server-side — no re-report of pacing either way),
   (b) fine-detail geometry/texture check (grey petrified look is intentional),
   (c) the "BaiumStone" name tag renders (an earlier "text didn't render" remark
   was never resolved — if the name tag is missing, that is a separate
   localized_texts/name issue; shipped NPCs prove the name can fall back to
   `npcs.name`, but the tag itself has not been confirmed).
2. No static world spawn entry for 8000014 yet — it exists via `/spawn` only. Add a
   `main_world/npc_spawns.json` entry once its permanent world position is decided
   (the 8000013 entry sits commented out at X 9615 Y 10358 from the Dec-12
   despawn test; north = +Y).
3. The animated `.chr` (8000013 'BaiumAwakened'): **PARKED per the user** —
   it CRASHED even with the v1.5.5 MeshSubsets stock-layout fix, so the
   `.chr`-path fault is deeper than that chunk (the MeshSubsets fix remains
   valid + necessary for the `.cgf` path — proven by the stone — but was not
   the whole `.chr` story). We come back to it later; next suspects then, in
   order: the `.cdf` empty AttachmentList, then the anim-graph/skeleton
   binding hypothesis.
4. The COLOURED STATIC twin (v1.5.6, §11): NPC 8000015 'BaiumAwakenedStatic'
   built + registered (server DB applied) — client test pending (spawn it
   beside 8000014). The animated awakened boss (materials on the `.chr` +
   real `Baium_anim` conversion) remains a later stage.
5. `crashlog.py` cannot auto-locate the client's Game.log yet (it falls back to
   `patch_log.txt` — the "only reporting the baiumpatcher" behavior). Once the
   user reports the Game.log path, add it to its TARGETED list.

## 10. Verification record (what was run, when)

- 2026-12-13 14:20 UTC — server DB: `UPDATE npcs SET ai_file_id=25, aggression='f'
  WHERE id=8000014` (backup `.bak-stone-ai-fix-20261213`); watchdog restarted the
  game 14:30 UTC (process start > DB mtime verified; ports 1250/1280 up).
- 2026-12-13 ~14:45-14:48 — client test on v1.5.2: `/spawn npc 8000014` -> crash;
  Game.log captured (silent on assets; 0xC0000005 @ 0x07a37000).
- 2026-12-13 ~15:27 — client patcher run aborted at the stale-manifest README md5
  (v1.5.3 bug); diagnosed from the user's patch log.
- 2026-12-13 ~15:3x — v1.5.4 pushed (manifest regenerated, 45/45 entries verified
  against disk before commit).
- 2026-12-13 ~15:4x — client test on v1.5.4 (double-run): stone RENDERS, NO CRASH.
  User: "YES FINALLY i see it and NO CRASH".
- 2026-12-13 ~16:xx — stage 2 started (v1.5.5): `baium_statue.chr` MeshSubsets
  stock-layout fix applied (`tools/fix_chr_meshsubsets.py`; 603,511 -> 603,209 B;
  md5 `2ecc9c1e53631e7b604602f903a246ef`; every other chunk payload byte-identical;
  converter re-parse rc=0; regenerating `baium_stone.cgf` from the fixed `.chr`
  reproduces md5 `ebf15c46…` exactly — the stone and the awakened `.chr` now carry
  the identical stock-layout MeshSubsets chunk). NPC 8000013 renamed
  'BaiumStatueTest' -> 'BaiumAwakened' (server DB + idempotent migration branch;
  rename tested on a DB copy incl. idempotency). Client test pending:
  patcher (twice) -> `/spawn npc 8000013`.
- Host-side validation of the shipped `.cgf`: `cgf_probe.py` (13 chunks tile, 13/13
  embedded headers, MeshSubsets 104 B stock layout) + cgf-converter GLB re-parse
  rc=0. See `artifacts/static_stone_verification.md` for md5 pins + outputs.
- 2026-12-13 ~16:5x — user reported: 8000013 CRASHED (v1.5.5 `.chr` + MeshSubsets
  fix) -> parked per user ("we will come back to it later"); instruction: build
  the coloured static as a NEW NPC (8000015), leave 8000013 alone.
- 2026-12-13 ~17:0x-17:3x — v1.5.6 (the coloured twin, §11): scanned all 476 L2
  client packages for baium textures; umodel shader-props export proved the
  awakened skin = the `_sp` textures' RGB (alpha = specularity mask; no separate
  `_t00/_t01` diffuse exists; antaras_m00 confirms the boss convention); built
  5 .dds + .mtl + renamed .cgf + register_baium_awakened_static.py; DB cycle
  tested on a copy (apply/rollback/re-apply) then applied to the server DB.
  Client test pending.

## 11. The coloured twin — NPC 8000015 'BaiumAwakenedStatic' (v1.5.6)

The awakened L2 appearance as a SECOND static PrefabModel: same validated
geometry as the stone, own material, own chain, nothing reused. Two
independently spawnable NPCs:

| NPC | Appearance | Animation |
|---|---|---|
| 8000014 BaiumStone | grey/petrified (baium_npc_t00/t01) | none |
| 8000015 BaiumAwakenedStatic | original living colours (baium_t00_sp/t01_sp) | none |

### The texture ground truth (why "_sp" IS the skin)

umodel's shader-props export of the awakened mesh (LineageMonsters.ukx
baium_m00 -> shaders baium_t00/baium_t01 in LineageMonstersTex; the SAME
pattern holds for antaras_m00, so it is the L2 boss convention, not a
Baium quirk):

```
Diffuse         = Texture'baium.baium_t00_sp'   <- the _sp RGB is the skin
Specular        = TexEnvMap'mechanic_golem.11'
SpecularityMask = Texture'baium.baium_t00_sp'   <- the _sp alpha is the mask
NormalMap       = None                          <- flat normal
AlphaTest       = false                         <- alpha not used for cutout
```

There is NO separate `baium_t00`/`baium_t01` diffuse texture anywhere in the
client (a full 476-package scan found only: the `_sp` masks in
LineageMonstersTex, the grey `baium_npc_t00/t01` stone diffuses in
LineageNpcsTex, `baium_00/01` in Aden_tower_of_hubris_t (512², not referenced
by the mesh — zone decor/props), and a ring icon). The 1392 B "baium_t00/
baium_t01" entries from Phase 7 are the SHADER objects. Bucket analysis of
the `_sp` textures: ~87-95% low-alpha (RGB = dark warm brown 64,48,39 /
36,30,26 — the skin base), sparse brighter tan/white detail distributed
across the whole map; the L2 shader ignores alpha, so the RGB is what renders
— a brown/bronze living skin against the stone's neutral grey (stone sat
39-51 vs `_sp` sat 104/67).

### Assets (all uniquely named; same directory as the stone)

- `baium_awakened_static.cgf` (249,150 B, md5 40346292c5e0c2571c54fdbe838f31bc)
  — the stone `.cgf` with both MtlName chunks rewritten
  'baium_statue' -> 'baium_awakened_static' and SourceInfo updated; geometry
  byte-identical; full rebuild (the 16-byte table carries absolute offsets, so
  any length change re-lays-out the file). Tool:
  `tools/make_baium_awakened_static_cgf.py`. Probe: 13 chunks tile, 13/13
  embedded headers, MeshSubsets 104 B stock layout; converter re-parses rc=0.
- `baium_awakened_static.mtl` — HumanSkin, 2 SubMaterials matching the mesh's
  2 sections (MatID 0 -> t00, MatID 1 -> t01): Diffuse/SubSurface =
  `baium_awakened_static_t00_df.dds` / `_t01_df.dds` (the `_sp` RGB, alpha
  forced 255 — opaque, so the template's AlphaTest 0.208 cannot cut);
  Specular = `baium_awakened_static_t00_spec.dds` / `_t01_spec.dds` (the
  `_sp` ALPHA as grayscale — the correct specularity masks per the L2 shader);
  Normalmap = `baium_awakened_static_ddn.dds` (flat 128,128,255 — L2
  NormalMap=None); Environment = sunol_cubemap (client-global).
- 5x `.dds`, each 1,398,232 B DXT5 1024x1024 9 mips (make_dds.py, byte-size
  identical to the client convention). md5s in artifacts.

### Registration (server DB applied 2026-12-13)

```
npcs 8000015 'BaiumAwakenedStatic'  (clone of 8000014: scale 2.0, faction 115,
                                     ai_file_id 25 'dummy', aggression 'f' -- inert)
  -> models 8000012 (PrefabModel, clone of the stone's 8000011)
     -> prefab_models / prefab_elements 8000012
        cgf://objects/characters/monster/baium/baium_statue/baium_awakened_static.cgf
```

Tool: `register_baium_awakened_static.py` (wired into migrate apply/rollback;
DB cycle tested on a copy: apply -> verify -> rollback -> re-apply, all clean).
Id safety: server maxima were npcs 8000014 / models 8000011 / prefab 8000011;
8000015 + 8000012 verified free before choosing. 8000012/13/14 + all
juggernaut records untouched.

### Test (pending)

Patcher (twice) -> restart client -> spawn BOTH beside each other:
`/spawn npc 8000014` (grey stone) and `/spawn npc 8000015` (brown/bronze
awakened). Both must be motionless and render. If the awakened twin renders
white/textureless -> material resolution (.mtl/dds paths); if it renders but
looks too dark -> raise the .mtl Diffuse multiplier (template values kept for
the first test — one variable).

### v1.5.8 correction — short material name + Node-chunk fix (2026-12-13)

The asset names in this section (`baium_awakened_static.*`) were superseded by
v1.5.8 after two client tests (v1.5.6 = grey/untextured, v1.5.7 = INVISIBLE):
1. **Node-chunk bug (v1.5.7):** `ChunkNode_823.Read` reads the node name as a
   FIXED 64-byte field (`ReadFString(64)`) with the node structure (ObjectNodeID,
   transform, Pos/Rot/Scale) at payload offset 64. The v1.5.7 rename
   (`name + NUL + rest`) changed the byte length and shifted the structure 9
   bytes -> garbage transform -> invisible. Fix: rewrite the name in place,
   NUL-pad the 64-byte field, keep offset 64+ verbatim — structure + transform
   now verified byte-identical to the stone's; converter renders clean.
2. **Material name length:** the 21-char `baium_awakened_static` failed the
   client's material lookup; every name that provably resolves is short
   (`baium_statue` 12, `ga_giantstone_01` 16). The whole material is now
   `baium_awake` (11): `baium_awake.cgf` / `baium_awake.mtl` +
   `baium_awake_t00_df/_t01_df/_t00_spec/_t01_spec/_ddn.dds`; MtlName + Node
   chunks = `baium_awake`; DB `prefab_elements.file_path` repointed via an
   idempotent fixup in `register_baium_awakened_static.py` (server DB applied).
   The `.cgf` geometry is unchanged (byte-identical chunks vs the stone).
   **CONFIRMED WORKING (v1.5.9, 2026-12-13):** after the clean v1.5.9 retest the
   user sees BOTH NPCs — the grey stone (8000014) and the brown/bronze awakened
   static (8000015) — rendering beside each other, no crash ("I LOVE YOU IT
   WORKED"). The decisive chain was v1.5.7→v1.5.9: the Node-chunk structure fix
   (ChunkNode_823's name is a FIXED 64-byte field; a length-changing rename
   shifted the transform and made the NPC invisible), the short material name
   (`baium_awake`, 11 chars — the 21-char name failed the client's material
   lookup), and the manifest md5 ordering fix (regenerate AFTER every edit).
