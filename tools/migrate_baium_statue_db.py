#!/usr/bin/env python3
"""migrate_baium_statue_db.py v2 — reversible DB migration for the Baium test
characters (compact.sqlite3). Works against SERVER DBs and CLIENT DBs alike,
including a PRISTINE official client DB (verified against
AAemu_client_official_2026-11-21.2 → game/db/compact.sqlite3).

Chain (verified against live DBs):
    npcs.model_id -> models.id ; models.sub_id -> actor_models.id ;
    actor_models.model_file = client-relative .cdf path.

WHAT v2 FIXES (incidents that motivated it):
  1. v1 cloned npc 8000013 from 8000012 and SILENTLY SKIPPED the step when
     8000012 was absent (pristine official client DBs have no 8000012).
     v2 bootstraps 8000012 from a shipped known-rendering row
     (--source-npc, default 1310 = a juggernaut NPC that renders in-client),
     then clones 8000013 from it.
  2. v1 overrides used server-schema casing ("COMMENT"); the client schema
     declares "comment"/"level" (lowercase). v2 matches override keys
     case-insensitively.
  3. v1 assumed localized_texts(id, language, text); the real layout is
     (id, tbl_name, tbl_column_name, idx, ko, en_us, ...). Shipped precedent:
     npcs 1310/10124 have NO tbl_name='npcs' row and still render → name
     falls back to npcs.name, so v2 does not require localized_texts
     (--with-name-text adds them anyway, best-effort).

Rows added (never modifies existing rows unless --repair-existing):
    actor_models 8000009 = clone of 294, model_file =
        objects/characters/monster/baium/baium_statue/baium_statue.cdf
    models       8000010 = clone of 586, name/comment = baium_statue,
        sub_id = 8000009
    npcs         8000012 = 'Baium'            (bootstrap from --source-npc
                 if absent; model_id 586 juggernaut — the rendering control)
    npcs         8000013 = 'BaiumAwakened'    (clone of 8000012,
                 model_id 8000010 — the AWAKENED boss; v1.5.5 rename from
                 'BaiumStatueTest'; the static stone is npc 8000014)
    Bootstrap overrides: name, level, scale=2.0, model_id, equips->NULL,
    crowd_effect->'f', comment fields. Structural render-relevant fields
    (grade/kind/template/tendency/milestone/translate) keep the shipped
    row's known-good values.

IDs verified free in the official client DB (maxima: npcs 8000010,
models 8000009, actor_models 8000008).

usage:
    migrate_baium_statue_db.py --db <compact.sqlite3> --status
    migrate_baium_statue_db.py --db <compact.sqlite3> --apply [--source-npc 1310] [--with-name-text]
    migrate_baium_statue_db.py --db <compact.sqlite3> --rollback
    migrate_baium_statue_db.py --db <compact.sqlite3> --promote | --demote

--apply backs the DB up to <db>.bak-baium-statue first (once).
"""
import argparse, os, shutil, sqlite3, sys

ACTOR_ID, MODEL_ID, NPC_LIVE, NPC_TEST = 8000009, 8000010, 8000012, 8000013
NPC_TEST_NAME = "BaiumAwakened"   # v1.5.5: 8000013 is the AWAKENED boss (the
                                  # static stone is npc 8000014 -- see docs/13)
SRC_ACTOR, SRC_MODEL, DEFAULT_SOURCE_NPC = 294, 586, 1310
NEW_CDF = "objects/characters/monster/baium/baium_statue/baium_statue.cdf"
SCALE = 2.0
LEVEL = 60

def cols(c, t):
    return [r[1] for r in c.execute(f"PRAGMA table_info({t})")]

def has(c, table, rid):
    return c.execute(f"SELECT 1 FROM {table} WHERE id=?", (rid,)).fetchone() is not None

def clone(c, table, src_id, new_id, overrides):
    """INSERT ... SELECT with case-insensitive override matching."""
    cs = cols(c, table)
    low = {col.lower(): col for col in cs}
    sel = []
    for col in cs:
        if col == "id":
            sel.append(str(new_id))
        elif col.lower() in {k.lower() for k in overrides}:
            v = overrides[[k for k in overrides if k.lower() == col.lower()][0]]
            sel.append(str(v) if isinstance(v, (int, float))
                       else "NULL" if v is None
                       else "'" + str(v).replace("'", "''") + "'")
        else:
            sel.append(col)
    c.execute(f"INSERT INTO {table} ({','.join(cs)}) SELECT {','.join(sel)} FROM {table} WHERE id={src_id}")

def npc_overrides(npc_id, name, model_id):
    return {
        "name": name, "level": LEVEL, "scale": SCALE, "model_id": model_id,
        "equip_bodies_id": None, "equip_cloths_id": None, "equip_weapons_id": None,
        "crowd_effect": "f",
        "comment1": "Baium - L2 raid boss backport (client-side display row; server DB authoritative for AI)",
        "comment2": "L2 Chaotic Throne 1 (Kamael era) raid boss",
        "comment3": "backport",
    }

def ensure_model_chain(c, verbose=True):
    if not has(c, "actor_models", SRC_ACTOR):
        sys.exit(f"source actor_models {SRC_ACTOR} missing (pristine DB expected)")
    if not has(c, "actor_models", ACTOR_ID):
        clone(c, "actor_models", SRC_ACTOR, ACTOR_ID, {"model_file": NEW_CDF})
        if verbose: print(f"actor_models +{ACTOR_ID} model_file={NEW_CDF}")
    if not has(c, "models", SRC_MODEL):
        sys.exit(f"source models {SRC_MODEL} missing")
    if not has(c, "models", MODEL_ID):
        clone(c, "models", SRC_MODEL, MODEL_ID,
              {"name": "baium_statue", "comment": "baium_statue", "sub_id": ACTOR_ID})
        if verbose: print(f"models +{MODEL_ID} (baium_statue -> actor {ACTOR_ID})")

def ensure_npcs(c, source_npc, with_name_text=False, verbose=True):
    # 8000012 live/control npc: bootstrap from shipped row if absent
    if not has(c, "npcs", NPC_LIVE):
        if not has(c, "npcs", source_npc):
            sys.exit(f"npc {NPC_LIVE} absent and bootstrap source {source_npc} missing")
        clone(c, "npcs", source_npc, NPC_LIVE, npc_overrides(NPC_LIVE, "Baium", SRC_MODEL))
        if verbose: print(f"npcs +{NPC_LIVE} 'Baium' BOOTSTRAPPED from {source_npc} (model {SRC_MODEL})")
    # 8000013 test npc
    if not has(c, "npcs", NPC_TEST):
        if not has(c, "npcs", NPC_LIVE):
            sys.exit(f"npc {NPC_LIVE} missing (bootstrap failed)")
        o = npc_overrides(NPC_TEST, NPC_TEST_NAME, MODEL_ID)
        clone(c, "npcs", NPC_LIVE, NPC_TEST, o)
        if verbose: print(f"npcs +{NPC_TEST} '{NPC_TEST_NAME}' (model {MODEL_ID})")
    else:
        # v1.5.5: idempotent rename -- 8000013 is the AWAKENED boss now.
        cur = c.execute("SELECT name FROM npcs WHERE id=?", (NPC_TEST,)).fetchone()[0]
        if cur != NPC_TEST_NAME:
            c.execute("UPDATE npcs SET name=? WHERE id=?", (NPC_TEST_NAME, NPC_TEST))
            if verbose: print(f"npcs {NPC_TEST} renamed '{cur}' -> '{NPC_TEST_NAME}'")
    if with_name_text:
        _name_text(c, verbose)

def _name_text(c, verbose):
    lc = cols(c, "localized_texts")
    need = {"id", "tbl_name", "tbl_column_name", "idx"}
    if not need.issubset(set(lc)):
        if verbose: print("localized_texts: unexpected layout, skipped")
        return
    import time
    base = int(time.time() * 1000) % 1000000 + 900000000
    for i, (nid, txt) in enumerate(((NPC_LIVE, "Baium"), (NPC_TEST, "Baium Awakened"))):
        exists = c.execute("SELECT 1 FROM localized_texts WHERE tbl_name='npcs' AND tbl_column_name='name' AND idx=?", (nid,)).fetchone()
        if exists:
            continue
        vals = {col: ("" if col.endswith("_ver") else txt) if col in ("ko", "en_us", "zh_cn", "ja", "ru", "zh_tw", "de", "fr")
                else (base + i if col == "id" else nid if col == "id" else
                      "npcs" if col == "tbl_name" else "name" if col == "tbl_column_name" else
                      nid if col == "idx" else 1 if col.endswith("_ver") else None)
                for col in lc}
        # id must be unique: use max(id)+1+i instead of timestamp guess
        mx = c.execute("SELECT MAX(id) FROM localized_texts").fetchone()[0] or 0
        vals["id"] = mx + 1 + i
        c.execute(f"INSERT INTO localized_texts ({','.join(lc)}) VALUES ({','.join('?'*len(lc))})",
                  [vals[col] for col in lc])
        if verbose: print(f"localized_texts +name '{txt}' for npc {nid} (id {vals['id']})")

def status(db):
    c = sqlite3.connect(db)
    for t, i in (("actor_models", ACTOR_ID), ("models", MODEL_ID),
                 ("npcs", NPC_LIVE), ("npcs", NPC_TEST)):
        r = has(c, t, i)
        extra = ""
        if r and t == "npcs":
            extra = f" name={c.execute('SELECT name FROM npcs WHERE id=?', (i,)).fetchone()[0]!r} model_id={c.execute('SELECT model_id FROM npcs WHERE id=?', (i,)).fetchone()[0]}"
        print(f"{t} id {i}: {'PRESENT' if r else 'ABSENT'}{extra}")
    if has(c, "models", MODEL_ID):
        print("join check:", c.execute(
            "SELECT n.id, n.name, am.model_file FROM npcs n JOIN models m ON m.id=n.model_id "
            "JOIN actor_models am ON am.id=m.sub_id WHERE n.id IN (?,?)", (NPC_LIVE, NPC_TEST)).fetchall())

def apply(db, source_npc=DEFAULT_SOURCE_NPC, with_name_text=False):
    c = sqlite3.connect(db)
    bak = db + ".bak-baium-statue"
    if not os.path.exists(bak):
        shutil.copy2(db, bak)
        print("backup:", bak)
    ensure_model_chain(c)
    ensure_npcs(c, source_npc, with_name_text)
    c.commit()
    c.close()
    import register_baium_stone
    register_baium_stone.apply(db)   # isolated static "Baium Stone" PrefabModel NPC
    import register_baium_awakened_static
    register_baium_awakened_static.apply(db)   # coloured static "BaiumAwakenedStatic"
    import register_baium_interactive_stone
    register_baium_interactive_stone.apply(db)   # docs/14 gate A0: interactive dormant stone 8000016
    import register_baium_awakened_boss
    register_baium_awakened_boss.apply(db)   # docs/14 gate A2: awakened boss 8000017
    import register_baium_awaken_interaction
    register_baium_awaken_interaction.apply(db)   # docs/14 gate A1: "Awaken Baium" interaction chain
    import register_baium_actormodel
    register_baium_actormodel.apply(db)   # v1.5.14: PrefabModel -> ActorModel (interaction + full unit UI)
    import register_baium_crash_test
    register_baium_crash_test.apply(db)   # GATE B2 phase 1: stock-Stonegolem crash-isolation test NPC 8000018
    import register_baium_awake_boss
    register_baium_awake_boss.rollback(db)   # 8000019 RETIRED (v1.5.24, 2026-12-15): the Phase 3C.1 bisect series is exhausted -- v1.5.19 (full custom chain), v1.5.21 T1 (stock-46 profile, .chr-direct) and v1.5.23 T2 (anthalon-467 profile + 9 cloned stances + baium_awake.cal) ALL crashed identically. The only constant across the three is the .chr CONTENT (baium_awake.chr / .mtl path), not the DB chain. Rows are removed here so client DBs converge to the operator's requested end state (only 8000012/8000014/8000015 custom rows); re-register by swapping this call back to .apply(db).
    status(db)
    print("APPLY_DONE")

def rollback(db):
    c = sqlite3.connect(db)
    if has(c, "npcs", NPC_LIVE):
        row = c.execute("SELECT model_id FROM npcs WHERE id=?", (NPC_LIVE,)).fetchone()
        if row and row[0] == MODEL_ID:
            c.execute("UPDATE npcs SET model_id=? WHERE id=?", (SRC_MODEL, NPC_LIVE))
            print(f"demoted npc {NPC_LIVE} model_id {MODEL_ID} -> {SRC_MODEL}")
    for t, i in (("npcs", NPC_TEST), ("npcs", NPC_LIVE), ("models", MODEL_ID), ("actor_models", ACTOR_ID)):
        if has(c, t, i):
            n = c.execute(f"DELETE FROM {t} WHERE id=?", (i,)).rowcount
            print(f"deleted {t} id {i} ({n} rows)")
    # NOTE: leaves localized_texts name rows in place (harmless; ids >> shipped range)
    c.commit()
    c.close()
    import register_baium_stone
    register_baium_stone.rollback(db)   # remove the Baium Stone PrefabModel chain
    import register_baium_awakened_static
    register_baium_awakened_static.rollback(db)   # remove the coloured static chain
    import register_baium_interactive_stone
    register_baium_interactive_stone.rollback(db)   # remove the interactive stone chain (docs/14 A0)
    import register_baium_awakened_boss
    register_baium_awakened_boss.rollback(db)   # remove the awakened boss chain (docs/14 A2)
    import register_baium_awaken_interaction
    register_baium_awaken_interaction.rollback(db)   # remove the awaken interaction chain (docs/14 A1)
    import register_baium_actormodel
    register_baium_actormodel.rollback(db)   # revert the ActorModel conversion (v1.5.14)
    import register_baium_crash_test
    register_baium_crash_test.rollback(db)   # remove the crash-isolation test NPC (GATE B2 phase 1)
    import register_baium_awake_boss
    register_baium_awake_boss.rollback(db)   # remove the awakened .chr chain test NPC (Phase 3C.1)
    print("ROLLBACK_DONE")

def promote(db):
    c = sqlite3.connect(db)
    if not has(c, "npcs", NPC_LIVE):
        sys.exit(f"npc {NPC_LIVE} missing")
    c.execute("UPDATE npcs SET model_id=? WHERE id=?", (MODEL_ID, NPC_LIVE))
    c.commit()
    print(f"PROMOTED npc {NPC_LIVE} model_id -> {MODEL_ID}")

def demote(db):
    c = sqlite3.connect(db)
    c.execute("UPDATE npcs SET model_id=? WHERE id=?", (SRC_MODEL, NPC_LIVE))
    c.commit()
    print(f"DEMOTE npc {NPC_LIVE} model_id -> {SRC_MODEL}")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--db", required=True)
    p.add_argument("--source-npc", type=int, default=DEFAULT_SOURCE_NPC,
                   help="shipped known-rendering npc to bootstrap 8000012 from (default 1310)")
    p.add_argument("--with-name-text", action="store_true",
                   help="also add localized_texts name rows (shipped NPCs prove they are optional)")
    g = p.add_mutually_exclusive_group(required=True)
    for m in ("status", "apply", "rollback", "promote", "demote"):
        g.add_argument("--" + m, action="store_true")
    a = p.parse_args()
    if not os.path.exists(a.db):
        sys.exit(f"db not found: {a.db}")
    fn = {"status": status, "rollback": rollback, "promote": promote, "demote": demote}[
        [k for k in ("status", "rollback", "promote", "demote") if getattr(a, k)][0]] \
        if not a.apply else (lambda db: apply(db, a.source_npc, a.with_name_text))
    fn(a.db)
