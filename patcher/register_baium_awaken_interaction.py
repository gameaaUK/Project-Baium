#!/usr/bin/env python3
"""register_baium_awaken_interaction.py -- docs/14 gate A1: the "Awaken Baium"
interaction chain on the dormant stone (NPC 8000016).

DATA half of the trigger; the ENGINE half is special effect type 900
(`npc_transform_swap` in the server binary: despawn the stone, spawn the
awakened boss at its transform -- the engine has no runtime morph).

Rows created (fixed ids verified free 2026-12-13; the effect-chain ids are
MAX+1 computed at apply time):
  skills 29025 'Awaken Baium'   -- clones the proven instant interaction
      skill 25216 ("check goods") for valid column defaults, overrides
      id/name/desc. 29025 = the original L2 Baium npc id. The CLIENT reads
      this row to render the interaction menu option (the fruit-tree pattern:
      interact -> option -> effect).
  special_effects <new>         -- (id, special_effect_type_id=900,
      value1=8000016 stone, value2=8000017 boss, 0, 0)
  effects <new>                 -- (id, actual_id=<special id>,
      actual_type='SpecialEffect')
  skill_effects <new>           -- clones the beauty salon's row 25798 for
      valid column defaults; (skill 29025 -> effect <new>)
      Chain evidence (data/skills.rs): skill_effects -> effects (by id) ->
      special_effects (actual_id where actual_type='SpecialEffect'); the
      salon chain 22780 -> 32940 -> 13400 -> type 101 verified end-to-end.
  npc_interaction_sets 113 'Baium Awakening'
  npc_interactions 141          -- (set 113 -> skill 29025)
  npcs 8000016 npc_interaction_set_id = 113   (NULL before; rollback
      restores NULL -- 8000014's untouched baseline is NULL too)

Both DBs (server + client) carry the full chain; all six tables exist in
both (verified 2026-12-13). Idempotent: every row is existence-checked.

Usage:
  python register_baium_awaken_interaction.py --db <compact.sqlite3> --status
  python register_baium_awaken_interaction.py --db <compact.sqlite3> --apply
  python register_baium_awaken_interaction.py --db <compact.sqlite3> --rollback
"""
import argparse, os, sqlite3, sys

STONE_NPC   = 8000016
BOSS_NPC    = 8000017
SKILL_ID    = 29025     # the original L2 Baium npc id -- free as a skill id
SKILL_SRC   = 25216     # clone source: instant "check goods" interaction skill
SKILL_NAME  = "Awaken Baium"
SKILL_DESC  = "Touch the dormant stone to wake the sealed Baium."
SET_ID      = 113       # npc_interaction_sets max was 112
SET_NAME    = "Baium Awakening"
INTERACT_ID = 141       # npc_interactions max was 140
SE_SRC      = 25798     # beauty salon skill_effects row (clone source)
EFFECT_TYPE = 900       # server-side custom npc_transform_swap


def cols(c, t):
    return [r[1] for r in c.execute(f"PRAGMA table_info({t})")]


def has(c, t, i):
    return c.execute(f"SELECT 1 FROM {t} WHERE id=?", (i,)).fetchone() is not None


def next_id(c, t):
    return int(c.execute(f"SELECT COALESCE(MAX(id),0)+1 FROM {t}").fetchone()[0])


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


def ensure(c, verbose=True):
    added = []
    # 1. the skill (client-visible menu option)
    if not has(c, "skills", SKILL_ID):
        clone(c, "skills", SKILL_SRC, SKILL_ID, {"name": SKILL_NAME, "desc": SKILL_DESC})
        added.append(f"skills {SKILL_ID} '{SKILL_NAME}' (clone of {SKILL_SRC})")
    # 2. the effect chain: special_effects <- effects <- skill_effects
    #    (idempotency: reuse the chain if OUR skill already has one)
    r = c.execute("SELECT se.effect_id FROM skill_effects se "
                  "JOIN effects e ON e.id=se.effect_id "
                  "WHERE se.skill_id=? AND e.actual_type='SpecialEffect'",
                  (SKILL_ID,)).fetchone()
    if not r:
        sp_id = next_id(c, "special_effects")
        c.execute("INSERT INTO special_effects (id,special_effect_type_id,value1,value2,value3,value4) "
                  "VALUES (?,?,?,?,?,?)",
                  (sp_id, EFFECT_TYPE, STONE_NPC, BOSS_NPC, 0, 0))
        added.append(f"special_effects {sp_id} (type {EFFECT_TYPE}, "
                     f"stone={STONE_NPC}, boss={BOSS_NPC})")
        ef_id = next_id(c, "effects")
        c.execute("INSERT INTO effects (id,actual_id,actual_type) VALUES (?,?,?)",
                  (ef_id, sp_id, "SpecialEffect"))
        added.append(f"effects {ef_id} -> special {sp_id}")
        se_id = next_id(c, "skill_effects")
        clone(c, "skill_effects", SE_SRC, se_id,
              {"skill_id": SKILL_ID, "effect_id": ef_id})
        added.append(f"skill_effects {se_id} (skill {SKILL_ID} -> effect {ef_id})")
    # 3. the interaction set + option
    if not has(c, "npc_interaction_sets", SET_ID):
        c.execute("INSERT INTO npc_interaction_sets (id,name) VALUES (?,?)", (SET_ID, SET_NAME))
        added.append(f"npc_interaction_sets {SET_ID} '{SET_NAME}'")
    if not has(c, "npc_interactions", INTERACT_ID):
        c.execute("INSERT INTO npc_interactions (id,npc_interaction_set_id,skill_id) "
                  "VALUES (?,?,?)", (INTERACT_ID, SET_ID, SKILL_ID))
        added.append(f"npc_interactions {INTERACT_ID} (set {SET_ID} -> skill {SKILL_ID})")
    # 4. wire the stone to the set
    cur = c.execute("SELECT npc_interaction_set_id FROM npcs WHERE id=?", (STONE_NPC,)).fetchone()
    if cur is not None and cur[0] != SET_ID:
        c.execute("UPDATE npcs SET npc_interaction_set_id=? WHERE id=?", (SET_ID, STONE_NPC))
        added.append(f"npcs {STONE_NPC}.npc_interaction_set_id = {SET_ID}")
    if verbose:
        print("  " + ("; ".join(added) if added else "(already registered)"))
    return added


def status(db):
    c = sqlite3.connect(db)
    print(f"db: {db}")
    for t, i in (("skills", SKILL_ID), ("npc_interaction_sets", SET_ID),
                 ("npc_interactions", INTERACT_ID)):
        print(f"  {t} {i}: {'PRESENT' if has(c, t, i) else 'ABSENT'}")
    r = c.execute("SELECT se.effect_id, e.actual_id, e.actual_type, s.special_effect_type_id, "
                  "s.value1, s.value2 FROM skill_effects se "
                  "JOIN effects e ON e.id=se.effect_id "
                  "JOIN special_effects s ON s.id=e.actual_id "
                  "WHERE se.skill_id=?", (SKILL_ID,)).fetchone()
    if r:
        print(f"  effect chain: skill {SKILL_ID} -> effect {r[0]} -> ({r[2]}) {r[1]} "
              f"-> type {r[3]} (stone={r[4]}, boss={r[5]})")
    else:
        print("  effect chain: ABSENT")
    row = c.execute("SELECT npc_interaction_set_id FROM npcs WHERE id=?", (STONE_NPC,)).fetchone()
    print(f"  npcs {STONE_NPC}.npc_interaction_set_id = {row[0] if row else '??'}")
    c.close()


def apply(db):
    c = sqlite3.connect(db)
    ensure(c)
    c.commit()
    r = c.execute("SELECT ni.skill_id, s.special_effect_type_id, s.value1, s.value2 "
                  "FROM npc_interactions ni "
                  "JOIN skill_effects se ON se.skill_id=ni.skill_id "
                  "JOIN effects e ON e.id=se.effect_id "
                  "JOIN special_effects s ON s.id=e.actual_id "
                  "JOIN npcs n ON n.npc_interaction_set_id=ni.npc_interaction_set_id "
                  "WHERE n.id=?", (STONE_NPC,)).fetchone()
    c.close()
    print(f"  VERIFIED: stone {STONE_NPC} -> set -> skill {r[0]} -> effect type {r[1]} "
          f"(stone={r[2]}, boss={r[3]})" if r else "  WARNING: chain did not resolve",
          file=sys.stderr if not r else sys.stdout)


def rollback(db):
    c = sqlite3.connect(db)
    se_ids = [r[0] for r in c.execute(
        "SELECT effect_id FROM skill_effects WHERE skill_id=?", (SKILL_ID,))]
    c.execute("DELETE FROM skill_effects WHERE skill_id=?", (SKILL_ID,))
    sp_ids = []
    for eid in se_ids:
        r = c.execute("SELECT actual_id FROM effects WHERE id=?", (eid,)).fetchone()
        if r:
            sp_ids.append(r[0])
        c.execute("DELETE FROM effects WHERE id=?", (eid,))
    for sid in sp_ids:
        c.execute("DELETE FROM special_effects WHERE id=?", (sid,))
    c.execute("DELETE FROM npc_interactions WHERE id=?", (INTERACT_ID,))
    c.execute("DELETE FROM npc_interaction_sets WHERE id=?", (SET_ID,))
    c.execute("DELETE FROM skills WHERE id=?", (SKILL_ID,))
    c.execute("UPDATE npcs SET npc_interaction_set_id=NULL WHERE id=?", (STONE_NPC,))
    c.commit()
    c.close()
    print(f"  removed skill {SKILL_ID}, its effect chain ({len(se_ids)} skill_effects), "
          f"set {SET_ID}, interaction {INTERACT_ID}; {STONE_NPC}.npc_interaction_set_id=NULL")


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
