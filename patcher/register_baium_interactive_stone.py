#!/usr/bin/env python3
"""register_baium_interactive_stone.py -- docs/14 gate A0: the interactive
"dormant stone" NPC 8000016 'BaiumDormantStone'.

Same proven STATIC PrefabModel chain as 8000014 (baium_stone.cgf geometry, NO
animation graph, inert ai 25 'dummy' / aggression 'f'), but an INDEPENDENT
registration with its own ids: this NPC is the interactive anchor for the
awakening design (docs/14) -- a later gate gives it an npc_interaction_set
whose trigger despawns the stone and spawns the awakened boss at the same
transform (the engine has no runtime model-swap primitive). Nothing about
8000012/8000013/8000014/8000015 is touched.

Chain (all NEW ids; verified free 2026-12-13: npcs max 8000015,
models/prefab_models/prefab_elements max 8000012):
  npcs 8000016 'BaiumDormantStone' -> models 8000013 (sub_type PrefabModel)
    -> prefab_models 8000013 -> prefab_elements 8000013
         file_path = cgf://objects/characters/monster/baium/baium_statue/baium_stone.cgf

  The npcs row clones 8000014 (the confirmed-working inert stone -- ai 25,
  aggression 'f', scale/faction inherited) and overrides name + model_id, so
  gate A0 renders with exactly the guarantee 8000014 already proved.
  models 8000013 clones a known-good PrefabModel row (1416 lootbox) for valid
  column defaults, then overrides sub_id/name. Column names are matched
  case-insensitively (server DB uses COMMENT, client DB uses comment).

Usage:
  python register_baium_interactive_stone.py --db <compact.sqlite3> --status
  python register_baium_interactive_stone.py --db <compact.sqlite3> --apply
  python register_baium_interactive_stone.py --db <compact.sqlite3> --rollback
"""
import argparse, os, sqlite3, sys

STONE_NPC    = 8000016
STONE_MODEL  = 8000013
STONE_PREFAB = 8000013
STONE_ELEM   = 8000013
NPC_SRC      = 8000014     # clone the confirmed inert stone (ai 25 / passive)
PREFAB_SRC   = 1416        # clone a known-good PrefabModel models row (lootbox)
STONE_AI_FILE = 25         # 'dummy' AI -- the stock inert PrefabModel AI
NPC_NAME     = "BaiumDormantStone"
CGF_PATH     = "objects/characters/monster/baium/baium_statue/baium_stone.cgf"
FILE_PATH    = "cgf://" + CGF_PATH


def cols(c, t):
    return [r[1] for r in c.execute(f"PRAGMA table_info({t})")]


def has(c, t, i):
    return c.execute(f"SELECT 1 FROM {t} WHERE id=?", (i,)).fetchone() is not None


def clone(c, table, src_id, new_id, overrides):
    cs = cols(c, table)
    row = c.execute(f"SELECT * FROM {table} WHERE id=?", (src_id,)).fetchone()
    if row is None:
        raise SystemExit(f"source {table} id={src_id} not found in this DB "
                         f"(run register_baium_stone.py first)")
    d = dict(zip(cs, row))
    d["id"] = new_id
    low = {x.lower(): x for x in cs}
    for k, v in overrides.items():
        d[low.get(k.lower(), k)] = v
    c.execute(f"INSERT INTO {table} ({','.join(cs)}) VALUES ({','.join('?'*len(cs))})",
              tuple(d[x] for x in cs))


def ensure_stone(c, verbose=True):
    added = []
    if not has(c, "prefab_models", STONE_PREFAB):
        c.execute("INSERT INTO prefab_models (id) VALUES (?)", (STONE_PREFAB,))
        added.append(f"prefab_models {STONE_PREFAB}")
    if not has(c, "prefab_elements", STONE_ELEM):
        c.execute("INSERT INTO prefab_elements (id,prefab_model_id,state_id,file_path) "
                  "VALUES (?,?,?,?)", (STONE_ELEM, STONE_PREFAB, 1, FILE_PATH))
        added.append(f"prefab_elements {STONE_ELEM} -> {FILE_PATH}")
    if not has(c, "models", STONE_MODEL):
        clone(c, "models", PREFAB_SRC, STONE_MODEL,
              {"sub_id": STONE_PREFAB, "name": "baium_dormant_stone",
               "comment": "baium_dormant_stone"})
        added.append(f"models {STONE_MODEL} (PrefabModel -> prefab {STONE_PREFAB})")
    if not has(c, "npcs", STONE_NPC):
        # Same inert pattern as 8000014 (v1.5.2 lesson): ai 25 'dummy' +
        # aggression 'f' -- a PrefabModel has no actor_models/stance row, so
        # any roaming AI + the 1.0 m/s speed fallback made stones wander.
        # The interaction trigger (docs/14 gate A1) is SERVER-side and does
        # not need the NPC to move or aggro.
        clone(c, "npcs", NPC_SRC, STONE_NPC,
              {"name": NPC_NAME, "model_id": STONE_MODEL,
               "ai_file_id": STONE_AI_FILE, "aggression": "f"})
        added.append(f"npcs {STONE_NPC} '{NPC_NAME}' (model {STONE_MODEL}, "
                     f"ai {STONE_AI_FILE} dummy, passive)")
    if verbose:
        print("  " + ("; ".join(added) if added else "(already registered)"))
    return added


def status(db):
    c = sqlite3.connect(db)
    print(f"db: {db}")
    for t, i in (("prefab_models", STONE_PREFAB), ("prefab_elements", STONE_ELEM),
                 ("models", STONE_MODEL), ("npcs", STONE_NPC)):
        print(f"  {t} {i}: {'PRESENT' if has(c, t, i) else 'ABSENT'}")
    if has(c, "npcs", STONE_NPC):
        r = c.execute("SELECT n.id,n.name,n.model_id,m.name,m.sub_id,m.sub_type "
                      "FROM npcs n JOIN models m ON m.id=n.model_id WHERE n.id=?",
                      (STONE_NPC,)).fetchone()
        print(f"  chain: npc {r[0]} '{r[1]}' -> model {r[2]} '{r[3]}' (sub_id {r[4]}, {r[5]})")
        if has(c, "prefab_elements", STONE_ELEM):
            print(f"  geometry: {c.execute('SELECT file_path FROM prefab_elements WHERE id=?',(STONE_ELEM,)).fetchone()[0]}")
    c.close()


def apply(db):
    c = sqlite3.connect(db)
    ensure_stone(c)
    c.commit()
    r = c.execute("SELECT n.id,m.sub_type,pe.file_path FROM npcs n "
                  "JOIN models m ON m.id=n.model_id "
                  "JOIN prefab_elements pe ON pe.prefab_model_id=m.sub_id "
                  "WHERE n.id=?", (STONE_NPC,)).fetchone()
    c.close()
    print(f"  VERIFIED: npc {r[0]} ({r[1]}) -> {r[2]}" if r else "  WARNING: chain did not resolve",
          file=sys.stderr if not r else sys.stdout)


def rollback(db):
    c = sqlite3.connect(db)
    for t, i in (("npcs", STONE_NPC), ("models", STONE_MODEL),
                 ("prefab_elements", STONE_ELEM), ("prefab_models", STONE_PREFAB)):
        if has(c, t, i):
            c.execute(f"DELETE FROM {t} WHERE id=?", (i,))
    c.commit()
    c.close()
    print(f"  removed npcs {STONE_NPC}, models {STONE_MODEL}, "
          f"prefab_elements {STONE_ELEM}, prefab_models {STONE_PREFAB}")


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
