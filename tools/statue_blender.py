#!/usr/bin/env python3
"""statue_blender.py — PHASE 11A/11B/11C in one reproducible Blender pass.

Imports the ORIGINAL umodel-exported baium_npc_m00.gltf (read-only source),
validates it inside Blender, restores the dormant stone materials from the
extracted baium_npc_t00/t01 textures (slot order = UE2 section order), renders
front/back/left/right + wireframe + UV layout + skeleton views, and exports
baium_statue.glb + baium_statue.blend + baium_statue_validation.json.

usage: blender --background --python statue_blender.py -- <gltf> <tex00.png> <tex01.png> <outdir>
"""
import sys, os, json, math
import bpy
import mathutils

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
GLTF = argv[0] if len(argv) > 0 else "/home/archeage/AAemu/lineage/baium/umodel_export/baium_npc_m00.gltf"
TEX00 = argv[1] if len(argv) > 1 else "/home/archeage/AAemu/lineage/baium/textures/baium_npc_t00.png"
TEX01 = argv[2] if len(argv) > 2 else "/home/archeage/AAemu/lineage/baium/textures/baium_npc_t01.png"
OUTDIR = argv[3] if len(argv) > 3 else "/home/archeage/AAemu/lineage/baium/statue"
os.makedirs(OUTDIR, exist_ok=True)

V = {"source_gltf": GLTF, "checks": {}, "errors": [], "warnings": []}


def check(name, ok, detail=""):
    V["checks"][name] = {"pass": bool(ok), "detail": detail}
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    if not ok:
        V["errors"].append(name)


# ---------------------------------------------------------------- import
bpy.ops.wm.read_factory_settings(use_empty=True)
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=GLTF)
new = [o for o in bpy.data.objects if o not in before]
meshes = [o for o in new if o.type == "MESH"]
arms = [o for o in new if o.type == "ARMATURE"]

V["checks"]["import"] = {"objects": len(new), "meshes": len(meshes),
                         "armatures": len(arms),
                         "names": [o.name for o in new][:20]}
# Blender's glTF importer leaves a stray default 'Icosphere' artifact next to the
# root node (mesh+skin on one node). Remove non-import content before validation.
strays = [o for o in new if o.type == "MESH" and o.name.lower().startswith("icosphere")]
stray_names = [o.name for o in strays]
for o in strays:
    bpy.data.objects.remove(o, do_unlink=True)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
V["checks"]["import"]["strays_removed"] = stray_names
check("mesh count == 1", len(meshes) == 1, f"{len(meshes)} mesh object(s)")
check("armature present", len(arms) == 1, f"{len(arms)} armature(s)")

me = meshes[0].data if meshes else None
if me is None:
    json.dump(V, open(f"{OUTDIR}/baium_statue_validation.json", "w"), indent=1)
    sys.exit(1)

# ------------------------------------------------- 11A structural checks
tris = sum(len(p.vertices) - 2 for p in me.polygons)
check("vertex count", len(me.vertices) == 4309, f"{len(me.vertices)} verts (expect 4309 = 2637+1672 wedges)")
check("triangle count", tris == 6676, f"{tris} tris (expect 6676 = 4238+2438)")
uv_layers = [l.name for l in me.uv_layers]
check("UV channel", len(uv_layers) >= 1, f"uv_layers={uv_layers}")
slots = [s.material.name if s.material else None for s in meshes[0].material_slots]
check("material slots", len(slots) == 2, f"slots={slots}")
arm = arms[0] if arms else None
bones = len(arm.data.bones) if arm else 0
check("bone count", bones == 205, f"{bones} bones (expect 205)")
# skin modifier + vertex groups
mods = [m for m in meshes[0].modifiers if m.type == "ARMATURE"]
check("armature modifier", len(mods) == 1 and (arm and mods[0].object == arm),
      f"modifiers={[m.type for m in meshes[0].modifiers]}")
vg = meshes[0].vertex_groups
bone_names = set(arm.data.bones.keys()) if arm else set()
vg_unbound = [g.name for g in vg if g.name not in bone_names]
check("vertex groups bound to bones", len(vg) > 0 and not vg_unbound,
      f"{len(vg)} vertex groups, unbound={vg_unbound[:5]}")
# weight sums
bad_rows = 0
for v in me.vertices:
    tot = 0.0
    for ge in v.groups:
        tot += ge.weight
    if abs(tot - 1.0) > 0.02:
        bad_rows += 1
check("skin weights sum to 1", bad_rows == 0, f"{bad_rows}/{len(me.vertices)} rows deviate >0.02")
# bbox + orientation (Blender is Z-up after glTF import)
xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
bb = {"min": [round(min(xs),3), round(min(ys),3), round(min(zs),3)],
      "max": [round(max(xs),3), round(max(ys),3), round(max(zs),3)]}
dims = [round(max(xs)-min(xs),3), round(max(ys)-min(ys),3), round(max(zs)-min(zs),3)]
V["checks"]["bbox"] = bb
upright = dims[2] >= dims[0] and dims[2] >= dims[1]
check("orientation Z-up upright", upright, f"dims(X,Y,Z)={dims}, tallest axis={'Z' if upright else 'NOT Z'}")
# scale sanity: L2 statue ~ 6.14 units tall in glTF space (umodel scales UE units /100)
check("height plausible (3..10 units)", 3.0 <= dims[2] <= 10.0, f"height={dims[2]}")
# invalid references
bad_faces = sum(1 for p in me.polygons if max(p.vertices) >= len(me.vertices))
check("no dangling face refs", bad_faces == 0, f"{bad_faces} bad polygons")
tex_missing = [t for t in (TEX00, TEX01) if not os.path.exists(t)]
check("stone textures exist", not tex_missing, f"missing={tex_missing}")

# ------------------------------------------------- 11B material restore
# slot order == UE2 section order (verified: m00 glTF names baium_t00/baium_t01
# in the same slots; npc dump sections FirstIndex 0/12714 = t00/t01 sections).
STONE = [("baium_statue_t00", TEX00), ("baium_statue_t01", TEX01)]
new_mats = []
for i, (mname, tpath) in enumerate(STONE):
    mat = bpy.data.materials.new(mname)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(tpath, check_existing=False)
    tex.image.colorspace_settings.name = "sRGB"
    tex.location = (bsdf.location.x - 400, bsdf.location.y)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.92   # stone: rough, non-metallic
    bsdf.inputs["Metallic"].default_value = 0.0
    new_mats.append(mat)
# assign in slot order; keep original dummy names recorded
old_names = list(slots)
for i, slot in enumerate(meshes[0].material_slots):
    if i < len(new_mats):
        slot.material = new_mats[i]
V["checks"]["materials_restored"] = {"old": old_names,
                                     "new": [s.material.name for s in meshes[0].material_slots],
                                     "mapping": "prim0/slot0(baium_t00 section, FirstIndex=0)<-baium_npc_t00.png; prim1/slot1(baium_t01 section, FirstIndex=12714)<-baium_npc_t01.png"}
check("material slots reassigned", all(s.material and s.material.name.startswith("baium_statue")
                                       for s in meshes[0].material_slots),
      f"{[s.material.name for s in meshes[0].material_slots]}")

# ---------------------------------------------------------------- render
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x = 1000
sc.render.resolution_y = 1000
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "TEXTURE"
sc.display.shading.show_backface_culling = False
sc.display.shading.show_specular_highlight = False

obj = meshes[0]
xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
ctr = mathutils.Vector(((min(xs)+max(xs))/2, (min(ys)+max(ys))/2, (min(zs)+max(zs))/2))
# frame so the bbox height fills ~75% of the frame (50mm lens, square render,
# vertical FOV = 2*atan(18/50) = 39.6 deg)
fov_v = 2*math.atan(18.0/50.0)
dist = (max(dims)/2) / math.tan(0.75*fov_v/2)

cam_data = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam


def aim(direction):
    d = mathutils.Vector(direction).normalized()
    cam.location = ctr + d * dist
    cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()


def render(path):
    sc.render.filepath = path
    try:
        bpy.ops.render.render(write_still=True)
        ok = os.path.exists(path) and os.path.getsize(path) > 5000
        print(f"[{'PASS' if ok else 'FAIL'}] render {os.path.basename(path)}")
        return ok
    except Exception as ex:
        print(f"[FAIL] render {path}: {ex}")
        return False


VIEWS = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (-1, 0, 0), "right": (1, 0, 0)}
renders = {}
for name, d in VIEWS.items():
    aim(d)
    renders[name] = render(f"{OUTDIR}/baium_statue_{name}.png")
check("4-view textured renders", all(renders.values()), str(renders))

# wireframe: temporary Wireframe modifier (replaces mesh with edge geometry;
# removed after render so the exported .blend/.glb keep the original mesh)
sc.display.shading.color_type = "MATERIAL"
wm_mod = obj.modifiers.new("WireframeTmp", "WIREFRAME")
wm_mod.thickness = 0.004
wm_mod.use_replace = True
aim((0.6, -0.8, 0.25))
renders["wireframe"] = render(f"{OUTDIR}/baium_statue_wireframe.png")
obj.modifiers.remove(wm_mod)

# skeleton: hide mesh, build an edge-mesh of bones + Wireframe modifier
# (workbench renders armature objects unreliably in background mode)
obj.hide_render = True
skel_me = bpy.data.meshes.new("SkelViz")
verts, edges = [], []
bmap = {}
if arm:
    for b in arm.data.bones:
        h = arm.matrix_world @ b.head_local
        t = arm.matrix_world @ b.tail_local
        i0 = len(verts); verts.append(h)
        i1 = len(verts); verts.append(t)
        edges.append((i0, i1))
        bmap[b.name] = (i0, i1)
    skel_me.from_pydata([tuple(v) for v in verts], edges, [])
    skel_me.update()
    skel_obj = bpy.data.objects.new("SkelViz", skel_me)
    sc.collection.objects.link(skel_obj)
    wmf = skel_obj.modifiers.new("Wire", "WIREFRAME")
    wmf.thickness = 0.012
    wmf.use_replace = True
    # joint markers: duplicate one small icosphere at every bone head
    mverts = [tuple(arm.matrix_world @ b.head_local) for b in arm.data.bones]
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.018)
    ico = bpy.context.active_object
    base = [v.co.copy() for v in ico.data.vertices]
    faces = [tuple(p.vertices) for p in ico.data.polygons]
    bpy.data.objects.remove(ico, do_unlink=True)
    mk_me = bpy.data.meshes.new("SkelMarks")
    new_verts = [tuple(mathutils.Vector(p) + b) for p in mverts for b in base]
    new_faces = [tuple(i + k*len(base) for i in f) for k in range(len(mverts)) for f in faces]
    mk_me.from_pydata(new_verts, [], new_faces)
    mk_me.update()
    mk_obj = bpy.data.objects.new("SkelMarks", mk_me)
    sc.collection.objects.link(mk_obj)
aim((0.7, -0.7, 0.2))
renders["skeleton"] = render(f"{OUTDIR}/baium_statue_skeleton.png")
if arm:
    for nm in ("SkelViz", "SkelMarks"):
        o = bpy.data.objects.get(nm)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)
obj.hide_render = False
check("skeleton render", renders.get("skeleton", False), "")

# UV layout: export_layout draws nothing reliably in background mode —
# dump UV triangles to JSON and rasterize with PIL in a second step.
uv_dump = {"uv_layers": [], "tris": []}
for l in me.uv_layers:
    uv_dump["uv_layers"].append(l.name)
for p in me.polygons:
    if len(p.loop_indices) == 3:
        uv_dump["tris"].append([list(me.uv_layers.active.data[li].uv) for li in p.loop_indices])
json.dump(uv_dump, open(f"{OUTDIR}/baium_statue_uv_data.json", "w"))
uv_ok = os.path.getsize(f"{OUTDIR}/baium_statue_uv_data.json") > 1000
check("UV layout data export", uv_ok, f"{len(uv_dump['tris'])} UV triangles dumped")

# ---------------------------------------------------------------- export
bpy.ops.wm.save_as_mainfile(filepath=f"{OUTDIR}/baium_statue.blend")
bpy.ops.export_scene.gltf(filepath=f"{OUTDIR}/baium_statue.glb",
                          export_format="GLB", export_apply=False,
                          export_yup=True, export_skins=True,
                          export_image_format="AUTO")
glb_ok = os.path.exists(f"{OUTDIR}/baium_statue.glb") and os.path.getsize(f"{OUTDIR}/baium_statue.glb") > 50000
blend_ok = os.path.exists(f"{OUTDIR}/baium_statue.blend")
check("GLB export", glb_ok, f"size={os.path.getsize(f'{OUTDIR}/baium_statue.glb') if glb_ok else 0}")
check("BLEND export", blend_ok, "")

V["info"] = {"verts": len(me.vertices), "tris": tris, "bones": bones,
             "bbox": bb, "dims": dims, "uv_layers": uv_layers,
             "vertex_groups": len(vg)}
json.dump(V, open(f"{OUTDIR}/baium_statue_validation.json", "w"), indent=1)
n_fail = len(V["errors"])
print(f"STATUE_DONE failures={n_fail} -> {OUTDIR}")
sys.exit(0 if n_fail == 0 else 2)