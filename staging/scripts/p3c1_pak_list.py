#!/usr/bin/env python3
"""List game_pak FAT entries matching filters (read-only)."""
import sys
sys.path.insert(0, '/home/archeage/AAemu/lineage/baium')
from pak_inplace_patch import open_pak, find_entry, entry_fields, crypt, ENTRY_SIZE

PAK = '/home/archeage/AAemu/AAEmu-1.2-Rust/rust/crates/aaemu-game/app/ClientData/game_pak'
f, info = open_pak(PAK)
print(f'pak type={info["type"]} fileCount={info["file_count"]} extra={info["extra_count"]} size={info["size"]}')
f.seek(info['fat_offset'])
fat = f.read(info['total'] * ENTRY_SIZE)
filters = [a.lower() for a in sys.argv[1:]] or ['stonegolem']
hits = 0
for i in range(info['file_count']):
    d = crypt(fat[i * ENTRY_SIZE:(i + 1) * ENTRY_SIZE], True)
    name, offset, size, padding, _ = entry_fields(info['type'], d)
    ln = name.lower()
    if any(ft in ln for ft in filters):
        print(f'  {name}  ({size} B @ {offset})')
        hits += 1
print(f'matched {hits} entries')