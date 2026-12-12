BAIUM AUTO-PATCHER — how to use
===============================

DOUBLE-CLICK:  BaiumPatcher.cmd

That's it. One run does everything, idempotently:
  1. self-updates its own files from the public repo (skip: add --offline)
  2. verifies the 8 bundled client assets (md5)
  3. syncs them into <client>\game_pak (handles pristine, old 6-file, and
     any previous patcher state — no manual restore needed)
  4. applies the DB migration to <client>\game\db\compact.sqlite3
     (bootstraps npc 8000012 from shipped 1310 if absent; adds 8000013)
  5. prints a PASS/FAIL report and logs to patch_log.txt

Then RESTART THE CLIENT and test in-game:
  /spawn npc 8000012   (control — should render the juggernaut)
  /spawn npc 8000013   (the statue test)

Client directory: auto-detected from
  D:\SSH Archeage\AA1.2_client\ArcheAge_1.2
otherwise you are prompted once and the answer is saved to client_path.txt
(next to this file). You can also edit client_path.txt by hand or set the
BAUM_CLIENT environment variable.

Other modes (run from a console):
  BaiumPatcher.cmd --status      show pak entries + db rows, change nothing
  BaiumPatcher.cmd --rollback    undo the last pak change (state\ snapshot)
  BaiumPatcher.cmd --offline     skip the self-update check

RESTORE (double-click):  BaiumRestore.cmd
  Full undo in one click: rolls game_pak back to the pre-patch snapshot AND
  removes the 4 DB rows it added (npcs 8000012/8000013, models 8000010,
  actor_models 8000009). After it, neither Baium NPC appears in-game;
  re-run BaiumPatcher.cmd to re-apply. Idempotent (safe to run twice).
  Console equivalent: patcher.py --full-restore (pak-only: --rollback).

BISECT THE 8000013 CRASH (double-click):  BaiumBisect.cmd
  Menu-driven tester for the client crash when NPC 8000013 renders. Each
  option installs ONE variant, you test in-game (/spawn npc 8000013), then
  press [R] to restore before the next test. Change one variable per test:
    [1] FULL    8 files, PhysicalProxies + .cal        (expected: crash)
    [2] no_pp   .chr WITHOUT PhysicalProxies, +.cal    (isolates the PP chunk)
    [3] no_cal  .cal/.bonelodxml removed, PP kept      (isolates the .cal)
    [4] legacy6 ball-era 6-file package                (expected: yellow ball)
  It is the same patcher.py underneath; the variants\ dirs hold the per-test
  asset sets. Reading the result:
    no_pp renders/yellow-balls  -> PhysicalProxies is the culprit
    no_pp still crashes         -> run no_cal next
    no_cal renders/yellow-balls -> .cal/.bonelodxml (juggernaut anim DB) is it
    no_cal still crashes        -> deeper .chr (skeleton/skinning/mesh)

Requirements: Python 3 with `cryptography` or `pycryptodome` (the pak tool
needs AES). Same python you already used for migrate_baium_statue_db.py.

Do not delete: assets\ (the 8 files), state\ (rollback snapshots),
MANIFEST.txt, VERSION.
