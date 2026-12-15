#!/usr/bin/env python3
"""Phase 3C.1 STEP 1 (corrected) — UV investigation, Y-up glb axes.

glb is Y-up (chr mapping (x,-z,y) per references/blender-retarget.md):
  up = +Y, front (render 'front' camera at blender -Y) = glb -Z,
  right (+X blender... verify via bbox), rear = +Z, left = -X.
Resolves the V convention empirically (UV centroid clustering per view),
predicts per-render-view grey coverage, and ties grey-sampling islands to
body regions via component centroids + orientation.
"""
import json, struct, math
from collections import Counter, defaultdict
from PIL import Image, ImageDraw

GLB = '/home/archeage/AAemu/lineage/baium/donor/baium_retarget.glb'
SRC = '/home/archeage/AAemu/lineage/baium/awakened_static'
OUT = '/home/archeage/.hermes/cache/scratch'

def load_glb(path):
    data = open(path, 'rb').read()
    assert data[:4] == b'glTF'
    length = struct.unpack_from('<I', data, 8)[0]
    pos = 12
    js = bin_chunk = None
    while pos < length:
        clen, ctype = struct.unpack_from('<II', data, pos)
        body = data[pos + 8: pos + 8 + clen]
        if ctype == 0x4E4F534A:
            js = json.loads(body.decode('utf-8'))
        elif ctype == 0x004E4942:
            bin_chunk = body
        pos += 8 + clen
    return js, bin_chunk

COMP_SIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}

def read_accessor(js, bin_chunk, acc_idx):
    acc = js['accessors'][acc_idx]
    bv = js['bufferViews'][acc['bufferView']]
    base = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    ct = acc['componentType']
    n = NCOMP[acc['type']]
    cs = COMP_SIZE[ct]
    stride = bv.get('byteStride', n * cs)
    out = []
    fmt = {5126: 'f', 5125: 'I', 5123: 'H', 5122: 'h', 5121: 'B', 5120: 'b'}[ct]
    for i in range(acc['count']):
        off = base + i * stride
        vals = struct.unpack_from('<' + fmt * n, bin_chunk, off)
        out.append(vals if n > 1 else vals[0])
    return out

def build_mask(im_path, chroma_thr=24, lum_min=40):
    im = Image.open(im_path).convert('RGBA')
    w, h = im.size
    px = im.load()
    mask = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y][:3]
            c = max(r, g, b) - min(r, g, b)
            lum = (r * 299 + g * 587 + b * 114) // 1000
            if c < chroma_thr and lum >= lum_min:
                mask[y * w + x] = 1
    return mask, w, h

def sample_mask(mask, w, h, u, v):
    x = int(u * w) % w
    y = int(v * h) % h
    return mask[y * w + x]

def orientYup(nx, ny, nz):
    """Y-up glb (verified via bbox). glb->blender/chr = (x,-z,y) so
    render front camera bl(0,-D,H) -> glb(0,H,+D): FRONT = +Z,
    side bl(+D,0,H) -> glb(+D,H,0): RIGHT = +X, rear = -Z, up = +Y."""
    el = math.degrees(math.asin(max(-1.0, min(1.0, ny))))
    if el > 60: return 'up'
    if el < -60: return 'down'
    az = math.degrees(math.atan2(nx, nz))  # 0=front(+Z), 90=right(+X), 180=rear(-Z), -90=left(-X)
    if az < 0: az += 360
    if az < 67.5 or az >= 292.5: return 'front'
    if az < 112.5: return 'right'
    if az < 247.5: return 'rear'
    return 'left'

js, bin_chunk = load_glb(GLB)
mesh = js['meshes'][0]
prims = mesh['primitives']

masks = {}
for key, fname in [('t00', 'baium_awakened_static_t00_df.png'),
                   ('t01', 'baium_awakened_static_t01_df.png')]:
    masks[key], MW, MH = build_mask(f'{SRC}/{fname}')

# global bbox (which axis is tall)
allpos = []
for prim in prims:
    allpos += read_accessor(js, bin_chunk, prim['attributes']['POSITION'])
xs = [p[0] for p in allpos]; ys = [p[1] for p in allpos]; zs = [p[2] for p in allpos]
print(f'POSITION bbox x[{min(xs):.2f}..{max(xs):.2f}] y[{min(ys):.2f}..{max(ys):.2f}] z[{min(zs):.2f}..{max(zs):.2f}]')
print(f'extents: dx={max(xs)-min(xs):.2f} dy={max(ys)-min(ys):.2f} dz={max(zs)-min(zs):.2f}  (tall axis = up)')

prims_data = []
for pi, prim in enumerate(prims):
    attrs = prim['attributes']
    mat_idx = prim.get('material')
    mat_name = js['materials'][mat_idx].get('name', f'mat{mat_idx}') if mat_idx is not None else '?'
    pos = read_accessor(js, bin_chunk, attrs['POSITION'])
    nrm = read_accessor(js, bin_chunk, attrs['NORMAL']) if 'NORMAL' in attrs else None
    uv = read_accessor(js, bin_chunk, attrs['TEXCOORD_0'])
    idx = read_accessor(js, bin_chunk, prim['indices'])
    tex_key = 't01' if 't01' in mat_name.lower() else 't00'
    tris = []
    for t in range(0, len(idx), 3):
        ia, ib, ic = idx[t], idx[t + 1], idx[t + 2]
        cx = (pos[ia][0] + pos[ib][0] + pos[ic][0]) / 3
        cy = (pos[ia][1] + pos[ib][1] + pos[ic][1]) / 3
        cz = (pos[ia][2] + pos[ib][2] + pos[ic][2]) / 3
        if nrm:
            nx = (nrm[ia][0] + nrm[ib][0] + nrm[ic][0]) / 3
            ny = (nrm[ia][1] + nrm[ib][1] + nrm[ic][1]) / 3
            nz = (nrm[ia][2] + nrm[ib][2] + nrm[ic][2]) / 3
            L = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
            n = (nx / L, ny / L, nz / L)
            o = orientYup(*n)
        else:
            n = (0.0, 0.0, 0.0)
            o = '?'
        tris.append(dict(ia=ia, ib=ib, ic=ic, c=(cx, cy, cz), n=n, o=o,
                         uv=[uv[ia], uv[ib], uv[ic]],
                         ucen=((uv[ia][0] + uv[ib][0] + uv[ic][0]) / 3,
                               (uv[ia][1] + uv[ib][1] + uv[ic][1]) / 3)))
    prims_data.append((mat_name, tex_key, tris))
    print(f'\n== prim {pi} {mat_name!r} tex={tex_key} verts={len(pos)} tris={len(tris)} ==')

# ---- V convention: per-view UV centroid clustering ----
# render cameras (glb space): front cam looks toward +Z from -Z... camera pos glb:
# front: blender (0,-D,H) -> glb (0, H, +D)?? invert (x,y,z)_bl=(X,-Z,Y): bl(0,-D,H) => X=0, -Z=-D => Z=D, Y=H. cam at glb (0,H,D) looking at center => view dir -Z+... 
# Simpler: a triangle is VISIBLE from a view if its normal points toward the camera position.
# camera directions (unit, from center toward camera) in glb space:
# front: blender -Y => glb: bl(0,-1,0) -> (X,Y,Z)=(0, 0, +1)?? use inverse (X,Y,Z)=(x,z,y): bl(0,-D,H)->(0,H,D): dir (0, ~0, +1) normalized ~ +Z? 
# Hmm bl y=-D maps to glb z=+D. So FRONT camera is at glb +Z?! Let's define cam dirs by mapping the four blender offsets:
def bl_to_glb(x, y, z):
    return (x, z, -y)  # inverse of glb->bl (x,-z,y)
cam_dirs = {}
for nm, off in [('front', (0, -1, 0.35)), ('side', (1, 0, 0.35)), ('rear', (0, 1, 0.35)), ('threequarter', (1.3, -2.0, 0.6))]:
    g = bl_to_glb(*off)
    L = math.sqrt(g[0]**2 + g[1]**2 + g[2]**2)
    cam_dirs[nm] = (g[0]/L, g[1]/L, g[2]/L)
print('\ncamera dirs (glb):', {k: tuple(round(c, 2) for c in v) for k, v in cam_dirs.items()})

for mat_name, tex_key, tris in prims_data:
    print(f'\n---- {mat_name} ----')
    # per-orientation UV centroid means (both flips) — resolves convention by
    # which flip puts FRONT tris in the WARM region and REAR/SIDE in the GREY band
    for flip in (False, True):
        stats = defaultdict(list)
        for t in tris:
            u, v = t['ucen']
            vv = (1.0 - v) if flip else v
            stats[t['o']].append((u, vv))
        out = []
        for o in ['front', 'rear', 'left', 'right', 'up', 'down']:
            if o in stats:
                us = [a for a, b in stats[o]]; vs = [b for a, b in stats[o]]
                out.append(f'{o}:u{sum(us)/len(us):.2f},v{sum(vs)/len(vs):.2f}')
        print(f'  flip={flip} UV-centroid means: ' + ' '.join(out))

    # grey fraction per orientation for both flips, and per-view prediction using
    # visibility = normal·camdir>0.2 (approximate with orientation bucket membership)
    def grey_frac(t, flip):
        hits = 0
        mask = masks[tex_key]
        for (u, v) in t['uv']:
            vv = (1.0 - v) if flip else v
            if sample_mask(mask, MW, MH, u, vv):
                hits += 1
        uc = t['ucen']
        vvc = (1.0 - uc[1]) if flip else uc[1]
        if sample_mask(mask, MW, MH, uc[0], vvc):
            hits += 1
        return hits / 4.0
    for flip in (False, True):
        byo = defaultdict(list)
        for t in tris:
            byo[t['o']].append(grey_frac(t, flip))
        s = ' '.join(f"{o}:{sum(v)/len(v)*100:.0f}%" for o, v in sorted(byo.items()))
        print(f'  flip={flip} grey% per orientation: {s}')

    # ---- components with corrected orientation ----
    vert2tris = defaultdict(list)
    for i, t in enumerate(tris):
        for v in (t['ia'], t['ib'], t['ic']):
            vert2tris[v].append(i)
    parent = list(range(len(tris)))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for v, tl in vert2tris.items():
        for a in tl:
            for b in tl:
                if a < b:
                    ra, rb = find(a), find(b)
                    if ra != rb: parent[ra] = rb
    comps = defaultdict(list)
    for i in range(len(tris)):
        comps[find(i)].append(i)
    # classify components: grey-dominant vs warm-dominant (using flip resolved below — print both)
    for flip in (False, True):
        rows = []
        for root, tl in comps.items():
            gf = sum(grey_frac(tris[i], flip) for i in tl) / len(tl)
            if gf < 0.4:
                continue
            cys = [tris[i]['c'][1] for i in tl]
            czs = [tris[i]['c'][2] for i in tl]
            cxs = [tris[i]['c'][0] for i in tl]
            oc = Counter(tris[i]['o'] for i in tl)
            us = [u for i in tl for (u, v) in tris[i]['uv']]
            vs = [((1.0 - v) if flip else v) for i in tl for (u, v) in tris[i]['uv']]
            rows.append((len(tl), gf, sum(cxs)/len(cxs), sum(cys)/len(cys), sum(czs)/len(czs),
                         dict(oc), min(us), max(us), min(vs), max(vs)))
        rows.sort(reverse=True)
        print(f'  flip={flip}: grey-dominant components (>={40}% grey): {len(rows)}')
        for nt, gf, cx, cy, cz, oc, u0, u1, v0, v1 in rows[:10]:
            top = sorted(oc.items(), key=lambda kv: -kv[1])[:3]
            print(f'    {nt} tris grey{gf*100:.0f}% centroid=({cx:.1f},{cy:.1f},{cz:.1f}) '
                  f'orient={top} uv u[{u0:.3f}..{u1:.3f}] v[{v0:.3f}..{v1:.3f}]')

    # ---- per-view prediction: visible tris (normal·camdir>0.15) grey% ----
    for flip in (False, True):
        res = []
        for nm, cd in cam_dirs.items():
            vis = [t for t in tris
                   if t['n'][0]*cd[0] + t['n'][1]*cd[1] + t['n'][2]*cd[2] > 0.15]
            if not vis:
                res.append(f'{nm}:n=0')
                continue
            gf = sum(grey_frac(t, flip) for t in vis) / len(vis)
            res.append(f'{nm}:grey{gf*100:.0f}%/warm{(1-gf)*100:.0f}%(n={len(vis)})')
        print(f'  flip={flip} per-view: ' + ' '.join(res))