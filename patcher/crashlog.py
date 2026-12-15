#!/usr/bin/env python3
"""crashlog.py -- find the ArcheAge client/game log and extract the crash context.

The game writes its log at runtime on the play machine (it is NOT in the repo),
so this tool locates it for you: it searches the client dir (and common
AppData/Documents locations) for log/text files, CLASSIFIES each candidate
(game-log-like via LOG_MARKERS, holds-a-crash via CRASH_MARKERS), and picks
the newest file that both looks like a game log AND holds a crash. Prints +
saves the ~N lines immediately before the most recent <CRITICAL EXCEPTION>
block, and the log's full path.

  python crashlog.py             auto-find the log + extract crash context
  python crashlog.py --list      only list the candidate log files it found
  python crashlog.py --log P     use a specific log file P (skip the search)
  python crashlog.py --lines N   context lines before the crash (default 40)

v1.5.20 fixes ("not picking up the client crash"):
  - deeper search (depth 5 under the client dir, was 3)
  - extra search roots: %LOCALAPPDATA%, %APPDATA%, %USERPROFILE%\\Documents,
    %USERPROFILE%\\SavedGames (game logs sometimes live outside the client dir)
  - client-dir fallback: walk up from this tool's own folder looking for a
    dir containing bin32\\ (helps when client_path.txt was never created)
  - selection is CLASSIFIED, not "newest file with any marker":
      tier 1  game-log-like AND has crash markers   (the real game log)
      tier 2  has crash markers (any file)          + note
      tier 3  game-log-like, no crash markers       + WARN (shows its tail)
      tier 4  newest .log that is not this tool's own output + WARN
      tier 5  newest candidate at all               + WARN (legacy behavior)
  - the tool's own outputs (crash_context.txt) and the patcher log
    (patch_log.txt) can no longer masquerade as the game log in tiers 1-4
  - read failures are REPORTED (a log locked by a still-running game used to
    be skipped silently)

It also prints the log's full path at the end, so you learn where it lives.
"""
import argparse, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CLIENTS = [r"D:\SSH Archeage\AA1.2_client\ArcheAge_1.2",
                   r"D:\ArcheAge\AA1.2_client\ArcheAge_1.2"]
CRASH_MARKERS = ("CRITICAL EXCEPTION", "Exception Code", "0xC0000005",
                 "EXCEPTION_ACCESS_VIOLATION", "Starting stack-walking",
                 "Attempt to read from address", "Attempt to write to address",
                 "Access violation", "Unhandled exception", "FATAL ERROR")
LOG_MARKERS = ("BackupNameAttachment", "Log Started at", "Running 32 bit version",
               "CryAnimation", "archeage.exe", "Splash:", "CryEngine",
               "physicSheet", "SysErr", "AudioSystem")
# files this tool / the patcher write about themselves -- never "the game log"
SELF_OUTPUTS = {"crash_context.txt", "patch_log.txt"}
TARGETED = ("game.log", os.path.join("log", "game.log"), os.path.join("logs", "game.log"),
            os.path.join("bin32", "game.log"), os.path.join("bin32", "debug.log"),
            "game.log.001", "archeage.log", os.path.join("log", "archeage.log"))
EXTRA_ROOT_NAMES = ("LOCALAPPDATA", "APPDATA", "USERPROFILE")
EXTRA_SUBPATHS = ("Documents", "SavedGames")
PATH_HINT_RE = re.compile(r"archeage|aa1[._-]?2|lineage|game\.log|cryengine", re.I)


def resolve_client(cli):
    cands = []
    if cli:
        cands.append(cli)
    cf = os.path.join(HERE, "client_path.txt")
    if os.path.exists(cf):
        try:
            cands.append(open(cf, encoding="utf-8").read().strip())
        except OSError:
            pass
    if os.environ.get("BAUM_CLIENT"):
        cands.append(os.environ["BAUM_CLIENT"])
    cands.extend(DEFAULT_CLIENTS)
    for c in cands:
        if c and os.path.isdir(c):
            return c
    # fallback: walk up from this tool's folder for a client dir (has bin32)
    d = HERE
    for _ in range(4):
        parent = os.path.dirname(d)
        if not parent or parent == d:
            break
        d = parent
        if os.path.isdir(os.path.join(d, "bin32")):
            return d
    return None


def extra_roots():
    """AppData/Documents locations where a game log may live outside the client."""
    roots = []
    for var in EXTRA_ROOT_NAMES:
        base = os.environ.get(var)
        if not base or not os.path.isdir(base):
            continue
        roots.append(base)
        for sub in EXTRA_SUBPATHS:
            p = os.path.join(base, sub)
            if os.path.isdir(p):
                roots.append(p)
    return roots


def candidate_logs(client, maxdepth=5):
    out = []
    for rel in TARGETED:
        p = os.path.join(client, rel)
        if os.path.isfile(p):
            out.append(p)
    base = client.rstrip("\\/").count(os.sep)
    for root, dirs, files in os.walk(client):
        if root.count(os.sep) - base >= maxdepth:
            dirs[:] = []
        for f in files:
            fl = f.lower()
            # .log/.txt plus rotated logs (game.log.001 etc.) at any depth
            if fl.endswith((".log", ".txt")) or ".log." in fl:
                out.append(os.path.join(root, f))
    # extra roots outside the client dir (shallow, name-filtered)
    for root_dir in extra_roots():
        b = root_dir.rstrip("\\/").count(os.sep)
        for root, dirs, files in os.walk(root_dir):
            if root.count(os.sep) - b >= 4:
                dirs[:] = []
            for f in files:
                if f.lower().endswith((".log", ".txt")):
                    p = os.path.join(root, f)
                    if PATH_HINT_RE.search(p):
                        out.append(p)
    seen, uniq = set(), []
    for p in out:
        try:
            rp = os.path.realpath(p)
        except OSError:
            rp = p
        if rp in seen:
            continue
        seen.add(rp)
        uniq.append(p)
    uniq.sort(key=lambda p: os.path.getmtime(p) if os.path.exists(p) else 0, reverse=True)
    return uniq


def read_text(path, cap=50_000_000):
    sz = os.path.getsize(path)
    with open(path, "rb") as f:
        if sz > cap:
            f.seek(sz - cap)
        data = f.read()
    return data.decode("utf-8", "replace")


def classify(path):
    """(looks_like_game_log, holds_crash) or None on read failure."""
    try:
        t = read_text(path)
    except OSError:
        return None
    return (any(m in t for m in LOG_MARKERS), any(m in t for m in CRASH_MARKERS))


def main():
    ap = argparse.ArgumentParser(description="find the game log + extract the crash context")
    ap.add_argument("--client")
    ap.add_argument("--log", help="explicit log file path (skip the search)")
    ap.add_argument("--lines", type=int, default=40)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--out", default="crash_context.txt")
    a = ap.parse_args()

    if a.log:
        chosen = a.log
        if not os.path.isfile(chosen):
            print(f"[FAIL] --log file not found: {chosen}")
            sys.exit(1)
        client = resolve_client(a.client) or "(explicit --log)"
    else:
        client = resolve_client(a.client)
        if not client:
            print("[FAIL] client dir not found. Put the client path in client_path.txt")
            print('       next to this file, set BAUM_CLIENT, or pass --client "D:\\...\\ArcheAge_1.2".')
            print(f"       (also tried walking up from {HERE} for a bin32\\ dir)")
            sys.exit(1)
        print("client:", client)
        cands = candidate_logs(client)
        if not cands:
            print("[FAIL] no .log/.txt files found under the client dir or extra roots.")
            sys.exit(1)
        # classify every candidate ONCE (read failures are reported, not skipped)
        info = []
        read_errors = []
        for p in cands:
            c = classify(p)
            if c is None:
                read_errors.append(p)
                info.append((p, None))
            else:
                info.append((p, c))
        print(f"\nfound {len(cands)} candidate log/text file(s), newest first "
              f"([G]=game-log-like  [C]=crash markers  [R]=read error  [S]=own output):")
        for p, c in info[:25]:
            tags = ""
            if c is None:
                tags = "[R]"
            else:
                tags = ("[G]" if c[0] else "") + ("[C]" if c[1] else "")
            if os.path.basename(p).lower() in SELF_OUTPUTS:
                tags += "[S]"
            try:
                sz = os.path.getsize(p)
            except OSError:
                sz = -1
            print(f"   {tags:<8}{time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(p)))}  {sz:>10} B  {p}")
        if read_errors:
            print(f"\n[WARN] {len(read_errors)} file(s) could not be read (locked by a running game?):")
            for p in read_errors[:8]:
                print("   ", p)
            print("       Close the game fully and re-run if the real game log is among them.")
        if a.list:
            return

        def not_self(p):
            return os.path.basename(p).lower() not in SELF_OUTPUTS

        chosen = None
        note = None
        # tier 1: game-log-like AND holds a crash (newest first)
        for p, c in info:
            if c and not_self(p) and c[0] and c[1]:
                chosen, note = p, None
                break
        # tier 2: holds a crash (any readable non-self file)
        if chosen is None:
            for p, c in info:
                if c and not_self(p) and c[1]:
                    chosen = p
                    note = ("matched crash markers but does NOT look like a game log "
                            "(no LOG_MARKERS) -- verifying manually may be needed")
                    break
        # tier 3: game-log-like, no crash markers -> show its tail
        if chosen is None:
            for p, c in info:
                if c and not_self(p) and c[0]:
                    chosen = p
                    note = ("looks like a game log but contains NO crash markers -- "
                            "showing its last lines; if the client crashed, the log may be "
                            "elsewhere (use --list output above, then --log <path>)")
                    break
        # tier 4: newest .log that is not our own output
        if chosen is None:
            for p, c in info:
                if not_self(p) and p.lower().endswith(".log"):
                    chosen = p
                    note = "no crash markers found anywhere -- falling back to the newest .log"
                    break
        # tier 5: legacy behavior
        if chosen is None:
            chosen = cands[0]
            note = "no crash markers found anywhere -- falling back to the newest candidate"
        if note:
            print(f"\n[WARN] {note}")

    print("\nusing log:", chosen)
    try:
        txt = read_text(chosen)
    except OSError as e:
        print(f"[FAIL] cannot read {chosen}: {e}")
        sys.exit(1)
    lines = txt.splitlines()
    last = -1
    for i, l in enumerate(lines):
        if any(m in l for m in CRASH_MARKERS):
            last = i
    bar = "=" * 72
    if last < 0:
        print("[WARN] no crash marker in this log - showing its last lines instead.")
        snippet = "\n".join(lines[max(0, len(lines) - a.lines):])
    else:
        start = max(0, last - a.lines)
        end = min(len(lines), last + 30)
        snippet = "\n".join(lines[start:end])
    print("\n" + bar)
    print(snippet)
    print(bar)
    outp = os.path.join(HERE, a.out)
    try:
        with open(outp, "w", encoding="utf-8") as f:
            f.write(snippet + "\n")
        print(f"\nsaved a copy to: {outp}")
    except OSError as e:
        print(f"\n(could not save {outp}: {e})")
    print(f"\nLOG LOCATION: {chosen}")
    print("Paste the block above (or the saved file) back to me.")


if __name__ == "__main__":
    main()