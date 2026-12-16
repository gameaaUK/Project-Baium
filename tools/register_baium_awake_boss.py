#!/usr/bin/env python3
"""register_baium_awake_boss.py -- PHASE 3C.1 bisect series: test NPC
8000019 'BaiumAwakeTest'.

HISTORY: v1.5.19 registered 8000019 with the full custom chain
(.cdf -> .chr -> .cal -> .mtl); the client crashed. v1.5.20 retired it
(traced + deleted + keep-blank); the trace found suspect #1: game_stances --
every stock actor carries 9 stance rows, every cloned actor row carried ZERO
(no register script ever copied game_stances). v1.5.21 re-registered it as
T1 (stock-46 clone, .chr-direct, zero stances). v1.5.23 RE-REGISTERS per
operator: "use anthalon animation and use 8000015 to create a new 8000019".
RESULT: CRASHED like the previous two designs -> RETIRED in v1.5.24
(migrate keeps the rows blank). Three chain designs (v1.5.19 custom,
v1.5.21 stock-46, v1.5.23 anthalon-467+stances+.cal) all crashed
identically: the constant is the .chr CONTENT, not the DB chain.
The script is kept for re-test once the .chr is rebuilt/validated.

CURRENT DESIGN (v1.5.23) -- anthalon's animation profile + 8000015's identity
+ the corrected awakened .chr:
    npcs 8000019         = clone of 8000015 'BaiumAwakenedStatic' (the
                           operator's base: ai 25 dummy, aggression f,
                           scale 2.0, LEVEL 60, grade 5, faction 115),
                           overriding ONLY: name + model_id
    models 8000015       = clone of 8000012 (8000015's models row),
                           sub_type -> 'ActorModel', sub_id -> 8000013
    actor_models 8000013 = clone of stock 467 (ANTHALON -- the actor whose
                           2-animation set this test uses: player_full_body.xml
                           graph, 9 stance rows), overriding ONLY:
                           model_file -> objects/characters/monster/
                           baium/baium_statue/baium_awake.chr
                           (the MeshSubsets-fixed .chr, md5 b162cfea)
    game_stances         = 9 rows cloned from actor 467's stances
                           (combat/relaxed/swim/coswim/combat/stealth/crouch/
                           prone/fly) with actor_model_id -> 8000013 --
                           fixes the zero-stance suspect in the same move
    assets               = baium_awake.chr (already shipped) +
                           baium_awake.cal (byte-copy of anthalon.cal:
                           $TracksDBH -> animations\\monster\\anthalon\\
                           anthalon.dbh + the 2 dedicated tracks
                           fist_ba_spawn/dead_01 + global_player include;
                           every target pak-verified) + the .mtl/corrected
                           diffuses already shipped for 8000015.

The animation data itself: .caf controllers key bones by crc32(bone name);
40 of anthalon's 68-75 controllers match Baium's body bones (the robe/tail/
item-hand bones are anthalon-only). The HTML preview (repo preview/
baium_awake_animated.html) plays both animations on the retarget skeleton
with the empirically-settled cry->glb space mapping.

CONVERGENCE: ensure() updates key fields on EXISTING rows (stale v1.5.19/
v1.5.21-era client DBs converge in place, never skipped); stances are
re-cloned as a set when the count != 9.

Untouched: 8000012/8000014/8000015, stock 467/2257-chain rows, game_pak,
Stonegolem originals, staging/ (keeps the validated package).

Usage:
  python register_baium_awake_boss.py --db <compact.sqlite3> --status
  python register_baium_awake_boss.py --db <compact.sqlite3> --apply
  python register_baium_awake_boss.py --db <compact.sqlite3> --rollback
"""
import argparse, os, sqlite3, sys

TEST_NPC    = 8000019
TEST_MODEL  = 8000015
TEST_ACTOR  = 8000013
NPC_SRC     = 8000015   # 'BaiumAwakenedStatic' -- operator's base ("use 8000015")
MODEL_SRC   = 8000012   # 8000015's models row (PrefabModel -> repointed)
ACTOR_SRC   = 467       # ANTHALON's actor profile ("use anthalon animation")
NPC_NAME    = "BaiumAwakeTest"
ACTOR_FILE  = "objects/characters/monster/baium/baium_statue/baium_awake.chr"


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
    """Idempotent registration WITH CONVERGENCE."""
    added, fixed = [], []
    # ---- actor_models: clone anthalon 467, repoint model_file ----
    src_cs = cols(c, "actor_models")
    src_row = c.execute("SELECT * FROM actor_models WHERE id=?", (ACTOR_SRC,)).fetchone()
    if src_row is None:
        raise SystemExit(f"source actor_models id={ACTOR_SRC} not found")
    src_d = dict(zip(src_cs, src_row))
    if not has(c, "actor_models", TEST_ACTOR):
        clone(c, "actor_models", ACTOR_SRC, TEST_ACTOR,
              {"model_file": ACTOR_FILE})
        added.append(f"actor_models {TEST_ACTOR} (ANTHALON 467 clone; model_file -> "
                     f"{ACTOR_FILE}; animation_graph {src_d.get('animation_graph')} kept)")
    else:
        r = c.execute("SELECT model_file, animation_graph, upperbody_graph "
                      "FROM actor_models WHERE id=?", (TEST_ACTOR,)).fetchone()
        if r[0] != ACTOR_FILE:
            c.execute("UPDATE actor_models SET model_file=? WHERE id=?",
                      (ACTOR_FILE, TEST_ACTOR))
            fixed.append(f"actor_models {TEST_ACTOR}.model_file -> {ACTOR_FILE}")
        for idx, k in ((1, "animation_graph"), (2, "upperbody_graph")):
            want = src_d.get(k)
            if want is not None and r[idx] != want:
                col = k
                c.execute(f"UPDATE actor_models SET {col}=? WHERE id=?",
                          (want, TEST_ACTOR))
                fixed.append(f"actor_models {TEST_ACTOR}.{col} -> {want}")
    # ---- game_stances: 9 rows cloned from 467's stances (zero-stance fix) ----
    scs = cols(c, "game_stances")
    src_stances = c.execute(
        "SELECT * FROM game_stances WHERE actor_model_id=? ORDER BY stance_id",
        (ACTOR_SRC,)).fetchall()
    mine = c.execute("SELECT id FROM game_stances WHERE actor_model_id=?",
                     (TEST_ACTOR,)).fetchall()
    if len(mine) != len(src_stances):
        for (sid,) in mine:
            c.execute("DELETE FROM game_stances WHERE id=?", (sid,))
        nid = c.execute("SELECT MAX(id) FROM game_stances").fetchone()[0] or 0
        low = {x.lower(): x for x in scs}
        ai_col = low.get("actor_model_id", "actor_model_id")
        first = nid + 1
        for row in src_stances:
            nid += 1
            d = dict(zip(scs, row))
            d["id"] = nid
            d[ai_col] = TEST_ACTOR
            c.execute(f"INSERT INTO game_stances ({','.join(scs)}) "
                      f"VALUES ({','.join('?'*len(scs))})",
                      tuple(d[x] for x in scs))
        added.append(f"game_stances: {len(src_stances)} rows cloned from actor "
                     f"{ACTOR_SRC} -> actor_model_id={TEST_ACTOR} "
                     f"(ids {first}..{nid})")
    # ---- models: 8000015's row, repointed to ActorModel ----
    if not has(c, "models", TEST_MODEL):
        clone(c, "models", MODEL_SRC, TEST_MODEL,
              {"sub_id": TEST_ACTOR, "sub_type": "ActorModel",
               "name": "baium_awake_test", "comment": "baium_awake_test"})
        added.append(f"models {TEST_MODEL} (8000012 clone -> ActorModel/actor {TEST_ACTOR})")
    else:
        r = c.execute("SELECT sub_type, sub_id FROM models WHERE id=?",
                      (TEST_MODEL,)).fetchone()
        if r[0] != "ActorModel" or r[1] != TEST_ACTOR:
            c.execute("UPDATE models SET sub_type='ActorModel', sub_id=? WHERE id=?",
                      (TEST_ACTOR, TEST_MODEL))
            fixed.append(f"models {TEST_MODEL} -> ActorModel/{TEST_ACTOR}")
    # ---- npcs: 8000015's profile, new identity ----
    if not has(c, "npcs", TEST_NPC):
        clone(c, "npcs", NPC_SRC, TEST_NPC,
              {"name": NPC_NAME, "model_id": TEST_MODEL})
        added.append(f"npcs {TEST_NPC} '{NPC_NAME}' (8000015 clone: ai 25 dummy, "
                     f"aggr f, scale 2.0, faction 115; model {TEST_MODEL})")
    else:
        r = c.execute("SELECT model_id FROM npcs WHERE id=?", (TEST_NPC,)).fetchone()
        if r[0] != TEST_MODEL:
            c.execute("UPDATE npcs SET model_id=? WHERE id=?", (TEST_MODEL, TEST_NPC))
            fixed.append(f"npcs {TEST_NPC}.model_id -> {TEST_MODEL}")
    if verbose:
        if added:
            print("  " + "; ".join(added))
        if fixed:
            print("  CONVERGED: " + "; ".join(fixed))
        if not added and not fixed:
            print("  (already registered, chain converged)")
    return added + fixed


def status(db):
    c = sqlite3.connect(db)
    print(f"db: {db}")
    for t, i in (("actor_models", TEST_ACTOR), ("models", TEST_MODEL),
                 ("npcs", TEST_NPC)):
        print(f"  {t} {i}: {'PRESENT' if has(c, t, i) else 'ABSENT'}")
    ns = c.execute("SELECT COUNT(*) FROM game_stances WHERE actor_model_id=?",
                   (TEST_ACTOR,)).fetchone()[0]
    print(f"  game_stances for actor {TEST_ACTOR}: {ns} rows (stock actors: 9)")
    if has(c, "npcs", TEST_NPC):
        r = c.execute(
            "SELECT n.id,n.name,n.model_id,n.ai_file_id,n.aggression,n.scale,"
            "m.name,m.sub_type,m.sub_id,am.model_file,am.animation_graph "
            "FROM npcs n JOIN models m ON m.id=n.model_id "
            "JOIN actor_models am ON am.id=m.sub_id WHERE n.id=?",
            (TEST_NPC,)).fetchone()
        print(f"  chain: npc {r[0]} '{r[1]}' -> model {r[2]} '{r[6]}' "
              f"({r[7]}/{r[8]}) -> {r[9]} (graph {r[10]})")
        print(f"         ai={r[3]} aggr={r[4]} scale={r[5]}")
    c.close()


def apply(db):
    c = sqlite3.connect(db)
    ensure(c)
    c.commit()
    r = c.execute("SELECT n.id,am.model_file FROM npcs n "
                  "JOIN models m ON m.id=n.model_id "
                  "JOIN actor_models am ON am.id=m.sub_id WHERE n.id=?",
                  (TEST_NPC,)).fetchone()
    ns = c.execute("SELECT COUNT(*) FROM game_stances WHERE actor_model_id=?",
                   (TEST_ACTOR,)).fetchone()[0]
    c.close()
    print(f"  VERIFIED: npc {r[0]} -> {r[1]} (stances: {ns}/9)" if r
          else "  WARNING: chain did not resolve",
          file=sys.stderr if not r else sys.stdout)


def rollback(db, verbose=True):
    """Delete the 8000019 chain rows (incl. its stance rows); idempotent."""
    c = sqlite3.connect(db)
    removed = []
    for t, i in (("npcs", TEST_NPC), ("models", TEST_MODEL),
                 ("actor_models", TEST_ACTOR)):
        if has(c, t, i):
            c.execute(f"DELETE FROM {t} WHERE id=?", (i,))
            removed.append(f"{t} {i}")
    n = c.execute("DELETE FROM game_stances WHERE actor_model_id=?",
                  (TEST_ACTOR,)).rowcount
    if n:
        removed.append(f"game_stances x{n}")
    c.commit()
    c.close()
    if verbose:
        print(f"  removed {', '.join(removed) if removed else '(nothing -- already blank)'}")
    return removed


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