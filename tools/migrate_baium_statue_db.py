#!/usr/bin/env python3
"""migrate_baium_statue_db.py — PHASE 13 step 6: reversible DB migration for
the dormant-Baium test character (compact.sqlite3, SQLite).

Chain (verified against the live server DB):
    npcs.model_id -> models.id ; models.sub_id -> actor_models.id ;
    actor_models.model_file = client-relative .cdf path.
Live Baium: npc 8000012 -> model 586 (juggernaut_warrior) -> actor 294.

This migration ADDS (never modifies existing rows):
    actor_models id 8000009  = clone of 294, model_file =
        objects/characters/monster/baium/baium_statue/baium_statue.cdf
    models       id 8000010  = clone of 586, name/COMMENT = baium_statue,
        sub_id = 8000009
    npcs         id 8000013  = clone of 8000012 'BaiumStatueTest',
        model_id = 8000010   (TEST npc; 8000012 untouched)
    localized_texts (en_us) for 8000013 when the table exists.

NPC 8000012's own model_id stays 586 until the explicit --promote step
(after the standalone client render passes):
    --promote  UPDATE npcs SET model_id=8000010 WHERE id=8000012
               (rollback: --demote restores 586; both recorded here)

usage:
    migrate_baium_statue_db.py --db <compact.sqlite3> --status
    migrate_baium_statue_db.py --db <compact.sqlite3> --apply
    migrate_baium_statue_db.py --db <compact.sqlite3> --rollback
    migrate_baium_statue_db.py --db <compact.sqlite3> --promote
    migrate_baium_statue_db.py --db <compact.sqlite3> --demote

IDs 8000009/8000010/8000013 were chosen above the current maxima
(actor_models max 8000008, models max 8000009, npc 8000012 in use).
--apply backs the DB up to <db>.bak-baium-statue first (once).
"""
import argparse, os, shutil, sqlite3, sys, time

ACTOR_ID, MODEL_ID, TEST_NPC_ID = 8000009, 8000010, 8000013
SRC_ACTOR, SRC_MODEL, SRC_NPC = 294, 586, 8000012
NEW_CDF = "objects/characters/monster/baium/baium_statue/baium_statue.cdf"

def cols(c, t):
    return [r[1] for r in c.execute(f"PRAGMA table_info({t})")]

def clone(c, table, src_id, new_id, overrides):
    cs = cols(c, table)
    vals, ph = [], []
    for col in cs:
        if col == "id":
            vals.append(new_id)
        elif col in overrides:
            vals.append(overrides[col])
        else:
            ph.append(col)
    # build INSERT ... SELECT with literal overrides + column passthrough
    sel = []
    for col in cs:
        if col == "id":
            sel.append(f"{new_id}")
        elif col in overrides:
            v = overrides[col]
            sel.append(str(v) if isinstance(v, (int, float)) else "'" + str(v).replace("'", "''") + "'")
        else:
            sel.append(col)
    c.execute(f"INSERT INTO {table} ({','.join(cs)}) SELECT {','.join(sel)} FROM {table} WHERE id={src_id}")

def has(c, table, idcol, rid):
    return c.execute(f"SELECT 1 FROM {table} WHERE {idcol}=?", (rid,)).fetchone() is not None

def status(db):
    c = sqlite3.connect(db)
    for t, i in (("actor_models", ACTOR_ID), ("models", MODEL_ID), ("npcs", TEST_NPC_ID)):
        print(f"{t} id {i}: {'PRESENT' if has(c, t, 'id', i) else 'absent'}")
    if has(c, "models", "id", MODEL_ID):
        print("models.model_file via sub_id:", c.execute(
            "SELECT am.model_file FROM models m JOIN actor_models am ON am.id=m.sub_id WHERE m.id=?",
            (MODEL_ID,)).fetchone())
    if has(c, "npcs", "id", SRC_NPC):
        print("npc 8000012 model_id (must stay 586 until --promote):",
              c.execute("SELECT model_id FROM npcs WHERE id=?", (SRC_NPC,)).fetchone()[0])

def apply(db):
    c = sqlite3.connect(db)
    bak = db + ".bak-baium-statue"
    if not os.path.exists(bak):
        shutil.copy2(db, bak)
        print("backup:", bak)
    if not has(c, "actor_models", "id", SRC_ACTOR):
        sys.exit(f"source actor_models {SRC_ACTOR} missing")
    if not has(c, "actor_models", "id", ACTOR_ID):
        clone(c, "actor_models", SRC_ACTOR, ACTOR_ID, {"model_file": NEW_CDF})
        print(f"actor_models +{ACTOR_ID} model_file={NEW_CDF}")
    if not has(c, "models", "id", SRC_MODEL):
        sys.exit(f"source models {SRC_MODEL} missing")
    if not has(c, "models", "id", MODEL_ID):
        clone(c, "models", SRC_MODEL, MODEL_ID,
              {"name": "baium_statue", "COMMENT": "baium_statue", "sub_id": ACTOR_ID})
        print(f"models +{MODEL_ID} (baium_statue -> actor {ACTOR_ID})")
    if has(c, "npcs", "id", SRC_NPC) and not has(c, "npcs", "id", TEST_NPC_ID):
        clone(c, "npcs", SRC_NPC, TEST_NPC_ID, {"name": "BaiumStatueTest", "model_id": MODEL_ID})
        print(f"npcs +{TEST_NPC_ID} 'BaiumStatueTest' model_id={MODEL_ID} (npc {SRC_NPC} untouched)")
    if has(c, "localized_texts", "id", SRC_NPC):
        try:
            lc = cols(c, "localized_texts")
            if "text_id" in lc and "language" in lc:
                row = c.execute("SELECT * FROM localized_texts WHERE id=?", (SRC_NPC,)).fetchone()
                if row and not c.execute("SELECT 1 FROM localized_texts WHERE id=? AND language='en_us'", (TEST_NPC_ID,)).fetchone():
                    d = dict(zip(lc, row))
                    d["id"] = TEST_NPC_ID
                    d["text"] = "Baium Statue (test)"
                    cs = [k for k in lc]
                    c.execute(f"INSERT INTO localized_texts ({','.join(cs)}) VALUES ({','.join('?'*len(cs))})",
                              [d[k] for k in cs])
                    print("localized_texts +en_us 'Baium Statue (test)'")
        except sqlite3.Error as e:
            print("localized_texts skipped:", e)
    c.commit()
    print("APPLY_DONE")

def rollback(db):
    c = sqlite3.connect(db)
    # undo a prior --promote first so no dangling model_id is left behind
    if has(c, "npcs", "id", SRC_NPC):
        row = c.execute("SELECT model_id FROM npcs WHERE id=?", (SRC_NPC,)).fetchone()
        if row and row[0] == MODEL_ID:
            c.execute("UPDATE npcs SET model_id=? WHERE id=?", (SRC_MODEL, SRC_NPC))
            print(f"demoted npc {SRC_NPC} model_id {MODEL_ID} -> {SRC_MODEL}")
    for t, i in (("localized_texts", TEST_NPC_ID), ("npcs", TEST_NPC_ID),
                 ("models", MODEL_ID), ("actor_models", ACTOR_ID)):
        if has(c, t, "id", i):
            n = c.execute(f"DELETE FROM {t} WHERE id=?", (i,)).rowcount
            print(f"deleted {t} id {i} ({n} rows)")
    c.commit()
    print("ROLLBACK_DONE")

def promote(db):
    c = sqlite3.connect(db)
    if not has(c, "npcs", "id", SRC_NPC):
        sys.exit("npc 8000012 missing")
    c.execute("UPDATE npcs SET model_id=? WHERE id=?", (MODEL_ID, SRC_NPC))
    c.commit()
    print(f"PROMOTED npc {SRC_NPC} model_id -> {MODEL_ID} (demote restores 586)")

def demote(db):
    c = sqlite3.connect(db)
    c.execute("UPDATE npcs SET model_id=? WHERE id=?", (SRC_MODEL, SRC_NPC))
    c.commit()
    print(f"DEMOTE npc {SRC_NPC} model_id -> {SRC_MODEL}")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--db", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    for m in ("status", "apply", "rollback", "promote", "demote"):
        g.add_argument("--" + m, action="store_true")
    a = p.parse_args()
    if not os.path.exists(a.db):
        sys.exit(f"db not found: {a.db}")
    {"status": status, "apply": apply, "rollback": rollback,
     "promote": promote, "demote": demote}[
        [k for k in ("status", "apply", "rollback", "promote", "demote") if getattr(a, k)][0]](a.db)