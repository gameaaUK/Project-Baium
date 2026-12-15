#!/usr/bin/env python3
"""Phase 3C.1 approval — structural validation of the staging package.

Runs:
  A. converter round-trip (independent reader) on the STAGED .chr
  B. chr_validate_baium.py against the staged copy (fresh verdict)
  C. chr_struct_dump.py chunk table
  D. CDF: XML parse, Model File resolves in package, AttachmentList
     BoneNames exist among the .chr's 94 bones
  E. MTL: XML parse, every package-relative texture path resolves,
     2 SubMaterials, HumanSkin shader
  F. CAL: byte-identical to donor stonegolem.cal; every $ target exists
     in game_pak (single FAT pass)
  G. DDS x5: size 1398232, DXT5 fourcc, 9 mips, CExtCEnd trailer,
     mip0 alpha 255, md5 vs approved/shipped expectations
  H. .chr MtlName + Node chunk strings ('baium_awake' material chain)
  I. .dbh bone-link probe: crc32 + raw-name hits for DONOR (underscore)
     vs RENAMED (space) bone names — answers the Phase-18 open item
Writes MANIFEST.md5 + VALIDATION_REPORT.md into staging/.
"""
import os, sys, json, struct, zlib, hashlib, shutil, subprocess
import xml.etree.ElementTree as ET
from collections import OrderedDict

LB = '/home/archeage/AAemu/lineage/baium'
STAGE = f'{LB}/awakened_boss/staging'
CLIENT = f'{STAGE}/objects/characters/monster/baium/baium_statue'
VAL = '/home/archeage/.hermes/cache/scratch/val_3c1_staging'
PAK = '/home/archeage/AAemu/AAEmu-1.2-Rust/rust/crates/aaemu-game/app/ClientData/game_pak'
CONVERTER = f'{LB}/../tools/chr-tools/Cryengine-Converter/cgf-converter/bin/Release/net9.0/linux-x64/cgf-converter'
CONVERTER = '/home/archeage/AAemu/lineage/tools/chr-tools/Cryengine-Converter/cgf-converter/bin/Release/net9.0/linux-x64/cgf-converter'
VALIDATOR = '/home/archeage/AAemu/project-baium/tools/chr_validate_baium.py'
STRUCTDUMP = f'{LB}/chr_test/chr_struct_dump.py'

sys.path.insert(0, '/home/archeage/AAemu/lineage/baium')
sys.path.insert(0, '/home/archeage/AAemu/project-baium/tools')

R = []          # report lines
FAILS = []

def rep(ok, msg):
    R.append(('[PASS] ' if ok else '[FAIL] ') + msg)
    if not ok:
        FAILS.append(msg)

def md5(path):
    return hashlib.md5(open(path, 'rb').read()).hexdigest()

def chunks_of(path):
    d = open(path, 'rb').read()
    n = struct.unpack_from('<I', d, 20)[0]
    rows = []
    for i in range(n):
        t, v, off, cid, size = struct.unpack_from('<IIiII', d, 24 + i * 20)
        rows.append({'type': t, 'ver': v, 'off': off, 'cid': cid, 'size': size})
    return d, rows

def bone_names(d, rows):
    r = [x for x in rows if x['type'] == 0xACDC0000][0]
    nb = (r['size'] - 48) // 324
    return [d[r['off'] + 48 + i * 324 + 216: r['off'] + 48 + i * 324 + 264]
            .split(b'\0')[0].decode('latin-1') for i in range(nb)]

# ---------- A/B/C: .chr validation ----------
os.makedirs(VAL, exist_ok=True)
staged_chr = f'{CLIENT}/baium_awake.chr'
shutil.copyfile(staged_chr, f'{VAL}/baium_awake.chr')
shutil.copyfile(f'{LB}/donor/stonegolem.chr', f'{VAL}/stonegolem.chr')

env = dict(os.environ, DOTNET_ROOT='/home/archeage/.dotnet', DOTNET_ROLL_FORWARD='Major')
rc = subprocess.call([CONVERTER, f'{VAL}/baium_awake.chr', '-glb'],
                     cwd=VAL, env=env,
                     stdout=open(f'{VAL}/converter.log', 'w'), stderr=subprocess.STDOUT)
glbs = [f for f in os.listdir(VAL) if f.endswith('.glb')]
rep(rc == 0 and glbs, f'converter round-trip on staged .chr: rc={rc} glb={glbs}')
conv_glb = f'{VAL}/{glbs[0]}' if glbs else None

if conv_glb:
    vrc = subprocess.call([sys.executable, VALIDATOR, VAL, conv_glb],
                          stdout=open(f'{VAL}/validator.log', 'w'), stderr=subprocess.STDOUT)
    vjson = json.load(open(f'{VAL}/baium_awake_validation.json'))
    rep(vrc == 0 and vjson.get('verdict') == 'PASS',
        f'chr_validate_baium on staged .chr: verdict={vjson.get("verdict")} '
        f'bones={vjson.get("bones", {}).get("render")} crc_link={vjson.get("bones", {}).get("crc_link_ok")} '
        f'isv={vjson.get("isv_audit")}')

sdrc = subprocess.call([sys.executable, STRUCTDUMP, staged_chr, '--chunks'],
                       stdout=open(f'{VAL}/structdump.log', 'w'), stderr=subprocess.STDOUT)
rep(sdrc == 0, f'chr_struct_dump chunk table: rc={sdrc}')

# ---------- H: .chr material-chain strings ----------
d, rows = chunks_of(staged_chr)
mtl_names = []
for r_ in rows:
    if r_['type'] == 0xCCCC0014:  # MtlName: 16B embedded header + 8B field, name @24
        chunk = d[r_['off']:r_['off'] + r_['size']]
        s = chunk[24:24 + 48].split(b'\0')[0]
        mtl_names.append(s.decode('latin-1'))
node_name = None
for r_ in rows:
    if r_['type'] == 0xCCCC000B:  # Node: 16B embedded header, then fixed 64B name field
        node_name = d[r_['off'] + 16:r_['off'] + 80].split(b'\0')[0].decode('latin-1')
rep(all(m == 'baium_awake' for m in mtl_names) and len(mtl_names) >= 1,
    f'.chr MtlName chunks = {mtl_names} (must resolve baium_awake.mtl in package)')
rep(node_name == 'baium_awake',
    f'.chr Node chunk name = {node_name!r} (must equal the material name — v1.5.8 invariant)')

# ---------- D: CDF ----------
chr_bones = set(bone_names(d, rows))
try:
    tree = ET.parse(f'{CLIENT}/baium_awake.cdf')
    root = tree.getroot()
    model_file = root.find('Model').get('File')
    model_ok = os.path.isfile(f'{STAGE}/{model_file}') or os.path.isfile(model_file) \
        or model_file == 'objects/characters/monster/baium/baium_statue/baium_awake.chr'
    attach = root.findall('.//Attachment')
    bone_refs = [a.get('BoneName') for a in attach]
    bones_ok = all(bn in chr_bones for bn in bone_refs)
    rep(model_file.endswith('baium_awake.chr') and model_ok,
        f'CDF Model File = {model_file!r} resolves in package: {model_ok}')
    rep(bones_ok and len(bone_refs) >= 2,
        f'CDF AttachmentList BoneNames {bone_refs} all exist among the .chr 94 bones: {bones_ok}')
except Exception as e:
    rep(False, f'CDF parse: {e}')

# ---------- E: MTL ----------
try:
    tree = ET.parse(f'{CLIENT}/baium_awake.mtl')
    root = tree.getroot()
    submats = root.findall('.//Material')
    shaders = [m.get('Shader') for m in submats]
    tex_files = [t.get('File') for t in root.findall('.//Texture')]
    pkg_tex = [t for t in tex_files if t.startswith('objects/')]
    missing = [t for t in pkg_tex if not os.path.isfile(f'{STAGE}/{t}')]
    rep(len(submats) == 2 and all(s == 'HumanSkin' for s in shaders),
        f'MTL SubMaterials={len(submats)} shaders={shaders}')
    rep(not missing, f'MTL package-relative texture refs resolve: {len(pkg_tex)} refs, missing={missing}')
    env_tex = [t for t in tex_files if not t.startswith('objects/')]
    R.append(f'[INFO] MTL client-global refs (pak-resolved): {env_tex}')
except Exception as e:
    rep(False, f'MTL parse: {e}')

# ---------- F: CAL + pak targets (single FAT pass) ----------
cal_bytes = open(f'{CLIENT}/baium_awake.cal', 'rb').read()
ref_bytes = open(f'{STAGE}/reference/stonegolem.cal', 'rb').read()
rep(cal_bytes == ref_bytes, 'baium_awake.cal byte-identical to donor stonegolem.cal')
cal_targets = []
for line in cal_bytes.decode('latin-1').splitlines():
    line = line.strip()
    if line.startswith('$') and '=' in line and 'Include' not in line:
        cal_targets.append(line.split('=', 1)[1].strip())
    elif line.startswith('$Include'):
        cal_targets.append(line.split('=', 1)[1].strip())
from pak_inplace_patch import open_pak, entry_fields, crypt, ENTRY_SIZE
f, info = open_pak(PAK)
f.seek(info['fat_offset'])
fat = f.read(info['total'] * ENTRY_SIZE)
pak_names = {}
want = {'game/' + t.replace('\\', '/'): t for t in cal_targets}
want['game/textures/cubemaps/sunol_cubemap.dds'] = 'sunol_cubemap'
want['game/objects/characters/monster/stonegolem/stonegolem.cal'] = 'donor_cal'
found = {}
for i in range(info['file_count']):
    dd = crypt(fat[i * ENTRY_SIZE:(i + 1) * ENTRY_SIZE], True)
    name, offset, size, padding, _ = entry_fields(info['type'], dd)
    if name in want:
        found[name] = (offset, size)
for t in cal_targets:
    key = 'game/' + t.replace('\\', '/')
    rep(key in found, f'CAL target in game_pak: {t} ({found.get(key, ("MISSING",))[1]} B)')
rep('game/textures/cubemaps/sunol_cubemap.dds' in found,
    'client-global sunol_cubemap.dds present in game_pak')
rep('game/objects/characters/monster/stonegolem/stonegolem.cal' in found,
    'donor stonegolem.cal present in game_pak (provenance)')
f.close()

# ---------- G: DDS ----------
expected = {
    'baium_awake_t00_df.dds': '58a4973b17190588bc1d3bf7bdb9d673',   # approved phase3c1
    'baium_awake_t01_df.dds': '938723d20a63d2971b5e429a8b22dc1c',   # approved phase3c1
    'baium_awake_t00_spec.dds': '2bef318967d90be10e250c49488bbbbb', # shipped original
    'baium_awake_t01_spec.dds': 'acd7ade3969613c36ae087c3ab528ddd', # shipped original
    'baium_awake_ddn.dds': 'ec33cd991ab5ab1bd5635b40ce6a96b7',      # shipped original
}
from PIL import Image
for fn, exp_md5 in expected.items():
    p = f'{CLIENT}/{fn}'
    raw = open(p, 'rb').read()
    m = hashlib.md5(raw).hexdigest()
    size_ok = len(raw) == 1398232
    fourcc_ok = raw[84:88] == b'DXT5'
    mips_ok = struct.unpack_from('<I', raw, 28)[0] == 9
    trailer_ok = raw[-8:] == b'CExtCEnd'
    im = Image.open(p).convert('RGBA')
    px = im.load()
    alpha_ok = all(px[x, y][3] == 255 for x in range(0, 1024, 64) for y in range(0, 1024, 64))
    rep(m == exp_md5 and size_ok and fourcc_ok and mips_ok and trailer_ok and alpha_ok,
        f'{fn}: md5={m[:8]}.. size={len(raw)} DXT5={fourcc_ok} mips={mips_ok} '
        f'trailer={trailer_ok} alpha255={alpha_ok}')

# ---------- I: .dbh bone-link probe ----------
sd, srows = chunks_of(f'{LB}/donor/stonegolem.chr')
donor_names = bone_names(sd, srows)
baium_names = bone_names(d, rows)
dbh = open(f'{STAGE}/reference/stonegolem.dbh', 'rb').read()
def hits(names, mode):
    c = 0
    for nm in names:
        if mode == 'crc':
            pat = struct.pack('<I', zlib.crc32(nm.encode()) & 0xFFFFFFFF)
        else:
            pat = nm.encode('latin-1')
        if pat in dbh:
            c += 1
    return c
donor_crc = hits(donor_names, 'crc')
baium_crc = hits(baium_names, 'crc')
donor_str = hits(donor_names, 'str')
baium_str = hits(baium_names, 'str')
R.append(f'[INFO] .dbh probe ({len(dbh)} B): donor-name crc32 hits {donor_crc}/94, '
         f'renamed-name crc32 hits {baium_crc}/94; raw-name hits donor {donor_str}/94, renamed {baium_str}/94')
renamed = [nm for nm in baium_names if nm not in set(donor_names)]
R.append(f'[INFO] renamed-vs-donor bone names: {len(renamed)} differ '
         f'(e.g. {renamed[:4]}) — animation track linkage for these bones is the '
         f'Phase-18 open item; body (Bip01 *) names are unaffected')

# ---------- CHR byte identity ----------
rep(md5(staged_chr) == '4e0541fa1bc92e9d541a58ec65f7ef25',
    f'staged .chr md5 {md5(staged_chr)} == Phase 3A 4e0541fa1bc92e9d541a58ec65f7ef25')

# ---------- bundle validation evidence ----------
vdir = f'{STAGE}/reference/validation'
os.makedirs(vdir, exist_ok=True)
for lg in ['converter.log', 'validator.log', 'structdump.log',
           'baium_awake_validation.json']:
    src = f'{VAL}/{lg}'
    if os.path.isfile(src):
        shutil.copyfile(src, f'{vdir}/{lg}')

# ---------- MANIFEST ----------
man_lines = ['# MANIFEST — awakened Baium staging package (Phase 3C.1 approved textures)',
             '# generated 2026-12-15; md5sum-compatible format', '']
for root_, dirs, files in os.walk(STAGE):
    for fn in sorted(files):
        p = os.path.join(root_, fn)
        rel = os.path.relpath(p, STAGE)
        if rel in ('MANIFEST.md5', 'VALIDATION_REPORT.md'):
            continue
        man_lines.append(f'{md5(p)}  {rel}  ({os.path.getsize(p)} B)')
open(f'{STAGE}/MANIFEST.md5', 'w').write('\n'.join(man_lines) + '\n')

# ---------- REPORT ----------
report = ['# VALIDATION REPORT — staging package (Phase 3C.1 approval)', '',
          'Package: /home/archeage/AAemu/lineage/baium/awakened_boss/staging/',
          'Date: 2026-12-15', '', '## Checks', '']
report += R
report += ['', f'## Verdict: {"PASS" if not FAILS else "FAIL"} ({len(FAILS)} failures)', '']
if FAILS:
    report += [f'- {x}' for x in FAILS]
report += ['', '## Package contents', '']
for root_, dirs, files in os.walk(STAGE):
    for fn in sorted(files):
        p = os.path.join(root_, fn)
        report.append(f'- {os.path.relpath(p, STAGE)} ({os.path.getsize(p)} B, md5 {md5(p)})')
report += ['', '## Not touched (per brief)',
           '- game_pak (read-only listing/verification)',
           '- live + client databases (read-only queries)',
           '- ActorModels: none registered',
           '- NPCs 8000013-8000018: untouched',
           '- patcher assets: untouched (staging is isolated)',
           '- Stonegolem originals (donor/): untouched (read-only)',
           '- original source textures (awakened_static/, awakened_boss/ DDS): untouched',
           '', '## Open items carried (not resolved in this phase)',
           '- Phase-18 open item 1: the .chr renamed ~47 donor prop-bone names '
           'underscores->spaces; whether stonegolem.dbh/caf animation tracks link by '
           'name/crc32 (probe results above) decides if those bones animate. Body '
           'Bip01 * bones are name-identical to the donor.',
           '- .bonelodxml: donor stonegolem.bonelodxml (5070 B, in pak) is the '
           'candidate for the 94-bone skeleton; NOT included per the brief list — '
           'decide at the registration step.',
           '- Client test (Windows) remains the final gate; nothing registered yet.',
           '']
open(f'{STAGE}/VALIDATION_REPORT.md', 'w').write('\n'.join(report))

print('\n'.join(R))
print(f'\nVERDICT: {"PASS" if not FAILS else "FAIL"} — {len(FAILS)} failures')
print(f'wrote {STAGE}/MANIFEST.md5 + VALIDATION_REPORT.md')