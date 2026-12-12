#!/usr/bin/env python3
"""build_statue_package.py — PHASE 12E/12F: assemble the dormant-Baium test
asset package in ArcheAge 1.2 client layout.

Outputs (under statue/test_package/objects/characters/monster/baium/baium_statue/):
  baium_statue.chr   (copied from chr_test — the PHASE 12D prototype)
  baium_statue.mtl   (stone material, HumanSkin shader, 2 sub-materials matching
                      the .chr's 2 mesh subsets / MatID 0+1)
  baium_statue.cdf   (character definition; statue => empty attachment list)
  baium_statue_df.dds  (grey stone diffuse, DXT5, from baium_npc_t00.png)
  baium_statue_sp.dds  (flat dark-grey specular — stone is matte)
  baium_statue_ddn.dds (flat normal map 128,128,255 — no baked detail yet)
  README.md

Textures are generated with make_dds.py against the juggernaut_warrior_df.dds
template so every DDS is byte-size-identical to the client convention
(128B header + DXT5 mip chain + 8B "CExtCEnd" trailer).

usage: python3 build_statue_package.py
"""
import os, shutil, subprocess, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))          # .../lineage/baium
BAIUM = ROOT
CHR_SRC = os.path.join(ROOT, "chr_test/baium_statue.chr")
TEMPLATE_DDS = os.path.join(BAIUM, "original/juggernaut_warrior_df.dds")
STONE_PNG = os.path.join(BAIUM, "textures/baium_npc_t00.png")
MAKE_DDS = os.path.join(BAIUM, "make_dds.py")

PKG = os.path.join(HERE, "test_package")
OBJREL = "objects/characters/monster/baium/baium_statue"
DEST = os.path.join(PKG, OBJREL.replace("/", os.sep))
os.makedirs(DEST, exist_ok=True)

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("CMD FAIL:", " ".join(cmd)); print(r.stdout[-800:]); print(r.stderr[-800:])
    return r

# ---- 1. copy the .chr ----
shutil.copyfile(CHR_SRC, os.path.join(DEST, "baium_statue.chr"))
print("copied baium_statue.chr", os.path.getsize(os.path.join(DEST,"baium_statue.chr")), "bytes")

# ---- 2. generate textures ----
TMP = os.path.join(HERE, "_texgen"); os.makedirs(TMP, exist_ok=True)

# diffuse: the stone PNG as-is
run([sys.executable, MAKE_DDS, STONE_PNG, TEMPLATE_DDS, os.path.join(DEST, "baium_statue_df.dds")])

# specular: flat dark grey (stone is matte; low specular). 64,64,64 opaque.
sp = Image.new("RGBA", (1024, 1024), (64, 64, 64, 255))
sp.save(os.path.join(TMP, "sp.png"))
run([sys.executable, MAKE_DDS, os.path.join(TMP, "sp.png"), TEMPLATE_DDS, os.path.join(DEST, "baium_statue_sp.dds")])

# normal: flat tangent-space normal (128,128,255) = no baked detail
ddn = Image.new("RGBA", (1024, 1024), (128, 128, 255, 255))
ddn.save(os.path.join(TMP, "ddn.png"))
run([sys.executable, MAKE_DDS, os.path.join(TMP, "ddn.png"), TEMPLATE_DDS, os.path.join(DEST, "baium_statue_ddn.dds")])

# ---- 3. write .mtl (2 sub-materials, both stone; HumanSkin shader) ----
def submtl(name, df):
    return f'''  <Material Name="{name}" MtlFlags="524416" SpecularLevel="1" Shader="HumanSkin" GenMask="80000102" SurfaceType="" sRGB="2" Diffuse="0.23529412,0.22745098,0.2" Specular="0.2509804,0.2509804,0.2509804" Emissive="0,0,0" Shininess="18" Opacity="1" AlphaTest="0.208">
   <Textures>
    <Texture Map="Diffuse" File="{OBJREL}/baium_statue_df.dds">
     <TexMod />
    </Texture>
    <Texture Map="Specular" File="{OBJREL}/baium_statue_sp.dds">
     <TexMod />
    </Texture>
    <Texture Map="Normalmap" File="{OBJREL}/baium_statue_ddn.dds">
     <TexMod />
    </Texture>
    <Texture Map="Environment" File="textures/cubemaps/sunol_cubemap.dds">
     <TexMod />
    </Texture>
    <Texture Map="SubSurface" File="{OBJREL}/baium_statue_df.dds">
     <TexMod />
    </Texture>
   </Textures>
   <PublicParams MSkinColor="0.23529412,0.22745098,0.2" DiffusionAmount="2" SubsurfaceStrenght="0.2" SSSMapSat="0.5" EnvFresnelScale="1" EnvFresnelBias="0" EnvReflectionAmount="0.4" RimPow="2.0" BSkinColor="0.3,0.29,0.26"/>
  </Material>'''

mtl = f'''<Material MtlFlags="524544" SpecularLevel="1">
 <SubMaterials>
{submtl("SubMtl1", "baium_statue_df.dds")}
{submtl("SubMtl2", "baium_statue_df.dds")}
 </SubMaterials>
 <PublicParams FresnelScale="1" AmbientMultiplier="1" FresnelBias="0" ReflectAmount="0.1"/>
</Material>
'''
open(os.path.join(DEST, "baium_statue.mtl"), "w").write(mtl)
print("wrote baium_statue.mtl")

# ---- 4. write .cdf (statue: no weapon attachments) ----
cdf = f'''<CharacterDefinition>
 <Model File="{OBJREL}/baium_statue.chr"/>
 <AttachmentList>
 </AttachmentList>
 <ShapeDeformation COL0="0" COL1="0" COL2="0" COL3="0" COL4="0" COL5="0" COL6="0" COL7="0"/>
</CharacterDefinition>
'''
open(os.path.join(DEST, "baium_statue.cdf"), "w").write(cdf)
print("wrote baium_statue.cdf")

# ---- 5. README ----
readme = f'''# Dormant Baium — ArcheAge 1.2 test asset package (PHASE 12)

First CryEngine (.chr) character reconstructed from Lineage 2. Source:
LineageNpcs.ukx :: baium_npc_m00 (UE2.5 SkeletalMesh) -> umodel glTF ->
chr_writer.py -> baium_statue.chr (CryTek v0x745).

## Files (client-relative path: {OBJREL}/)
- baium_statue.chr   geometry + 205-bone Bip01 skeleton + skin (4309 verts / 6676 tris / 2 subsets)
- baium_statue.mtl   stone material (HumanSkin shader; 2 sub-materials -> MatID 0/1)
- baium_statue.cdf   character definition (statue: empty attachment list)
- baium_statue_df.dds  grey stone diffuse (DXT5 1024^2, from baium_npc_t00.png)
- baium_statue_sp.dds  flat dark-grey specular (stone is matte)
- baium_statue_ddn.dds flat normal map (no baked detail in this prototype)

## Validation status
- .chr parsed by the INDEPENDENT Cryengine-Converter reader; round-trip glTF
  matches the source umodel geometry vertex-for-vertex (2637/2637 prim0,
  maxdev 0.0), 205 joints, JOINTS_0 in range, 2 materials. See
  ../PHASE12_FINDINGS.md.
- NOT yet loaded in the live ArcheAge 1.2 client (Windows) — that is the
  remaining 12G gate. NPC 8000012 + boss AI + spawn config UNTOUCHED.

## Known prototype simplifications (stage-2 refinements)
- Single stone diffuse shared by both material subsets (t00/t01 are both grey
  stone; mean RGB 60,58,51 / 55,53,45). A dedicated stone shader (if the client
  registry has one) would replace HumanSkin.
- Flat specular + flat normal (no _sp mask / _ddn bake for the statue yet).
- No .cal/.dbh animation set — dormant statue is a static bind-pose prop; the
  L2 "wait" anim can be retargeted later (stage 2 / awakening).
- PhysicalProxies chunk omitted (converter ignores it; physics optional for a
  static statue).

## Install (Windows client) — do NOT touch NPC 8000012 yet
Place these files into the client game_pak at {OBJREL}/ (new entry, via the
Pipeline-A pak tooling), then point a TEST npc row's model at this .cdf. Keep
the live Baium (8000012) on its current model until the statue renders.
'''
open(os.path.join(HERE, "test_package/README.md"), "w").write(readme)
print("wrote test_package/README.md")

# ---- summary ----
print("\n=== package contents ===")
for dp, _, fns in os.walk(PKG):
    for fn in sorted(fns):
        p = os.path.join(dp, fn)
        print("  %-70s %8d" % (os.path.relpath(p, PKG), os.path.getsize(p)))
print("PACKAGE_DONE")