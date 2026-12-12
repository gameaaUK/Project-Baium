# 01 — Environment and tools

**Path caveat:** every `/home/archeage/...` path in this repo's docs is the original host's layout — substitute your own root on a new machine. `docs/12-fresh-install-runbook.md` is the new-machine entry point. Baseline numbers elsewhere (fileCount 218068, DB max-ids) are pinned to the 2026-11-21.2 official client; re-derive them if your client build differs.

## Hosts

| Machine | Role | Notes |
|---|---|---|
| Linux dev box (user `archeage`) | All reconstruction work: parsing, umodel, Blender, `.chr` writer, game server | **No sudo.** Dev headers must come from `.deb` extraction into a local sysroot. |
| Windows client machine | Runs the actual ArcheAge 1.2 client | Client at `D:\SSH Archeage\AA1.2_client\ArcheAge_1.2\`. Only the user can test here — every client claim is NOT TESTED until they report back. |

## Required tooling

| Tool | Version / path | Acquisition on this host |
|---|---|---|
| Python | `/home/archeage/miniconda3/bin/python` (use this for PIL/struct work; system python may lack deps) | preinstalled |
| Blender | 4.4.3 at `/home/archeage/blender/blender` | preinstalled; run with `blender -b -P script.py` |
| git + credentials | `~/.git-credentials` holds a `github_pat_…` token for `github.com`; repo-local identity `hermes-agent <hermes-agent@localhost>` | `gh` CLI itself is NOT logged in — use the token from `~/.git-credentials` for API calls (`curl -H "Authorization: token $TOKEN"`) |
| .NET SDK | `/home/archeage/.dotnet` (net9.0) | needed for Cryengine-Converter; set `DOTNET_ROOT=/home/archeage/.dotnet` and `DOTNET_ROLL_FORWARD=Major` |
| UE Viewer (umodel) | built from source → `lineage/tools/ueviewer-build/` (wrapper `umodel`) | see `04-ueviewer-build-linux.md` |
| Cryengine-Converter | `lineage/tools/chr-tools/Cryengine-Converter`, built linux-x64, 0 errors | `git clone https://github.com/Markemp/Cryengine-Converter`; build with local sysroot deps |
| game server | AAEmu-1.2-Rust, watchdog-managed `aaemu-game`; ports 1237/1250/1280 | `systemctl --user` style watchdog restores it; logs at `/home/archeage/AAemu/logs/game.log` |
| sqlite3 | via Python (`compact.sqlite3` on server AND client) | both DBs carry the migration rows |

## No-sudo build pattern (reuse this everywhere)

When a `-dev` package is missing and there is no sudo:

```bash
mkdir -p sysroot/debs && cd sysroot/debs
apt-get download <pkg1> <pkg2> ...          # fetch .debs without installing
for d in *.deb; do dpkg-deb -x "$d" ../; done   # extract into local sysroot
# then point the build at it:
#   -I$SYSROOT/usr/include  -L$SYSROOT/usr/lib/x86_64-linux-gnu  -Wl,-rpath,$SYSROOT/usr/lib/x86_64-linux-gnu
```

Pitfalls learned the hard way:
- `X11/Xatom.h` is in **`x11proto-dev`**, NOT `libx11-dev`. Several upstream fetch attempts 404'd before this was found.
- GitHub/GitLab/cgit raw-file fetches for single headers are unreliable — prefer `apt-get download`.
- Run heavy builds in a scoped slice so they don't fight the desktop:
  `systemd-run --user --slice=apps.slice -p MemoryMax=24G -p Nice=10 make -j 12`

## Directory conventions

```
lineage/l2-kamael/DefaultComponent/   ← the L2 "game root" umodel scans (782 files, 7 folders)
lineage/tools/<tool>/                 ← one dir per tool; keep build inputs (src/, sysroot/, debs/)
lineage/baium/umodel_export/          ← glTF exports (source of truth for geometry)
lineage/baium/original/               ← reference character (juggernaut_warrior) ground truth
lineage/baium/statue/                 ← Phase 11+ outputs; test_package/; windows_install/
lineage/baium/chr_test/               ← .chr writer + its outputs + reports
```

Rule: **new findings get new files.** Probes are named `probe_phaseN*.py` with `*_out.txt` dumps beside them. Nothing is overwritten once it has been cited in a report.

## Scripts shipped in `tools/` (this repo)

| Script | Purpose | Doc |
|---|---|---|
| `umodel-wrapper.sh` | runs the source-built umodel with correct `LD_LIBRARY_PATH` | 04 |
| `phase11a_validate_gltf.py` | validates exported glTF (meshes, accessors, joints, materials) | 05 |
| `statue_blender.py` | Blender: import GLTF, restore stone materials, export GLB/BLEND, render previews | 06 |
| `uv_layout_render.py` | PIL-based UV layout renderer (Blender's own exporter renders blank in background mode) | 06 |
| `build_statue_package.py` | assembles the client test package dir | 09 |
| `chr_struct_dump.py` | dumps `.chr` chunk tables / record layouts (ground-truth tool) | 07 |
| `bone_compat_report.py` | compares L2 skeleton vs ArcheAge skeleton (Phase 12C) | 07 |
| `chr_writer.py` | GLB → CryEngine `.chr` writer (the core artifact) | 08 |
| `render_chr_validation.py` | re-imports the written `.chr` (via converter round-trip) into Blender and renders | 08 |
| `pak_add.py` | WIBO game_pak tool: `add / manifest / verify / restore` | 09 |
| `migrate_baium_statue_db.py` | reversible DB migration (actor_models/models/npcs) | 09 |
| `audit_phase13.py` | 23-check package audit (structure, deps, md5s, manifest) | 09 |
| `install_baium_statue.cmd` / `restore_baium_statue.cmd` | Windows install / rollback wrappers (manual path) | 09 |
| `../patcher/BaiumPatcher.cmd` + `../patcher/patcher.py` | **double-click auto-patcher**: self-update + pak sync + DB migration + verify, one idempotent run | 09 |
