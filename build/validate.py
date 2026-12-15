"""Validate the assembled skeleton in Blender.

Checks object counts, bounds, height, ground contact, mirrored left/right
bounding boxes, empty meshes, stray non-delivery objects and the major
joint alignments. Writes out/validation.json.

Run:
  blender --background out/GraysSkeleton.blend --python build/validate.py -- --out out/validation.json
"""
import os
import sys
import json
import math
import argparse
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import scale as S


def bbox(objs):
    mn = [1e9, 1e9, 1e9]
    mx = [-1e9, -1e9, -1e9]
    for o in objs:
        for v in o.data.vertices:
            p = o.matrix_world @ v.co
            for i in range(3):
                mn[i] = min(mn[i], p[i])
                mx[i] = max(mx[i], p[i])
    return mn, mx


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/validation.json")
    args = ap.parse_args(argv)

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    object_names = {o.name for o in meshes}
    by_region = {}
    for o in meshes:
        reg = o.users_collection[0].name if o.users_collection else "?"
        by_region.setdefault(reg, []).append(o)

    failures = []
    warnings = []
    gmin, gmax = bbox(meshes) if meshes else ([0, 0, 0], [0, 0, 0])
    height = gmax[2] - gmin[2]

    expected_regions = ["Skull", "VertebralColumn", "Thorax", "UpperLimb.R",
                        "UpperLimb.L", "Pelvis", "LowerLimb.R", "LowerLimb.L"]
    counts = {r: len(by_region.get(r, [])) for r in expected_regions}
    for r in expected_regions:
        if counts[r] == 0:
            failures.append("empty region: " + r)
    stray = [o.name for o in meshes if o.name.startswith(("REF_", "CAL_", "BLOCK_"))]
    if stray:
        failures.append("non-delivery objects in final blend: %s" % stray[:8])
    if abs(height - S.HEIGHT) > 0.02:
        failures.append("height %.4f differs from 1.70 m by more than 0.02 m" % height)
    if gmin[2] < -0.01 or gmin[2] > 0.02:
        failures.append("ground contact min z %.4f outside [-0.01, 0.02]" % gmin[2])

    # empty / NaN meshes
    empties = []
    nan_objs = []
    zero_area = 0
    for o in meshes:
        me = o.data
        if len(me.vertices) == 0 or len(me.polygons) == 0:
            empties.append(o.name)
        bad = False
        for v in me.vertices:
            if any(math.isnan(c) or math.isinf(c) for c in v.co):
                bad = True
                break
        if bad:
            nan_objs.append(o.name)
        zero_area += sum(1 for p in me.polygons if p.area < 1e-12)
    if empties:
        failures.append("empty meshes: %s" % empties)
    if nan_objs:
        failures.append("NaN vertices: %s" % nan_objs)
    if zero_area > 200:
        warnings.append("degenerate faces: %d" % zero_area)

    # symmetry of right/left paired objects
    pairs = []
    asym = []
    for name in sorted(object_names):
        if name.endswith(".R"):
            other = name[:-2] + ".L"
            if other in object_names:
                a = bpy.data.objects[name]
                b = bpy.data.objects[other]
                amn, amx = bbox([a])
                bmn, bmx = bbox([b])
                d = max(abs(amn[0] + bmx[0]), abs(amx[0] + bmn[0]),
                        abs(amn[1] - bmn[1]), abs(amx[1] - bmx[1]),
                        abs(amn[2] - bmn[2]), abs(amx[2] - bmx[2]))
                pairs.append(name[:-2])
                if d > 0.004:
                    asym.append((name[:-2], round(d, 4)))
    if asym:
        failures.append("mirror bbox mismatch > 4 mm: %s" % asym[:10])
    for name in sorted(object_names):
        if name.endswith(".R") and (name[:-2] + ".L") not in object_names:
            warnings.append("unpaired right object: " + name)
        if name.endswith(".L") and (name[:-2] + ".R") not in object_names:
            warnings.append("unpaired left object: " + name)

    # joint alignment checks
    def center(name):
        o = bpy.data.objects.get(name)
        if o is None:
            return None
        mn, mx = bbox([o])
        return Vector(((mn[0] + mx[0]) * 0.5, (mn[1] + mx[1]) * 0.5, (mn[2] + mx[2]) * 0.5))

    joint_report = {}
    # skull vertex height
    skull = by_region.get("Skull", [])
    if skull:
        smn, smx = bbox(skull)
        joint_report["skull_bounds"] = {"min": [round(x, 4) for x in smn], "max": [round(x, 4) for x in smx],
                                        "height": round(smx[2] - smn[2], 4), "width": round(smx[0] - smn[0], 4)}
    # femur head vs acetabulum
    if "Femur.R" in object_names and "OsCoxae.R" in object_names:
        fmn, fmx = bbox([bpy.data.objects["Femur.R"]])
        joint_report["femur_R_bounds"] = {"min": [round(x, 4) for x in fmn], "max": [round(x, 4) for x in fmx]}
    if "Tibia.R" in object_names and "Fibula.R" in object_names:
        tmn, tmx = bbox([bpy.data.objects["Tibia.R"]])
        joint_report["tibia_R_bounds"] = {"min": [round(x, 4) for x in tmn], "max": [round(x, 4) for x in tmx]}
    # ribcage width and height
    ribs = [o for o in by_region.get("Thorax", []) if o.name.startswith("Rib.")]
    if ribs:
        rmn, rmx = bbox(ribs)
        joint_report["ribcage"] = {"width": round(rmx[0] - rmn[0], 4), "height": round(rmx[2] - rmn[2], 4),
                                   "depth": round(rmx[1] - rmn[1], 4)}
    # spine segment order
    spine_z = []
    for label, *_ in S.SPINE:
        o = bpy.data.objects.get(label)
        if o is not None:
            spine_z.append((label, round(center(label).z, 4)))
    decreasing = all(spine_z[i][1] > spine_z[i + 1][1] for i in range(len(spine_z) - 1))
    if not decreasing:
        failures.append("spine z order is not descending")
    joint_report["spine_z"] = spine_z

    # counts
    material_counts = {}
    for o in meshes:
        m = o.data.materials[0].name if o.data.materials else "none"
        material_counts[m] = material_counts.get(m, 0) + 1
    discs = [n for n in object_names if n.startswith("Disc_")]
    cartilages = [n for n in object_names if n.startswith("CostalCartilage.")]
    teeth = [n for n in object_names if n.startswith("Tooth_")]
    bones = len(meshes) - len(discs) - len(teeth) - len(cartilages)
    total_v = sum(len(o.data.vertices) for o in meshes)
    total_f = sum(len(o.data.polygons) for o in meshes)

    out = {
        "status": "PASS" if not failures else "FAIL",
        "failures": failures,
        "warnings": warnings,
        "objects": len(meshes),
        "bones_excluding_teeth_discs_cartilages": bones,
        "teeth": len(teeth),
        "intervertebral_discs": len(discs),
        "costal_cartilages": len(cartilages),
        "region_counts": counts,
        "material_counts": material_counts,
        "vertices": total_v,
        "faces": total_f,
        "bounds": {"min": [round(x, 5) for x in gmin], "max": [round(x, 5) for x in gmax]},
        "height_m": round(height, 5),
        "width_m": round(gmax[0] - gmin[0], 5),
        "depth_m": round(gmax[1] - gmin[1], 5),
        "mirrored_pairs_checked": len(pairs),
        "mirror_mismatches": asym,
        "joint_report": joint_report,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(out, f, indent=2)
    print("VALIDATION", out["status"], "objects", out["objects"], "bones", bones,
          "height %.4f" % height, "min_z %.4f" % gmin[2])
    for key in ("skull_bounds", "ribcage", "femur_R_bounds", "tibia_R_bounds"):
        if key in joint_report:
            print(" ", key, joint_report[key])
    if failures:
        print("FAILURES:")
        for f_ in failures:
            print("  -", f_)
    if warnings:
        print("WARNINGS:", warnings[:10])
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
