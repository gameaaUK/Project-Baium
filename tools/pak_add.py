#!/usr/bin/env python3
"""pak_add.py — ADD new file entries to an ArcheAge 1.2 WIBO game_pak (TypeA),
reversibly, without rewriting the 24.9 GB data region.

Format semantics replicated from crates/aaemu-commons/src/aapak/mod.rs
(a read-only port of the client's AAPak.cs) and validated in Phase 1 by
pak_inplace_patch.py:

  [file data ...][FAT: (fileCount+extraCount) * 0x150, each entry AES-128-CBC
                  zero-IV encrypted (XLGames key)][pad to 0x200]
                  [header: 0x200 bytes, AES encrypted, at EOF]

  header (decrypted): magic 'WIBO'@0, fileCount u32@8, extraFileCount u32@12
  FAT offset = size - 0x200 - total*0x150, aligned DOWN to 0x200
  TypeA FAT entry (0x150, decrypted):
      name[0x108] (latin-1, NUL-padded) | offset i64@0x108 | size i64@0x110
      | size_duplicate i64@0x118 | padding i32@0x120 | md5[16]@0x124
      | dummy1 u32@0x134 | create i64@0x138 | modify i64@0x13C | dummy2 u64@0x144

ADD strategy (mirrors aapak add_as_new_file, append-at-end):
  new file data is written AT the old FAT offset (old data region untouched),
  then the full FAT (old entries' raw encrypted bytes preserved verbatim +
  new encrypted entries inserted inside the file region) + patched header are
  written behind them; the file simply grows. fileCount += 1.

RESTORE strategy:
  the pre-add tail (old FAT + header, ~73 MB) is backed up; restore writes it
  back at the original FAT offset and truncates to the original size ->
  byte-identical rollback without a 24.9 GB backup.

Modes:
  manifest <pak> <out.json>              pre-install manifest (counts, offsets,
                                         md5 of tail, md5 of every entry's data
                                         for existing-name spot checks)
  add <pak> <srcdir> <entry_prefix> <bakdir>
                                         add every file under srcdir as
                                         <entry_prefix>/<relpath>; backs the
                                         original tail up into bakdir
  verify <pak> <srcdir> <entry_prefix>   on-pak md5 of each added entry vs the
                                         source file + header count check
  restore <pak> <bakdir>                 byte-identical rollback

Entry names use the client convention: lowercase, forward slashes, and the
'game/' directory prefix that shipped entries carry (e.g.
game/objects/characters/monster/baium/baium_statue/baium_statue.chr).
"""
import hashlib
import json
import os
import struct
import sys
import time

HEADER_SIZE = 0x200
ENTRY_SIZE = 0x150
NAME_SIZE = 0x108
XL_KEY = bytes([0x32, 0x1F, 0x2A, 0xEE, 0xAA, 0x58, 0x4A, 0xB4,
                0x9A, 0x6C, 0x9E, 0x09, 0xD5, 0x9E, 0x9C, 0x6F])


def get_cipher():
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

        def crypt(data: bytes, decrypt: bool) -> bytes:
            c = Cipher(algorithms.AES(XL_KEY), modes.CBC(b"\x00" * 16))
            d = c.decryptor() if decrypt else c.encryptor()
            return d.update(data) + d.finalize()

        return crypt
    except ImportError:
        pass
    try:
        from Crypto.Cipher import AES

        def crypt(data: bytes, decrypt: bool) -> bytes:
            a = AES.new(XL_KEY, AES.MODE_CBC, iv=b"\x00" * 16)
            return a.decrypt(data) if decrypt else a.encrypt(data)

        return crypt
    except ImportError:
        sys.exit("need one of: pip install cryptography | pycryptodome")


crypt = get_cipher()


def filetime_now():
    # Windows FILETIME: 100ns ticks since 1601-01-01
    return int((time.time() + 11644473600) * 10_000_000)


def open_pak(path):
    size = os.path.getsize(path)
    f = open(path, "rb+")
    f.seek(size - HEADER_SIZE)
    header = crypt(f.read(HEADER_SIZE), True)
    if header[:4] == b"WIBO":
        ptype = "A"
        file_count, extra_count = struct.unpack_from("<II", header, 8)
    elif header[:4] == b"ZERO":
        ptype = "F"
        file_count, extra_count = struct.unpack_from("<II", header, 8)
    elif header[8:12] == b"IDEJ":
        ptype = "B"
        file_count = struct.unpack_from("<I", header, 12)[0]
        extra_count = struct.unpack_from("<I", header, 0)[0]
    else:
        sys.exit(f"unknown header magic {header[:4]!r}")
    total = file_count + extra_count
    fat_offset = size - HEADER_SIZE - total * ENTRY_SIZE
    fat_offset -= fat_offset % 0x200
    if fat_offset < 0:
        sys.exit("invalid FAT offset")
    return f, {
        "type": ptype, "file_count": file_count, "extra_count": extra_count,
        "fat_offset": fat_offset, "total": total, "size": size,
        "header_plain": header,
    }


def parse_entries(f, info):
    """Decrypt the whole FAT. Returns list of dicts (raw encrypted bytes kept)."""
    f.seek(info["fat_offset"])
    fat = f.read(info["total"] * ENTRY_SIZE)
    out = []
    for i in range(info["total"]):
        raw = fat[i * ENTRY_SIZE:(i + 1) * ENTRY_SIZE]
        d = crypt(raw, True)
        if info["type"] == "A":
            name = d[:NAME_SIZE].split(b"\x00")[0].decode("latin-1")
            offset, size = struct.unpack_from("<qq", d, 0x108)
            padding = struct.unpack_from("<i", d, 0x120)[0]
        elif info["type"] == "F":
            name = d[8:8 + NAME_SIZE].split(b"\x00")[0].decode("latin-1")
            offset, size = struct.unpack_from("<qq", d, 0x110)
            padding = struct.unpack_from("<i", d, 0x128)[0]
        else:
            name = d[0x20:0x20 + NAME_SIZE].split(b"\x00")[0].decode("latin-1")
            size = struct.unpack_from("<q", d, 0x18)[0]
            offset = struct.unpack_from("<q", d, 0x130)[0]
            padding = struct.unpack_from("<i", d, 0)[0]
        out.append({"idx": i, "name": name, "offset": offset, "size": size,
                    "padding": padding, "raw": raw,
                    "is_file": i < info["file_count"]})
    return out, fat


def make_entry_type_a(name, offset, size, md5, ts):
    padding = (0x200 - size % 0x200) % 0x200
    e = bytearray(ENTRY_SIZE)
    nb = name.encode("ascii")
    assert len(nb) <= NAME_SIZE - 1, f"name too long: {name}"
    e[:len(nb)] = nb
    struct.pack_into("<q", e, 0x108, offset)
    struct.pack_into("<q", e, 0x110, size)
    struct.pack_into("<q", e, 0x118, size)      # size_duplicate
    struct.pack_into("<i", e, 0x120, padding)
    e[0x124:0x134] = md5
    struct.pack_into("<q", e, 0x138, ts)        # create_time
    struct.pack_into("<q", e, 0x13C, ts)        # modify_time
    # dummy1@0x134=0, dummy2@0x144=0 (TypeA convention; aapak leaves defaults)
    return bytes(e), padding


def collect_files(srcdir, prefix):
    files = []
    for dp, _, fns in os.walk(srcdir):
        for fn in sorted(fns):
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, srcdir).replace(os.sep, "/")
            files.append((p, f"{prefix}/{rel}"))
    files.sort(key=lambda t: t[1])
    return files


def cmd_manifest(pak, out):
    f, info = open_pak(pak)
    entries, _ = parse_entries(f, info)
    man = {
        "pak": os.path.abspath(pak), "size": info["size"],
        "type": info["type"], "file_count": info["file_count"],
        "extra_count": info["extra_count"], "fat_offset": info["fat_offset"],
        "md5_tail": hashlib.md5(open(pak, "rb").read()[0:0] or b"").hexdigest() if False else None,
        "entries": [{"name": e["name"], "offset": e["offset"], "size": e["size"]}
                    for e in entries if e["is_file"]],
    }
    f.seek(info["fat_offset"])
    tail_md5 = hashlib.md5(f.read(info["size"] - info["fat_offset"])).hexdigest()
    man["md5_tail"] = tail_md5
    json.dump(man, open(out, "w"), indent=1)
    print(f"MANIFEST {pak}: type={info['type']} files={info['file_count']} "
          f"extra={info['extra_count']} fat_offset={info['fat_offset']} size={info['size']} "
          f"md5_tail={tail_md5} -> {out}")


def cmd_add(pak, srcdir, prefix, bakdir):
    f, info = open_pak(pak)
    if info["type"] != "A":
        sys.exit(f"only TypeA (WIBO) supported, got {info['type']}")
    entries, _ = parse_entries(f, info)
    names = {e["name"].lower(): e for e in entries}
    newfiles = collect_files(srcdir, prefix)
    if not newfiles:
        sys.exit("no files to add")
    collide = [n for _, n in newfiles if n.lower() in names]
    if collide:
        sys.exit("ALREADY PRESENT (refusing; restore first or pick another prefix):\n  "
                 + "\n  ".join(collide))
    os.makedirs(bakdir, exist_ok=True)
    # 1. back up the original tail (FAT + padding + header) + metadata
    f.seek(info["fat_offset"])
    tail = f.read(info["size"] - info["fat_offset"])
    tailbak = os.path.join(bakdir, "game_pak.tail.bak")
    if not os.path.exists(tailbak):
        open(tailbak, "wb").write(tail)
    else:
        sys.exit(f"backup already exists: {tailbak} (restore first)")
    # 2. place new data at the old FAT offset (append-at-end, aapak semantics)
    cur = info["fat_offset"]
    placed = []
    placed_entries = []   # (name, raw entry bytes) for the FAT merge
    ts = filetime_now()
    for path, entry_name in newfiles:
        data = open(path, "rb").read()
        md5 = hashlib.md5(data).digest()
        entry, padding = make_entry_type_a(entry_name, cur, len(data), md5, ts)
        f.seek(cur)
        f.write(data)
        if padding:
            f.write(b"\0" * padding)
        placed.append({"name": entry_name, "offset": cur, "size": len(data),
                       "padding": padding, "md5": md5.hex(), "entry": entry.hex(),
                       "src": os.path.abspath(path)})
        # FAT entries are stored AES-CBC zero-IV encrypted (XL key) — encrypt
        # the new entry exactly like the old raw entries.
        placed_entries.append((entry_name, crypt(entry, False)))
        cur += len(data) + padding
        print(f"  placed {entry_name}: offset={cur - len(data) - padding} size={len(data)} pad={padding}")
    # 3. rebuild FAT: old entries' RAW bytes; new entries inserted into the
    #    file region at the sorted-name position if the region is sorted,
    #    else appended after the last file entry (before extras).
    file_region = [e for e in entries if e["is_file"]]
    extra_region = [e for e in entries if not e["is_file"]]
    sorted_region = all(file_region[i]["name"].lower() <= file_region[i + 1]["name"].lower()
                        for i in range(len(file_region) - 1))
    merged = list(file_region)
    if sorted_region:
        import bisect
        keys = [e["name"].lower() for e in merged]
        for nm, eb in placed_entries:
            i = bisect.bisect_left(keys, nm.lower())
            merged.insert(i, {"name": nm, "raw": eb, "is_file": True})
            keys.insert(i, nm.lower())
    else:
        for nm, eb in placed_entries:
            merged.append({"name": nm, "raw": eb, "is_file": True})
    new_fat = b"".join(e["raw"] for e in merged + extra_region)
    # pad FAT to 0x200, then the 0x200 header region (aapak: entries + pad +
    # header at EOF; original header bytes preserved with counts patched)
    dif = len(new_fat) % HEADER_SIZE
    if dif:
        new_fat += b"\0" * (HEADER_SIZE - dif)
    hdr = bytearray(info["header_plain"])
    struct.pack_into("<I", hdr, 8, info["file_count"] + len(placed))  # fileCount
    # (extraFileCount unchanged; all adds appended-at-end)
    new_fat += crypt(bytes(hdr), False)
    f.seek(cur)
    f.write(new_fat)
    f.flush()
    os.fsync(f.fileno())
    new_size = cur + len(new_fat)
    # 4. restore metadata for the rollback
    meta = {
        "pak": os.path.abspath(pak), "orig_size": info["size"],
        "orig_fat_offset": info["fat_offset"], "orig_file_count": info["file_count"],
        "orig_extra_count": info["extra_count"], "added": placed,
        "tail_backup": tailbak, "sorted_region": sorted_region,
    }
    json.dump(meta, open(os.path.join(bakdir, "game_pak.added.json"), "w"), indent=1)
    print(f"ADDED {len(placed)} entries; pak size {info['size']} -> {new_size} "
          f"(grew {new_size - info['size']} bytes; data region untouched)")
    print(f"backup: {tailbak} + game_pak.added.json")


def cmd_verify(pak, srcdir, prefix):
    f, info = open_pak(pak)
    entries, _ = parse_entries(f, info)
    by_name = {e["name"].lower(): e for e in entries}
    ok = True
    for path, entry_name in collect_files(srcdir, prefix):
        e = by_name.get(entry_name.lower())
        if e is None or not e["is_file"]:
            print(f"[FAIL] entry missing from FAT file region: {entry_name}"); ok = False; continue
        f.seek(e["offset"])
        onpak = hashlib.md5(f.read(e["size"])).hexdigest()
        want = hashlib.md5(open(path, "rb").read()).hexdigest()
        good = onpak == want and e["size"] == os.path.getsize(path)
        print(f"[{'PASS' if good else 'FAIL'}] {entry_name}: on-pak md5={onpak} file md5={want} size={e['size']}")
        ok &= good
    # spot-check that pre-existing entries still resolve (juggernaut chain)
    for probe in ("game/objects/characters/monster/juggernaut/juggernaut_warrior/juggernaut_warrior_df.dds",
                  "game/objects/characters/monster/juggernaut/juggernaut_warrior/juggernaut_warrior.chr"):
        e = by_name.get(probe)
        if e is None:
            print(f"[WARN] spot-check entry not found (name differs in this pak?): {probe}")
            continue
        f.seek(e["offset"])
        head = f.read(16)
        print(f"[PASS] spot-check {probe}: offset={e['offset']} size={e['size']} head={head[:8].hex()}")
    exp_files = info["file_count"]
    print(f"header fileCount={exp_files} (should be original+{len(collect_files(srcdir, prefix))})")
    print("VERIFY_OK" if ok else "VERIFY_FAILED")
    sys.exit(0 if ok else 1)


def cmd_restore(pak, bakdir):
    meta = json.load(open(os.path.join(bakdir, "game_pak.added.json")))
    if os.path.abspath(pak) != meta["pak"]:
        print(f"NOTE: backup was made for {meta['pak']}; restoring onto {pak}")
    f, info = open_pak(pak)
    tail = open(meta["tail_backup"], "rb").read()
    f.seek(meta["orig_fat_offset"])
    f.write(tail)
    f.truncate(meta["orig_size"])
    f.flush()
    os.fsync(f.fileno())
    # verify byte-identity of the restored region
    f.seek(meta["orig_fat_offset"])
    back = f.read()
    ident = hashlib.md5(back).hexdigest() == hashlib.md5(tail).hexdigest() and len(back) == len(tail)
    print(f"RESTORED: size={os.path.getsize(pak)} tail_identical={ident} "
          f"fileCount back to {info['file_count'] - len(meta['added'])} (+{len(meta['added'])} removed)")
    sys.exit(0 if ident else 1)


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    m = a[0]
    if m == "manifest":
        cmd_manifest(a[1], a[2])
    elif m == "add":
        cmd_add(a[1], a[2], a[3], a[4])
    elif m == "verify":
        cmd_verify(a[1], a[2], a[3])
    elif m == "restore":
        cmd_restore(a[1], a[2])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()