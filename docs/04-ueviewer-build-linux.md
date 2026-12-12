# 04 — Building UE Viewer (umodel) from source on no-sudo Linux

UE Viewer (https://github.com/gildor2/UEViewer) is the reference implementation: it detects the Lineage 2 package variant (`Lineage2Ver` 28-byte header + XOR, `Ver: 123/35`, `Game: 200005`) and applies its own `GAME_Lineage2` / `RestoreLineageMesh()` branches. Building it once removes an entire class of parser guesswork.

## Location on this host

```
/home/archeage/AAemu/lineage/tools/ueviewer-build/
├── src/        the clone (HEAD a0bfb468d42be831b126632fd8a0ae6b3614f981) + build artifacts
├── sysroot/    extracted .deb tree (headers + libs, no sudo needed)
├── debs/       downloaded .deb files
└── umodel      wrapper script (tools/umodel-wrapper.sh in this repo)
```

## Build recipe (repeatable)

### 1. Clone + prerequisites

```bash
git clone --depth 1 https://github.com/gildor2/UEViewer.git src
cd src
# genmake refuses to run without these two generated/prereq files:
echo "#define GIT_REVISION $(git rev-list --count HEAD)" > UmodelTool/Version.h
perl Unreal/Shaders/make.pl          # generates Unreal/Shaders.h + shader headers
./Tools/genmake UmodelTool/umodel.project TARGET=linux64    # → /tmp/umodel.mak
```

### 2. Local sysroot (no sudo)

```bash
mkdir -p ../sysroot/debs && cd ../sysroot/debs
apt-get download libgl-dev libpng-dev libsdl2-dev libsdl2-2.0-0 \
  libx11-dev x11proto-dev libxext-dev libxrender-dev libpulse0 \
  libsamplerate0 libsndfile1 libflac12t64 libogg0 libvorbis0a libvorbisenc2 \
  libopus0 libmpg123-0 libmp3lame0 libwayland-client0 libxss1 libdecor-0-0 libasyncns0
for d in *.deb; do dpkg-deb -x "$d" ../; done
```

**Pitfalls:**
- `X11/Xatom.h` ships in **`x11proto-dev`**, not `libx11-dev`. SDL's `SDL_syswm.h` pulls it in; without it the build dies at `Unreal/TargaLoader`/X11 sources.
- Several single-header GitHub/GitLab/cgit fetches 404'd — `apt-get download` is the reliable path.
- oodle SDK is absent → the build auto-disables it. Harmless.

### 3. Patch the makefile

In `/tmp/umodel.mak`, extend the compile and link lines:

```
CPP  += -I$(SYSROOT)/usr/include -L$(SYSROOT)/usr/lib/x86_64-linux-gnu
LINK += -L$(SYSROOT)/usr/lib/x86_64-linux-gnu -Wl,-rpath,$(SYSROOT)/usr/lib/x86_64-linux-gnu \
        -Wl,--allow-shlib-undefined -Wl,--as-needed
```

`--allow-shlib-undefined` is required because the sysroot has runtime libs without their full dev closure.

### 4. Build

```bash
systemd-run --user --slice=apps.slice -p MemoryMax=24G -p Nice=10 make -f /tmp/umodel.mak -j 12
# ~2 minutes; produces src/umodel
```

### 5. Runtime wrapper (required)

RUNPATH does not cover transitive dependencies (e.g. `libpulse.so.0`), so always run through the wrapper — `tools/umodel-wrapper.sh`:

```bash
#!/bin/bash
export LD_LIBRARY_PATH=/home/archeage/AAemu/lineage/tools/ueviewer-build/sysroot/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
exec /home/archeage/AAemu/lineage/tools/ueviewer-build/src/umodel "$@"
```

Symlinks that were needed inside the sysroot lib dir: `libGL.so.1`, `libpng16.so.16`, `libSDL2-2.0.so.0`, `libpulsecommon-16.1.so`.

## Verifying the build

```bash
./umodel -path /home/archeage/AAemu/lineage/l2-kamael/DefaultComponent -export -log \
    Animations/LineageMonsters.ukx baium_m00
```

Expected log head (SOLID — this is the Lineage2 detection working):

```
Detected game root /home/archeage/AAemu/lineage/l2-kamael/DefaultComponent
Found 782 game files (456 skipped) in 7 folders at path "..."
Loading package: Animations/LineageMonsters.ukx Ver: 123/35 Names: 9846 Exports: 6870 Imports: 2155 Game: 200005
Export "baium_m00" was found in package "Animations/LineageMonsters.ukx"
Loading SkeletalMesh baium_m00 from package Animations/LineageMonsters.ukx
```

It also resolves cross-package imports automatically (`SysTextures/LineageMonstersTex.utx` shaders `baium_t00/t01`, `Baium_anim` MeshAnimation, `MonSound3.uax`). Unknown-class warnings (`AnimNotify_*`, `Sound`) are expected noise.

Add `-dump` to get the full serialization trace into the log (used for the format forensics in `03`; the baium log is 3719 lines).

Export writes `<name>.gltf` + `<name>.bin` into the CWD — see `05` for the export set and validation.
