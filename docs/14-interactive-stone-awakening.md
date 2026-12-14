# 14 — NPC 8000016: interactive stone → awakened boss (design + gate A0)

Status: **gates A0 CONFIRMED + A1/A2 BUILT + v1.5.14 ActorModel conversion** —
A0: NPC 8000016 'BaiumDormantStone' confirmed rendering in-client ("8000016
spawns correctly"). A1: the "Awaken Baium" interaction chain is registered
(skill 29025 + effect chain type 900 + set 113 + option 141 wired to the
stone) and the ENGINE half exists — special effect 900 `npc_transform_swap`
in the server binary (unit_actions.rs): despawn the stone, spawn the boss at
its transform (no runtime morph exists). A2: NPC 8000017 'BaiumAwakenedBoss'
registered (8000012's combat profile, grade 8, LEVEL 60, ai 13 roaming per
the operator). **v1.5.14 (operator decision)**: 8000016 + 8000017 converted
from PrefabModel to ActorModel (new actor_models 8000010 = clone of the
working juggernaut profile 294) because the client only gives interaction
affordance + the full unit frame (HP bar/level/grade) to ActorModels —
evidence: 142/142 stock interaction NPCs are ActorModels and the server debug
log shows the PrefabModel stone never receives a CSStartInteraction. 8000013
stays parked/untouched; the L2 animation backport later repoints actor_models
8000010. Client test of the converted pair pending.

## 1. Goal (operator's words, 2026-12-13)

> "next we do a new npc 8000016 and work on stone to awake with some form of
> interaction with stone npc, perhaps something like the fruit trees wheel
> interactive but the fruit trees gives you fruit in inventory in baium case it
> goes to awaken state and hp bar lvl60 3 stars epic boss."

Reading: a NEW NPC (8000016) that starts as the dormant stone; the player
interacts with it (the fruit-tree pattern: interact → something happens);
instead of receiving an item it **goes to the awakened state** and becomes a
**level-60 boss with an HP bar, "3 stars", epic tier**.

## 2. Evidence base (what was actually inspected, 2026-12-13)

Engine (AAEmu-1.2-Rust/rust, `crates/aaemu-game/src`):

- **Interaction system**: `npcs.npc_interaction_set_id` (npc/data.rs:195) →
  `npc_interaction_sets` (named) → `npc_interactions` (set → `skill_id`).
  data.rs:560: "Ordered skills for each `npc_interactions` interaction set —
  what the client's talk offers". Shipped NPCs already use it (e.g. 10529 set
  63, 10641 set 61); shipped skills are merchant-style ("취급 물품 확인" =
  check goods, skill 25216+).
- **Interaction packets**: `CSStartInteractionPacket` (opcode 0x068) carries an
  `interaction_option` derived from template flags — banker/ability_changer/
  auctioneer/priest/repairman/merchant/stabler/expedition/battlefield/
  blacksmith, else 0 (npc/packets.rs:262-290 `interaction_option()`).
  `CSInteractNPCPacket` sets `Unit.CurrentInteractionObject` (economy/renew.rs:158,
  economy/store.rs:261 — the store hook reads it as fallback).
  `ai_command_sets.can_interact` gates whether the client shows the interaction
  marker at all (ai/interaction.rs, WP-5b).
- **No runtime model swap / morph exists in the engine** (grep for
  morph/change_model/set_model/look-change → nothing usable; `look_converter`
  is a housing-residency flag, npcs/residency.rs:90). The Phase-0 note on
  8000012 says it outright: "swap look via `UPDATE npcs SET model_id=...`
  **then restart**" — DB-level only. ⇒ A stone→awakened *transformation of one
  entity* has no proven primitive; **despawn stone + spawn boss at the same
  transform** uses only proven capabilities (server-side spawn works — that is
  how every test so far ran).
- **HP**: the `npcs` table has no HP column ⇒ max HP is derived engine-side
  from LEVEL/grade/kind. "HP bar lvl60" therefore needs only `LEVEL=60` on the
  boss template; the target-frame HP bar comes free.
- **Boss template that already exists**: 8000012 'Baium' — LEVEL 60,
  `ai_file_id 13`, `aggression t`, `scale 2.0`, faction 115, `npc_grade_id 5`,
  base_skill_id 2. This is the combat-profile clone source.
- **Grades**: `npc_grade_id` values in use are 1–8; the top tier (8) is held by
  e.g. the Red Dragon (level 50). No NPC in this client's data uses 9+.
  `item_grades` (the ITEM ladder: 저급→일반→고급→희귀→고대→영웅→유일→유물→경이→
  서사(epic, order 9)→전설(legendary)→신화(mythic)) is a separate table —
  "epic" as a *name* maps to 서사/order 9 there, but that ladder is not proven
  for NPC display. ⇒ "3 stars epic" is the one genuinely open mapping (Q1).
- **Assets**: the proven static geometry + both skins already exist and are
  confirmed rendering: `baium_stone.cgf` (grey) and `baium_awake.cgf`
  (brown/bronze), both PrefabModel, both in the patcher (v1.5.9) and now also
  in the Live-Client repo (patch_4). No new art is required for gates A0–A3.

## 3. Proposed design

### 3.1 The stone — NPC 8000016 'BaiumDormantStone'

Independent registration chain (same pattern as 8000014, own records, nothing
reused or overwritten):

```
npcs 8000016 'BaiumDormantStone'
  └─ models 8000013 (sub_type 'PrefabModel')
       └─ prefab_models 8000013 ─ prefab_elements 8000013
            file_path cgf://objects/characters/monster/baium/baium_statue/baium_stone.cgf
  ai_file_id 25 (dummy), aggression 'f', scale 1.0  — inert, like 8000014
```

Renders with the exact guarantee already proven by 8000014 (no actor_models,
no animation graph, stock MeshSubsets layout).

### 3.2 The trigger — interaction

Primary: a new `npc_interaction_sets` row (e.g. 'Baium Awakening') + an
`npc_interactions` row pointing at a custom skill ('Awaken Baium'), assigned
via `npcs 8000016.npc_interaction_set_id`. The client's talk/interaction UI
(the "wheel" the operator described) presents the option from that set.

**Implementation step 1 (must be done first, evidence before assumptions):**
trace what the server does today when a player picks a talk option / clicks
interact on a plain NPC (dispatch of 0x068 / `CSInteractNPC`). The economy
hooks show the server reads `CurrentInteractionObject`; if a generic
"interaction skill executes" path exists, the awaken skill rides it; if not,
add a minimal handler keyed on the interaction set (or on npc id 8000016) that
fires the awakening. Do not guess which — read the dispatch first.

### 3.3 The awakening — entity replacement (no morph primitive exists)

On trigger, server-side, atomically:

1. despawn the 8000016 entity at transform T;
2. spawn **NPC 8000017 'BaiumAwakenedBoss'** at the same transform T:

```
npcs 8000017 'BaiumAwakenedBoss'   (clone of 8000012's combat profile)
  LEVEL 60, ai_file_id 15 'hold_position' (v1.5.12 — was 13 'roaming', which
  made the static mesh slide "back and forth like a still image"; stock
  hostile stationary precedent: npc 10011), aggression 't', scale 2.0,
  faction 115, base_skill_id 2, npc_grade_id 8 (Q1 proposal)
  └─ models 8000014 (sub_type 'PrefabModel')
       └─ prefab_models/prefab_elements 8000014
            file_path cgf://.../baium_statue/baium_awake.cgf   (proven asset)
```

Visually this reads as a transformation (stone gone, coloured boss standing
there). Optional later garnish (NOT in the gates): crumble FX / sound /
shake at the swap point.

Alternative (only if Q3 says no): investigate an in-place appearance update
for the existing entity (would need a client-proven packet; none found yet —
this is research, not a promise).

### 3.4 What "3 stars" maps to — open (Q1)

Proposal: `npc_grade_id 8` (highest tier attested in this client's data).
If the operator's "3 stars" is a specific client display (target frame,
summon UI, custom HUD), tell us where it is seen and we set the grade (or the
field behind it) accordingly — it is a one-line change either way. Note:
grade 9 (서사/"epic" on the item ladder) exists in data but no NPC ships with
it; using it is untested for display.

## 4. Build gates (one variable per test, per the standing rules)

- **A0** — register 8000016 (stone chain only); `/spawn npc 8000016` → grey
  stone renders, motionless, no crash. (Proven by analogy with 8000014; still
  verify — the interaction-set assignment must not disturb rendering.)
- **A1** — wire the trigger; interact with the stone → server log shows the
  awaken event firing (no world change yet, or with it — operator's choice;
  recommended: log-only first).
- **A2** — full swap: stone despawns, boss appears at T; target it → HP bar,
  name, LEVEL 60, grade display. No crash, no missing-asset errors.
- **A3** — combat loop with the STATIC boss model: aggro → attacks land →
  damage → death. **Key risk to verify here**: a PrefabModel has no animation
  graph, so attack animations are absent — confirm the client degrades
  gracefully (damage numbers/HP work, no error spam/crash). If it does not,
  the boss form needs the animated `.chr` (gate B) before A3 can pass.
- **B (parked)** — animated awakened form: fix 8000013's `.chr` (deeper fault:
  .cdf/anim/skeleton layer) and repoint 8000017's model chain at it. Only
  after A3 is confirmed.

## 5. Database changes (when built) + rollback

- Additive only: `npcs` 8000016 + 8000017, `models` 8000013 + 8000014,
  `prefab_models`/`prefab_elements` 8000013 + 8000014, one
  `npc_interaction_sets` row, one `npc_interactions` row (+ possibly one
  `skills` row for 'Awaken Baium'). No UPDATE of any existing row except
  `npcs 8000016.npc_interaction_set_id` (its own new row).
- Shipped as `register_baium_awakened_boss.py` (apply/rollback, idempotent,
  cloned-row audit like the existing register scripts) + hooked into
  `migrate_baium_statue_db.py`.
- Rollback: `--rollback` removes exactly the added rows (max-id guarded);
  pre-change `compact.sqlite3` backup kept (established pattern).

## 6. Open questions for the operator

1. **"3 stars"**: where is that seen in your client (target frame? summon
   menu? a HUD mod?), and should the boss be grade 8 (highest attested) or
   something else? Proposal: grade 8 until you confirm otherwise.
2. **Where does the stone live?** GM-spawn for testing (as now), or a static
   world spawn (`main_world/npc_spawns.json`) at a chosen coordinate — and if
   static, which map position? (8000013's commented-out entry sits at
   X 9615 Y 10358.)
3. **Two templates** (stone 8000016 + boss 8000017, entity replacement) —
   acceptable? It is the only morph-free design the engine provably supports
   today. (In-place morph = research item, no promise.)
4. **Boss disposition**: aggressive on sight once awakened (proposal: yes —
   that is the point of the awakening), and does it need a loot table /
   exp on death (proposal: start with none, add after A3 passes)?

## 7. Not started yet (stop rule)

No rows applied, no patcher version bumped, no gate started. This document is
the plan of record; A0 begins on operator approval (and answers to Q1–Q4
where noted).
