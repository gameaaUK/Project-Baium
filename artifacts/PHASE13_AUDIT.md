# PHASE 13 AUDIT — baium_statue package vs juggernaut_warrior reference

Result: 23 PASS / 0 WARN / 0 FAIL

| Section | Check | Status | Detail |
|---|---|---|---|
| package | inventory | PASS | 13 files |
| package | filename case (all lowercase) | PASS | all lowercase |
| package | .mtl texture paths resolve | PASS | 10 refs OK (5 local + cubemap global) |
| package | .cdf Model File resolves | PASS | objects/characters/monster/baium/baium_statue/baium_statue.chr |
| package | baium_statue_df.dds | PASS | magic=b'DDS ' size=1398232 fourcc=b'DXT5' |
| package | baium_statue_sp.dds | PASS | magic=b'DDS ' size=1398232 fourcc=b'DXT5' |
| package | baium_statue_ddn.dds | PASS | magic=b'DDS ' size=1398232 fourcc=b'DXT5' |
| chr | baium chunk table in-bounds | PASS | 21 chunks |
| chr | reference chunk table in-bounds | PASS | 21 chunks |
| chr | chunk type sets | PASS | reference-only types: [] (PhysicalProxies 0xacdc0003 deliberately omitted — converter ignores it; client-tolerance is a test variable); baium-only: none |
| chr | chunk versions per type match reference | PASS | all shared types use identical versions |
| chr | file signature+version | PASS | baium sig=b'CryTek\x00\x00' ver=0x745 | ref ver=0x745 |
| chr | MtlName structure | PASS | baium=[{'id': 4, 'matType': '0x1', 'name': 'baium_statue', 'phys': '0x1000', 'kids': [5]}, {'id': 5, 'matType': '0x12', 'name': 'baium_statue', 'phys': '0xffffffff', 'kids': []}] | ref=[{'id': 4, 'matType': '0x1', 'name': 'juggernaut_warrior', 'phys': '0x1000', 'kids': [5]}, {'id': 5, 'matType': '0x |
| chr | Node references (ObjectNodeID->Mesh, MaterialID->MtlName) | PASS | baium={'name': 'baium_statue', 'ObjectNodeID': 36, 'ParentNodeID': -1, 'NumChildren': 0, 'MaterialID': 4, 'size': 220} | ref={'name': 'juggernaut_warrior', 'ObjectNodeID': 36, 'ParentNodeID': -1, 'NumChildren': 0, 'MaterialID': 4, 'size': 220} |
| chr | MeshSubsets contiguous + cover all indices | PASS | baium flags=2 subsets=[{'FirstIndex': 0, 'NumIndices': 12714, 'FirstVertex': 0, 'NumVertices': 2637, 'MatID': 0}, {'FirstIndex': 12714, 'NumIndices': 7314, 'FirstVertex': 2637, 'NumVertices': 1672, 'MatID': 1}] NumIdx=20028 | ref flags=2 nsub=1 (ref is single-material; baium 2-material is the intend |
| chr | subset MatIDs within .mtl sub-material range | PASS | MatIDs=[0, 1] (0-based -> SubMtl1/SubMtl2; reference convention MatID=0 for its single sub-material) |
| chr | bone names valid (<=47 chars, non-empty) | PASS | 205/205 |
| chr | bone crc32(name)@+208 (reference convention) | PASS | 205/205 (reference: 112/112) |
| chr | B2W rotation orthogonality ALL bones | PASS | 205/205 orthogonal (err<1e-3); reference bone0 err~1e-6 |
| chr | hierarchy: single root + ochild resolves (relative-parent convention) | PASS | roots=[0]; children-linked=152/152 |
| chr | IntSkinVertices weight sums == 1 | PASS | 4309/4309 ok, zero-weight rows=0 |
| chr | Mesh MinBound/MaxBound == vertex bounds | PASS | mesh=[-0.913, -0.411, -0.609]..[0.913, 2.669, 3.472] verts=[-0.913, -0.411, -0.609]..[0.913, 2.669, 3.472] (nv=4309) |
| pak | client-global dependencies exist in game_pak | PASS | {'game/textures/cubemaps/sunol_cubemap.dds': True, 'game/objects/characters/monster/juggernaut/juggernaut_warrior/juggernaut_warrior.cdf': True, 'game/objects/characters/monster/juggernaut/juggernaut_warrior/juggernaut_warrior.chr': True, 'game/objects/characters/monster/juggernaut/juggernaut_warrio |
| pak | baium_statue entries pre-existing? | INFO | 0 found (server game_pak was RESTORED to pre-install state: none) |

## ArcheAge-specific conventions the converter does NOT validate (reviewed manually)

1. **PhysicalProxies chunk (0xACDC0003, ref id 23)** — omitted in baium_statue.chr.
   The converter ignores it; whether the client requires it is a TEST VARIABLE
   (failure class B if the client aborts on a missing chunk; easy to add later —
   the reference's chunk is 570 B of opaque counts).
2. **Bone-name case conventions** — the AA client matches animation/LOD bones by
   EXACT case (juggernaut: `Bip01 Head`, `Bip01 Spine1`). The L2 statue skeleton
   carries `Bip01 head`, `bip01 spine2`, `BoneNN` extras. For a STATIC bind-pose
   statue with no .cal animation set this should not matter; if the client
   requires specific bones (camera/eye/weapon sockets) it may warn or ignore.
   Stage-2 rename map is specified in statue/bone_compat_report.md.
3. **No .cal/.dbh/.bonelodxml** — the reference character has an animation
   config + per-bone LOD xml. The statue package has neither. Expected outcome:
   static bind-pose render (desired). If the client HARD-REQUIRES a .cal, the
   failure shows as class A (character definition) — mitigate by cloning the
   juggernaut .cal with retargeted track names (stage 2).
4. **MtlName child reference** — baium id4(matType 0x1)->[5], id5(matType 0x12)
   mirrors the reference exactly ✓ (checked above).
5. **SourceInfo payload** — baium carries `path\0 date\0` (89 B); the reference
   additionally carries an author field (120 B). The converter tolerates both;
   metadata-only chunk, low risk (class B only if the client parses strictly).
6. **ExportFlags/Timing copied verbatim from the reference** — includes the
   reference's "RCVer:1.4" string and GlobalRange; byte-identical convention ✓.
7. **FAT entry extras** — the 5 spare FAT slots in game_pak are named
   `__unused__`; the installer appends at end (fileCount+1) instead of reusing
   them, mirroring aapak add_as_new_file append semantics. extraFileCount
   unchanged. Proven reversible on the real 24.9 GB pak (Phase 13 step 3).
8. **Texture path prefix** — pak entry names carry the `game/` prefix; .mtl/.cdf
   internal paths do NOT (client-relative from the pak root). Both conventions
   match the reference exactly ✓.

