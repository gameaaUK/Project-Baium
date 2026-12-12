# 05 — Export set and differential validation

## The export commands

Run from `lineage/baium/umodel_export/` with the wrapper (`tools/umodel-wrapper.sh`):

```bash
GAME_ROOT=/home/archeage/AAemu/lineage/l2-kamael/DefaultComponent
./umodel -path "$GAME_ROOT" -export -log Animations/LineageMonsters.ukx baium_m00      # awakened boss
./umodel -path "$GAME_ROOT" -export -log Animations/LineageNpcs.ukx   baium_npc_m00    # dormant statue (TARGET)
./umodel -path "$GAME_ROOT" -export -log Animations/LineageMonsters.ukx manadragora_m00 # control mesh
```

Each produces `<name>.gltf` + `<name>.bin`. Keep the logs — they are the serialization record (`umodel_baium.log`, 3719 lines with `-dump`).

Expected outputs (md5s pinned in `artifacts/BINARY_MD5_MANIFEST.txt`):

| File | Role |
|---|---|
| `baium_m00.gltf/.bin` | awakened boss mesh |
| `baium_npc_m00.gltf/.bin` | **dormant statue mesh — the target** |
| `manadragora_m00.gltf/.bin` | small control mesh (651 verts, 1048 tris, 72 joints, 1 material) |

## What the glTF contains (decoded + verified)

- **LOD0**: NumVerts = 4309, IndexCount = 20028.
- **2 primitives** (2 material subsets): `baium_t00` FirstIndex=0 NumFaces=4238; `baium_t01` FirstIndex=12714 NumFaces=2438.
- **205-joint skeleton**, standard Bip01 hierarchy, socket `e_bone` on the head bone.
- MeshOrigin {0,0,179}, MeshScale {1,1,1}, RotOrigin yaw 49152.
- Attributes: POSITION, NORMAL, TANGENT, JOINTS_0 (u16×4), WEIGHTS_0 (f32×4), TEXCOORD_0.
- Faces index **wedges**, which is why 4309 verts < 20028 indices — consistent with `RestoreLineageMesh()` (`03`).

## Differential validation (the key result)

```bash
md5sum baium_m00.bin baium_npc_m00.bin
# 7f3bd0c1258a56fa4c9b36294acc99ab  (both)
```

**The statue and the awakened boss export byte-identical geometry.** Differences are limited to:
- material names: `baium_t00`/`baium_t01` vs `dummy_material_0`/`dummy_material_1`,
- root node name.

The `dummy_material_*` names appear because `LineageNpcs.ukx` imports no Baium textures — the NPC package references materials it doesn't own. The texture truth lives in `LineageMonstersTex.utx` (`baium_t00/t01`), and umodel resolves those shaders when exporting the monster variant.

## Texture → primitive mapping (decision, SOLID)

Map `baium_npc_t00` → primitive 0 and `baium_npc_t01` → primitive 1, following the original UE2 section info (`baium_t00` = FirstIndex 0 subset, `baium_t01` = the rest). Do **not** substitute the awakened `_sp` masks for diffuse (standing rule; `_sp` = specular/blend masks).

## Validation script

`tools/phase11a_validate_gltf.py` checks the export programmatically (mesh count, primitive counts, accessor ranges, joint count/order, material list, texture references). Its output `phase11a_gltf_validation.json` lives beside the exports. Run it after ANY re-export — if the md5s change, something upstream changed and you must re-validate before proceeding.

## Pitfalls

1. **Export from the right package.** `baium_m00` (LineageMonsters.ukx) and `baium_npc_m00` (LineageNpcs.ukx) are different exports of shared geometry; the NPC one is what carries the statue material slots. Validate BOTH.
2. umodel auto-resolves imports across packages — the log shows every dependency it pulled (`LineageMonstersTex.utx`, `CubeMaps.utx`, `MonSound3.uax`). If a dependency is missing from the game root, the export silently loses that material/texture — check the log, don't assume.
3. The manadragora control exists to catch toolchain regressions: if manadragora's export changes (651/1048/72/1), the umodel build or game root changed — re-validate baium too.
4. Do not hand-edit the `.bin` — it is accessor-indexed; any geometry change must go through the writer chain (`08`), never a hex editor.
