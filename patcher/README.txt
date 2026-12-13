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

STEP 3 ISOLATION TEST (double-click):  BaiumStep3.cmd
  Run this AFTER the bisect shows EVERY variant crashes (that rules out
  PhysicalProxies and the .cal). It proves whether the crash is the baium
  asset CONTENT or the 8000013 registration: it points NPC 8000013's model at
  the KNOWN-GOOD juggernaut CDF. ONE variable, fully reversible:
    [1] Apply   actor_models 8000009.model_file -> juggernaut_warrior.cdf
    [2] Undo    point it back at baium_statue.cdf (rollback)
    [S] Status  show the current model_file + the npc->model->actor chain
  Close the client first. Needs the baium registration (run BaiumPatcher.cmd
  first if you pressed [R] Restore after a bisect test). Then restart the
  client and /spawn npc 8000013:
    RENDERS (a giant juggernaut) -> registration + pipeline are GOOD; the
                                   crash is 100% the baium asset content.
    STILL CRASHES                -> the 8000013 registration path is implicated.
  Backs up compact.sqlite3 -> compact.sqlite3.step3bak before any change.
  The exact SQL it runs (apply):
    UPDATE actor_models SET model_file='objects/characters/monster/juggernaut/juggernaut_warrior/juggernaut_warrior.cdf' WHERE id=8000009;
  rollback (undo):
    UPDATE actor_models SET model_file='objects/characters/monster/baium/baium_statue/baium_statue.cdf' WHERE id=8000009;

CRASH LOG (double-click):  BaiumCrashLog.cmd
  The game log is written on the play machine at runtime (it is NOT in the
  repo), so this finds it for you. AFTER reproducing a crash (spawn 8000013,
  let it crash), double-click this: it searches the client folder for the game
  log, picks the newest one holding a crash, and prints + saves the ~40 lines
  immediately before the last EXCEPTION block, plus the log's full path.
  Paste that back for diagnosis. Options:
    --list        only list the log files it found
    --log <path>  use a specific log file (skip the search)
    --lines N     context lines before the crash (default 40)

Requirements: Python 3 with `cryptography` or `pycryptodome` (the pak tool
needs AES). Same python you already used for migrate_baium_statue_db.py.

Do not delete: assets\ (the 8 files), state\ (rollback snapshots),
MANIFEST.txt, VERSION.
