#!/usr/bin/env python3
"""register_baium_awake_boss.py -- PHASE 3C.1 authorization: the single
isolated test NPC 8000019 'BaiumAwakeTest' -- the FIRST in-client test of the
custom awakened character chain (baium_awake.cdf -> .chr -> .cal -> .mtl ->
corrected textures) built in Phase 3A/3C.1.

RETIREMENT (2026-12-15, operator instruction): 8000019 was traced, deleted,
and left blank -- npcs 8000019 / models 8000015 / actor_models 8000013 removed
from the server DB, the apply-side wiring replaced by a keep-blank call in
migrate, and the exclusive assets (baium_awake.chr/.cdf/.cal) pulled from the
patcher assets (the corrected diffuses + .mtl stay: 8000015's static chain
uses them). The staging package (repo staging/) keeps the full validated set.
Re-test path: restore the apply() call here + re-copy the three assets; the
trace below (and the game_stances finding: stock actors carry 9 stance rows,
every cloned actor row carries ZERO -- a prime crash suspect for the client)
is the reference for the next attempt.

Design (docs/10 rule: ONE variable per test cycle):
  8000018 'StonegolemTest' (GATE B2 phase 1) is the proven control -- a
  verbatim clone of stock Stone Golem NPC 2257 on the STOCK ActorModel chain,
  which SPAWNED PERFECT. 8000019 changes exactly ONE dimension against that
  control: the character chain. Everything else stays verbatim stock:
    npcs 8000019        = clone of 2257 (ai 13, aggression t, scale 1.0,
                          stock level/grade/faction/kind, NO interaction set)
                          overriding ONLY: name + model_id
    models 8000015      = clone of stock models 162 (ActorModel), overriding
                          ONLY: sub_id -> 8000013 + identity labels
    actor_models 8000013 = clone of stock actor_models 46 (Stonegolem),
                          overriding ONLY: model_file ->
                          objects/characters/monster/baium/baium_statue/baium_awake.cdf
                          (animation_graph monster_full_body.xml STAYS -- the
                          donor's proven graph; portrait/radius/physics stock)

The character chain (all files validated in the staging package,
VERDICT PASS 25 checks, 2026-12-15):
    baium_awake.cdf  Model File -> baium_awake.chr; AttachmentList
                     'item hand r'/'item hand l' (the .chr's ACTUAL bone names)
    baium_awake.chr  94-bone Stonegolem retarget, md5 4e0541fa (Phase 3A
                     byte-identical), MtlName/Node = 'baium_awake',
                     PhysicalProxies payload donor-identical
    baium_awake.cal  byte-copy of donor stonegolem.cal (donor anim binding;
                     all 5 targets pak-verified)
    baium_awake.mtl  unchanged (2x HumanSkin, SubMtl1=t00 / SubMtl2=t01)
    textures         CORRECTED t00/t01_df (Phase 3C.1 approved) + shipped
                     t00/t01_spec + ddn

KNOWN RISK FLAG (Phase 18, quantified 2026-12-15 MeshSubsets comparison):
the staged .chr MeshSubsets = Flags=2 + 2 records + 49-bone u16 array +
ZERO tail, while every working stock Flags=2 .chr carries a tail (stonegolem
108 B, juggernaut 78 B -- identical editor-metadata bytes) and the proven
.cgf-path convention is Flags=0 + records (no array, no tail). The converter
never reads the tail, so offline validation cannot catch the deviation. This
test is the decider: RENDERS -> the actor path tolerates the no-tail hybrid;
CRASHES (page-aligned AV signature) -> the tail/Flags=0 conversion is the
next candidate fix (NOT done here: the .chr stays byte-identical to Phase 3A
per authorization).

Untouched: 8000012-8000018, stock 2257/162/46, game_pak, the staged package.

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
ACTOR_SRC   = 46          # stock Stonegolem actor profile
NPC_NAME    = "BaiumAwakeTest"
CDF_PATH    = "objects/characters/monster/baium/baium_statue/baium_awake.cdf"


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
    if not has(c, "actor_models", TEST_ACTOR):
        clone(c, "actor_models", ACTOR_SRC, TEST_ACTOR,
              {"model_file": CDF_PATH})
        added.append(f"actor_models {TEST_ACTOR} (stock 46 clone, model_file -> "
                     f"{CDF_PATH}; animation_graph monster_full_body.xml kept)")
    if not has(c, "models", TEST_MODEL):
        clone(c, "models", MODEL_SRC, TEST_MODEL,
              {"sub_id": TEST_ACTOR, "name": "baium_awake_test",
               "comment": "baium_awake_test"})
        added.append(f"models {TEST_MODEL} (ActorModel -> actor {TEST_ACTOR})")
    if not has(c, "npcs", TEST_NPC):
        clone(c, "npcs", NPC_SRC, TEST_NPC,
              {"name": NPC_NAME, "model_id": TEST_MODEL})
        added.append(f"npcs {TEST_NPC} '{NPC_NAME}' (verbatim stock 2257 clone, "
                     f"model {TEST_MODEL}; ai/aggression/scale/level/grade/faction stock)")
    if verbose:
        print("  " + ("; ".join(added) if added else "(already registered)"))
    return added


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