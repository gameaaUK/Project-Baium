#!/usr/bin/env python3
"""Phase 3C.1 approval — build the isolated staging package for the
corrected awakened Baium asset set.

Layout (client-relative, mirrors the .mtl texture paths):
  staging/objects/characters/monster/baium/baium_statue/
    baium_awake.chr           copy of donor/ (Phase 3A byte-identical)
    baium_awake.mtl           copy (unchanged)
    baium_awake_t00_df.dds    CORRECTED (phase3c1)
    baium_awake_t01_df.dds    CORRECTED (phase3c1)
    baium_awake_t00_spec.dds  existing (unchanged)
    baium_awake_t01_spec.dds  existing (unchanged)
    baium_awake_ddn.dds       existing (unchanged)
    baium_awake.cdf           BUILT: v1.5.15 proven pattern, Model repointed
                              to baium_awake.chr, AttachmentList BoneNames
                              set to the .chr's ACTUAL bone names
                              ('item hand r'/'item hand l' — spaces)
    baium_awake.cal           BUILT: byte-copy of the donor stonegolem.cal
                              (donor anim binding — all targets pak-verified)
  staging/reference/
    stonegolem.dbh            copy from game_pak (the .cal's TracksDBH)
    stonegolem.cal            copy from game_pak (provenance)

Nothing outside staging/ is written. game_pak, DBs, patcher assets,
Stonegolem originals, NPCs: read-only.
"""
import os, shutil, sys, hashlib
sys.path.insert(0, '/home/archeage/AAemu/lineage/baium')
from pak_inplace_patch import open_pak, find_entry

LB = '/home/archeage/AAemu/lineage/baium'
STAGE = f'{LB}/awakened_boss/staging'
CLIENT_DIR = f'{STAGE}/objects/characters/monster/baium/baium_statue'
REF_DIR = f'{STAGE}/reference'
PAK = '/home/archeage/AAemu/AAEmu-1.2-Rust/rust/crates/aaemu-game/app/ClientData/game_pak'

os.makedirs(CLIENT_DIR, exist_ok=True)
os.makedirs(REF_DIR, exist_ok=True)

def md5(path):
    return hashlib.md5(open(path, 'rb').read()).hexdigest()

# ---- 1. copies ----
copies = [
    (f'{LB}/donor/baium_awake.chr',              f'{CLIENT_DIR}/baium_awake.chr'),
    (f'{LB}/awakened_boss/baium_awake.mtl',      f'{CLIENT_DIR}/baium_awake.mtl'),
    (f'{LB}/awakened_boss/phase3c1/baium_awake_t00_df.dds', f'{CLIENT_DIR}/baium_awake_t00_df.dds'),
    (f'{LB}/awakened_boss/phase3c1/baium_awake_t01_df.dds', f'{CLIENT_DIR}/baium_awake_t01_df.dds'),
    (f'{LB}/awakened_boss/baium_awake_t00_spec.dds',        f'{CLIENT_DIR}/baium_awake_t00_spec.dds'),
    (f'{LB}/awakened_boss/baium_awake_t01_spec.dds',        f'{CLIENT_DIR}/baium_awake_t01_spec.dds'),
    (f'{LB}/awakened_boss/baium_awake_ddn.dds',             f'{CLIENT_DIR}/baium_awake_ddn.dds'),
]
for src, dst in copies:
    shutil.copyfile(src, dst)
    print(f'copied {os.path.basename(src)}  md5={md5(dst)}')

# ---- 2. build baium_awake.cdf from the proven v1.5.15 pattern ----
cdf_src = '/home/archeage/AAemu/project-baium/patcher/assets/objects/characters/monster/baium/baium_statue/baium_statue_actor.cdf'
cdf = open(cdf_src, 'rb').read()
assert b'baium_statue_actor.chr' in cdf and b'item_hand_r' in cdf and b'item_hand_l' in cdf
cdf = cdf.replace(b'baium_statue_actor.chr', b'baium_awake.chr')
cdf = cdf.replace(b'item_hand_r', b'item hand r')
cdf = cdf.replace(b'item_hand_l', b'item hand l')
open(f'{CLIENT_DIR}/baium_awake.cdf', 'wb').write(cdf)
print(f'built baium_awake.cdf ({len(cdf)} B) from baium_statue_actor.cdf pattern')

# ---- 3. build baium_awake.cal = byte-copy of donor stonegolem.cal ----
f, info = open_pak(PAK)
ok, payload = find_entry(f, info, 'game/objects/characters/monster/stonegolem/stonegolem.cal')
assert ok
idx, name, offset, size, d = payload
f.seek(offset)
cal = f.read(size)
open(f'{CLIENT_DIR}/baium_awake.cal', 'wb').write(cal)
open(f'{REF_DIR}/stonegolem.cal', 'wb').write(cal)
print(f'built baium_awake.cal ({size} B) = byte-copy of donor stonegolem.cal')

# ---- 4. reference dbh from pak ----
ok, payload = find_entry(f, info, 'game/animations/monster/stonegolem/stonegolem.dbh')
assert ok
idx, name, offset, size, d = payload
f.seek(offset)
dbh = f.read(size)
open(f'{REF_DIR}/stonegolem.dbh', 'wb').write(dbh)
print(f'reference/stonegolem.dbh ({size} B) md5={md5(f"{REF_DIR}/stonegolem.dbh")}')
f.close()

print('\nstaging tree:')
for root, dirs, files in os.walk(STAGE):
    for fn in sorted(files):
        p = os.path.join(root, fn)
        print(f'  {os.path.relpath(p, STAGE)}  ({os.path.getsize(p)} B, md5 {md5(p)})')