# 00 — Project overview

## Goal

Port the **original dormant/petrified stone Baium** (Lineage 2 NPC 29025, the statue that awakens into the boss) into the ArcheAge 1.2 CryEngine client as the project's first finished character.

**Statue-first**: the dormant stone statue (stone materials, dormant pose, waiting animation) is the first release. The **awakened** Baium (combat animations, awakened materials) is stage 2. Both assets share ONE recovered geometry — this is a deliberate architectural decision so the awakening sequence can be added later without maintaining two independently reconstructed models:

- **Baium Statue** — first release. Stone materials, dormant pose, waiting animation.
- **Baium Awakened** — stage 2. Awakened materials, combat animations, original boss appearance.

## Why this was hard (read this before debugging anything)

The source assets are **UE2.5 (Unreal Engine 2.5) Lineage 2 packages** — a format with no mainstream tooling. The mesh data does not store face-ordered positions in an obvious array. Early efforts burned many iterations on *geometric scoring* (guessing vertex strides by bounding-box fit) and were fooled: several "known-good" landmarks turned out to be wrong (see `03-ue25-mesh-format.md`, §The trap). The breakthrough was stopping heuristics and using **UE Viewer (gildor2/UEViewer) built from source**, which natively understands the Lineage 2 package variant and implements the mesh restoration (`RestoreLineageMesh()`) in C++. Everything downstream (Blender → CryEngine `.chr` → client pak) consumes UE Viewer's glTF export.

## Pipeline architecture

```
Pipeline B (this repo — asset reconstruction)
  L2 .ukx packages ──XOR──▶ UE2.5 structs ──umodel──▶ glTF ──▶ Blender GLB/BLEND
       ──▶ chr_writer.py ──▶ baium_statue.chr ──▶ pak_add.py ──▶ game_pak ──▶ client test

Pipeline A (CryEngine-side track — SEPARATE, keep untouched)
```

The two pipelines must not interfere: Pipeline B produces assets; Pipeline A consumes/converts engine-side.

## Phase timeline (what happened, in order)

| Phase | What | Status |
|---|---|---|
| 0 | Live test NPC 8000012 (Baium, juggernaut placeholder model 586), spawn + SQL + boss AI on the server | DONE (untouched since) |
| — | Asset discovery: locate baium meshes/textures/anims across L2 packages; statue↔awakened share geometry (97.9% byte-identical, +46 offset); `_sp` ≠ diffuse | DONE |
| — | XOR crack of `.ukx/.usx/.utx`; UE2.5 structure research from UE Viewer source; compact-int format | DONE (`02`, `03`) |
| — | Geometric-scoring trap: stride scanners, bbox fits, false landmarks — all ruled out | CLOSED as method (`03`) |
| — | Build UE Viewer from source on no-sudo Linux; export glTF; differential validation | DONE (`04`, `05`) |
| 11 | Blender validation + stone material restore + previews (27/27 checks) | DONE (`06`) |
| 12 | CryEngine `.chr` research + from-scratch writer; independent round-trip 0 mismatches | DONE (`07`, `08`) |
| 13 | Windows client integration: test package, pak install/restore, DB migration, test NPC 8000013, spawn swap | DONE — client showed yellow ball |
| 13b | Diagnosis + fix: PhysicalProxies chunk restored, `.cal`/`.bonelodxml` added; package = 8 files; server-verified | BUILT — **awaiting client test** |

## Acceptance criteria (Phase 13, verbatim intent)

The dormant Baium must render in the actual ArcheAge 1.2 Windows client with:

- original proportions, original stone textures, correct orientation,
- correct material assignments (both subsets), correct skeletal deformation,
- no missing assets, no client instability.

Geometry must be reconstructed from the actual serialized relationships — **not** validated by bounding box or vertex count alone. Every test reported PASS / FAIL / NOT TESTED.

## Failure classification (use these letters in reports)

- **A** — character definition failure (`.cdf` / DB / model resolution)
- **B** — `.chr` parsing failure
- **C** — material/shader failure
- **D** — texture path failure
- **E** — skeleton/skinning failure
- **F** — client PAK/cache issue

## Where things live (host: `archeage`, Linux, no sudo)

```
/home/archeage/AAemu/lineage/
├── l2-kamael/DefaultComponent/     L2 game files (the umodel game root; 782 files, 7 folders)
├── tools/
│   ├── ukx-skeletal-inspector/     Python package parser + probe battery + ue2-reference/ (UE Viewer sources)
│   ├── ueviewer-build/             src/ sysroot/ debs/ + umodel wrapper script
│   └── chr-tools/                  Cryengine-Converter (built), Cryengine-Reimporter (rejected)
└── baium/
    ├── umodel_export/              glTF exports + umodel logs (source of truth for geometry)
    ├── original/                   juggernaut_warrior reference character (.chr/.cdf/.mtl/.cal/.bonelodxml)
    ├── statue/                     Phase 11 Blender outputs + test_package/ + windows_install/
    └── chr_test/                   chr_writer.py + produced baium_statue.chr + reports
/home/archeage/AAemu/AAEmu-1.2-Rust/   game server + client (rust/crates/aaemu-game/app/...)
```

## Next action (at time of writing)

Client-side: `restore_baium_statue.cmd` → `install_baium_statue.cmd` (8 entries) → restart client → `/spawn npc 8000013`. Control test: `/spawn npc 8000012` (juggernaut model) — if that renders, the client pipeline is proven and any remaining fault is in the Baium assets. See `09` and `10`.
