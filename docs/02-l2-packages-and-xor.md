# 02 — Lineage 2 packages and the XOR crack

## What the source assets are

The dormant Baium lives in the client-side data of Lineage 2 (Kamael era, package version `Ver: 123/35`, `Game: 200005`):

| Package | Contains | Used for |
|---|---|---|
| `Animations/LineageMonsters.ukx` | `baium_m00` (awakened boss mesh), `Baium_anim` (MeshAnimation), 6870 exports | awakened geometry + animations |
| `Animations/LineageNpcs.ukx` | `baium_npc_m00` (dormant statue mesh), 1775 exports | **statue geometry (the target)** |
| `SysTextures/LineageMonstersTex.utx` | `baium_t00`, `baium_t01` shaders/textures, `baium_t00_sp`, `baium_t01_sp` | stone textures |
| `SysTextures/CubeMaps.utx` | cube maps | shading context only |
| `Sounds/MonSound3.uax` | Baium sounds | stage 2 |

They sit under the L2 game root `lineage/l2-kamael/DefaultComponent/` (the directory umodel auto-detects — 782 game files in 7 folders).

The statue and the awakened boss **share geometry**: their exported binary buffers are byte-identical (md5 `7f3bd0c1258a56fa4c9b36294acc99ab`); only material names and the root node name differ. The raw packages differ by 97.9% bytes with a +46 offset — the statue is the same mesh with statue materials. This is why one reconstruction serves both stage-1 and stage-2 assets.

## The XOR crack (SOLID)

UE2.5 Lineage packages are XOR-obfuscated with a **28-byte header**:

```
body   = raw[28:]
key    = body[0] ^ 0xC1        # first plaintext byte of the UE magic
magic  = C1 83 2A 9E           # UE package magic — first 4 bytes after de-XOR must equal this
```

System packages use different keys: `.int` → `0xAC`, `.u` → `0x8C`.

Validation recipe (always do this after any change to the reader):

```python
raw = open(pkg, "rb").read()
body = raw[28:]
key = body[0] ^ 0xC1
plain = bytes(b ^ key for b in body[:4])
assert plain == b"\xC1\x83\x2A\x9E", plain.hex()
```

The same XOR scheme was validated against 7+ packages (baium, baium_npc, manadragora, lienrik, light_bringer, Great_white_shark, life_cubic, water.usx) via `ukx-skeletal-inspector/ukx_inspect.py` (pure-Python package parser: header decode, face-region autodetect, connectivity BFS, OBJ/JSON export). That inspector remains useful for byte-offset cross-checks — but for actual mesh extraction, umodel is the reference implementation (see `03`, `04`).

## Textures

- Statue diffuse: `baium_npc_t00` / `baium_npc_t01` — DXT1 1024², **100% opaque dark grey stone, RGB ≈ (60,58,51)**. The grey is intentional stone, NOT a texture-load failure.
- Awakened masks: `baium_t00_sp` / `baium_t01_sp` — these are **specular/blend masks, NOT diffuse**. Do not substitute them for the statue's diffuse maps (standing rule).
- Extraction path: locate texture exports inside the `.utx` (after de-XOR), pull the DXT blocks, wrap into `.dds` headers (`tools/make_dds.py` does this; DXT5 variants were generated for the client package).

## Materials and animations discovered

| Asset | Size | Notes |
|---|---|---|
| `Baium_npc_anim` | ~10 KB | wait-only animation (statue) |
| `Baium_anim` | ~5.3 MB | 19 combat animations (awakened) |
| statue materials | `baium_t00`/`baium_t01` (2 subsets) | mapped to the 2 glTF primitives — see `05` |
| awakened materials | distinct from statue's | stage 2 |

## Topology fact (was solved early, keep it)

Connectivity BFS (union-find, after fixing a merge bug): baium = **13 components**, largest 3290 (one body + 12 isolated tris); manadragora / lienrik / life_cubic = 1 component each. The mesh is coherent — fragmentation was never the problem, so don't go looking for it again.

## Pitfalls

1. **Do not trust offset landmarks inherited from earlier sessions.** Several famous ones (`faces@0x5E`, manadragora `points@0x1D061` / `faces@0xA7D0`) were invalidated by direct byte inspection — see `03`.
2. The 28-byte header is NOT part of the UE package; off-by-28 errors show up as "magic mismatch" or plausible-but-wrong parses.
3. `.ukx` = mesh/animation, `.utx` = texture, `.usx` = static mesh, `.u` = generic, `.int` = introspection. Same XOR, different keys for `.int`/`.u`.
4. Package `Ver: 123/35` + `Game: 200005` — umodel keys its Lineage2 branches off this; don't "fix" it to look like a standard UE2 package.
