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

BAIUM STONE (static dormant form, v1.5.x): registered automatically by the
  patcher's db step.  Baium is being split into two visual states: a DORMANT
  stone statue and a LIVE animated boss.  The live .chr crashes this client
  (205-bone L2 skeleton vs the ArcheAge biped convention), so the dormant
  stone ships FIRST as a static PrefabModel -- no skeleton, skinning, .cal or
  animation graph anywhere in its path.

  NPC 8000014 "BaiumStone" is a PrefabModel (the same path stock fences and
  lootboxes use), NOT an ActorModel:
    npcs 8000014 -> models 8000011 (sub_type PrefabModel)
      -> prefab_models / prefab_elements 8000011
         file_path = cgf://objects/characters/monster/baium/baium_statue/baium_stone.cgf
  register_baium_stone.py builds that chain (it clones npc 8000013 for Baium's
  scale/faction, then forces the stock inert AI -- ai_file_id 25 'dummy' +
  aggression 'f', the lootbox pattern -- so the stone never wanders; every id
  is NEW -- 8000012/8000013 and all juggernaut records are untouched).  The
  patcher runs it from inside migrate_baium_statue_db.py, so an ordinary
  BaiumPatcher.cmd registers it.
  Rollback: register_baium_stone.py --rollback (deletes just those 4 rows).
  v1.5.2 note: an earlier build cloned 8000013's boss AI ('roaming',
  aggressive) wholesale; in-game the stone paced back and forth at the 1.0 m/s
  fallback speed.  Existing installs: re-run BaiumPatcher.cmd (it self-updates)
  -- the server-side row was fixed in place on 2026-12-13; a fresh client DB
  now gets the inert AI at registration time.

  v1.5.3 CRASH FIX (static stone render): the first client test of 8000014
  crashed (0xC0000005, "attempt to read from address 0x07a37000" -- a
  page-aligned read past a buffer; the Game.log stayed silent, i.e. every
  asset WAS found and the client died mid-parse).  Root-cause candidate: the
  .cgf's MeshSubsets chunk was a hybrid no shipped file uses -- .chr-style
  Flags=2 + a 149-bone index array but WITHOUT the tail the juggernaut .chr
  carries, while every stock .cgf PrefabModel (bomb / housing_sign /
  ga_giantstone / towerrock) uses Flags=0 + records only.  The chunk is now
  rewritten to the stock .cgf layout: Flags=0, the same two 36-byte subset
  records (index ranges verified against the umodel sections), array dropped.
  Everything else in the .cgf is byte-identical; the converter re-parses it
  clean.  The previous .cgf is kept as variants\stone_f2_flags2\ for the next
  bisect step if the stock layout still crashes.

  v1.5.4 MANIFEST FIX: the v1.5.3 MANIFEST.txt was regenerated BEFORE the
  v1.5.3 README edit, so its README.txt md5 was stale.  The self-update
  verifies each download against the manifest and ABORTS the refresh at the
  first mismatch -- it stopped at README.txt (entry 6 of 45), leaving the old
  code + assets in place and the pak un-synced (a 15:27-style run shows
  "md5 mismatch after download: README.txt", "asset self-check: 8/8",
  "pak: ... UP-TO-DATE", and a 3 PASS / 1 FAIL result).  Manifest regenerated
  with all entries verified; re-run the patcher TWICE (first refreshes files,
  second applies them) and expect "10/10" + a pak sync line, not UP-TO-DATE.

  v1.5.5 AWAKENED LEAD (stage 2 started): (1) baium_statue.chr got the same
  MeshSubsets stock-layout fix the stone .cgf needed (Flags=0 + records, bone
  array dropped; 603,209 B, md5 2ecc9c1e53631e7b604602f903a246ef) -- the .chr
  carried the IDENTICAL hybrid chunk that crashed the .cgf, and regenerating
  baium_stone.cgf from the fixed .chr reproduces the shipped stone byte for
  byte (consistency proof; pre-fix .chr kept as
  baium_statue.chr.bak-meshsubsets-20261213; tool:
  tools/fix_chr_meshsubsets.py).  (2) NPC 8000013 renamed 'BaiumStatueTest'
  -> 'BaiumAwakened' (idempotent in the migration): 8000013 is the awakened
  boss, 8000014 is the stone.  TEST: re-run the patcher (twice), restart the
  client, /spawn npc 8000013 -- renders -> the .chr path works and the
  Dec-12 crash WAS the MeshSubsets defect (next: awakened materials + real
  Baium_anim animations); still crashes -> capture the Game.log (next
  suspects: the .cdf empty AttachmentList, then anim-graph/skeleton binding).

  v1.5.6 THE COLOURED TWIN (NPC 8000015 'BaiumAwakenedStatic'): the awakened
  L2 skin as a SECOND static PrefabModel -- same validated geometry as the
  stone, own material + own chain, nothing reused. Ground truth (umodel
  shader-props export, confirmed identical for antaras_m00): the L2 boss
  shaders reference Diffuse = baium_t00_sp / SpecularityMask = baium_t00_sp
  with AlphaTest=false and NormalMap=None -- the "_sp" textures ARE the skin
  (RGB = skin, alpha = specularity mask); there is NO separate baium_t00/t01
  diffuse texture in the client (the 1392 B entries are the SHADER objects).
  Assets (all uniquely named, same directory): baium_awakened_static.cgf
  (the stone .cgf with both MtlName chunks + SourceInfo rewritten to resolve
  baium_awakened_static.mtl; geometry byte-identical), .mtl (HumanSkin, 2
  SubMaterials: t00/t01 opaque _sp-RGB diffuses + the _sp-ALPHA grayscale
  specularity masks + flat normal), 5x .dds (1398232 B DXT5 1024x1024 9 mips).
  Registration: npcs 8000015 clones 8000014 (keeps scale 2.0 / faction 115 /
  inert AI) -> models 8000012 -> prefab 8000012 -> the new .cgf. Wired into
  migrate apply/rollback; tested on a DB copy (apply/rollback/re-apply).
  TEST: patcher (twice) -> restart client -> spawn 8000014 AND 8000015 side
  by side: grey petrified stone vs brown/bronze living skin, both motionless.
  Tools: make_baium_awakened_static_cgf.py, register_baium_awakened_static.py.

  baium_stone.cgf is the baium_statue.chr geometry with every 0xACDC* skeleton/
  skinning chunk and the BoneMap stream removed and the Mesh BoneMap pointer
  zeroed -- same silhouette, materials and textures, but static.  Its MtlName
  chunks reference "baium_statue", so it resolves baium_statue.mtl plus the
  baium_statue_df/sp/ddn.dds textures; baium_stone.mtl is a same-named copy
  kept as belt-and-braces in case the client keys materials off the .cgf name.

  TEST: run BaiumPatcher.cmd (self-updates, packs the stone assets, registers
  npc 8000014), then in game:  /spawn npc 8000014
    renders, no crash   -> the static path works; the crash is confined to the
                           .chr animation/skeleton chain (next: the boss).
    still crashes       -> the crash is in the shared geometry/materials.
    white / no textures -> material resolution (.mtl / .dds paths).

Requirements: Python 3 with `cryptography` or `pycryptodome` (the pak tool
needs AES). Same python you already used for migrate_baium_statue_db.py.

Do not delete: assets\ (the 17 files), state\ (rollback snapshots),
MANIFEST.txt, VERSION.

  v1.5.8 SHORT MATERIAL NAME (the invisible fix): v1.5.7 renamed the .cgf Node
  chunk but did it wrong -- ChunkNode_823 reads the node name as a FIXED 64-byte
  field (ReadFString(64)) with the node structure at payload offset 64, so the
  naive name+NUL+rest edit shifted the structure 9 bytes (garbage transform ->
  the NPC rendered INVISIBLE). Fixed: rewrite the name in place, NUL-pad the
  64-byte field, keep offset 64+ verbatim (structure + transform now verified
  byte-identical to the stone's; converter renders the .cgf clean). ALSO: the
  21-char 'baium_awakened_static' failed the client's material lookup (grey or
  invisible); every name that provably resolves is short ('baium_statue' 12,
  'ga_giantstone_01' 16) -> the whole material is renamed 'baium_awake' (11):
  baium_awake.cgf/.mtl + baium_awake_t00_df/_t01_df/_t00_spec/_t01_spec/
  _ddn.dds, MtlName + Node chunks = 'baium_awake', DB file_path repointed
  (idempotent fixup in register_baium_awakened_static.py). TEST: patcher (twice)
  -> restart client -> /spawn npc 8000015 (expect the brown/bronze skin now).

  v1.5.9 MANIFEST FIX (the v1.5.3 mistake, again): the v1.5.8 MANIFEST was
  regenerated BEFORE its final README edit, so its README.txt md5 was stale.
  The client self-update then failed "md5 mismatch after download: README.txt"
  on EVERY run, VERSION never left 1.5.4, and the v1.5.8 code (the
  awakened-static registration + the node-structure fix) never reached the
  client -- which is why a half-updated patcher showed the stone but not
  8000015, and an old v1.2.0 patcher showed neither. Manifest regenerated
  AFTER the edit this time; re-run the patcher (twice) and it self-updates
  cleanly.

  v1.5.10 (2026-12-13): docs/14 GATE A0 -- interactive dormant stone.
  New script register_baium_interactive_stone.py (hooked into
  migrate_baium_statue_db.py apply/rollback) registers NPC 8000016
  'BaiumDormantStone' -> models/prefab 8000013 -> baium_stone.cgf: an
  INDEPENDENT chain (own ids, nothing reused), inert ai 25 'dummy' /
  aggression 'f' -- the same rendering guarantee 8000014 already proved.
  NO asset changes (baium_stone.cgf already ships); DB-only. Server DB
  applied 2026-12-13 (copy-tested: apply x2 idempotent, rollback isolated).
  CLIENT TEST: patcher (twice) -> restart client -> /spawn npc 8000016
  (expect a grey, motionless stone exactly like 8000014). The interaction
  trigger (stone -> awakened boss swap) is gate A1 and later -- see
  docs/14-interactive-stone-awakening.md; not part of this version.

  v1.5.11 (2026-12-14): docs/14 GATES A1+A2 -- the awakening itself.
  Two new registration scripts (hooked into migrate apply/rollback):
  - register_baium_awakened_boss.py: NPC 8000017 'BaiumAwakenedBoss' --
    clone of 8000012's combat profile (LEVEL 60, ai 13, aggressive, scale
    2.0, faction 115) + its OWN PrefabModel chain (models/prefab 8000014 ->
    baium_awake.cgf, the confirmed-rendering awakened skin) + grade 8 (the
    docs/14 Q1 proposal for "3 stars epic"; one line to change).
  - register_baium_awaken_interaction.py: the "Awaken Baium" chain --
    skill 29025 (clone of instant interaction skill 25216; the client
    renders it as the stone's interaction option), the effect chain
    (skill_effects -> effects 'SpecialEffect' -> special_effects type 900,
    value1=8000016 stone, value2=8000017 boss), interaction set 113 +
    option 141, and npcs 8000016.npc_interaction_set_id = 113.
  ENGINE half (server binary, NOT the patcher): special effect 900
  `npc_transform_swap` (unit_actions.rs) -- resolves the stone (skill target
  / the caster's interaction object / nearest within 6 m), despawns it, and
  spawns the boss at the same transform (the engine has no runtime morph).
  Built + deployed on the server 2026-12-14.
  TEST: patcher (twice) -> restart client -> /spawn npc 8000017 proves the
  boss template standalone (gate A2: renders, HP bar, LEVEL 60); then walk
  to a spawned 8000016, interact, choose "Awaken Baium" -> the stone is
  replaced by the boss at the same spot (gate A1).

  v1.5.12 (2026-12-14): boss movement fix + test findings. Operator test of
  A1/A2: BOTH 8000016 and 8000017 spawn visible, no crash (renders CONFIRMED).
  Negative: the roaming boss (ai 13) moved "back and forth like a static
  image" (a static mesh translating with no rotation/animation). Fix:
  8000017 ai_file_id 13 -> 15 'hold_position' (stationary + alert/attack;
  stock hostile precedent npc 10011: ai 15, aggression t, param 0 defaults).
  register_baium_awakened_boss.py gained an update path migrating existing
  rows, so both DBs agree on re-run. Remaining cosmetic gaps are inherent to
  the static PrefabModel form (no limb animation; the converted model has no
  hair bone -- bonelodxml lists 'Head' only); the full-polish fix is gate B
  (animated .chr, the parked 8000013). The stone's missing interaction menu
  is under investigation (server side verified: it sends skill 29025; the
  client DB needs the v1.5.11+ rows -- run this patcher twice).

  v1.5.13 (2026-12-14): operator feedback round 2. (1) REVERTED 8000017 to
  ai 13 'roaming' ("i like the roaming revert to roaming") -- the v1.5.12
  hold_position experiment is rolled back; the register script's update path
  keeps both DBs in agreement. (2) The 8000016 stone STILL shows no
  interaction menu even with the v1.5.11+ client rows applied (the operator's
  patcher run proves the migration ran -- it changed 8000017's AI). Server
  side is verified correct (CSStartInteraction -> set 113 -> skill 29025,
  skill row identical in shape to the PROVEN beauty-salon skill 22780, reach
  window 5.0 m with the check on by default), so the watchdog now runs the
  game with targeted DEBUG (aaemu_game::systems::npcs::npc=debug) to capture
  the arrival/refuse evidence on the next stone click. (3) Next experiment
  (pending operator confirmation): give 8000017 animation by moving it to the
  ActorModel (.chr) path -- L2 animation sources located
  (lineage/l2-kamael/DefaultComponent/Animations/LineageMonsters*.ukx); the
  .cal currently runs the juggernaut shim; the brown .chr material rename is
  the proven fixed-64-byte Node-chunk technique.

  v1.5.14 (2026-12-14): ActorModel conversion for 8000016 + 8000017 (the
  operator's call: "change 8000016 and 17 to actormodel ... interactive to
  8000016 ... 8000017 roaming ... animation backporting later"; 8000013 stays
  parked/untouched). Why: the client only offers NPC interaction for
  ActorModels (142/142 stock interaction NPCs are ActorModels; the ONLY
  PrefabModel with a set in the whole DB is our own 8000016), and the server
  debug log proved the PrefabModel stone never receives a CSStartInteraction
  at all. PrefabModels also render as static objects (no HP bar / level --
  the operator's 8000017 observation); 8000012 (juggernaut ActorModel) is the
  "perfect" reference. register_baium_actormodel.py: NEW actor_models 8000010
  (clone of the working juggernaut profile 294: juggernaut_warrior.cdf +
  monster_full_body.xml anim graph + portrait + physics) and models 8000013 /
  8000014 rewired to ActorModel/8000010. The old prefab chains are ORPHANED,
  not deleted (rollback path + gate B reference). Unchanged: 8000016 (ai 25
  dormant, interaction set 113), 8000017 (ai 13 roaming, aggressive, grade 8,
  LEVEL 60), the skill 29025 chain, effect 900, every other NPC. The later
  animation backport (L2 Baium anims onto a working Baium .chr) will be a
  one-row repoint of actor_models 8000010. TEST: patcher (twice) -> restart
  client -> /spawn npc 8000016 -> the interaction menu must now appear
  ("Awaken Baium") -> choose it -> the stone is replaced by the roaming boss
  with a full target frame (HP bar, LEVEL 60).

  v1.5.15 (2026-12-14): NEW BAIUM ActorModels for 8000016 + 8000017 (the
  operator: "revert what you did in patch 1514 ... build actormodel new ...
  not replica"). v1.5.14 cloned the JUGGERNAUT actor_model (294), so 16/17
  rendered as juggernauts -- REVERTED (models back to PrefabModel, actor_models
  8000010 removed). The new build clones actor_models 8000009 (the EXISTING
  BAIUM actor_model -- baium_statue.cdf profile) into 8000011 (stone) + 8000012
  (boss) and repoints model_file at a NEW baium_statue_actor.cdf carrying a
  real AttachmentList (mainhand/offhand -> item_hand_r/item_hand_l -- bones the
  baium .chr has). That removes the empty-AttachmentList crash suspect WITHOUT
  touching 8000013's baium_statue.cdf; the .cdf auto-syncs to the client pak.
  KNOWN RISK: the baium .chr has only 57 bones (armor/prop + Bip01 + hands +
  eyes) while all 755 stock ActorModels use a full-body anim graph
  (monster_full_body.xml; 0 empty) -- 8000013 runs this same .chr + graph and
  crashes, so if the crash is the bone mismatch this build crashes too; the
  durable fix is the .chr skeleton rebuild / L2 animation backport (gate B,
  deferred). Copy-tested (apply x2 idempotent, rollback clean); server applied
  + join-verified. TEST: patcher (twice) -> restart -> /spawn npc 8000016 ->
  does it render as the BAIUM statue (not a juggernaut), does it crash, and
  does the "Awaken Baium" interaction menu now appear?

  v1.5.16 (2026-12-14): GATE B RECONSTRUCTION -- the baium .chr rebuilt on the
  AA skeleton. The v1.5.15 ActorModel (baium .chr, 205 L2 bones) CRASHED (like
  8000013): the full-body anim graph (monster_full_body.xml) + the .cal sim
  reference AA bones absent from the L2 skeleton, and bone_compat_report shows
  only a partial L2->AA map (68 AA-only bones) -- no clean per-bone remap.
  Reconstruction (tools/chr_writer_aa.py): keep the baium statue MESH (4309
  verts / 6676 tris / 2 materials) but give it the AA JUGGERNAUT SKELETON --
  the reference .chr's CompiledBones / CompiledPhysicalBones / PhysicalProxies
  chunks copied VERBATIM (112 AA bones, chr-space, exactly what the graph +
  .cal expect) -- and RIGID-BIND the skin (every vertex -> root Bip01, weight
  1.0). The graph + .cal now find every bone (no crash) and the statue renders
  rigid (correct for stone). New data/baium_statue_actor.chr (558,953 B;
  structurally verified: 21 chunks, all in-bounds), packaged with
  baium_statue_actor.cal (juggernaut-shim copy) + the .cdf repointed to it.
  8000013's baium_statue.chr/.cdf/.cal are UNTOUCHED. actor_models 8000011/
  8000012 already point at baium_statue_actor.cdf (v1.5.15) -- NO db change,
  NO server restart. TEST: patcher (twice, v1.5.16) -> restart -> /spawn npc
  8000016 -> does it render as the BAIUM statue without crashing + show
  "Awaken Baium"? CAVEAT: rigid bind = the boss slides when moving (no
  deformation) until the L2 animation backport adds proper skinning + anims.

  v1.5.17 (2026-12-14): 8000016/8000017 rebuilt on a STOCK ActorModel (the
  default). Operator, after v1.5.16 crashed: "DO NOT USE ANY JUGERNAUT
  actormodel ... delete 8000016 and 8000017 and start new ... DO NOT USE
  80012 or 80013 ... if there is a default use it." v1.5.15 (baium .chr, L2
  bones) AND v1.5.16 (the same statue mesh on the juggernaut skeleton) both
  crashed -- the crash survived both skeletons, so the suspect is the custom
  baium MESH/skinning, not the skeleton. So use a stock default:
  register_baium_actormodel.py now clones actor_models 312 (gargoyle_big -- a
  winged stone colossus, the closest vanilla model to Baium, used by 8 stock
  NPCs so it is PROVEN to render; NOT the juggernaut, NOT 80012/80013-derived)
  into 8000011 (stone) + 8000012 (boss) and rewires models 8000013/8000014 to
  ActorModel. NO new asset files (gargoyle_big is already in the client pak).
  Copy-tested (apply x2 idempotent, rollback clean); server applied + verified.
  This is a PLACEHOLDER look (a gargoyle, not the L2 Baium statue) -- the
  reliable default: it renders + gives interaction + the full unit frame.
  Restoring the true Baium look = fix the custom .chr mesh/skinning (gate-B
  follow-up) then repoint actor_models 8000011/8000012 (one row). Other proven
  stock stone-boss defaults if preferred: stonegolem (46), irongolem (146),
  gargoyle (325). TEST: patcher (twice, v1.5.17) -> restart -> /spawn npc
  8000016 -> should render (a gargoyle), NOT crash, + show "Awaken Baium".

  v1.5.18 (2026-12-14): GATE B2 PHASE 1 -- crash-isolation test NPC 8000018.
  v1.5.15/16/17 ALL crashed 8000016 -- including v1.5.17's STOCK proven model
  (gargoyle_big, 8 live NPCs). So the crash is NOT the mesh; it is 8000016's
  custom setup (cloned actor_model, ai 25 dummy on an ActorModel, interaction
  set 113, scale 2.0, rewired models row). register_baium_crash_test.py adds
  ONE brand-new NPC (8000018 'StonegolemTest') = a verbatim clone of the stock
  Stonegolem NPC 2257 (model 162 -> ActorModel/46 -> stonegolem.chr, ai 13,
  aggr t, scale 1.0, faction 115, kind 14, grade 1, NO interaction set) --
  differing only in id + name. ZERO custom elements: no juggernaut, no baium
  .chr, no custom CDF, no custom animation, stock AI + stock scale. If 8000018
  renders: the stock ActorModel instantiates through a new NPC, so the crash
  lives in 8000016's setup (then add the suspects back one at a time). If it
  crashes: the registration path / client itself, isolated before any baium
  asset exists. Copy-tested (apply x2, clean rollback); server applied;
  8000012-8000017 untouched. TEST: patcher (twice) -> restart -> /spawn npc
  8000018.
