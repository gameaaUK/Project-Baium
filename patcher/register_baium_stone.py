#!/usr/bin/env python3
"""register_baium_stone.py -- isolated PrefabModel registration for the static
"Baium Stone" NPC (dormant statue: renders .cgf geometry, NO animation graph).

Why PrefabModel: every actor_model in this client carries an animation_graph
(0 of 755 are null), so a .chr character always runs the animation pipeline --
and the L2-derived baium skeleton crashes it. A PrefabModel NPC instead points
straight at static .cgf geometry via prefab_elements.file_path, with NO
actor_models row and NO animation_graph. 46 stock NPCs already use this path
(fence, lootboxes, defense towers), so it is proven in this exact client.

Chain (all NEW ids; 8000012/8000013 + every juggernaut record untouched):
  npcs 8000014 "BaiumStone" -> models 8000011 (sub_type PrefabModel)
    -> prefab_models 8000011 -> prefab_elements 8000011
         file_path = cgf://objects/characters/monster/baium/baium_statue/baium_stone.cgf

  npcs 8000014 clones npc 8000013 (Baium) so it keeps Baium's scale/faction,
  then overrides the AI to the stock inert PrefabModel pattern (v1.5.2:
  ai_file_id 25 'dummy' + aggression 'f' -- cloning 8000013 wholesale
  inherited 'roaming' + aggressive, and with no actor_models row the server's
  1.0 m/s speed fallback made the stone wander).
  models 8000011 clones a known-good PrefabModel row (1416 lootbox) for valid
  column defaults, then overrides sub_id/name. Column names are matched
  case-insensitively (server DB uses COMMENT, client DB uses comment).

Usage:
  python register_baium_stone.py --db <compact.sqlite3> --status
  python register_baium_stone.py --db <compact.sqlite3> --apply
  python register_baium_stone.py --db <compact.sqlite3> --rollback
"""
import argparse, os, sqlite3, sys

STONE_NPC    = 8000014
STONE_MODEL  = 8000011
STONE_PREFAB = 8000011
STONE_ELEM   = 8000011
NPC_SRC      = 8000013     # clone Baium's npc row (scale 2.0 / faction / AI)
PREFAB_SRC   = 1416        # clone a known-good PrefabModel models row (lootbox)
STONE_AI_FILE = 25         # 'dummy' AI -- the stock lootbox AI (inert, static)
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
        raise SystemExit(f"source {table} id={src_id} not found in this DB")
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
              {"sub_id": STONE_PREFAB, "name": "baium_stone", "comment": "baium_stone"})
        added.append(f"models {STONE_MODEL} (PrefabModel -> prefab {STONE_PREFAB})")
    if not has(c, "npcs", STONE_NPC):
        # v1.5.2: inert AI, matching every stock PrefabModel (lootbox pattern).
        # Cloning 8000013 wholesale inherited ai_file_id 13 'roaming' +
        # aggression 't'; a PrefabModel has no actor_models/stance row, so the
        # server's 1.0 m/s speed fallback made the "stone" wander back and
        # forth. ai 25 = 'dummy' (the lootbox AI -- no movement, no attacks),
        # aggression 'f' = passive. AI is server-side, but the field is kept
        # consistent in both DBs so the rows never disagree.
        clone(c, "npcs", NPC_SRC, STONE_NPC,
              {"name": "BaiumStone", "model_id": STONE_MODEL,
               "ai_file_id": STONE_AI_FILE, "aggression": "f"})
        added.append(f"npcs {STONE_NPC} 'BaiumStone' (model {STONE_MODEL}, "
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