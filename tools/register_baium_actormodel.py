#!/usr/bin/env python3
"""register_baium_actormodel.py -- v1.5.17: rebuild 8000016 (stone) + 8000017
(boss) on a STOCK ActorModel -- the safe default after the custom baium .chr
crashed the client twice.

Why ActorModel (evidence, 2026-12-14):
  - The client only offers NPC interaction for ActorModels: of every NPC with
    an npc_interaction_set, 142 are ActorModels and the ONLY PrefabModel is our
    own 8000016 (zero stock precedent among the 50 stock PrefabModels).
  - Server debug log proof: clicking the PrefabModel stone produced NO
    CSStartInteraction at all -- the client never asks.
  - PrefabModels also render as static objects (no HP bar / level -- the
    operator's 8000017 observation). ActorModels get the full unit treatment.

Why a STOCK model now (operator, after v1.5.16 crashed: "DO NOT USE ANY
JUGERNAUT actormodel ... DO NOT USE 80012 or 80013 ... if there is a default
use it"):
  - v1.5.15 (baium .chr, 205 L2 bones) CRASHED. v1.5.16 rebuilt the same
    statue mesh on the AA JUGGERNAUT skeleton (112 bones, rigid-bound) and it
    CRASHED too. The crash survived both skeletons, so the suspect is the
    custom baium MESH/skinning, not the skeleton.
  - The operator rejects the juggernaut and 8000012/8000013 as sources and says
    to use a DEFAULT if one exists. A stock vanilla ActorModel is exactly that:
    it ships with the client and renders for stock NPCs today.
  - Chosen default: actor_models 312 gargoyle_big -- a winged stone colossus,
    the closest vanilla model to Baium (a winged stone statue), used by 8 stock
    NPCs so it is proven to render. NOT the juggernaut, NOT 8000012/8000013-
    derived. (stonegolem 46 / irongolem 146 / gargoyle 325 are the other proven
    stone-boss candidates if the operator prefers a different look.)

What changes (per DB; both DBs run the same migrate):
  actor_models 8000011 (stone) + 8000012 (boss)  NEW -- verbatim clones of the
          STOCK gargoyle_big actor_model 312 (model_file, anim graph, physics,
          portrait inherited unchanged). NO new asset files: gargoyle_big is
          stock and already in the client game_pak.
  models 8000013 'baium_dormant_stone'  PrefabModel -> ActorModel / 8000011
  models 8000014 'baium_awake_boss'     PrefabModel -> ActorModel / 8000012
  The custom baium_statue_actor.cdf/.chr/.cal (v1.5.15/16) stay in the assets
  dir, orphaned (rollback / future gate-B reference).

Unchanged: npcs 8000016 (ai 25 dormant, interaction set 113) and 8000017
(ai 13 roaming, aggressive, grade 8, LEVEL 60); the "Awaken Baium" skill chain
(29025 -> special effect 900 npc_transform_swap); 8000012/8000013/8000014/
8000015 and every stock record.

NOTE: this is a PLACEHOLDER look (a gargoyle, not the L2 Baium statue) -- the
reliable default: it renders and gives interaction + the full unit frame.
Restoring the true Baium appearance = fix the custom .chr mesh/skinning (gate
B follow-up: proper per-bone skinning + the L2 animation backport), then
repoint actor_models 8000011/8000012 (a one-row change).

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
AM_SRC   = 312       # STOCK clone source: gargoyle_big -- a winged stone
                     # colossus, the closest vanilla model to Baium; proven
                     # (8 stock NPCs use it); NOT the juggernaut, NOT
                     # 8000012/8000013-derived (operator: "use a default")
M_STONE  = 8000013   # models row of npc 8000016
M_BOSS   = 8000014   # models row of npc 8000017
STONE_NPC = 8000016
BOSS_NPC  = 8000017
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
            clone(c, "actor_models", AM_SRC, am)   # stock profile verbatim
            added.append(f"actor_models {am} (stock clone of {AM_SRC} gargoyle_big)")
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
