# 07 — Phase 12: CryEngine `.chr` research (ground truth + tooling survey)

Before writing a `.chr`, establish ground truth from a character the ArcheAge 1.2 client definitely renders, and survey what existing tooling does.

## Ground truth: `juggernaut_warrior`

Reference character extracted from the live game_pak into `lineage/baium/original/`:

| Property | Value |
|---|---|
| Magic | `CryT` (CryTek), FileType `0xFFFF0000`, **version `0x745`** |
| File | 837 KB, **21 chunks** |
| Header | 24 B; chunk-table entries **20 B** each (`type u32, ver u32, offset u32, id i32, size u32`) — NOT 24 B (first wrong assumption, corrected) |
| Geometry | 7420 verts, 10216 tris, 112 joints |
| Material | `SubMtl1`, shader `HumanSkin` |
| Companion files | `.cdf`, `.mtl`, `.cal`, `.bonelodxml` (+ `_df/_sp/_ddn` textures), LOD `.chr` variants |

Chunk type catalog (from the reference + 500-file scan):

| id | type | meaning |
|---|---|---|
| 0 | `0xCCCC0013` | SourceInfo (NO embedded header — every other chunk has a 16 B embedded header: type/ver/offset/id) |
| 2 | `0xCCCC000E` | Timing |
| 4,5 | `0xCCCC0014` | MtlName ×2 |
| 21 | `0xACDC0000` | CompiledBones (324 B/record; `crc32(name)` at +208) |
| 22 | `0xACDC0001` | CompiledPhysicalBones (152 B/record) |
| **23** | **`0xACDC0003`** | **PhysicalProxies — present in 392/500 sampled monster `.chr`; every absence is an `_lod1/_lod2` file → main skeletal `.chr` files effectively always carry it** (this was the Phase-13b fix; see `08`) |
| 24 | `0xACDC0002` | MorphTargets |
| 25 | `0xACDC0005` | IntSkinVertices (40 B/record) |
| 26 | `0xACDC0004` | IntFaces (u16 triangles) |
| 27 | `0xACDC0006` | Ext2IntMap |
| 28 | `0xCCCC0015` | MeshSubsets |
| 29 | `0xCCCC0017` | (trailing u16 list — see `08`) |
| 30–35 | `0xCCCC0016` | DataStreams ×6: VERTICES/NORMALS (12 B), UVS (8 B), INDICES (u16), TANGENTS (16 B: T+B+signs i16), BONEMAP (8 B: 4×u8 bones + 4×u8 weights) |
| 36 | `0xCCCC0000` | Mesh (Node) |
| 37 | `0xCCCC000B` | (tail chunk, ver `0x823`) |

`tools/chr_struct_dump.py` parses all of this from any `.chr` — run it on the reference first, always.

## The bone-link discovery (critical)

The stable link between render bones and physical bones is **`crc32(bone_name)` stored at +208 of each 324 B record — NOT positional index.** The reference orders physical bones differently from render bones; all 112 physical ControllerIDs are members of the render-bone CRC set, but indices disagree. Any tooling that matches bones by index will silently corrupt skinning. (This also fixed a false self-test failure: the invariant was wrong, not the data.)

## Tooling survey (what exists, what it does)

| Tool | Verdict |
|---|---|
| **Markemp/Cryengine-Converter** (`lineage/tools/chr-tools/Cryengine-Converter`) | Reads `.chr` → glTF/OBJ etc. **Write path for `.chr` throws `NotImplementedException`** — read-only. Still valuable as an *independent validation oracle* (round-trip our written `.chr` through it). Build: local sysroot deps + `DOTNET_ROOT=/home/archeage/.dotnet`, `DOTNET_ROLL_FORWARD=Major`; linux-x64, 0 errors. |
| **Strawberry-devs/Cryengine-Reimporter** | Re-imports into an *existing template* `.chr` — same topology only. Baium has different topology → **rejected as the writer base.** |
| Modern CryEngine SDK docs | Not authoritative for ArcheAge 1.2 — the client is v`0x745`; actual client assets are the ground truth. Do not invent headers/offsets from SDK docs. |

**Decision: from-scratch writer** (`tools/chr_writer.py`, doc `08`) modeled chunk-for-chunk on the reference, with the Converter as independent oracle.

## `.cdf` / `.mtl` conventions (mirror the reference exactly)

- `.cdf` (255 B for Baium): XML `<CharacterDefinition>` whose `Model File` attribute points at the `.chr` — **client-relative path WITHOUT the `game/` prefix**; plus an (empty for us) `AttachmentList` and zeroed `ShapeDeformation`.
- `.mtl`: sub-material list (`SubMtl1`, `SubMtl2` for Baium's 2 subsets); texture paths inside are also **without** the `game/` prefix, while game_pak entry names **carry** it. Both conventions match the juggernaut reference exactly — get this wrong and you get failure class D (texture path).
- `.cal` (428 B): text config — `$AnimEventDatabase`, `$SoundEventDatabase`, `$TracksDBH` (all `animations\monster\<name>\…`) + `$Include = objects\characters\global_monster.cal` / `global_monster_weapon.cal`. Not universal (292/349 monster dirs) — but the `.cal`-less monsters (starfish, flamingo) have **no `.chr` at all**, so for skeletal characters keep it.
- `.bonelodxml`: per-bone distance-culling config (XML `NodeName` entries). Clone of the reference is acceptable; unmatched bone names are ignored by the client (best-effort, untested).

## Skeleton compatibility (Phase 12C summary)

Baium: 205 bones (L2 `Bip01` hierarchy + cosmetic `BoneNN` bones). ArcheAge juggernaut: 108/112. `tools/bone_compat_report.py` classifies each Baium bone: exact match / case-only / rename / cosmetic. **Do not discard the 98 cosmetic `BoneNN` bones** — they are still skin-weighted; bone records are variable-length 324 B so 205 fits with headroom. The full hierarchy is retained; the client format was not proven to require reduction.
