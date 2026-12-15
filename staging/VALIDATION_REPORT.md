# VALIDATION REPORT — staging package (Phase 3C.1 approval)

Package: /home/archeage/AAemu/lineage/baium/awakened_boss/staging/
Date: 2026-12-15

## Checks

[PASS] converter round-trip on staged .chr: rc=0 glb=['baium_awake.glb']
[PASS] chr_validate_baium on staged .chr: verdict=PASS bones=94 crc_link=94/94 isv={'verts': 4321, 'nan': 0, 'bone_refs_ge94': 0, 'unweighted': 0, 'weight_sum_off': 0, 'bounds_min': [-5.9, -5.9, -5.9], 'bounds_max': [5.542, 5.542, 5.542]}
[PASS] chr_struct_dump chunk table: rc=0
[PASS] .chr MtlName chunks = ['baium_awake', 'baium_awake'] (must resolve baium_awake.mtl in package)
[PASS] .chr Node chunk name = 'baium_awake' (must equal the material name — v1.5.8 invariant)
[PASS] CDF Model File = 'objects/characters/monster/baium/baium_statue/baium_awake.chr' resolves in package: True
[PASS] CDF AttachmentList BoneNames ['item hand r', 'item hand l'] all exist among the .chr 94 bones: True
[PASS] MTL SubMaterials=2 shaders=['HumanSkin', 'HumanSkin']
[PASS] MTL package-relative texture refs resolve: 8 refs, missing=[]
[INFO] MTL client-global refs (pak-resolved): ['textures/cubemaps/sunol_cubemap.dds', 'textures/cubemaps/sunol_cubemap.dds']
[PASS] baium_awake.cal byte-identical to donor stonegolem.cal
[PASS] CAL target in game_pak: animations\monster\stonegolem\event_database.animevents (11624 B)
[PASS] CAL target in game_pak: animations\monster\stonegolem\sound_event_database.animevents (13219 B)
[PASS] CAL target in game_pak: animations\monster\stonegolem\stonegolem.dbh (165804 B)
[PASS] CAL target in game_pak: objects\characters\global_monster.cal (7359 B)
[PASS] CAL target in game_pak: objects\characters\global_monster_weapon.cal (4327 B)
[PASS] client-global sunol_cubemap.dds present in game_pak
[PASS] donor stonegolem.cal present in game_pak (provenance)
[PASS] baium_awake_t00_df.dds: md5=58a4973b.. size=1398232 DXT5=True mips=True trailer=True alpha255=True
[PASS] baium_awake_t01_df.dds: md5=938723d2.. size=1398232 DXT5=True mips=True trailer=True alpha255=True
[PASS] baium_awake_t00_spec.dds: md5=2bef3189.. size=1398232 DXT5=True mips=True trailer=True alpha255=True
[PASS] baium_awake_t01_spec.dds: md5=acd7ade3.. size=1398232 DXT5=True mips=True trailer=True alpha255=True
[PASS] baium_awake_ddn.dds: md5=ec33cd99.. size=1398232 DXT5=True mips=True trailer=True alpha255=True
[INFO] .dbh probe (165804 B): donor-name crc32 hits 82/94, renamed-name crc32 hits 40/94; raw-name hits donor 0/94, renamed 0/94
[INFO] renamed-vs-donor bone names: 47 differ (e.g. ['B EChainR 01', 'B EChainR 02', 'B EChainL 01', 'B EChainL 02']) — animation track linkage for these bones is the Phase-18 open item; body (Bip01 *) names are unaffected
[PASS] staged .chr md5 4e0541fa1bc92e9d541a58ec65f7ef25 == Phase 3A 4e0541fa1bc92e9d541a58ec65f7ef25

## Verdict: PASS (0 failures)


## Package contents (final tree, md5-verified with `md5sum -c MANIFEST.md5`)

- MANIFEST.md5 (md5sum-compatible, 19 asset/evidence files)
- VALIDATION_REPORT.md (this file)
- objects/characters/monster/baium/baium_statue/baium_awake.chr (551,702 B, md5 4e0541fa1bc92e9d541a58ec65f7ef25 — BYTE-IDENTICAL to Phase 3A)
- objects/characters/monster/baium/baium_statue/baium_awake.mtl (2,504 B, md5 84bf7a88a02d613f628675d52083d187 — unchanged)
- objects/characters/monster/baium/baium_statue/baium_awake_t00_df.dds (1,398,232 B, md5 58a4973b17190588bc1d3bf7bdb9d673 — APPROVED corrected)
- objects/characters/monster/baium/baium_statue/baium_awake_t01_df.dds (1,398,232 B, md5 938723d20a63d2971b5e429a8b22dc1c — APPROVED corrected)
- objects/characters/monster/baium/baium_statue/baium_awake_t00_spec.dds (md5 2bef318967d90be10e250c49488bbbbb — shipped original)
- objects/characters/monster/baium/baium_statue/baium_awake_t01_spec.dds (md5 acd7ade3969613c36ae087c3ab528ddd — shipped original)
- objects/characters/monster/baium/baium_statue/baium_awake_ddn.dds (md5 ec33cd991ab5ab1bd5635b40ce6a96b7 — shipped original)
- objects/characters/monster/baium/baium_statue/baium_awake.cdf (516 B, md5 dc4ae59fbb674644a47bf333533e51f0 — BUILT: v1.5.15 proven pattern, Model repointed to baium_awake.chr, AttachmentList BoneNames 'item hand r'/'item hand l' matched to the .chr's actual bone names)
- objects/characters/monster/baium/baium_statue/baium_awake.cal (384 B, md5 dc95c9c32f2601ff486dcf28ee3c8e1f — BUILT: byte-copy of donor stonegolem.cal; donor anim binding, all 5 targets pak-verified)
- reference/stonegolem.cal + reference/stonegolem.dbh (pak provenance copies; dbh md5 fbe320ad6e27161ed1835263cf4a0fd2)
- reference/validation/ (converter.log, validator.log, structdump.log, baium_awake_validation.json — fresh evidence)
- scripts/ (build + validate + pak-list — reproducibility)

## Not touched (per brief)
- game_pak (read-only listing/verification)
- live + client databases (read-only queries)
- ActorModels: none registered
- NPCs 8000013-8000018: untouched
- patcher assets: untouched (staging is isolated)
- Stonegolem originals (donor/): untouched (read-only)
- original source textures (awakened_static/, awakened_boss/ DDS): untouched

## Open items carried (not resolved in this phase)
- Phase-18 open item 1 — NOW WITH EVIDENCE: the .dbh probe shows stonegolem.dbh
  links bones by crc32(bone name) (0 raw-name hits; donor underscore names hit
  82/94, of which 42 are prop/chain bones WITH tracks; the renamed space names
  add 0 hits — only the 40 shared body bones link). Consequence: under donor
  animation the 42 renamed prop/chain bones (item hands, B gear, chains,
  EChains) stay in bind pose; the body (Bip01 spine/arms/legs/head, 40 track
  bones) animates. Resolution options at the next stage: re-retarget preserving
  donor-exact names (preferred per references/blender-retarget.md) or accept
  static prop bones. The staged .chr stays byte-identical to Phase 3A per brief.
- .bonelodxml: donor stonegolem.bonelodxml (5070 B, md5 4925ecaa8be6ff1c15bc2714017d6c53, in pak) is the candidate for the 94-bone skeleton; NOT included per the brief list — decide at the registration step.
- Client test (Windows) remains the final gate; nothing registered yet.

## Addendum — MeshSubsets STOCK-LAYOUT FIX (v1.5.22, 2026-12-15, operator highest priority)

baium_awake.chr MeshSubsets forced to the exact layout that fixed the static
stone (v1.5.3): Flags=0 + the same two 36B records verbatim, bone array and
count dropped, nothing after. Was: Flags=2 + 2 records + 49-bone u16 array +
ZERO tail (206 B chunk — the stone-crash hybrid shape). Now: 104 B chunk —
identical layout to the proven baium_statue.chr (v1.5.5) and the 4/4 stock
cgf:// PrefabModel convention. File 551,702 -> 551,600 B (-102).
md5 4e0541fa1bc92e9d541a58ec65f7ef25 (Phase 3A) -> b162cfeafae19b6888a8402c892e637e.
The .chr is therefore NO LONGER byte-identical to Phase 3A — it is Phase 3A +
this correction; pre-fix backup kept as baium_awake.chr.bak-meshsubsets-prefix-
20261215 (md5 4e0541fa = the Phase-3A bytes). Tool: tools/fix_chr_meshsubsets.py
(generic; rebuilds the file, preserves the SourceInfo no-header exception and
trailing padding; asserts every other chunk payload byte-identical — it did).

Re-validation (offline, 2026-12-15): chr_struct_dump 21 chunks all in bounds,
FileVersion 0x745; cgf-converter round-trip rc=0 (known 'camera Self-reference'
warning = the documented converter quirk); chr_validate_baium VERDICT PASS —
94 render + 94 physical bones, crc32 linkage 94/94, isv audit 4321 verts /
0 NaN / 0 unweighted / weights normalized; records verified verbatim
[(0,12714,0,2643,0),(12714,7314,2643,1678,1)] = the umodel sections
(12714+7314=20028 indices, 2643+1678=4321 verts, MatID 0/1).

Test impact: 8000019's registration is UNCHANGED (T1 chr-direct shape, zero
stances inherited); the corrected .chr is the single changed variable for the
next isolated client test. Suspect ranking after this fix: if it still crashes,
game_stances-zero (T2) is next; the MeshSubsets hybrid is now corrected.

## Addendum — MeshSubsets comparison vs working stock characters (2026-12-15, pre-8000019 authorization)

Quick safety comparison requested before the isolated 8000019 test. MeshSubsets
chunk (0xCCCC0017) layout decoded: 16B embedded header + [Flags u32][Num u32]
[8B skip][Num x 36B records] and, when Flags=2, [count u32][u16 bone array]
[tail]:

| .chr | Flags | Num | records | bone array | tail |
|---|---|---|---|---|---|
| stonegolem.chr (12 live NPCs) | 2 | 1 | 36B | 74 x u16 | 108 B |
| juggernaut_warrior.chr (ref) | 2 | 1 | 36B | 89 x u16 | 78 B |
| baium_statue.chr (v1.5.5 fixed) | 0 | 2 | 72B | none | none (104 B total) |
| baium_awake.chr (STAGED) | 2 | 2 | 72B | 49 x u16 | 0 B |

Findings: every working stock Flags=2 .chr carries a tail (stonegolem 108 B /
juggernaut 78 B — the last 32 bytes are IDENTICAL between the two: editor
metadata, not geometry). The proven .cgf-path convention is Flags=0 + records.
The staged .chr is Flags=2 + array + ZERO tail — the exact hybrid shape that
crashed the stone .cgf (client branches on Flags=2, reads past the chunk end;
page-aligned 0xC0000005). The converter stops after the records, so offline
validation cannot see it. Per authorization the .chr was NOT modified (stays
byte-identical to Phase 3A); the 8000019 client test is the decider:
RENDERS -> actor path tolerates the no-tail hybrid; CRASHES -> tail-append or
Flags=0 conversion is the next candidate (in-place chunk surgery, not a
rebuild). Also noted: the staged file's array count (49) is below the donor's
(74) — the array semantics (weighted-bone subset) were not fully decoded;
records themselves verify correct (FI/NI/FV/NV/MatID match the umodel sections:
12714/7314 indices, 2643/1678 verts, MatID 0/1).
