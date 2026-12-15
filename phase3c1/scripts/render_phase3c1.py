"""Phase 3C.1 STEP 3 — render the retargeted Baium with the CORRECTED
awakened diffuses, front / side / rear / three-quarter.

Identical to render_phase3c.py (same import, lighting, cameras, resolution,
roughness/metallic) except the baseColor images point at the phase3c1
corrected PNGs and outputs land in phase3c1/ — so before/after differs ONLY
by the texture correction.
"""
import bpy, math
from mathutils import Vector

RETARG_GLB = '/home/archeage/AAemu/lineage/baium/donor/baium_retarget.glb'
TEX = {'t00': '/home/archeage/AAemu/lineage/baium/awakened_boss/phase3c1/baium_awake_t00_df.png',
       't01': '/home/archeage/AAemu/lineage/baium/awakened_boss/phase3c1/baium_awake_t01_df.png'}
OUT = '/home/archeage/AAemu/lineage/baium/awakened_boss/phase3c1'

def log(*a): print('[p3c1]', *a, flush=True)

_img_cache = {}
def img(path):
    if path not in _img_cache:
        _img_cache[path] = bpy.data.images.load(path)
    return _img_cache[path]

# ---- 1. import the skinned retarget mesh ----
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=RETARG_GLB)
ico = bpy.data.objects.get('Icosphere')
if ico:
    bpy.data.objects.remove(ico, do_unlink=True); log('removed Icosphere artifact')
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
log('imported mesh objects:',
    [(m.name, len(m.data.vertices), [s.material.name if s.material else None for s in m.material_slots])
     for m in meshes])

# ---- 2. swap baseColor -> CORRECTED awakened diffuse ----
def swap(mat, path):
    if mat is None or not mat.use_nodes:
        log(f'  {mat}: no node tree'); return
    hit = False; imgname = None
    for n in mat.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            if 'Roughness' in n.inputs: n.inputs['Roughness'].default_value = 0.85
            if 'Metallic' in n.inputs: n.inputs['Metallic'].default_value = 0.0
            bc = n.inputs.get('Base Color')
            if bc and bc.links:
                src = bc.links[0].from_node
                if src.type == 'TEX_IMAGE':
                    src.image = img(path); hit = True
                    imgname = src.image.name if src.image else None
    log(f'  material {mat.name!r}: swapped={hit} baseColorImg={imgname!r}')

for obj in meshes:
    for slot in obj.material_slots:
        mat = slot.material
        if mat is None: continue
        nm = mat.name.lower()
        swap(mat, TEX['t01'] if 't01' in nm else TEX['t00'])

# ---- 3. world + lighting (identical to phase 3C) ----
scene = bpy.context.scene
world = bpy.data.worlds.new('w'); scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get('Background')
if bg: bg.inputs[0].default_value = (0.06, 0.06, 0.07, 1.0)
key = bpy.data.objects.new('key', bpy.data.lights.new('key', 'SUN'))
scene.collection.objects.link(key); key.data.energy = 3.2
fillL = bpy.data.objects.new('fillL', bpy.data.lights.new('fillL', 'SUN'))
scene.collection.objects.link(fillL); fillL.rotation_euler = (0.9, 0.3, 2.2); fillL.data.energy = 1.3

# ---- 4. camera framing from the mesh bounds ----
scene.render.engine = 'BLENDER_EEVEE_NEXT'
scene.render.resolution_x = 900; scene.render.resolution_y = 900
scene.render.film_transparent = False
baium = meshes[0]
mw = baium.matrix_world
xs, ys, zs = [], [], []
for v in baium.data.vertices:
    w = mw @ v.co; xs.append(w.x); ys.append(w.y); zs.append(w.z)
ctr = Vector(((min(xs)+max(xs))/2, (min(ys)+max(ys))/2, (min(zs)+max(zs))/2))
size = max(max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs)) or 1.0
log(f'center={tuple(round(c,2) for c in ctr)} size={size:.2f}')

def shoot(name, off):
    cam = bpy.data.objects.new('cam_'+name, bpy.data.cameras.new('cam_'+name))
    scene.collection.objects.link(cam); scene.camera = cam
    cam.location = ctr + Vector(off)
    cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Y').to_euler()
    key.rotation_euler = cam.rotation_euler
    scene.render.filepath = f'{OUT}/render_{name}.png'
    bpy.ops.render.render(write_still=True)
    log(f'rendered render_{name}.png')

D = size * 2.4; H = size * 0.35
shoot('front',        (0.0, -D, H))
shoot('side',         (D, 0.0, H))
shoot('rear',         (0.0, D, H))
shoot('threequarter', (size*1.3, -size*2.0, size*0.6))
log('DONE')