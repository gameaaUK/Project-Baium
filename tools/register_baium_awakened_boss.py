#!/usr/bin/env python3
"""register_baium_awakened_boss.py -- docs/14 gate A2: the AWAKENED BOSS NPC
8000017 'BaiumAwakenedBoss' -- the form the dormant stone (8000016) becomes
when the player triggers the awakening interaction.

Design (docs/14 section 3.3): the engine has NO runtime model-swap/morph
primitive, so the awakening is an entity replacement -- the stone despawns and
this boss spawns at the same transform (gate A1's trigger does that). This
script only registers the boss TEMPLATE; the trigger is separate.

The combat profile clones 8000012 'Baium' (the Phase-0 host boss: LEVEL 60,
ai_file_id 13, aggression 't', scale 2.0, faction 115, base_skill_id 2,
npc_kind_id 1) and overrides:
  name           -> 'BaiumAwakenedBoss'
  model_id       -> models 8000014 (NEW independent PrefabModel chain below)
  npc_grade_id   -> 8 (highest tier attested in this client's data; the
                    docs/14 Q1 proposal for the "3 stars epic" boss -- one
                    line to change if the operator points at the real mapping)
  ai_file_id / aggression -> 13 / 't' (explicit, identical to 8000012)

Chain (all NEW ids; verified free 2026-12-13: npcs max 8000016,
models/prefab_models/prefab_elements max 8000013):
  npcs 8000017 'BaiumAwakenedBoss' -> models 8000014 (sub_type PrefabModel)
    -> prefab_models 8000014 -> prefab_elements 8000014
         file_path = cgf://objects/characters/monster/baium/baium_statue/baium_awake.cgf

The geometry/material is the CONFIRMED-RENDERING awakened static (8000015's
asset -- brown/bronze, short material name 'baium_awake'). NOTE (docs/14
gate A3 risk): a PrefabModel has no animation graph, so the boss will not
play attack animations -- gate A3 verifies the client degrades gracefully.
The animated .chr (gate B, parked) can replace this chain later by repointing
prefab_elements.file_path.

Usage:
  python register_baium_awakened_boss.py --db <compact.sqlite3> --status
  python register_baium_awakened_boss.py --db <compact.sqlite3> --apply
  python register_baium_awakened_boss.py --db <compact.sqlite3> --rollback
"""
import argparse, os, sqlite3, sys

BOSS_NPC    = 8000017
BOSS_MODEL  = 8000014
BOSS_PREFAB = 8000014
BOSS_ELEM   = 8000014
NPC_SRC      = 8000012     # clone Baium's combat profile (LEVEL 60 boss)
PREFAB_SRC   = 1416        # clone a known-good PrefabModel models row (lootbox)
# v1.5.12: ai 15 'hold_position' instead of 8000012's ai 13 'roaming' -- the
# operator's test showed a roaming PrefabModel boss "moving back and forth
# like a static image" (a static mesh translating with no animation). Stock
# precedent for a STATIONARY hostile: npc 10011 (ai 15, aggression t,
# npc_ai_param_id 0 defaults). The boss now holds the awakening spot and
# alerts/attacks from there.
BOSS_AI_FILE = 15          # 'hold_position' AI (stationary, alert/attack)
BOSS_GRADE   = 8           # docs/14 Q1 proposal (highest attested tier)
NPC_NAME     = "BaiumAwakenedBoss"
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


def ensure_boss(c, verbose=True):
    added = []
    if not has(c, "prefab_models", BOSS_PREFAB):
        c.execute("INSERT INTO prefab_models (id) VALUES (?)", (BOSS_PREFAB,))
        added.append(f"prefab_models {BOSS_PREFAB}")
    if not has(c, "prefab_elements", BOSS_ELEM):
        c.execute("INSERT INTO prefab_elements (id,prefab_model_id,state_id,file_path) "
                  "VALUES (?,?,?,?)", (BOSS_ELEM, BOSS_PREFAB, 1, FILE_PATH))
        added.append(f"prefab_elements {BOSS_ELEM} -> {FILE_PATH}")
    if not has(c, "models", BOSS_MODEL):
        clone(c, "models", PREFAB_SRC, BOSS_MODEL,
              {"sub_id": BOSS_PREFAB, "name": "baium_awake_boss",
               "comment": "baium_awake_boss"})
        added.append(f"models {BOSS_MODEL} (PrefabModel -> prefab {BOSS_PREFAB})")
    if not has(c, "npcs", BOSS_NPC):
        clone(c, "npcs", NPC_SRC, BOSS_NPC,
              {"name": NPC_NAME, "model_id": BOSS_MODEL,
               "npc_grade_id": BOSS_GRADE,
               "ai_file_id": BOSS_AI_FILE, "aggression": "t"})
        added.append(f"npcs {BOSS_NPC} '{NPC_NAME}' (model {BOSS_MODEL}, "
                     f"grade {BOSS_GRADE}, ai {BOSS_AI_FILE}, aggressive)")
    else:
        # v1.5.12 update path: existing rows registered with the old roaming
        # AI (13) get migrated to hold_position (15) so both DBs agree.
        r = c.execute("SELECT ai_file_id FROM npcs WHERE id=?", (BOSS_NPC,)).fetchone()
        if r is not None and r[0] != BOSS_AI_FILE:
            c.execute("UPDATE npcs SET ai_file_id=? WHERE id=?", (BOSS_AI_FILE, BOSS_NPC))
            added.append(f"npcs {BOSS_NPC}.ai_file_id {r[0]} -> {BOSS_AI_FILE} (hold_position)")
    if verbose:
        print("  " + ("; ".join(added) if added else "(already registered)"))
    return added


def status(db):
    c = sqlite3.connect(db)
    print(f"db: {db}")
    for t, i in (("prefab_models", BOSS_PREFAB), ("prefab_elements", BOSS_ELEM),
                 ("models", BOSS_MODEL), ("npcs", BOSS_NPC)):
        print(f"  {t} {i}: {'PRESENT' if has(c, t, i) else 'ABSENT'}")
    if has(c, "npcs", BOSS_NPC):
        r = c.execute("SELECT n.id,n.name,n.model_id,n.npc_grade_id,n.LEVEL,n.aggression,"
                      "m.name,m.sub_id,m.sub_type "
                      "FROM npcs n JOIN models m ON m.id=n.model_id WHERE n.id=?",
                      (BOSS_NPC,)).fetchone()
        print(f"  chain: npc {r[0]} '{r[1]}' model {r[2]} '{r[6]}' (sub_id {r[7]}, {r[8]}) "
              f"grade {r[3]} LEVEL {r[4]} aggr {r[5]}")
        if has(c, "prefab_elements", BOSS_ELEM):
            print(f"  geometry: {c.execute('SELECT file_path FROM prefab_elements WHERE id=?',(BOSS_ELEM,)).fetchone()[0]}")
    c.close()


def apply(db):
    c = sqlite3.connect(db)
    ensure_boss(c)
    c.commit()
    r = c.execute("SELECT n.id,m.sub_type,pe.file_path FROM npcs n "
                  "JOIN models m ON m.id=n.model_id "
                  "JOIN prefab_elements pe ON pe.prefab_model_id=m.sub_id "
                  "WHERE n.id=?", (BOSS_NPC,)).fetchone()
    c.close()
    print(f"  VERIFIED: npc {r[0]} ({r[1]}) -> {r[2]}" if r else "  WARNING: chain did not resolve",
          file=sys.stderr if not r else sys.stdout)


def rollback(db):
    c = sqlite3.connect(db)
    for t, i in (("npcs", BOSS_NPC), ("models", BOSS_MODEL),
                 ("prefab_elements", BOSS_ELEM), ("prefab_models", BOSS_PREFAB)):
        if has(c, t, i):
            c.execute(f"DELETE FROM {t} WHERE id=?", (i,))
    c.commit()
    c.close()
    print(f"  removed npcs {BOSS_NPC}, models {BOSS_MODEL}, "
          f"prefab_elements {BOSS_ELEM}, prefab_models {BOSS_PREFAB}")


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
