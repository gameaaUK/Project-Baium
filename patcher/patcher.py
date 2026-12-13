#!/usr/bin/env python3
"""patcher.py — Baium Auto-Patcher (double-click entry: BaiumPatcher.cmd).

One run does everything the client side needs, idempotently:
  1. self-update from the public repo (gameaaUK/Project-Baium/patcher/) unless
     --offline; graceful skip when there is no network.
  2. verify its own bundled assets against MANIFEST.txt.
  3. sync the 8 client files into <client>/game_pak (WIBO TypeA):
       - all 8 present with matching md5  -> UP-TO-DATE (fast path)
       - otherwise -> unified tail rebuild: old baium_statue entries are
         dropped from the FAT (their data orphaned, harmless), the 8 files are
         appended, FAT+header rewritten. Works from pristine, from an old
         6-file install, and from any previous patcher version — no manual
         restore needed. A pre-patch tail snapshot is kept in state/ for
         --rollback.
  4. apply the DB migration (migrate_baium_statue_db v2, idempotent) to
     <client>/game/db/compact.sqlite3: bootstraps npc 8000012 from shipped
     1310 when absent, adds 8000013 + model chain, prints the join check.
  5. print a PASS/FAIL report, append patch_log.txt.

usage:
  python patcher.py [--client DIR] [--status] [--rollback] [--offline]
                    [--no-self-update]

client dir resolution order: --client > client_path.txt (next to this file)
> $BAUM_CLIENT > D:\\SSH Archeage\\AA1.2_client\\ArcheAge_1.2
"""
import argparse, hashlib, json, os, shutil, struct, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_BASE = "https://raw.githubusercontent.com/gameaaUK/Project-Baium/main/patcher/"
ENTRY_PREFIX = "game/objects/characters/monster/baium/baium_statue"
ASSETS_DIR = os.path.join(HERE, "assets", "objects", "characters", "monster", "baium", "baium_statue")
STATE_DIR = os.path.join(HERE, "state")
DEFAULT_CLIENTS = [r"D:\SSH Archeage\AA1.2_client\ArcheAge_1.2",
                   r"D:\ArcheAge\AA1.2_client\ArcheAge_1.2"]
LOG = os.path.join(HERE, "patch_log.txt")
_results = []


def log(msg, ok=None):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    _results.append((ok, msg))
    print(line)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + ("\n" if ok is None else f" -> {'PASS' if ok else 'FAIL'}\n"))
    except OSError:
        pass


def md5_file(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- client dir
def resolve_client(cli):
    cands = []
    if cli:
        cands.append(cli)
    cf = os.path.join(HERE, "client_path.txt")
    if os.path.exists(cf):
        cands.append(open(cf).read().strip())
    if os.environ.get("BAUM_CLIENT"):
        cands.append(os.environ["BAUM_CLIENT"])
    cands.extend(DEFAULT_CLIENTS)
    for c in cands:
        if c and os.path.isdir(c):
            return os.path.abspath(c)
    print("Client directory not found. Tried:")
    for c in cands:
        print("  ", c or "(empty)")
    try:
        c = input("Enter the ArcheAge_1.2 client directory (containing game_pak): ").strip().strip('"')
    except EOFError:
        c = ""
    if c and os.path.isdir(c):
        open(cf, "w").write(c + "\n")
        log(f"client dir saved to client_path.txt: {c}", True)
        return os.path.abspath(c)
    sys.exit("client dir unresolved — put it in client_path.txt next to BaiumPatcher.cmd")


# ---------------------------------------------------------------- self-update
def fetch(url, timeout=8):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "BaiumPatcher"}),
                                  timeout=timeout).read()


def self_update(offline):
    if offline:
        log("self-update skipped (--offline)")
        return
    try:
        remote_v = fetch(REPO_BASE + "VERSION").decode().strip()
        # Always refresh MANIFEST.txt locally FIRST. The old code downloaded the
        # files the manifest listed but never the manifest itself, so once an
        # asset's md5 changed between versions, check_assets compared the good
        # new asset against a STALE manifest and falsealarmed "asset broken".
        man_bytes = fetch(REPO_BASE + "MANIFEST.txt")
        with open(os.path.join(HERE, "MANIFEST.txt"), "wb") as _fh:
            _fh.write(man_bytes)
        local_v = open(os.path.join(HERE, "VERSION")).read().strip() if os.path.exists(os.path.join(HERE, "VERSION")) else "0"
        if remote_v == local_v:
            log(f"self-update: up-to-date (v{local_v})", True)
            return
        log(f"self-update: v{local_v} -> v{remote_v}; refreshing files")
        man = man_bytes.decode()
        n = 0
        for line in man.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            want_md5, rel = line.split(None, 1)
            rel = rel.strip()
            local = os.path.join(HERE, rel)
            if os.path.exists(local) and md5_file(local) == want_md5:
                continue
            data = fetch(REPO_BASE + rel)
            os.makedirs(os.path.dirname(local), exist_ok=True)
            open(local, "wb").write(data)
            if md5_file(local) != want_md5:
                log(f"self-update: md5 mismatch after download: {rel}", False)
                return
            n += 1
        open(os.path.join(HERE, "VERSION"), "w").write(remote_v + "\n")
        log(f"self-update: {n} file(s) refreshed (new code applies on next run)", True)
    except Exception as e:
        log(f"self-update: offline/skipped ({type(e).__name__}: {e})")


def check_assets():
    man = os.path.join(HERE, "MANIFEST.txt")
    if not os.path.exists(man):
        log("MANIFEST.txt missing — cannot self-check assets", False)
        return False
    bad = 0
    checked = 0
    for line in open(man):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        want, rel = line.split(None, 1)
        rel = rel.strip()
        if not rel.startswith("assets/"):
            continue
        local = os.path.join(HERE, rel)
        checked += 1
        if not os.path.exists(local) or md5_file(local) != want:
            # self-heal: re-download from the repo, then re-verify
            try:
                os.makedirs(os.path.dirname(local), exist_ok=True)
                with open(local, "wb") as _fh:
                    _fh.write(fetch(REPO_BASE + rel))
            except Exception as _e:
                log(f"asset re-download failed: {rel} ({type(_e).__name__})", False)
            if not os.path.exists(local) or md5_file(local) != want:
                log(f"asset broken/missing: {rel}", False)
                bad += 1
            else:
                log(f"asset re-downloaded + verified: {rel}", True)
    log(f"asset self-check: {checked - bad}/{checked} ok", bad == 0)
    return bad == 0


# ---------------------------------------------------------------- pak sync
def collect(assets_dir, prefix):
    files = []
    for dp, _, fns in os.walk(assets_dir):
        for fn in sorted(fns):
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, assets_dir).replace(os.sep, "/")
            files.append((p, f"{prefix}/{rel}"))
    files.sort(key=lambda t: t[1])
    return files


def sync_pak(pak, assets_dir, prefix, state_dir):
    import pak_add as K
    f, info = K.open_pak(pak)
    if info["type"] != "A":
        log(f"pak type {info['type']} (need A/WIBO)", False)
        return False
    entries, _ = K.parse_entries(f, info)
    by_name = {e["name"].lower(): e for e in entries}
    want = collect(assets_dir, prefix)
    pl = prefix.lower() + "/"

    # fast path: everything present with matching md5?
    ok = True
    for path, name in want:
        e = by_name.get(name.lower())
        if not e or not e["is_file"]:
            ok = False
            break
        f.seek(e["offset"])
        if hashlib.md5(f.read(e["size"])).hexdigest() != md5_file(path):
            ok = False
            break
    if ok:
        log(f"pak: all {len(want)} entries present and current — UP-TO-DATE", True)
        f.close()
        return True

    stale = [e for e in entries if e["is_file"] and e["name"].lower().startswith(pl)]
    # snapshot current tail for --rollback (last pre-patch state wins)
    os.makedirs(state_dir, exist_ok=True)
    f.seek(info["fat_offset"])
    tail = f.read(info["size"] - info["fat_offset"])
    open(os.path.join(state_dir, "pre_patch.tail.bak"), "wb").write(tail)
    json.dump({"pak": os.path.abspath(pak), "orig_size": info["size"],
               "orig_fat_offset": info["fat_offset"],
               "orig_file_count": info["file_count"], "orig_extra_count": info["extra_count"],
               "removed": [e["name"] for e in stale]},
              open(os.path.join(state_dir, "pre_patch.json"), "w"), indent=1)

    # place new data at EOF
    ts = K.filetime_now()
    cur = info["size"]
    placed, placed_enc = [], []
    for path, name in want:
        data = open(path, "rb").read()
        entry, padding = K.make_entry_type_a(name, cur, len(data), hashlib.md5(data).digest(), ts)
        f.seek(cur)
        f.write(data)
        if padding:
            f.write(b"\0" * padding)
        placed.append({"name": name, "offset": cur, "size": len(data)})
        placed_enc.append((name, K.crypt(entry, False)))
        cur += len(data) + padding

    # rebuild FAT: drop stale baium entries, keep everything else verbatim
    keep_files = [e for e in entries if e["is_file"] and not e["name"].lower().startswith(pl)]
    keep_extras = [e for e in entries if not e["is_file"]]
    sorted_region = all(keep_files[i]["name"].lower() <= keep_files[i + 1]["name"].lower()
                        for i in range(len(keep_files) - 1))
    merged = list(keep_files)
    if sorted_region:
        import bisect
        keys = [e["name"].lower() for e in merged]
        for nm, eb in placed_enc:
            i = bisect.bisect_left(keys, nm.lower())
            merged.insert(i, {"name": nm, "raw": eb, "is_file": True})
            keys.insert(i, nm.lower())
    else:
        for nm, eb in placed_enc:
            merged.append({"name": nm, "raw": eb, "is_file": True})
    new_fat = b"".join(e["raw"] for e in merged + keep_extras)
    dif = len(new_fat) % K.HEADER_SIZE
    if dif:
        new_fat += b"\0" * (K.HEADER_SIZE - dif)
    hdr = bytearray(info["header_plain"])
    struct.pack_into("<I", hdr, 8, info["file_count"] - len(stale) + len(placed))
    new_fat += K.crypt(bytes(hdr), False)
    f.seek(cur)
    f.write(new_fat)
    f.flush()
    os.fsync(f.fileno())
    f.close()

    log(f"pak: synced {len(want)} entries (dropped {len(stale)} stale, "
        f"fileCount {info['file_count']} -> {info['file_count'] - len(stale) + len(placed)}); "
        f"rollback snapshot in state/", True)
    # in-place verify
    f2, info2 = K.open_pak(pak)
    ents2, _ = K.parse_entries(f2, info2)
    bn2 = {e["name"].lower(): e for e in ents2}
    bad = 0
    for path, name in want:
        e = bn2.get(name.lower())
        if not e:
            log(f"verify: MISSING {name}", False)
            bad += 1
            continue
        f2.seek(e["offset"])
        if hashlib.md5(f2.read(e["size"])).hexdigest() != md5_file(path):
            log(f"verify: md5 mismatch {name}", False)
            bad += 1
    f2.close()
    log(f"pak verify: {len(want) - bad}/{len(want)} entries ok", bad == 0)
    return bad == 0


def rollback_pak(pak, state_dir):
    import pak_add as K
    meta_p = os.path.join(state_dir, "pre_patch.json")
    tail_p = os.path.join(state_dir, "pre_patch.tail.bak")
    if not (os.path.exists(meta_p) and os.path.exists(tail_p)):
        log("rollback: no state/ snapshot found", False)
        return False
    meta = json.load(open(meta_p))
    if os.path.abspath(pak) != meta["pak"]:
        log(f"rollback: snapshot was for {meta['pak']}", False)
        return False
    f, _ = K.open_pak(pak)
    tail = open(tail_p, "rb").read()
    f.seek(meta["orig_fat_offset"])
    f.write(tail)
    f.truncate(meta["orig_size"])
    f.flush()
    os.fsync(f.fileno())
    f.seek(meta["orig_fat_offset"])
    ident = f.read() == tail
    f.close()
    log(f"rollback: pak restored to pre-patch state (tail_identical={ident})", ident)
    return ident


# ---------------------------------------------------------------- db
def run_db(client_dir):
    db = os.path.join(client_dir, "game", "db", "compact.sqlite3")
    if not os.path.exists(db):
        log(f"db not found: {db}", False)
        return False
    sys.path.insert(0, HERE)
    import migrate_baium_statue_db as mig
    try:
        mig.apply(db, 1310, False)
        log("db migration applied (idempotent; see rows above)", True)
        return True
    except SystemExit as e:
        log(f"db migration: {e}", False)
        return False


def undo_db(client_dir):
    db = os.path.join(client_dir, "game", "db", "compact.sqlite3")
    if not os.path.exists(db):
        log(f"db not found: {db}", False)
        return False
    sys.path.insert(0, HERE)
    import migrate_baium_statue_db as mig
    try:
        mig.rollback(db)   # removes npcs 8000013/8000012, models 8000010, actor_models 8000009
        log("db: Baium rows removed (pre-patch state)", True)
        return True
    except SystemExit as e:
        log(f"db rollback: {e}", False)
        return False


# ---------------------------------------------------------------- main
def main():
    p = argparse.ArgumentParser(add_help=True)
    p.add_argument("--client")
    p.add_argument("--assets", help="alternative flat asset dir (e.g. variants\\no_cal) — for crash bisection")
    p.add_argument("--status", action="store_true")
    p.add_argument("--rollback", action="store_true")
    p.add_argument("--full-restore", action="store_true",
                   help="rollback game_pak AND remove the DB rows the patcher added")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--no-self-update", action="store_true")
    a = p.parse_args()

    log(f"=== Baium Auto-Patcher v{open(os.path.join(HERE, 'VERSION')).read().strip() if os.path.exists(os.path.join(HERE, 'VERSION')) else '?'} ===")
    if not a.no_self_update:
        self_update(a.offline)

    client = resolve_client(a.client)
    pak = os.path.join(client, "game_pak")
    log(f"client dir: {client}")
    if not os.path.exists(pak):
        log(f"game_pak not found at {pak}", False)
        summary(1)
    if not check_assets():
        summary(1)

    if a.rollback:
        okk = rollback_pak(pak, STATE_DIR)
        summary(0 if okk else 1)
    if a.full_restore:
        if os.path.exists(os.path.join(STATE_DIR, "pre_patch.json")):
            okk = rollback_pak(pak, STATE_DIR)
        else:
            log("pak: no pre-patch snapshot — nothing to roll back", True)
            okk = True
        okd = undo_db(client)
        summary(0 if (okk and okd) else 1)
    if a.status:
        import pak_add as K
        f, info = K.open_pak(pak)
        ents, _ = K.parse_entries(f, info)
        mine = [e for e in ents if e["name"].lower().startswith(ENTRY_PREFIX.lower() + "/")]
        f.close()
        log(f"status: fileCount={info['file_count']}; baium_statue entries={len(mine)}:")
        for e in sorted(mine, key=lambda x: x["name"]):
            log(f"  {e['name']}  offset={e['offset']} size={e['size']}")
        dbp = os.path.join(client, "game", "db", "compact.sqlite3")
        if os.path.exists(dbp):
            import sqlite3
            c = sqlite3.connect(dbp)
            for t, i in (("npcs", 8000012), ("npcs", 8000013), ("models", 8000010), ("actor_models", 8000009)):
                r = c.execute(f"SELECT 1 FROM {t} WHERE id=?", (i,)).fetchone()
                log(f"status: {t} {i}: {'PRESENT' if r else 'ABSENT'}")
        summary(0)

    assets = os.path.abspath(a.assets) if a.assets else ASSETS_DIR
    if a.assets and not os.path.isdir(assets):
        log(f"--assets dir not found: {assets}", False)
        summary(1)
    log(f"asset set: {assets}")
    ok1 = sync_pak(pak, assets, ENTRY_PREFIX, STATE_DIR)
    ok2 = run_db(client)
    summary(0 if (ok1 and ok2) else 1)


def summary(rc):
    npass = sum(1 for ok, _ in _results if ok)
    nfail = sum(1 for ok, _ in _results if ok is False)
    print("\n" + "=" * 60)
    print(f"RESULT: {npass} PASS / {nfail} FAIL" + ("  — restart the client now." if nfail == 0 else "  — see FAIL lines above."))
    print("=" * 60)
    sys.exit(rc)


if __name__ == "__main__":
    main()
