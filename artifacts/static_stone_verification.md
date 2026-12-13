# Static stone (NPC 8000014) — verification record, 2026-12-13

Companion to `docs/13-static-stone-prefabmodel.md`. All outputs below were
produced on the dev host against the shipped files; the client confirmation is
the user's in-game report.

## Shipped asset md5 pins (patcher v1.5.4, repo head fc63139)

Path prefix: `patcher/assets/objects/characters/monster/baium/baium_statue/`

| File | Bytes | md5 |
|---|---|---|
| `baium_stone.cgf` | 249,120 | `ebf15c46de181265858ec718c0ec37e6` |
| `baium_statue.mtl` | 2,530 | `c7673bcfd3805600a09f37819305654b` |
| `baium_stone.mtl` (same-content copy) | 2,530 | `c7673bcfd3805600a09f37819305654b` |
| `baium_statue_df.dds` | 1,398,232 | `2b2018130b8bc15efccbcbab98f8076c` |
| `baium_statue_sp.dds` | 1,398,232 | `de3e50576c84507e2904b583982a3fad` |
| `baium_statue_ddn.dds` | 1,398,232 | `ec33cd991ab5ab1bd5635b40ce6a96b7` |

Pre-fix `.cgf` (MeshSubsets Flags=2 hybrid, v1.5.0-v1.5.2) preserved as
`patcher/variants/stone_f2_flags2/baium_stone.cgf` for the next bisect step.

## Structural validation of the shipped baium_stone.cgf (host-side)

`tools/cgf_probe.py baium_stone.cgf`:

- CryTek header: FileType 0xFFFF0000, FileVersion 0x744, 13 chunks, table@24.
- 16-byte table entries tile the file contiguously; embedded header == table
  entry for 13/13 chunks.
- Chunk inventory: SourceInfo id0 (path rewritten to baium_stone.cgf); Timing
  id2 ver 0x918 "GlobalRange"; MtlName id4+id5 "baium_statue"; ExportFlags id28
  " RCVer:1.4 "; MeshSubsets id29 = 104 B STOCK LAYOUT (Flags=0, Num=2, two
  36-byte records: (FirstIndex 0, NumIndices 12714, FirstVertex 0, NumVertices
  2637, MatID 0) + (12714, 7314, 2637, 1672, MatID 1); sums = NumIdx 20028 /
  NumVerts 4309, matching the umodel LOD0 sections); Mesh id36 (276 B: NumVerts
  4309, NumIdx 20028, NumVertSubsets 2, pointer table -> MeshSubsets 29 +
  streams 30-34, BoneMap pointer 0, physics 0 — no dangling references);
  DataStreams id30-34 = VERTICES/NORMALS 51748 B (40 + 4309x12), UVS 34512 B
  (40 + 4309x8), INDICES 40096 B (40 + 20028x2), TANGENTS 68984 B
  (40 + 4309x16); Node id37 (220 B, "baium_statue").
- Dropped from the source .chr: all 0xACDC* skeleton/skinning/PhysicalProxies
  chunks (ids 21-27) + the BoneMap DataStream (type 9).

`cgf-converter baium_stone.cgf -glb -notex` -> rc=0, GLB written (same
material-warning pattern as stock bomb.cgf/ga_giantstone_01.cgf when the .mtl
is not next to the file; in the client the .mtl resolves via MtlName).

Container-style context (why Flags=0 is the safe convention): the client pak
ships BOTH 0x744/16B-entry styles and 0x745/20B-entry styles; every stock
cgf:// PrefabModel sample examined (bomb.cgf, housing_sign.cgf,
ga_giantstone_01.cgf, nuia_h_castle_towerrock.cgf) uses MeshSubsets Flags=0 +
records only; the juggernaut .chr uses Flags=2 + records + bone array + 72B
tail. Our pre-fix file was Flags=2 + array + NO tail (hybrid) -> the client
read past the chunk end (0xC0000005 @ page-aligned 0x07a37000). Full analysis:
docs/13 §7. Tools: `tools/cgf_probe.py`, `tools/cgf_census2.py`,
`tools/cgf_stock_compare.py` (stock samples extract from the server game_pak).

## Server-side registration verification (live server DB)

- Join check: `8000014 | BaiumStone | 8000011 | PrefabModel |
  cgf://objects/characters/monster/baium/baium_statue/baium_stone.cgf`
- `npcs 8000014`: ai_file_id 25 ('dummy'), aggression 'f', scale 2.0, faction
  115, grade 5, LEVEL 60 (clone of 8000013 with the v1.5.2 AI override).
- Untouched (verified by full-column comparison): npcs 8000012 (model 586),
  8000013 (model 8000010), 1310 (juggernaut, model 586); models 586 (ActorModel
  -> actor_models 294); actor_models 294/8000009.
- Id maxima after registration: npcs 8000014, models 8000011, actor_models
  8000009, prefab_models 8000011, prefab_elements 8000011.
- Backups: `compact.sqlite3.bak-baium-statue` (pre-stone),
  `compact.sqlite3.bak-stone-ai-fix-20261213` (pre-AI-fix).
- Game server: restarted 2026-12-13 14:30 UTC via watchdog with the AI fix
  loaded (process start time > DB mtime verified; ports 1250/1280 up).

## Client confirmation (the gate that matters)

- 2026-12-13 ~14:48 UTC — v1.5.2 .cgf: `/spawn npc 8000014` -> CRASH
  (0xC0000005 read from 0x07a37000; Game.log silent on all baium assets =
  every file found, death mid-parse).
- 2026-12-13 ~15:27 UTC — patcher run aborted at the stale-manifest README md5
  (v1.5.3 bug; fixed v1.5.4).
- 2026-12-13 ~15:4x UTC — v1.5.4 (double-run: refresh, then apply): stone
  RENDERS, NO CRASH. User report, verbatim: **"YES FINALLY i see it and NO
  CRASH"**.
- Pending user confirmations (docs/13 §9): stays completely still; fine-detail
  geometry/texture check; "BaiumStone" name tag renders.
