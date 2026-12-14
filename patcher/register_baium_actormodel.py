#!/usr/bin/env python3
"""register_baium_actormodel.py -- v1.5.15: build NEW Baium ActorModels for
8000016 (stone) and 8000017 (boss) -- NOT a juggernaut replica.

Why ActorModel (evidence, 2026-12-14):
  - The client only offers NPC interaction for ActorModels: of every NPC with
    an npc_interaction_set, 142 are ActorModels and the ONLY PrefabModel is our
    own 8000016 (zero stock precedent among the 50 stock PrefabModels).
  - Server debug log proof: clicking the PrefabModel stone produced NO
    CSStartInteraction at all -- the client never asks.
  - PrefabModels also render as static objects (no HP bar / level -- the
    operator's 8000017 observation). 8000012 (juggernaut ActorModel) is the
    operator's "perfect" reference (HP bar, name, stars).

Why NOT a replica (operator: "build actormodel new ... not replica"):
  v1.5.14 cloned actor_models 294 (the juggernaut) and repointed model_file at
  juggernaut_warrior.cdf -- so 8000016/8000017 RENDERED AS JUGGERNAUTS. Reverted.
  This build instead clones actor_models 8000009 -- the EXISTING Baium
  actor_model (baium_statue.cdf profile: monster_full_body.xml anim graph,
  portrait, physics) -- and repoints model_file at a NEW .cdf
  (baium_statue_actor.cdf) that carries a real AttachmentList (mainhand /
  offhand -> item_hand_r / item_hand_l, bones the baium .chr actually has).
  The old baium_statue.cdf (8000013's, empty AttachmentList) is left untouched
  so 8000013 is not affected.

What changes (per DB; both DBs run the same migrate):
  assets: NEW baium_statue_actor.cdf (patcher assets dir -> auto-synced to the
          client game_pak; the server never reads model assets from its pak).
  actor_models 8000011 (stone) + 8000012 (boss)  NEW -- clones of 8000009 with
          model_file = baium_statue_actor.cdf.
  models 8000013 'baium_dormant_stone'  PrefabModel -> ActorModel / 8000011
  models 8000014 'baium_awake_boss'     PrefabModel -> ActorModel / 8000012
  The old prefab chains (prefab_models/prefab_elements 8000013/8000014 ->
  baium_stone.cgf / baium_awake.cgf) are ORPHANED, not deleted (rollback path).

Unchanged: npcs 8000016 (ai 25 dormant, interaction set 113) and 8000017
(ai 13 roaming, aggressive, grade 8, LEVEL 60); the "Awaken Baium" skill chain
(29025 -> special effect 900 npc_transform_swap); 8000012/8000013/8000014/
8000015 and every juggernaut record.

KNOWN RISK (honest): the baium .chr carries only 57 bones (armor/prop bones +
Bip01 + item_hand_l/r + eyes), while every stock ActorModel animation graph is
a full-body biped (monster_full_body.xml x552; 0 of 755 actor_models have an
empty graph). 8000013 already runs this exact .chr + graph and crashes, so if
the crash is the bone mismatch this build can still crash -- the new .cdf only
removes the empty-AttachmentList suspect. The durable fix is the .chr skeleton
rebuild / L2 animation backport (gate B, deferred by the operator).

Rollback: models rows back to PrefabModel (sub_id 8000013/8000014) + delete
actor_models 8000011/8000012.

Usage:
  python register_baium_actormodel.py --db <compact.sqlite3> --status
  python register_baium_actormodel.py --db <compact.sqlite3> --apply
  python register_baium_actormodel.py --db <compact.sqlite3> --rollback
"""
import argparse, os, sqlite3, sys

AM_STONE = 8000011   # NEW actor_model for npc 8000016 (stone)
AM_BOSS  = 8000012   # NEW actor_model for npc 8000017 (boss)
AM_SRC   = 8000009   # clone source: the EXISTING Baium actor_model
M_STONE  = 8000013   # models row of npc 8000016
M_BOSS   = 8000014   # models row of npc 8000017
STONE_NPC = 8000016
BOSS_NPC  = 8000017
NEW_CDF  = "objects/characters/monster/baium/baium_statue/baium_statue_actor.cdf"
STONE_PREFAB_SUB = 8000013
BOSS_PREFAB_SUB  = 8000014


def cols(c, t):
    return [r[1] for r in c.execute(f"PRAGMA table_info({t})")]


def has(c, t, i):
    return c.execute(f"SELECT 1 FROM {t} WHERE id=?", (i,)).fetchone() is not None


def clone(c, table, src_id, new_id, overrides=None):
    cs = cols(c, table)
    row = c.execute(f"SELECT * FROM {table} WHERE id=?", (src_id,)).fetchone()
    if row is None:
        raise SystemExit(f"source {table} id={src_id} not found in this DB")
    d = dict(zip(cs, row))
    d["id"] = new_id
    low = {x.lower(): x for x in cs}
    for k, v in (overrides or {}).items():
        d[low.get(k.lower(), k)] = v
    c.execute(f"INSERT INTO {table} ({','.join(cs)}) VALUES ({','.join('?'*len(cs))})",
              tuple(d[x] for x in cs))


def convert(c, verbose=True):
    added = []
    for am, m, npc in ((AM_STONE, M_STONE, STONE_NPC), (AM_BOSS, M_BOSS, BOSS_NPC)):
        if not has(c, "actor_models", am):
            clone(c, "actor_models", AM_SRC, am, {"model_file": NEW_CDF})
            added.append(f"actor_models {am} (clone of {AM_SRC} -> {NEW_CDF})")
        r = c.execute("SELECT sub_type,sub_id FROM models WHERE id=?", (m,)).fetchone()
        if r and (r[0] != "ActorModel" or r[1] != am):
            c.execute("UPDATE models SET sub_type='ActorModel',sub_id=? WHERE id=?",
                      (am, m))
            added.append(f"models {m} (npc {npc}) -> ActorModel/{am} (was {r[0]}/{r[1]})")
    if verbose:
        print("  " + ("; ".join(added) if added else "(already converted)"))
    return added


def status(db):
    c = sqlite3.connect(db)
    print(f"db: {db}")
    for am in (AM_STONE, AM_BOSS):
        print(f"  actor_models {am}: {'PRESENT' if has(c, 'actor_models', am) else 'ABSENT'}")
    for npc, m in ((STONE_NPC, M_STONE), (BOSS_NPC, M_BOSS)):
        r = c.execute("SELECT n.name,n.ai_file_id,n.aggression,m.sub_type,m.sub_id,am.model_file "
                      "FROM npcs n JOIN models m ON m.id=n.model_id "
                      "LEFT JOIN actor_models am ON am.id=m.sub_id WHERE n.id=?",
                      (npc,)).fetchone()
        if r:
            print(f"  npc {npc} '{r[0]}' ai={r[1]} aggr={r[2]} -> {r[3]}/{r[4]} -> {r[5]}")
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
    for am in (AM_STONE, AM_BOSS):
        if has(c, "actor_models", am):
            c.execute("DELETE FROM actor_models WHERE id=?", (am,))
    c.commit()
    c.close()
    print(f"  models {M_STONE}/{M_BOSS} back to PrefabModel; "
          f"actor_models {AM_STONE}/{AM_BOSS} removed")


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
