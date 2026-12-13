#!/usr/bin/env python3
"""register_baium_awakened_static.py -- isolated PrefabModel registration for the
COLOURED static "BaiumAwakenedStatic" NPC (Project-Baium v1.5.6).

The awakened STATIC form: the same validated geometry as the stone (NPC 8000014,
which stays grey/petrified), but with the awakened L2 skin. Ground truth from
umodel's shader-props export (LineageMonstersTex, baium_m00 -> shaders
baium_t00/baium_t01, confirmed identical for antaras_m00):

    Diffuse        = Texture'baium.baium_t00_sp'   <- the _sp RGB IS the skin
    SpecularityMask= Texture'baium.baium_t00_sp'   <- the _sp alpha is the mask
    NormalMap      = None                          <- flat normal
    AlphaTest      = false                         <- alpha not used for cutout

There is NO separate baium_t00/t01 diffuse texture in the client; the "_sp"
textures are packed (RGB=skin, A=specularity mask). The 1392 B "baium_t00/
baium_t01" entries are the SHADER objects, not textures.

Asset chain (all NEW ids; 8000012/13/14 + every juggernaut record untouched):
  npcs 8000015 "BaiumAwakenedStatic"
    -> models 8000012 (sub_type PrefabModel)
      -> prefab_models / prefab_elements 8000012
         file_path = cgf://objects/characters/monster/baium/baium_statue/baium_awakened_static.cgf
  The .cgf carries MtlName "baium_awakened_static" -> baium_awakened_static.mtl
  -> baium_awakened_static_t00_df/_t01_df.dds (opaque _sp RGB) +
     _t00_spec/_t01_spec.dds (the _sp alpha as grayscale specularity masks) +
     _ddn.dds (flat, NormalMap=None).

npcs 8000015 clones npc 8000014 (the stone) so it keeps scale 2.0 / faction 115
/ the inert AI (ai_file_id 25 'dummy', aggression 'f'). models 8000012 clones
the stone's PrefabModel models row 8000011. Column names are matched
case-insensitively (server DB uses COMMENT, client DB uses comment).

Usage:
  python register_baium_awakened_static.py --db <compact.sqlite3> --status
  python register_baium_awakened_static.py --db <compact.sqlite3> --apply
  python register_baium_awakened_static.py --db <compact.sqlite3> --rollback
"""
import argparse, os, sqlite3, sys

AWAKE_NPC    = 8000015
AWAKE_MODEL  = 8000012
AWAKE_PREFAB = 8000012
AWAKE_ELEM   = 8000012
NPC_SRC      = 8000014     # clone the stone (scale/faction/inert AI)
MODEL_SRC    = 8000011     # clone the stone's PrefabModel models row
# v1.5.8: short material name. The 21-char 'baium_awakened_static' failed the
# client's material lookup (v1.5.7 rendered the NPC invisible); every name that
# provably resolves is short ('baium_statue' 12, 'ga_giantstone_01' 16). The
# .cgf/.mtl/.dds and the MtlName+Node chunks all carry 'baium_awake' (11).
CGF_PATH     = "objects/characters/monster/baium/baium_statue/baium_awake.cgf"
FILE_PATH    = "cgf://" + CGF_PATH


def cols(c, t):
    return [r[1] for r in c.execute(f"PRAGMA table_info({t})")]


def has(c, t, i):
    return c.execute(f"SELECT 1 FROM {t} WHERE id=?", (i,)).fetchone() is not None


def clone(c, table, src_id, new_id, overrides):
    cs = cols(c, table)
    row = c.execute(f"SELECT * FROM {table} WHERE id=?", (src_id,)).fetchone()
    if row is None:
        raise SystemExit(f"source {table} id={src_id} not found in this DB")
    d = dict(zip(cs, row))
    d["id"] = new_id
    low = {x.lower(): x for x in cs}
    for k, v in overrides.items():
        d[low.get(k.lower(), k)] = v
    c.execute(f"INSERT INTO {table} ({','.join(cs)}) VALUES ({','.join('?'*len(cs))})",
              tuple(d[x] for x in cs))


def ensure_awake(c, verbose=True):
    added = []
    if not has(c, "prefab_models", AWAKE_PREFAB):
        c.execute("INSERT INTO prefab_models (id) VALUES (?)", (AWAKE_PREFAB,))
        added.append(f"prefab_models {AWAKE_PREFAB}")
    if not has(c, "prefab_elements", AWAKE_ELEM):
        c.execute("INSERT INTO prefab_elements (id,prefab_model_id,state_id,file_path) "
                  "VALUES (?,?,?,?)", (AWAKE_ELEM, AWAKE_PREFAB, 1, FILE_PATH))
        added.append(f"prefab_elements {AWAKE_ELEM} -> {FILE_PATH}")
    else:
        # v1.5.8 idempotent fixup: existing rows may point at the old long
        # material name; repoint them at the short 'baium_awake' .cgf.
        cur = c.execute("SELECT file_path FROM prefab_elements WHERE id=?",
                        (AWAKE_ELEM,)).fetchone()[0]
        if cur != FILE_PATH:
            c.execute("UPDATE prefab_elements SET file_path=? WHERE id=?",
                      (FILE_PATH, AWAKE_ELEM))
            added.append(f"prefab_elements {AWAKE_ELEM} file_path repointed -> {FILE_PATH}")
    if not has(c, "models", AWAKE_MODEL):
        clone(c, "models", MODEL_SRC, AWAKE_MODEL,
              {"sub_id": AWAKE_PREFAB, "name": "baium_awakened_static",
               "comment": "baium_awakened_static"})
        added.append(f"models {AWAKE_MODEL} (PrefabModel -> prefab {AWAKE_PREFAB})")
    if not has(c, "npcs", AWAKE_NPC):
        # clones the stone: scale 2.0 / faction 115 / ai 25 'dummy' / aggression
        # 'f' all inherited -- the coloured twin is as static as the grey one.
        clone(c, "npcs", NPC_SRC, AWAKE_NPC,
              {"name": "BaiumAwakenedStatic", "model_id": AWAKE_MODEL})
        added.append(f"npcs {AWAKE_NPC} 'BaiumAwakenedStatic' (model {AWAKE_MODEL})")
    if verbose:
        print("  " + ("; ".join(added) if added else "(already registered)"))
    return added


def status(db):
    c = sqlite3.connect(db)
    print(f"db: {db}")
    for t, i in (("prefab_models", AWAKE_PREFAB), ("prefab_elements", AWAKE_ELEM),
                 ("models", AWAKE_MODEL), ("npcs", AWAKE_NPC)):
        print(f"  {t} {i}: {'PRESENT' if has(c, t, i) else 'ABSENT'}")
    if has(c, "npcs", AWAKE_NPC):
        r = c.execute("SELECT n.id,n.name,n.model_id,m.name,m.sub_id,m.sub_type "
                      "FROM npcs n JOIN models m ON m.id=n.model_id WHERE n.id=?",
                      (AWAKE_NPC,)).fetchone()
        print(f"  chain: npc {r[0]} '{r[1]}' -> model {r[2]} '{r[3]}' (sub_id {r[4]}, {r[5]})")
        if has(c, "prefab_elements", AWAKE_ELEM):
            print(f"  geometry: {c.execute('SELECT file_path FROM prefab_elements WHERE id=?',(AWAKE_ELEM,)).fetchone()[0]}")
    c.close()


def apply(db):
    c = sqlite3.connect(db)
    ensure_awake(c)
    c.commit()
    r = c.execute("SELECT n.id,m.sub_type,pe.file_path FROM npcs n "
                  "JOIN models m ON m.id=n.model_id "
                  "JOIN prefab_elements pe ON pe.prefab_model_id=m.sub_id "
                  "WHERE n.id=?", (AWAKE_NPC,)).fetchone()
    c.close()
    print(f"  VERIFIED: npc {r[0]} ({r[1]}) -> {r[2]}" if r else "  WARNING: chain did not resolve",
          file=sys.stderr if not r else sys.stdout)


def rollback(db):
    c = sqlite3.connect(db)
    for t, i in (("npcs", AWAKE_NPC), ("models", AWAKE_MODEL),
                 ("prefab_elements", AWAKE_ELEM), ("prefab_models", AWAKE_PREFAB)):
        if has(c, t, i):
            c.execute(f"DELETE FROM {t} WHERE id=?", (i,))
    c.commit()
    c.close()
    print(f"  removed npcs {AWAKE_NPC}, models {AWAKE_MODEL}, "
          f"prefab_elements {AWAKE_ELEM}, prefab_models {AWAKE_PREFAB}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    for m in ("status", "apply", "rollback"):
        g.add_argument("--" + m, action="store_true")
    a = p.parse_args()
    if not os.path.exists(a.db):
        sys.exit(f"db not found: {a.db}")
    {"status": status, "apply": apply, "rollback": rollback}[
        next(m for m in ("status", "apply", "rollback") if getattr(a, m))](a.db)


if __name__ == "__main__":
    main()
