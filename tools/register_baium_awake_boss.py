#!/usr/bin/env python3
"""register_baium_awake_boss.py -- PHASE 3C.1 bisect series: test NPC
8000019 'BaiumAwakeTest' -- the isolated in-client test of the custom
awakened character chain built in Phase 3A/3C.1.

HISTORY: v1.5.19 registered 8000019 with the FULL custom chain (.cdf -> .chr
-> .cal -> .mtl) -- client crashed; the tooling then failed to capture the
log. v1.5.20 retired it (traced + deleted + left blank) and the trace found
suspect #1: game_stances -- every stock actor carries 9 stance rows, every
cloned actor row carries ZERO. v1.5.21 RE-REGISTERS 8000019 as bisect test
T1 per operator ("CHR: baium_awake.chr only row -- test one by one"):

T1 (this version) -- ONE variable vs the proven 8000018 control:
    npcs 8000019         = verbatim clone of stock Stone Golem 2257
                           (ai 13, aggr t, scale 1.0, stock level/grade/
                           faction/kind, NO interaction set)
    models 8000015       = clone of stock models 162, sub_id -> 8000013
    actor_models 8000013 = clone of stock actor_models 46 (Stonegolem) with
                           ONLY model_file changed:
                           objects/characters/monster/baium/baium_statue/
                           baium_awake.chr
                           -- the .CHR-DIRECT chain, exactly like stock
                           stonegolem (actor 46 -> stonegolem.chr, NO .cdf).
                           animation_graph monster_full_body.xml KEPT stock.
    Assets: baium_awake.chr only (+ the .mtl/textures its own MtlName chunk
    resolves -- already shipped for 8000015). NO .cdf, NO .cal in this test.
    KNOWN DEVIATION: stock .chr-direct chains have a same-basename .cal;
    ours has none -> expect bind-pose rendering (no anim tracks) if it
    renders, or a chain-resolution soft-fail (yellow ball) if the client
    requires the .cal. Both outcomes are information, not errors.

Series plan (one variable per cycle, docs/10 rule):
    T1 (here): chr-direct, zero stances      -> exonerates/implicates .cdf/.cal
    T2: + clone the 9 game_stances rows      -> isolates the stance blank
    T3: MeshSubsets tail fix (Flags=0)       -> isolates the .chr content
    T4: + .cal (donor byte-copy)             -> isolates the anim binding
    T5: + .cdf (character definition)        -> isolates the cdf layer
Interpretation of T1:
    RENDERS (bind pose ok)  -> the fault was the .cdf/.cal layer or the
        .cdf->.chr indirection; proceed to T4/T5 to pin which.
    YELLOW BALL             -> chain resolution soft-fail; the missing .cal
        (or the .chr) is implicated -- check Game.log, then T2/T4.
    CRASH (page-aligned AV) -> inside the .chr (MeshSubsets hybrid /
        skeleton) or the zero-stance init -- proceed to T2 (stances),
        then T3 (MeshSubsets).
    INVISIBLE + damageable  -> row present, model load failed (B/C class).

CONVERGENCE: ensure() updates key fields on EXISTING rows too (stale
v1.5.19-era client DBs carry the old .cdf chain at these ids -- they get
repointed in place, never skipped).

Untouched: 8000012-8000018, stock 2257/162/46, game_pak, Stonegolem
originals, staging/ (keeps the full validated package).

Usage:
  python register_baium_awake_boss.py --db <compact.sqlite3> --status
  python register_baium_awake_boss.py --db <compact.sqlite3> --apply
  python register_baium_awake_boss.py --db <compact.sqlite3> --rollback
"""
import argparse, os, sqlite3, sys

TEST_NPC    = 8000019
TEST_MODEL  = 8000015
TEST_ACTOR  = 8000013
NPC_SRC     = 2257        # stock Stone Golem -- the 8000018 control's source
MODEL_SRC   = 162         # stock 'stonegolem' models row -> ActorModel/46
ACTOR_SRC   = 46          # stock Stonegolem actor profile (.chr-DIRECT chain)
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
    """Idempotent registration WITH CONVERGENCE: existing rows (e.g. stale
    v1.5.19-era client DBs carrying the old .cdf chain at these ids) get
    their key fields updated in place -- never skipped."""
    added, fixed = [], []
    if not has(c, "actor_models", TEST_ACTOR):
        clone(c, "actor_models", ACTOR_SRC, TEST_ACTOR,
              {"model_file": ACTOR_FILE})
        added.append(f"actor_models {TEST_ACTOR} (stock 46 clone, model_file -> "
                     f"{ACTOR_FILE}; .chr-DIRECT chain, no .cdf; animation_graph "
                     f"monster_full_body.xml kept stock)")
    else:
        r = c.execute("SELECT model_file FROM actor_models WHERE id=?",
                      (TEST_ACTOR,)).fetchone()
        if r and r[0] != ACTOR_FILE:
            c.execute("UPDATE actor_models SET model_file=? WHERE id=?",
                      (ACTOR_FILE, TEST_ACTOR))
            fixed.append(f"actor_models {TEST_ACTOR}.model_file repointed -> {ACTOR_FILE}")
    if not has(c, "models", TEST_MODEL):
        clone(c, "models", MODEL_SRC, TEST_MODEL,
              {"sub_id": TEST_ACTOR, "name": "baium_awake_test",
               "comment": "baium_awake_test"})
        added.append(f"models {TEST_MODEL} (ActorModel -> actor {TEST_ACTOR})")
    else:
        r = c.execute("SELECT sub_id FROM models WHERE id=?", (TEST_MODEL,)).fetchone()
        if r and r[0] != TEST_ACTOR:
            c.execute("UPDATE models SET sub_id=? WHERE id=?", (TEST_ACTOR, TEST_MODEL))
            fixed.append(f"models {TEST_MODEL}.sub_id repointed -> {TEST_ACTOR}")
    if not has(c, "npcs", TEST_NPC):
        clone(c, "npcs", NPC_SRC, TEST_NPC,
              {"name": NPC_NAME, "model_id": TEST_MODEL})
        added.append(f"npcs {TEST_NPC} '{NPC_NAME}' (verbatim stock 2257 clone, "
                     f"model {TEST_MODEL}; ai/aggression/scale/level/grade/faction stock)")
    else:
        r = c.execute("SELECT model_id FROM npcs WHERE id=?", (TEST_NPC,)).fetchone()
        if r and r[0] != TEST_MODEL:
            c.execute("UPDATE npcs SET model_id=? WHERE id=?", (TEST_MODEL, TEST_NPC))
            fixed.append(f"npcs {TEST_NPC}.model_id repointed -> {TEST_MODEL}")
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
    if has(c, "npcs", TEST_NPC):
        r = c.execute(
            "SELECT n.id,n.name,n.model_id,n.ai_file_id,n.aggression,n.scale,"
            "m.name,m.sub_type,m.sub_id,am.model_file,n.npc_interaction_set_id "
            "FROM npcs n JOIN models m ON m.id=n.model_id "
            "LEFT JOIN actor_models am ON am.id=m.sub_id WHERE n.id=?",
            (TEST_NPC,)).fetchone()
        print(f"  chain: npc {r[0]} '{r[1]}' -> model {r[2]} '{r[6]}' "
              f"({r[7]}/{r[8]}) -> {r[9]}")
        print(f"         ai={r[3]} aggr={r[4]} scale={r[5]} "
              f"interaction_set={r[10]}")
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


def rollback(db, verbose=True):
    """Delete the 8000019 chain rows if present; idempotent. Used both as the
    explicit --rollback and (since the 2026-12-15 retirement) from migrate
    apply() to KEEP THE ROWS BLANK on every patcher run."""
    c = sqlite3.connect(db)
    removed = []
    for t, i in (("npcs", TEST_NPC), ("models", TEST_MODEL),
                 ("actor_models", TEST_ACTOR)):
        if has(c, t, i):
            c.execute(f"DELETE FROM {t} WHERE id=?", (i,))
            removed.append(f"{t} {i}")
    c.commit()
    c.close()
    if verbose:
        if removed:
            print(f"  removed {', '.join(removed)} (no other row touched)")
        else:
            print("  (nothing to remove -- 8000019 chain already blank)")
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