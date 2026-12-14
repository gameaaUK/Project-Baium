#!/usr/bin/env python3
"""register_baium_actormodel.py -- v1.5.14: convert 8000016 (stone) and 8000017
(boss) from PrefabModel to ActorModel so the client gives them the FULL UNIT
TREATMENT: interaction affordance, target frame with HP bar, level, and grade.

Why (evidence, 2026-12-14):
  - The client only offers NPC interaction for ActorModels: of every NPC in the
    DB with an npc_interaction_set, 142 are ActorModels and the ONLY PrefabModel
    is our own 8000016 (zero stock precedent among the 50 stock PrefabModels).
  - Server-side debug proof: clicking the PrefabModel stone produced NO
    CSStartInteraction / CSInteractNPC at all -- the client never asks.
  - The same object-treatment explains "8000017 has no HP bar / no lvl 60":
    PrefabModels render as static objects, not combat units. 8000012 (the
    juggernaut ActorModel) is the operator's "perfect" reference.
  - The Baium .chr (L2-derived, 205-bone skeleton) still crashes the client
    (8000013 -- PARKED, untouched per the operator), so the conversion uses the
    PROVEN native ActorModel: a clone of actor_models 294 (the juggernaut
    chain 8000012 runs: juggernaut_warrior.cdf + monster_full_body.xml anim
    graph + portrait + physics). Looks: the juggernaut, for now.
  - "Animation backporting later" (operator): when the L2 Baium animations are
    backported onto a working Baium .chr (gate B), repoint actor_models 8000010
    (model_file / animation_graph) -- one row, no NPC changes.

What changes (per DB; both DBs run the same migrate):
  actor_models 8000010  NEW -- clone of 294 (juggernaut profile, untouched src)
  models 8000013  'baium_dormant_stone'  sub_type PrefabModel -> ActorModel,
                  sub_id 8000013 -> 8000010
  models 8000014  'baium_awake_boss'     sub_type PrefabModel -> ActorModel,
                  sub_id 8000014 -> 8000010
  The old prefab chains (prefab_models/prefab_elements 8000013/8000014 ->
  baium_stone.cgf / baium_awake.cgf) are ORPHANED, not deleted -- they are the
  rollback path and the gate B reference.

Unchanged: npcs 8000016 (ai 25 dormant, interaction set 113) and 8000017
(ai 13 roaming, aggressive, grade 8, LEVEL 60); the "Awaken Baium" skill chain
(29025 -> special effect 900 -> npc_transform_swap: despawn the stone, spawn
the boss at its transform); 8000012/8000013/8000014/8000015 and all juggernaut
records.

Rollback: models rows back to PrefabModel (sub_id 8000013/8000014) + delete
actor_models 8000010.

Usage:
  python register_baium_actormodel.py --db <compact.sqlite3> --status
  python register_baium_actormodel.py --db <compact.sqlite3> --apply
  python register_baium_actormodel.py --db <compact.sqlite3> --rollback
"""
import argparse, os, sqlite3, sys

AM_ID   = 8000010   # NEW actor_model (clone of 294)
AM_SRC  = 294       # the working juggernaut actor_model (8000012's)
M_STONE = 8000013   # models row of npc 8000016
M_BOSS  = 8000014   # models row of npc 8000017
STONE_NPC = 8000016
BOSS_NPC  = 8000017
# rollback targets (the original PrefabModel wiring)
STONE_PREFAB_SUB = 8000013
BOSS_PREFAB_SUB  = 8000014


def cols(c, t):
    return [r[1] for r in c.execute(f"PRAGMA table_info({t})")]


def has(c, t, i):
    return c.execute(f"SELECT 1 FROM {t} WHERE id=?", (i,)).fetchone() is not None


def clone(c, table, src_id, new_id):
    cs = cols(c, table)
    row = c.execute(f"SELECT * FROM {table} WHERE id=?", (src_id,)).fetchone()
    if row is None:
        raise SystemExit(f"source {table} id={src_id} not found in this DB")
    d = dict(zip(cs, row))
    d["id"] = new_id
    c.execute(f"INSERT INTO {table} ({','.join(cs)}) VALUES ({','.join('?'*len(cs))})",
              tuple(d[x] for x in cs))


def convert(c, verbose=True):
    added = []
    if not has(c, "actor_models", AM_ID):
        clone(c, "actor_models", AM_SRC, AM_ID)
        added.append(f"actor_models {AM_ID} (clone of {AM_SRC}: juggernaut_warrior.cdf)")
    r = c.execute("SELECT sub_type,sub_id FROM models WHERE id=?", (M_STONE,)).fetchone()
    if r and (r[0] != "ActorModel" or r[1] != AM_ID):
        c.execute("UPDATE models SET sub_type='ActorModel',sub_id=? WHERE id=?",
                  (AM_ID, M_STONE))
        added.append(f"models {M_STONE} -> ActorModel/{AM_ID} (was {r[0]}/{r[1]})")
    r = c.execute("SELECT sub_type,sub_id FROM models WHERE id=?", (M_BOSS,)).fetchone()
    if r and (r[0] != "ActorModel" or r[1] != AM_ID):
        c.execute("UPDATE models SET sub_type='ActorModel',sub_id=? WHERE id=?",
                  (AM_ID, M_BOSS))
        added.append(f"models {M_BOSS} -> ActorModel/{AM_ID} (was {r[0]}/{r[1]})")
    if verbose:
        print("  " + ("; ".join(added) if added else "(already converted)"))
    return added


def status(db):
    c = sqlite3.connect(db)
    print(f"db: {db}")
    print(f"  actor_models {AM_ID}: {'PRESENT' if has(c, 'actor_models', AM_ID) else 'ABSENT'}")
    for npc, m in ((STONE_NPC, M_STONE), (BOSS_NPC, M_BOSS)):
        r = c.execute("SELECT n.name,n.ai_file_id,n.aggression,m.sub_type,m.sub_id,am.model_file "
                      "FROM npcs n JOIN models m ON m.id=n.model_id "
                      "LEFT JOIN actor_models am ON am.id=m.sub_id WHERE n.id=?",
                      (npc,)).fetchone()
        if r:
            print(f"  npc {npc} '{r[0]}' ai={r[1]} aggr={r[2]} -> {r[3]}/{r[4]} "
                  f"-> {r[5]}")
        else:
            print(f"  npc {npc}: ABSENT")
    c.close()


def apply(db):
    c = sqlite3.connect(db)
    convert(c)
    c.commit()
    r = c.execute("SELECT n.id,am.model_file FROM npcs n "
                  "JOIN models m ON m.id=n.model_id "
                  "JOIN actor_models am ON am.id=m.sub_id "
                  "WHERE n.id IN (?,?) ORDER BY n.id", (STONE_NPC, BOSS_NPC)).fetchall()
    c.close()
    for row in r:
        print(f"  VERIFIED: npc {row[0]} (ActorModel) -> {row[1]}")
    if len(r) != 2:
        print("  WARNING: chain did not resolve for both NPCs", file=sys.stderr)


def rollback(db):
    c = sqlite3.connect(db)
    if has(c, "models", M_STONE):
        c.execute("UPDATE models SET sub_type='PrefabModel',sub_id=? WHERE id=?",
                  (STONE_PREFAB_SUB, M_STONE))
    if has(c, "models", M_BOSS):
        c.execute("UPDATE models SET sub_type='PrefabModel',sub_id=? WHERE id=?",
                  (BOSS_PREFAB_SUB, M_BOSS))
    if has(c, "actor_models", AM_ID):
        c.execute("DELETE FROM actor_models WHERE id=?", (AM_ID,))
    c.commit()
    c.close()
    print(f"  models {M_STONE}/{M_BOSS} back to PrefabModel/{STONE_PREFAB_SUB}/"
          f"{BOSS_PREFAB_SUB}; actor_models {AM_ID} removed")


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
