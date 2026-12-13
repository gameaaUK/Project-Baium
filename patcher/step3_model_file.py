#!/usr/bin/env python3
"""step3_model_file.py -- STEP 3 controlled isolation test for the 8000013 crash.

Points NPC 8000013's model chain (actor_models 8000009.model_file) at the
KNOWN-GOOD juggernaut CDF. If 8000013 then renders in-client, the registration
+ client render pipeline are proven good and the crash is 100% in the baium
asset content. ONE variable changes: only actor_models 8000009.model_file.

    python step3_model_file.py --status     show current model_file + chain
    python step3_model_file.py --apply      back up DB, point 8000009 -> juggernaut
    python step3_model_file.py --undo       point 8000009 -> baium (rollback)

Client dir resolution (same order as patcher.py):
    --client  >  client_path.txt (next to this file)  >  $BAUM_CLIENT
             >  D:\\SSH Archeage\\AA1.2_client\\ArcheAge_1.2
"""
import argparse, os, shutil, sqlite3, sys

JUGG_CDF  = "objects/characters/monster/juggernaut/juggernaut_warrior/juggernaut_warrior.cdf"
BAIUM_CDF = "objects/characters/monster/baium/baium_statue/baium_statue.cdf"
ACTOR_ID, MODEL_ID, NPC_ID = 8000009, 8000010, 8000013
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CLIENTS = [r"D:\SSH Archeage\AA1.2_client\ArcheAge_1.2",
                   r"D:\ArcheAge\AA1.2_client\ArcheAge_1.2"]


def resolve_client(cli):
    cands = []
    if cli:
        cands.append(cli)
    cf = os.path.join(HERE, "client_path.txt")
    if os.path.exists(cf):
        cands.append(open(cf, encoding="utf-8").read().strip())
    if os.environ.get("BAUM_CLIENT"):
        cands.append(os.environ["BAUM_CLIENT"])
    cands.extend(DEFAULT_CLIENTS)
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "game", "db", "compact.sqlite3")):
            return c
    return None


def main():
    ap = argparse.ArgumentParser(description="STEP 3 juggernaut-cdf isolation test")
    ap.add_argument("--client")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--undo", action="store_true")
    a = ap.parse_args()

    client = resolve_client(a.client)
    if not client:
        print("[FAIL] client dir not found (no game/db/compact.sqlite3).")
        print('       Put the client path in client_path.txt next to this file,')
        print('       set BAUM_CLIENT, or pass --client "D:\\path\\to\\ArcheAge_1.2".')
        sys.exit(1)
    db = os.path.join(client, "game", "db", "compact.sqlite3")

    try:
        c = sqlite3.connect(db)
    except sqlite3.Error as e:
        print(f"[FAIL] cannot open {db}: {e}")
        sys.exit(1)

    # verify the registration chain resolves before touching anything
    ch = c.execute(
        "SELECT n.model_id, m.sub_id FROM npcs n JOIN models m ON m.id=n.model_id "
        "WHERE n.id=?", (NPC_ID,)).fetchone()
    if not ch:
        print(f"[FAIL] npc {NPC_ID} -> models chain not found in the client DB.")
        print("       Run BaiumPatcher.cmd first (it adds the registration), then re-run.")
        c.close()
        sys.exit(1)
    row = c.execute("SELECT model_file FROM actor_models WHERE id=?", (ACTOR_ID,)).fetchone()
    cur = row[0] if row else None

    print(f"client  : {client}")
    print(f"chain   : npc {NPC_ID} -> model {ch[0]} -> actor_models {ch[1]}")
    print(f"current : actor_models {ACTOR_ID}.model_file = {cur}")

    if a.status or (not a.apply and not a.undo):
        c.close()
        return

    if a.apply:
        if cur == JUGG_CDF:
            print("already pointing at the juggernaut cdf -- nothing to do.")
            c.close()
            return
        bak = db + ".step3bak"
        try:
            if not os.path.exists(bak):
                shutil.copy2(db, bak)
                print(f"backup  : {bak}")
            else:
                print(f"backup  : {bak} (already exists -- kept)")
            c.execute("UPDATE actor_models SET model_file=? WHERE id=?", (JUGG_CDF, ACTOR_ID))
            c.commit()
        except sqlite3.Error as e:
            print(f"[FAIL] update failed (is the client open / DB locked?): {e}")
            c.close()
            sys.exit(1)
        print()
        print(f"APPLIED : actor_models {ACTOR_ID}.model_file -> juggernaut cdf")
        print()
        print("NOW: close+reopen the client, then  /spawn npc 8000013")
        print("  RENDERS (a giant juggernaut) -> registration + pipeline are GOOD;")
        print("                                the crash is 100% the baium asset content.")
        print("  STILL CRASHES                -> the 8000013 registration path itself")
        print("                                is implicated (unexpected -- send me the log).")
        print()
        print(f"ROLLBACK: BaiumStep3.cmd [2]   (or SQL:")
        print(f"  UPDATE actor_models SET model_file='{BAIUM_CDF}' WHERE id={ACTOR_ID}; )")
    elif a.undo:
        try:
            c.execute("UPDATE actor_models SET model_file=? WHERE id=?", (BAIUM_CDF, ACTOR_ID))
            c.commit()
        except sqlite3.Error as e:
            print(f"[FAIL] update failed (is the client open / DB locked?): {e}")
            c.close()
            sys.exit(1)
        print(f"UNDONE  : actor_models {ACTOR_ID}.model_file -> baium cdf")
        print("          (backup kept at compact.sqlite3.step3bak if you need it)")
    c.close()


if __name__ == "__main__":
    main()