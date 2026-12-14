#!/usr/bin/env python3
"""bone_compat_report.py — PHASE 12C complete bone compatibility report.

Classifies every one of the 205 Baium (L2) bones against the 108-bone
ArcheAge juggernaut_warrior skeleton, cross-referenced with actual skin-weight
usage extracted from baium_npc_m00.gltf (which bones deform the statue).

Inputs (read-only):
  umodel_export/baium_npc_m00.gltf + .bin  (L2 skeleton + JOINTS_0/WEIGHTS_0)
  /tmp/aa_bones_sorted.txt                 (AA juggernaut bone names, from .chr strings)
  /tmp/baium_joint_usage.json              (joint node ids + used/unused sets)

Output: bone_compat_report.json + a human-readable .md table.
"""
import json, re, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
GLTF = os.path.join(ROOT, "data/umodel_export/baium_npc_m00.gltf")
GLTB = GLTF.replace(".gltf", ".bin")
AA_CHR = os.path.join(ROOT, "..", "lineage/baium/original/juggernaut_warrior.chr")

g = json.load(open(GLTF))
buf = open(GLTB, "rb").read()
nodes = g["nodes"]
joints = g["skins"][0]["joints"]
joint_name = {j: nodes[j].get("name", "") for j in joints}

# --- derive weighted-set directly from the GLB (reproducible, no /tmp state) ---
used_nodes = set()
for m in g["meshes"]:
    for p in m["primitives"]:
        aj = g["accessors"][p["attributes"]["JOINTS_0"]]
        aw = g["accessors"][p["attributes"]["WEIGHTS_0"]]
        oj = g["bufferViews"][aj["bufferView"]].get("byteOffset", 0) + aj.get("byteOffset", 0)
        ow = g["bufferViews"][aw["bufferView"]].get("byteOffset", 0) + aw.get("byteOffset", 0)
        for r in range(aj["count"]):
            jb = __import__("struct").unpack_from("<4H", buf, oj + r * 8)
            wb = __import__("struct").unpack_from("<4B", buf, ow + r * 4)
            for k in range(4):
                if wb[k] / 255.0 > 0.001:
                    used_nodes.add(jb[k])

# --- derive AA bone names from the .chr (ASCII bone-name strings) ---
import subprocess
_aa = subprocess.run(["strings", AA_CHR], capture_output=True, text=True).stdout.splitlines()
aa_bones = set()
for s in _aa:
    s = s.strip()
    if re.match(r"^(Bip01|bone_|item_|Bip01 )", s) and len(s) < 40:
        aa_bones.add(s)
aa_bones = {b for b in aa_bones if b}
aa_lower = {b.lower(): b for b in aa_bones}

# AA attachment/physics bone prefixes (must be ADDED, not present in L2)
AA_ATTACH = [b for b in aa_bones if b.startswith(("item_", "bone_")) or b in ("Bip01 Hit",)]

def classify(name, jn):
    """Return (primary_class, flags dict)."""
    flags = {
        "weighted": jn in used_nodes,
        "in_aa_exact": name in aa_bones,
        "in_aa_case": name.lower() in aa_lower and name not in aa_bones,
    }
    is_bonenN = bool(re.match(r"^Bone\d+$", name))
    is_bip = name.lower().startswith("bip01")
    # primary classification (most specific wins)
    if not flags["weighted"]:
        primary = "unused_by_dormant_statue"
    elif flags["in_aa_exact"]:
        primary = "exact_functional_match"
    elif flags["in_aa_case"]:
        primary = "case_only_match"
    elif is_bonenN:
        primary = "cosmetic_ornamental_weighted"   # BoneNN that still deforms
    elif is_bip:
        primary = "rename_required"                # biped bone AA lacks by this name
    else:
        primary = "l2_specific_weighted"
    return primary, flags

rows = []
counts = {}
for j in joints:
    name = joint_name[j]
    primary, flags = classify(name, j)
    counts[primary] = counts.get(primary, 0) + 1
    rows.append({
        "joint_node": j, "name": name, "class": primary,
        "weighted": flags["weighted"],
        "aa_exact": flags["in_aa_exact"], "aa_case": flags["in_aa_case"],
        "aa_canonical": aa_lower.get(name.lower()) if (flags["in_aa_exact"] or flags["in_aa_case"]) else None,
    })

# AA bones with NO L2 counterpart (attachment/physics -> must be added)
l2_lower = {joint_name[j].lower() for j in joints}
aa_only = sorted(b for b in aa_bones if b.lower() not in l2_lower)

report = {
    "summary": {
        "l2_bones": len(joints),
        "aa_bones": len(aa_bones),
        "weighted_l2_bones": sum(1 for r in rows if r["weighted"]),
        "unused_l2_bones": sum(1 for r in rows if not r["weighted"]),
        "class_counts": counts,
        "aa_only_bones_to_add": aa_only,
        "aa_only_count": len(aa_only),
    },
    "bones": rows,
}
json.dump(report, open(os.path.join(HERE, "bone_compat_report.json"), "w"), indent=1)

# markdown table
md = ["# PHASE 12C — Baium bone compatibility report\n"]
md.append(f"- L2 bones: **{len(joints)}**  |  AA juggernaut bones: **{len(aa_bones)}**")
md.append(f"- Weighted (deform the statue): **{report['summary']['weighted_l2_bones']}**  |  unused: **{report['summary']['unused_l2_bones']}**\n")
md.append("## Class counts\n")
for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
    md.append(f"- `{k}`: {v}")
md.append(f"\n## AA-only bones (no L2 counterpart) — must be ADDED for .cdf attachments/physics ({len(aa_only)})\n")
for b in aa_only:
    md.append(f"- `{b}`")
md.append("\n## Full classification (205 bones)\n")
md.append("| # | L2 bone | class | weighted | AA match |")
md.append("|---|---------|-------|----------|----------|")
for i, r in enumerate(rows):
    aa = r["aa_canonical"] or ("(exact)" if r["aa_exact"] else ("(case)" if r["aa_case"] else "—"))
    md.append(f"| {i} | {r['name']} | {r['class']} | {'Y' if r['weighted'] else '.'} | {aa} |")
open(os.path.join(HERE, "bone_compat_report.md"), "w").write("\n".join(md) + "\n")

print(json.dumps(report["summary"], indent=1))
print("WROTE bone_compat_report.json + .md")