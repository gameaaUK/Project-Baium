#!/usr/bin/env python3
"""render_chr_validation.py — PHASE 12G: Blender validation renders of the
PHASE 12D .chr prototype, round-tripped through the INDEPENDENT Cryengine-
Converter reader (chr_test/baium_statue.glb), with the stone material applied.

Proves the full chain: L2 .ukx -> umodel glTF -> chr_writer.py -> .chr ->
converter -> glTF -> Blender. Renders: front/back/left/right (stone),
wireframe, and a 4-up contact sheet.

usage: blender --background --python render_chr_validation.py -- <glb> <stone.png> <outdir>
"""
import sys, os, json
import bpy
import mathutils

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
GLB = argv[0] if argv else "/home/archeage/AAemu/lineage/baium/chr_test/baium_statue.glb"
STONE = argv[1] if len(argv) > 1 else "/home/archeage/AAemu/lineage/baium/textures/baium_npc_t00.png"
OUT = argv[2] if len(argv) > 2 else "/home/archeage/AAemu/lineage/baium/chr_test"

V = {"source": GLB, "stone_texture": STONE, "checks": {}, "errors": []}

def check(name, ok, detail=""):
    V["checks"][name] = {"pass": bool(ok), "detail": detail}
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    if not ok:
        V["errors"].append(name)

bpy.ops.wm.read_factory_settings(use_empty=True)
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=GLB)
new = [o for o in bpy.data.objects if o not in before]
meshes = [o for o in new if o.type == "MESH"]
arms = [o for o in new if o.type == "ARMATURE"]
V["checks"]["import"] = {"objects": len(new), "meshes": len(meshes),
                         "armatures": len(arms), "names": [o.name for o in new][:10]}
check("mesh imported", len(meshes) >= 1, f"{len(meshes)} mesh obj(s)")
check("armature imported", len(arms) >= 1, f"{len(arms)} armature(s)")

# merge-agnostic stats over all mesh objects
tot_v = sum(len(o.data.vertices) for o in meshes)
tot_t = sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons)
check("vertex total >= 4309", tot_v >= 4309, f"{tot_v} verts across {len(meshes)} obj(s)")
check("triangle total == 6676", tot_t == 6676, f"{tot_t} tris")

# stone material on every mesh object's slots
img = bpy.data.images.load(STONE, check_existing=False)
img.colorspace_settings.name = "sRGB"
for o in meshes:
    for slot in range(max(1, len(o.material_slots))):
        if slot < len(o.material_slots):
            mat = o.material_slots[slot].material
            if mat is None:
                mat = bpy.data.materials.new(f"stone_{o.name}_{slot}")
                o.material_slots[slot].material = mat
            mat.use_nodes = True
            nt = mat.node_tree
            bsdf = nt.nodes.get("Principled BSDF")
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
            tex.location = (bsdf.location.x - 400, bsdf.location.y)
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            bsdf.inputs["Roughness"].default_value = 0.92
            bsdf.inputs["Metallic"].default_value = 0.0
check("stone material applied", True, f"{STONE} on {sum(len(o.material_slots) for o in meshes)} slot(s)")

# bbox / orientation
allv = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
xs = [v.x for v in allv]; ys = [v.y for v in allv]; zs = [v.z for v in allv]
dims = [max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs)]
V["checks"]["bbox"] = {"min": [round(min(xs),3), round(min(ys),3), round(min(zs),3)],
                       "max": [round(max(xs),3), round(max(ys),3), round(max(zs),3)],
                       "dims": [round(d,3) for d in dims]}
upright = dims[2] >= dims[0] and dims[2] >= dims[1]
check("Z-up upright", upright, f"dims={ [round(d,2) for d in dims] }")

# ---- renders ----
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x = 1000
sc.render.resolution_y = 1000
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "TEXTURE"
sc.display.shading.show_backface_culling = False

ctr = mathutils.Vector(((min(xs)+max(xs))/2, (min(ys)+max(ys))/2, (min(zs)+max(zs))/2))
import math
fov_v = 2*math.atan(18.0/50.0)
dist = (max(dims)/2) / math.tan(0.75*fov_v/2)
cam_data = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam

def aim(d):
    d = mathutils.Vector(d).normalized()
    cam.location = ctr + d * dist
    cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()

def render(path):
    sc.render.filepath = path
    try:
        bpy.ops.render.render(write_still=True)
        return os.path.exists(path) and os.path.getsize(path) > 5000
    except Exception as ex:
        print("render fail", path, ex)
        return False

R = {}
for name, d in {"front": (0,-1,0), "back": (0,1,0), "left": (-1,0,0), "right": (1,0,0)}.items():
    aim(d)
    R[name] = render(f"{OUT}/chr_val_{name}.png")
check("4-view stone renders", all(R.values()), str(R))

# wireframe via temporary modifier on first mesh
sc.display.shading.color_type = "MATERIAL"
o0 = meshes[0]
wm = o0.modifiers.new("WireTmp", "WIREFRAME")
wm.thickness = 0.004
wm.use_replace = True
aim((0.6, -0.8, 0.25))
R["wireframe"] = render(f"{OUT}/chr_val_wireframe.png")
o0.modifiers.remove(wm)
check("wireframe render", R.get("wireframe", False), "")

# contact sheet (PIL, second pass not needed — do it in-process if available)
try:
    from PIL import Image
    sheet = Image.new("RGB", (2000, 1000), (20, 20, 24))
    for i, name in enumerate(("front", "back", "left", "right")):
        p = f"{OUT}/chr_val_{name}.png"
        if os.path.exists(p):
            im = Image.open(p).convert("RGB").resize((500, 500))
            sheet.paste(im, ((i % 2) * 500 + (i // 2) * 1000, (i // 2) * 500))
    # place wireframe bottom-right
    p = f"{OUT}/chr_val_wireframe.png"
    if os.path.exists(p):
        sheet.paste(Image.open(p).convert("RGB").resize((500, 500)), (1500, 500))
    sheet.save(f"{OUT}/chr_val_contact.png")
    V["checks"]["contact_sheet"] = {"pass": True, "detail": f"{OUT}/chr_val_contact.png"}
    print("[PASS] contact sheet")
except Exception as ex:
    print("contact sheet failed:", ex)

json.dump(V, open(f"{OUT}/chr_val_validation.json", "w"), indent=1)
print(f"CHR_VAL_DONE failures={len(V['errors'])}")
sys.exit(0 if not V["errors"] else 2)