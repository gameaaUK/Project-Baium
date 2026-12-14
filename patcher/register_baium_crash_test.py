#!/usr/bin/env python3
"""register_baium_crash_test.py -- PROJECT BAIUM GATE B2 / PHASE 1: crash
isolation. A single brand-new test NPC on the STOCK Stonegolem ActorModel, with
nothing custom, to prove the client can instantiate a stock ActorModel through a
newly registered NPC before we build the Baium character.

Why: v1.5.15/16/17 all crashed 8000016 -- including v1.5.17, which used a STOCK
proven model (gargoyle_big, 8 live NPCs). So the crash is almost certainly NOT
the mesh; it is 8000016's custom setup (cloned actor_model, ai 25 dummy on an
ActorModel, interaction set 113, scale 2.0, rewired models row). This test
removes every one of those variables at once.

The test NPC (8000018) is a verbatim clone of the stock Stonegolem NPC 2257
("오래된 돌 골렘", Ancient Stone Golem) -- which already renders for players --
differing ONLY in id + name:
  model_id      162   (the EXISTING stock 'stonegolem' models row -> ActorModel/46)
  actor_model   46    (stock Stonegolem, used DIRECTLY -- no clone, no custom CDF)
  ai_file_id    13    (stock)          aggression  t (stock)
  scale         1.0   (stock)          faction 115, npc_kind 14, grade 1 (stock)
  interaction   NONE (2257 has none)   -- no custom animation, no Baium .chr,
                                          no Juggernaut dependency

If 8000018 spawns + renders: the stock ActorModel instantiates fine through a
new NPC, so the crash lives in 8000016's custom setup -- and we add the
suspects back one at a time to find the exact culprit. If 8000018 ALSO crashes:
the problem is in the registration path / client itself, isolated here before
any Baium asset exists.

Untouched: 8000012, 8000013, 8000014, 8000015, 8000016, 8000017, model 162,
actor_model 46, every stock record.

Usage:
  python register_baium_crash_test.py --db <compact.sqlite3> --status
  python register_baium_crash_test.py --db <compact.sqlite3> --apply
  python register_baium_crash_test.py --db <compact.sqlite3> --rollback
"""
import argparse, os, sqlite3, sys

TEST_NPC = 8000018          # brand-new isolated test NPC
CLONE_SRC = 2257            # stock Stonegolem NPC (renders for players today)
TEST_NAME = "StonegolemTest"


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


def ensure(c, verbose=True):
    added = []
    if not has(c, "npcs", TEST_NPC):
        clone(c, "npcs", CLONE_SRC, TEST_NPC, {"name": TEST_NAME})
        added.append(f"npcs {TEST_NPC} '{TEST_NAME}' (verbatim clone of stock "
                     f"Stonegolem {CLONE_SRC}: model 162 -> ActorModel/46, "
                     f"ai 13, aggr t, scale 1.0, no interaction set)")
    if verbose:
        print("  " + ("; ".join(added) if added else "(already registered)"))
    return added


def status(db):
    c = sqlite3.connect(db)
    print(f"db: {db}")
    print(f"  npcs {TEST_NPC}: {'PRESENT' if has(c, 'npcs', TEST_NPC) else 'ABSENT'}")
    r = c.execute("SELECT n.id,n.name,n.model_id,n.ai_file_id,n.aggression,n.scale,"
                  "m.sub_type,m.sub_id,am.model_file,n.npc_interaction_set_id "
                  "FROM npcs n JOIN models m ON m.id=n.model_id "
                  "LEFT JOIN actor_models am ON am.id=m.sub_id WHERE n.id=?",
                  (TEST_NPC,)).fetchone()
    if r:
        print(f"  chain: npc {r[0]} '{r[1]}' -> model {r[2]} ({r[6]}/{r[7]}) -> {r[8]}")
        print(f"         ai={r[3]} aggr={r[4]} scale={r[5]} interaction_set={r[9]}")
    c.close()


def apply(db):
    c = sqlite3.connect(db)
    ensure(c)
    c.commit()
    r = c.execute("SELECT n.id,am.model_file FROM npcs n "
                  "JOIN models m ON m.id=n.model_id "
                  "JOIN actor_models am ON am.id=m.sub_id WHERE n.id=?",
                  (TEST_NPC,)).fetchone()
    c.close()
    print(f"  VERIFIED: npc {r[0]} -> {r[1]}" if r else "  WARNING: chain did not resolve",
          file=sys.stderr if not r else sys.stdout)


def rollback(db):
    c = sqlite3.connect(db)
    if has(c, "npcs", TEST_NPC):
        c.execute("DELETE FROM npcs WHERE id=?", (TEST_NPC,))
    c.commit()
    c.close()
    print(f"  removed npcs {TEST_NPC} (test only -- no other row touched)")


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
