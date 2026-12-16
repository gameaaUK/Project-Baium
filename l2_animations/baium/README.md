# L2 Baium animations — extracted from the Lineage II (Kamael) client

Grabbed 2026-12-16 from the local L2 client at
`/home/archeage/AAemu/lineage/l2-kamael/DefaultComponent/Animations`
(UE1 packages, Game tag 200005 = Lineage II, package Ver 123/35) and
exported with **umodel** (UE Viewer, built from source — see
`../../tools/umodel-wrapper.sh` + `../../tools/BUILD_NOTES.md`).

## Files

| File | Source package / object | Size | md5 |
|---|---|---|---|
| `Baium_anim.psa` | LineageMonsters.ukx → MeshAnimation `Baium_anim` (export 463, offset 0x653959, serialized 0x51A4FA) | 14,459,112 B | 5105f30f101d3ae69e267fcee241b101 |
| `Baium_npc_anim.psa` | LineageNpcs.ukx → MeshAnimation `Baium_npc_anim` (export 237, offset 0x10D7B5F, serialized 0x2779) | 31,488 B | 5ef2d2bc32156de75c739776ba3e86b4 |
| `baium_m00.psk` | LineageMonsters.ukx → SkeletalMesh `baium_m00` (export 6829) | 290,576 B | 2156e0859ff67858b55a6030a70910e0 |

`baium_npc_m00` (LineageNpcs.ukx, export 1774) exports **byte-identical** to
`baium_m00.psk` (same md5) — one copy is kept.

These are the only four Baium objects in the whole Animations folder
(verified by listing all 20 .ukx packages: 31,920 entries, grep 'aium').
`Baium_anim` is the full raid-boss animation set; `Baium_npc_anim` is the
small NPC variant (idle-type set, 31 KB).

## Re-extract (if ever needed)

```sh
cd <client>/DefaultComponent/Animations
umodel-wrapper.sh -export -path=. LineageMonsters.ukx Baium_anim MeshAnimation
umodel-wrapper.sh -export -path=. LineageNpcs.ukx    Baium_npc_anim MeshAnimation
umodel-wrapper.sh -export -path=. LineageMonsters.ukx baium_m00 SkeletalMesh
# exports land under /home/archeage/UmodelExport/<Package>/<Class>/<Name>.{psa,psk}
```

(`-list` on each package shows the export table; the .ukx name tables are
obfuscated — plain `strings`/grep find nothing, umodel resolves them.)

## .psa format notes (umodel UE1 export)

- `ANIMHEAD` @0 (u32s @8..32: 0,0,0,0x01330006,0,0), `BONENAMES` @32.
- Bone table: 0x78 = **120 bones** — `Bip01`, `Bip01 Pelvis`, `Bip01 Spine`,
  `Bip01 Spine1`, `bip01 spine2` (lowercase in source!), …, `Bone101`,
  `Bip01 L Clavicle`, `Bip01 L UpperArm`, …
- Then ONE continuous keyframe stream for the whole MeshAnimation group —
  the .psa carries **no per-sequence name table**; individual L2 sequences
  (idle/attacks/death/…) are concatenated inside the group stream.
- Embedded sound-notify names found in the stream include `death`,
  `deathwait` (AnimNotify_Sound references; the client's MonSound3/ItemSound2
  sound packages are not present in this client copy, hence export warnings).
- The 120-bone L2 skeleton is the SOURCE of the project's retarget: the
  donor pipeline's `baium_retarget.glb` was built from `baium_npc_m00`
  (95-bone retarget), and the shipped `baium_awake.chr` has 94 bones.

## Using these

- View/bind: .psk + .psa are standard UE1 export formats (Blender's
  Unreal PSK/PSA importers, or UE Viewer itself).
- For the project pipeline (ArcheAge .cal/.caf or three.js previews), parse
  the .psa the same way the .caf files were parsed (see
  `docs/10-diagnosis-playbook.md` and the animated-preview builder
  `preview/make_preview_animated_html.py`): bone names above match the
  project's Bip01-space names; the cry→glb space mapping
  (q_glb = S⁻¹·q_cry·S, S = RotX(+90°); v_glb = (vx, vz, −vy)) applies to
  L2/UE1 quaternion+position streams as well once sequence boundaries are
  located in the stream.