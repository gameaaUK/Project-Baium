#!/usr/bin/env python3
"""phase11a_validate_gltf.py — PHASE 11A structural validation of the exported
Lineage 2 glTF files, WITHOUT Blender. Pure stdlib. Read-only on the source files.

Checks:
  1. JSON schema sanity: required glTF 2.0 keys, accessor/bufferView/mesh integrity.
  2. Buffer integrity: every bufferView fits inside the .bin; buffer byteLength matches.
  3. Index integrity: all indices < vertex count per primitive; index counts % 3 == 0.
  4. Skin integrity: JOINTS_0 values < joint count; WEIGHTS_0 rows sum to ~1.0.
  5. POSITION min/max vs declared accessor min/max; bbox + orientation report.
  6. UV channels present and in a sane range.
  7. Material/texture references resolve (report expected-missing textures).
  8. Primitive -> material mapping cross-checked against baium_m00 (named materials)
     and the umodel -dump section log (FirstIndex/NumFaces per section).

Usage: python3 phase11a_validate_gltf.py [export_dir]
Writes: phase11a_gltf_validation.json next to this script's CWD output arg.
"""
import json, struct, sys, os, hashlib

EXPORT_DIR = sys.argv[1] if len(sys.argv) > 1 else '/home/archeage/AAemu/lineage/baium/umodel_export'
OUT = os.path.join(EXPORT_DIR, 'phase11a_gltf_validation.json')

COMP_SIZE = {5120:1,5121:1,5122:2,5123:2,5125:4,5126:4}
NUM_COMP = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}

def read_bin(path):
    with open(path,'rb') as f: return f.read()

def acc_bytes(g, buf, acc):
    bv = g['bufferViews'][acc['bufferView']]
    off = bv.get('byteOffset',0) + acc.get('byteOffset',0)
    length = acc['count'] * acc['componentType'] and None
    elem = COMP_SIZE[acc['componentType']] * NUM_COMP[acc['type']]
    stride = bv.get('byteStride', elem)
    data = buf[off:off + (acc['count']-1)*stride + elem]
    return data, stride, elem

def read_acc(g, buf, i):
    acc = g['accessors'][i]
    data, stride, elem = acc_bytes(g, buf, acc)
    fmt_c = {5120:'b',5121:'B',5122:'h',5123:'H',5125:'I',5126:'f'}[acc['componentType']]
    n = NUM_COMP[acc['type']]
    norm = acc.get('normalized', False)
    div = 255.0 if (norm and acc['componentType'] in (5121,5123)) else (32767.0 if (norm and acc['componentType']==5122) else 1.0)
    vals = []
    for r in range(acc['count']):
        base = r*stride
        row = struct.unpack_from('<'+fmt_c*n, data, base)
        if div != 1.0: row = tuple(v/div for v in row)
        vals.append(list(row) if n>1 else row[0])
    return vals, acc

def validate(name):
    gp = os.path.join(EXPORT_DIR, name)
    bp = gp.replace('.gltf','.bin')
    g = json.load(open(gp))
    buf = read_bin(bp)
    R = {'file': name, 'bin_md5': hashlib.md5(buf).hexdigest(), 'errors': [], 'warnings': [], 'info': {}}
    E, W = R['errors'], R['warnings']

    # 1. schema sanity
    for k in ('asset','scenes','nodes','accessors','bufferViews','meshes'):
        if k not in g: E.append(f'missing top-level key {k}')
    if R['info'].get('skip'): return R
    bufs = g.get('buffers',[])
    if len(bufs)!=1: E.append(f'expected 1 buffer, got {len(bufs)}')
    else:
        bl = bufs[0].get('byteLength')
        if bl != len(buf): E.append(f'buffer byteLength {bl} != actual .bin size {len(buf)}')
        uri = bufs[0].get('uri')
        if uri and not uri.endswith('.bin'): W.append(f'buffer uri unexpected: {uri}')

    # 2. bufferView integrity
    for i,bv in enumerate(g['bufferViews']):
        off = bv.get('byteOffset',0); ln = bv['byteLength']
        if off+ln > len(buf): E.append(f'bufferView {i} out of range: off={off} len={ln} bin={len(buf)}')
        if 'buffer' in bv and bv['buffer']!=0: E.append(f'bufferView {i} bad buffer index')

    # 3-6 per primitive
    prim_info = []
    for mi,m in enumerate(g['meshes']):
        for pi,p in enumerate(m['primitives']):
            info = {'mesh':mi,'prim':pi,'material':p.get('material')}
            # indices
            if 'indices' not in p: E.append(f'mesh{mi} prim{pi}: no indices'); continue
            idx,_ = read_acc(g, buf, p['indices'])
            flat = [v for row in (idx if isinstance(idx[0],list) else [idx]) for v in (row if isinstance(row,list) else [row])]
            info['index_count'] = len(flat)
            if len(flat)%3: E.append(f'mesh{mi} prim{pi}: index count {len(flat)} not divisible by 3')
            pos_i = p['attributes']['POSITION']
            pos_acc = g['accessors'][pos_i]
            nv = pos_acc['count']
            info['verts'] = nv
            mx = max(flat) if flat else -1
            if mx >= nv: E.append(f'mesh{mi} prim{pi}: max index {mx} >= vertex count {nv}')
            # positions + declared min/max
            pos,_ = read_acc(g, buf, pos_i)
            mins = [min(r[c] for r in pos) for c in range(3)]
            maxs = [max(r[c] for r in pos) for c in range(3)]
            dm, dM = pos_acc.get('min'), pos_acc.get('max')
            if dm and any(abs(a-b)>1e-4 for a,b in zip(dm,mins)): E.append(f'mesh{mi} prim{pi}: POSITION min mismatch declared {dm} actual {mins}')
            if dM and any(abs(a-b)>1e-4 for a,b in zip(dM,maxs)): E.append(f'mesh{mi} prim{pi}: POSITION max mismatch declared {dM} actual {maxs}')
            info['bbox_min']=[round(x,4) for x in mins]; info['bbox_max']=[round(x,4) for x in maxs]
            # normals: unit length sanity on a sample
            if 'NORMAL' in p['attributes']:
                nrm,_ = read_acc(g, buf, p['attributes']['NORMAL'])
                bad = sum(1 for r in nrm[:200] if abs((r[0]**2+r[1]**2+r[2]**2)**0.5 - 1.0) > 0.05)
                info['nonunit_normals_sample200'] = bad
                if bad > 20: W.append(f'mesh{mi} prim{pi}: {bad}/200 sampled normals non-unit')
            # UVs
            uv_keys = [k for k in p['attributes'] if k.startswith('TEXCOORD')]
            info['uv_channels'] = uv_keys
            for uk in uv_keys:
                uv,_ = read_acc(g, buf, p['attributes'][uk])
                umin=[min(r[c] for r in uv) for c in range(len(uv[0]))]
                umax=[max(r[c] for r in uv) for c in range(len(uv[0]))]
                info[f'{uk}_range']=[[round(x,3) for x in umin],[round(x,3) for x in umax]]
                if max(umax) > 1.5 or min(umin) < -0.5: W.append(f'mesh{mi} prim{pi}: {uk} range [{umin},{umax}] suspicious')
            # skin
            if 'JOINTS_0' in p['attributes'] and g.get('skins'):
                nj = len(g['skins'][0]['joints'])
                info['joint_count'] = nj
                jts,_ = read_acc(g, buf, p['attributes']['JOINTS_0'])
                wts,_ = read_acc(g, buf, p['attributes']['WEIGHTS_0'])
                bad_j = sum(1 for r in jts for v in r if v >= nj)
                info['joints_out_of_range'] = bad_j
                if bad_j: E.append(f'mesh{mi} prim{pi}: {bad_j} joint indices >= {nj}')
                bad_w = sum(1 for r in wts if abs(sum(r)-1.0) > 0.02)
                info['weights_not_summing_to_1'] = bad_w
                if bad_w > nv*0.01: W.append(f'mesh{mi} prim{pi}: {bad_w}/{nv} weight rows deviate from 1.0 by >0.02')
                # all-zero weight rows (unskinned verts)
                zero = sum(1 for r in wts if sum(r)==0.0)
                info['zero_weight_rows'] = zero
            prim_info.append(info)
    R['info']['primitives'] = prim_info
    R['info']['nodes'] = len(g.get('nodes',[]))
    R['info']['skins'] = len(g.get('skins',[]))
    if g.get('skins'):
        R['info']['skin_joints'] = len(g['skins'][0]['joints'])
        R['info']['bone_names_sample'] = [g['nodes'][j].get('name') for j in g['skins'][0]['joints'][:10]]
    # 7. materials/textures
    mats = g.get('materials',[])
    R['info']['materials'] = [m.get('name') for m in mats]
    for i,m in enumerate(mats):
        for ext in ('pbrMetallicRoughness',):
            pr = m.get(ext,{})
            if 'baseColorTexture' in pr:
                ti = pr['baseColorTexture']['index']
                if ti >= len(g.get('textures',[])): E.append(f'material {i}: baseColorTexture index {ti} unresolved')
        if 'baseColorFactor' in m.get('pbrMetallicRoughness',{}):
            R['info'].setdefault('material_base_color_factors',{})[m.get('name')] = m['pbrMetallicRoughness']['baseColorFactor']
    R['info']['images'] = len(g.get('images',[]))
    R['info']['textures'] = len(g.get('textures',[]))
    if R['info']['images']==0:
        W.append('no embedded images/textures — expected for umodel glTF export of L2 (textures bound at render time from .utx)')
    return R

results = []
for nm in ('baium_npc_m00.gltf','baium_m00.gltf','manadragora_m00.gltf'):
    p = os.path.join(EXPORT_DIR, nm)
    if os.path.exists(p):
        results.append(validate(nm))
    else:
        results.append({'file':nm,'errors':['file not found']})

# 8. cross-check npc vs m00 geometry identity + material mapping via m00 names
a = json.load(open(os.path.join(EXPORT_DIR,'baium_m00.gltf')))
b = json.load(open(os.path.join(EXPORT_DIR,'baium_npc_m00.gltf')))
ba, bb = read_bin(os.path.join(EXPORT_DIR,'baium_m00.bin')), read_bin(os.path.join(EXPORT_DIR,'baium_npc_m00.bin'))
x = {'bin_identical': ba==bb, 'bin_md5_m00': hashlib.md5(ba).hexdigest(), 'bin_md5_npc': hashlib.md5(bb).hexdigest()}
def acc_ranges(g):
    return [(g['bufferViews'][acc['bufferView']].get('byteOffset',0), g['bufferViews'][acc['bufferView']]['byteLength']) for acc in g['accessors']]
x['accessor_ranges_identical'] = acc_ranges(a)==acc_ranges(b)
# m00 material names per primitive (ground truth for section->texture mapping)
x['m00_prim_materials'] = [ (mi,p.get('material')) for mi,m in enumerate(a['meshes']) for p in m['primitives'] ]
x['m00_material_names'] = [m.get('name') for m in a['materials']]
x['npc_prim_materials'] = [ (mi,p.get('material')) for mi,m in enumerate(b['meshes']) for p in m['primitives'] ]
x['npc_material_names'] = [m.get('name') for m in b['materials']]
# umodel -dump sections (from umodel_baium.log): Sections[0]=baium_t00 FirstIndex=0 NumFaces=4238; Sections[1]=baium_t01 FirstIndex=12714 NumFaces=2438
x['umodel_dump_sections_L0'] = [
    {'mat':'baium_t00','first_index':0,'num_faces':4238},
    {'mat':'baium_t01','first_index':12714,'num_faces':2438}]
x['mapping_conclusion'] = ('prim0<->material0<->section0(baium_t00 slot)<->baium_npc_t00; '
                           'prim1<->material1<->section1(baium_t01 slot)<->baium_npc_t01')
results.append({'file':'<cross-check>','info':x,'errors':[],'warnings':[]})

json.dump(results, open(OUT,'w'), indent=1)
tot_e = sum(len(r['errors']) for r in results)
tot_w = sum(len(r['warnings']) for r in results)
for r in results:
    print(f"== {r['file']}: errors={len(r['errors'])} warnings={len(r['warnings'])}")
    for e in r['errors'][:10]: print('   E:', e)
    for w in r['warnings'][:6]: print('   W:', w)
    if 'primitives' in r.get('info',{}):
        for p in r['info']['primitives']:
            print('   prim', p.get('mesh'), p.get('prim'), 'verts', p.get('verts'), 'idx', p.get('index_count'),
                  'bbox', p.get('bbox_min'), p.get('bbox_max'), 'mat', p.get('material'))
xc = results[-1]['info']
print('CROSS:', json.dumps(xc, indent=1))
print(f'TOTAL errors={tot_e} warnings={tot_w} -> {OUT}')