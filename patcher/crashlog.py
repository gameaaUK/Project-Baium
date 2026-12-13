#!/usr/bin/env python3
"""crashlog.py -- find the ArcheAge client/game log and extract the crash context.

The game writes its log at runtime on the play machine (it is NOT in the repo),
so this tool locates it for you: it searches the client dir for log/text files
that contain the ArcheAge/CryEngine game-log markers, picks the newest one that
holds a crash, and prints + saves the ~N lines immediately before the most
recent <CRITICAL EXCEPTION> block.

  python crashlog.py             auto-find the log + extract crash context
  python crashlog.py --list      only list the candidate log files it found
  python crashlog.py --log P     use a specific log file P (skip the search)
  python crashlog.py --lines N   context lines before the crash (default 40)

It also prints the log's full path at the end, so you learn where it lives.
"""
import argparse, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CLIENTS = [r"D:\SSH Archeage\AA1.2_client\ArcheAge_1.2",
                   r"D:\ArcheAge\AA1.2_client\ArcheAge_1.2"]
CRASH_MARKERS = ("CRITICAL EXCEPTION", "Exception Code", "0xC0000005",
                 "EXCEPTION_ACCESS_VIOLATION", "Starting stack-walking",
                 "Attempt to read from address")
LOG_MARKERS = ("BackupNameAttachment", "Log Started at", "Running 32 bit version",
               "CryAnimation", "archeage.exe", "Splash:")
TARGETED = ("game.log", os.path.join("log", "game.log"), os.path.join("logs", "game.log"),
            os.path.join("bin32", "game.log"), os.path.join("bin32", "debug.log"),
            "game.log.001", "archeage.log", os.path.join("log", "archeage.log"))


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
        if c and os.path.isdir(c):
            return c
    return None


def candidate_logs(client, maxdepth=3):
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
            if f.lower().endswith((".log", ".txt")):
                out.append(os.path.join(root, f))
    seen, uniq = set(), []
    for p in out:
        rp = os.path.realpath(p)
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
            sys.exit(1)
        print("client:", client)
        cands = candidate_logs(client)
        if not cands:
            print("[FAIL] no .log/.txt files found under the client dir.")
            sys.exit(1)
        print(f"\nfound {len(cands)} candidate log/text file(s), newest first:")
        for p in cands[:15]:
            try:
                sz = os.path.getsize(p)
            except OSError:
                sz = -1
            print(f"   {time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(p)))}  {sz:>10} B  {p}")
        if a.list:
            return
        chosen = None
        for p in cands:
            try:
                t = read_text(p)
            except OSError:
                continue
            if any(m in t for m in CRASH_MARKERS):
                chosen = p
                break
        if chosen is None:
            print("\n[WARN] no candidate contained a crash marker; using the newest log instead.")
            chosen = cands[0]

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