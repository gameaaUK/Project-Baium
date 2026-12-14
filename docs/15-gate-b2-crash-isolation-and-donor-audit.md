# 15 — GATE B2: Phase 1 (crash isolation) + Phase 2 (Stonegolem donor audit)

Status: Phase 1 test NPC deployed (server + patcher v1.5.18), in-client test
pending. Phase 2 audit complete — Stonegolem (actor_model 46) CONFIRMED suitable
as the donor; operator approval stands ("do not choose another donor unless
evidence indicates Stonegolem is unsuitable" — no such evidence found).

Guiding evidence: v1.5.15/16/17 all crashed 8000016 — including v1.5.17, which
used a STOCK proven model (gargoyle_big, 8 live NPCs). A stock model crashing
means the fault is 8000016's custom setup, not the mesh. Phase 1 removes every
custom variable at once; Phase 2 pins the donor.

## Phase 1 — crash-isolation test NPC 8000018

`register_baium_crash_test.py` adds ONE brand-new NPC, a verbatim clone of the
stock Stonegolem NPC 2257 ("오래된 돌 골렘", Ancient Stone Golem — renders for
players today), differing ONLY in id + name:

  npcs 8000018 'StonegolemTest'
    model_id      162   (EXISTING stock 'stonegolem' models row -> ActorModel/46)
    actor_model   46    (stock Stonegolem, used DIRECTLY — no clone, no custom CDF)
    ai_file_id    13    (stock)        aggression t (stock)
    scale         1.0   (stock)        faction 115, npc_kind 14, grade 1 (stock)
    interaction   NONE  (2257 has none)

Zero custom elements: no Juggernaut, no baium .chr, no custom CDF, no custom
animation, no interaction set, stock AI + stock scale. Untouched: 8000012-
8000017, model 162, actor_model 46, every stock record. Copy-tested (apply x2
idempotent, clean rollback); server applied; hooked into migrate apply+rollback.

TEST: BaiumPatcher.cmd twice (v1.5.18) -> restart client -> /spawn npc 8000018.

Decision tree:
- 8000018 RENDERS  -> the stock ActorModel instantiates fine through a newly
  registered NPC, so the crash lives in 8000016's custom setup. Then re-add the
  suspects ONE at a time (ai 25 dummy, interaction set 113, scale 2.0, cloned
  actor_model, rewired models row) to find the exact culprit before the Baium
  build.
- 8000018 CRASHES  -> the fault is in the registration path / client itself
  (not 8000016's specifics), isolated here before any baium asset exists. Then
  audit the new-NPC registration + client-side model resolution.

## Phase 2 — Stonegolem donor audit (actor_model 46)

### Database records
- actor_models 46: model_file = objects/characters/monster/stonegolem/stonegolem.chr
  (DIRECT .chr — no .cdf), animation_graph = monster_full_body.xml, upperbody_graph
  = monster_upper_body.xml, radius/height 1.5/1.5, turn_speed 360, ground_targetable t,
  portrait ui/portrait/stonegolem.dds, collider mat_player_collider, full physics/IK block.
- models 162 'stonegolem' -> ActorModel/46 (the stock chain; .chr-direct).
- game_stances: 9 rows for actor_model_id 46 — stance 1 combat, 2 relaxed, 3 swim,
  4 coswim, 5 combat, 6 stealth, 7 crouch, 8 prone, 9 fly (the standard full set;
  identical shape to fleshgolem/irongolem/ogre_warrior/juggernaut — no gap).
- 12 live stock NPCs use this model (stable, proven to render).

### .chr structure (stonegolem.chr)
- FileVersion 0x745, same chunk scheme as the juggernaut reference.
- 94 bones — a COMPLETE standard Bip01 humanoid:
    0 Bip01 (root) | 1 Pelvis | 2 camera | 15 Hit
    spine: 3 Spine -> 6 Spine1 -> 7 Spine2 | 9 Neck | 10 Head
    L leg: 4 L Thigh -> 84 L Calf -> 85 L Foot -> 86 L Toe0 -> 87 L Heel -> 88 L Toe0Nub
    R leg: 5 R Thigh -> 89 R Calf -> 90 R Foot -> 91 R Toe0 -> 92 R Heel -> 93 R Toe0Nub
    L arm: 11 L Clavicle -> 18 L UpperArm -> 19 L Forearm -> 20 L Hand -> 22-25 L Finger0-3 (+26-29 secondary)
    R arm: 12 R Clavicle -> 51 R UpperArm -> 52 R Forearm -> 53 R Hand -> 55-58 R Finger0-3 (+59-62 secondary)
    hand item bones: 50 item_hand_l, 83 item_hand_r
    golem prop bones (NOT needed for Baium — drop on retarget): 8 B_gear, 13/14/16/17
      B_EChainR/L_01/02, 21 Prop2, 54 Prop3, 30-49 B_ChainL01-20, 63-82 B_ChainR01-20
- PhysicalProxies chunk (0xACDC0003): 622 B (minimal).

### .cal / .dbh / animations
- stonegolem.cal: `#filepath = animations\monster\stonegolem`;
  $TracksDBH = stonegolem.dbh (165,804 B); $AnimEventDatabase + $SoundEventDatabase
  (event_database.animevents / sound_event_database.animevents);
  $Include global_monster.cal + global_monster_weapon.cal.
- 54 .caf animations — FULL combat + locomotion set: fist / onehand / twohand /
  staff / bow attacks, spell cast + launch, leap attack, combat idle, knockback,
  parry, death, swim attack, normal walk/run (with _ub upper-body variants).
- Animation graph: monster_full_body.xml (+ monster_upper_body.xml) — the standard
  monster graph (the same proven graph the juggernaut reference and every golem use;
  NOT the "_big" variant gargoyle_big ran).

### Materials
- stonegolem.mtl: ONE material "stonegolem" (Shader=Illum, GenMask 41000094,
  SpecularLevel 18); textures stonegolem_df.dds (diffuse), stonegolem_sp.dds
  (specular), stonegolem_ddn.dds (normal), + environment cubemap.

### Asset chain (the exact compatibility-relevant path)
  actor_models 46 --model_file--> stonegolem.chr (skeleton + render mesh + PhysicalProxies)
  stonegolem.chr --name convention--> stonegolem.cal --TracksDBH--> stonegolem.dbh --> .caf set
  stonegolem.chr --materials--> stonegolem.mtl --> _df/_sp/_ddn .dds
  NO .cdf (the .chr-direct chain), NO .chrparams (does not exist anywhere in
  ArcheAge 1.2 — 0 files in the 218k-entry pak; it is a CryEngine V concept whose
  role here is covered by .cal/.dbh + the PhysicalProxies chunk + .bonelodxml).

## Comparison with the other working candidates

  donor           id  bones  .caf  r/h  live NPCs  anim graph            chain
  stonegolem      46   94     54   1.5   12         monster_full_body     .chr-direct
  fleshgolem      72   78     65   2.0   19         monster_full_body     .chr-direct
  irongolem      146   48     54   1.8   21         monster_full_body     .chr-direct
  ogre_warrior    99  128     54   0.8   14         monster_full_body     .cdf
  (gargoyle      325    --    55   2.0    8         monster_full_body     .chr-direct, winged)
  (juggernaut ref 294 112     --   0.7    --        monster_full_body     .cdf)

- fleshgolem: MORE animations (65), LARGER (2.0), MORE stable (19 NPCs) — the
  strongest alternative, but stonegolem is not unsuitable (see below).
- irongolem: most stable (21 NPCs) but the thinnest skeleton (48 bones).
- ogre_warrior: the most complete skeleton (128 bones) but the smallest (r/h 0.8)
  and a .cdf chain.
- gargoyle: the only winged donor (relevant ONLY if Baium's wings must animate on
  real wing bones).

## Conclusion — donor CONFIRMED: Stonegolem (46)

Stonegolem meets every Phase 2 requirement: a large humanoid with two arms, two
legs, spine (3 segments), neck, head, hand bones (+ fingers), foot bones (+ toes/
heels), a full working attack set AND locomotion (54 .caf), the standard
monster_full_body animation graph, a complete 9-stance set, and a stable proven
configuration (12 live NPCs). Its skeleton is the cleanest standard biped to
drape the Baium mesh onto — the golem chain/gear prop bones are simply dropped on
retarget. Fleshgolem is a close second (more anims, larger, more stable) but the
differences are marginal for the donor's role, and no evidence makes Stonegolem
unsuitable — so per the operator's approval the donor stays Stonegolem.

NEXT (gated on the Phase 1 in-client test): Phase 3 — clean character namespace
(new baium .chr on the Stonegolem skeleton, preserving the stock skeleton/.cal/
PhysicalProxies structure, separate attachments + materials, NOT a juggernaut
copy); Phase 4 — Baium mesh retarget (Blender armature matched to the Stonegolem
skeleton, proper skin-weight transfer, coloured awakened material, no rigid bind);
Phase 5 — offline validation; Phase 6 — single-NPC in-game test, then the second
NPC + awakening interaction.
