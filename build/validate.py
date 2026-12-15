"""Validate the 1 mm voxel skeleton in Blender.

Checks: region coverage, 1.30 m target height, ground contact, all vertices
on the 1 mm grid, all faces axis-aligned (proof of block-built geometry),
mirror symmetry of .R/.L pairs, and absence of empty meshes.

Run:
  blender --background out/GraysSkeleton.blend --python build/validate.py -- \
      --out out/validation.json --manifest out/voxel/manifest.json
"""
import os
import sys
import json
import math
import argparse
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

TARGET_HEIGHT = 1.30
VOX = 0.001
EXPECTED_REGIONS = ["Skull", "VertebralColumn", "Thorax", "UpperLimb.R", "UpperLimb.L",
                    "Pelvis", "LowerLimb.R", "LowerLimb.L"]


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
    ap.add_argument("--manifest", default="")
    args = ap.parse_args(argv)

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    names = {o.name for o in meshes}
    by_region = {}
    for o in meshes:
        reg = o.users_collection[0].name if o.users_collection else "?"
        by_region.setdefault(reg, []).append(o)
    failures = []
    warnings = []
    counts = {r: len(by_region.get(r, [])) for r in EXPECTED_REGIONS}
    for r in EXPECTED_REGIONS:
        if counts[r] == 0:
            failures.append("empty region: " + r)
    if not meshes:
        failures.append("no meshes")
        gmin = gmax = [0, 0, 0]
    else:
        gmin, gmax = bbox(meshes)
    height = gmax[2] - gmin[2]
    width = gmax[0] - gmin[0]
    depth = gmax[1] - gmin[1]
    if abs(height - TARGET_HEIGHT) > 0.01:
        failures.append("height %.4f m not within 1 cm of 1.30 m" % height)
    if abs(gmin[2]) > 0.003:
        failures.append("ground contact min z %.4f m not within 3 mm of 0" % gmin[2])

    total_verts = 0
    total_faces = 0
    off_grid = 0
    non_axis_faces = 0
    empties = []
    max_grid_res = 0.0
    for o in meshes:
        me = o.data
        if len(me.vertices) == 0 or len(me.polygons) == 0:
            empties.append(o.name)
            continue
        total_verts += len(me.vertices)
        total_faces += len(me.polygons)
        co = np.empty(len(me.vertices) * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        # vertices must sit on the 1 mm grid
        q = co / VOX
        res = np.abs(q - np.round(q)).max(axis=1)
        mx_res = float(res.max())
        max_grid_res = max(max_grid_res, mx_res)
        off_grid += int((res > 1e-4).sum())
        # every face normal must be axis aligned
        for p in me.polygons:
            n = p.normal
            if max(abs(n.x), abs(n.y), abs(n.z)) < 0.999:
                non_axis_faces += 1
    if empties:
        failures.append("empty meshes: %s" % empties[:6])
    if off_grid > 0:
        failures.append("%d vertices are off the 1 mm voxel grid (max residual %.6f)" % (off_grid, max_grid_res))
    if non_axis_faces > 0:
        failures.append("%d faces are not axis-aligned 1 mm block faces" % non_axis_faces)

    # mirrored pairs
    asym = []
    pairs = 0
    for name in sorted(names):
        if name.endswith(".R"):
            other = name[:-2] + ".L"
            if other in names:
                amn, amx = bbox([bpy.data.objects[name]])
                bmn, bmx = bbox([bpy.data.objects[other]])
                pairs += 1
                d = max(abs(amn[0] + bmx[0]), abs(amx[0] + bmn[0]),
                        abs(amn[1] - bmn[1]), abs(amx[1] - bmx[1]),
                        abs(amn[2] - bmn[2]), abs(amx[2] - bmx[2]))
                if d > 0.003:
                    asym.append((name[:-2], round(d, 5)))
    if asym:
        failures.append("mirror bbox mismatch > 3 mm: %s" % asym[:8])

    total_vox = None
    if args.manifest and os.path.exists(args.manifest):
        try:
            with open(args.manifest) as f:
                mf = json.load(f)
            total_vox = sum(int(p.get("voxels", 0)) for p in mf.get("parts", []))
            if abs(float(mf.get("voxel_mm", 1.0)) - 1.0) > 1e-9:
                failures.append("manifest voxel size is not 1 mm")
        except Exception as e:
            warnings.append("could not read manifest: %s" % e)

    out = {
        "status": "PASS" if not failures else "FAIL",
        "failures": failures,
        "warnings": warnings,
        "objects": len(meshes),
        "region_counts": counts,
        "vertices": total_verts,
        "faces": total_faces,
        "voxel_size_mm": 1.0,
        "target_height_m": TARGET_HEIGHT,
        "total_voxels": total_vox,
        "bounds": {"min": [round(x, 5) for x in gmin], "max": [round(x, 5) for x in gmax]},
        "height_m": round(height, 5),
        "width_m": round(width, 5),
        "depth_m": round(depth, 5),
        "vertices_off_1mm_grid": off_grid,
        "max_grid_residual_m": round(max_grid_res, 7),
        "non_axis_aligned_faces": non_axis_faces,
        "mirrored_pairs_checked": pairs,
        "mirror_mismatches": asym,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(out, f, indent=2)
    print("VALIDATION", out["status"], "objects", out["objects"], "height %.4f m" % height,
          "width %.4f m" % width, "min_z %.4f" % gmin[2],
          "vertices_on_1mm_grid", off_grid == 0, "axis_faces", non_axis_faces == 0)
    if failures:
        for f_ in failures:
            print("  FAIL:", f_)
        sys.exit(1)


if __name__ == "__main__":
    main()
