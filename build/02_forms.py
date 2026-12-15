"""Build the complete skeleton forms.

Assembles the Skull, VertebralColumn, Thorax, UpperLimb, Pelvis and
LowerLimb collections from the measured plate modules, writes the
master .blend, the delivery .glb, parts.json and build_log.txt.

Run:
  blender --background --factory-startup --python build/02_forms.py -- --out out/GraysSkeleton.blend
"""
import os
import sys
import json
import argparse
import traceback
from datetime import datetime, timezone

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import scale as S
import meshkit as K
import forms_skull
import forms_spine
import forms_thorax
import forms_upper
import forms_lower


def make_materials():
    return {
        "Bone": K.make_material("Bone", S.COL_BONE, roughness=0.46, specular=0.32),
        "Cartilage": K.make_material("Cartilage", S.COL_CARTILAGE, roughness=0.30, specular=0.40),
        "Enamel": K.make_material("Enamel", S.COL_ENAMEL, roughness=0.22, specular=0.50),
        "Disc": K.make_material("IntervertebralDisc", S.COL_DISC, roughness=0.58, specular=0.25),
    }


def part_record(obj):
    mesh = obj.data
    mat = mesh.materials[0].name if mesh.materials else ""
    xs = [tuple(round(c, 5) for c in v.co) for v in mesh.vertices]
    if xs:
        mn = [min(p[i] for p in xs) for i in range(3)]
        mx = [max(p[i] for p in xs) for i in range(3)]
    else:
        mn = mx = [0, 0, 0]
    colls = [c.name for c in obj.users_collection]
    return {
        "name": obj.name,
        "region": colls[0] if colls else "",
        "material": mat,
        "vertices": len(mesh.vertices),
        "faces": len(mesh.polygons),
        "min": mn,
        "max": mx,
    }


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/GraysSkeleton.blend")
    args = ap.parse_args(argv)
    out_blend = os.path.abspath(args.out)
    out_dir = os.path.dirname(out_blend)
    os.makedirs(out_dir, exist_ok=True)

    K.clean_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene["subject"] = S.SUBJECT
    scene["height_m"] = S.HEIGHT
    scene["anterior_axis"] = "+Y"

    regions = ["Skull", "VertebralColumn", "Thorax",
               "UpperLimb.R", "UpperLimb.L", "Pelvis",
               "LowerLimb.R", "LowerLimb.L"]
    colls = {r: K.ensure_collection(r) for r in regions}
    mats = make_materials()

    log_lines = []
    log_lines.append("Gray's Skeleton build  %s" % datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    log_lines.append("subject %s  height %.3f m  units metres  Z up, +Y anterior, +X right" % (S.SUBJECT, S.HEIGHT))
    log_lines.append("plate set: Gray's Anatomy (1918), reference/plates/")

    all_names = []

    def run(label, fn):
        before = set(o.name for o in bpy.data.objects)
        try:
            names = []
            fn(names)
            new = [n for n in names if n in bpy.data.objects]
            log_lines.append("OK    %-16s %3d objects" % (label, len(new)))
            all_names.extend(new)
        except Exception:
            log_lines.append("FAIL  %-16s" % label)
            for line in traceback.format_exc().rstrip().splitlines():
                log_lines.append("      " + line)
            print("REGION FAILED:", label)
            traceback.print_exc()

    run("Skull", lambda n: forms_skull.build_skull(colls["Skull"], mats, n))
    run("VertebralColumn", lambda n: forms_spine.build_vertebral_column(colls["VertebralColumn"], mats, n))
    run("Thorax", lambda n: forms_thorax.build_thorax(colls["Thorax"], mats, n))
    run("UpperLimb.R", lambda n: forms_upper.build_upper_limb(1, colls["UpperLimb.R"], mats, n))
    run("UpperLimb.L", lambda n: forms_upper.build_upper_limb(-1, colls["UpperLimb.L"], mats, n))
    run("Pelvis", lambda n: forms_lower.build_pelvis(colls["Pelvis"], mats, n))
    run("LowerLimb.R", lambda n: forms_lower.build_lower_limb(1, colls["LowerLimb.R"], mats, n))
    run("LowerLimb.L", lambda n: forms_lower.build_lower_limb(-1, colls["LowerLimb.L"], mats, n))

    # parts index and global bounds
    parts = []
    seen = set()
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.name not in seen:
            seen.add(obj.name)
            parts.append(part_record(obj))
    parts.sort(key=lambda p: (p["region"], p["name"]))
    if parts:
        gmin = [min(p["min"][i] for p in parts) for i in range(3)]
        gmax = [max(p["max"][i] for p in parts) for i in range(3)]
    else:
        gmin = gmax = [0, 0, 0]
    total_v = sum(p["vertices"] for p in parts)
    total_f = sum(p["faces"] for p in parts)
    log_lines.append("TOTAL %d objects, %d vertices, %d faces" % (len(parts), total_v, total_f))
    log_lines.append("BOUNDS min (%.4f, %.4f, %.4f)  max (%.4f, %.4f, %.4f)" % (*gmin, *gmax))
    log_lines.append("HEIGHT %.4f m   WIDTH %.4f m   DEPTH %.4f m" % (
        gmax[2] - gmin[2], gmax[0] - gmin[0], gmax[1] - gmin[1]))

    with open(os.path.join(out_dir, "build_log.txt"), "w") as f:
        f.write("\n".join(log_lines) + "\n")
    with open(os.path.join(out_dir, "parts.json"), "w") as f:
        json.dump({"parts": parts, "count": len(parts), "bounds": {"min": gmin, "max": gmax}},
                  f, indent=1)

    # save master blend
    bpy.ops.wm.save_as_mainfile(filepath=out_blend)

    # export delivery GLB
    glb_path = os.path.join(out_dir, "GraysSkeleton.glb")
    try:
        bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB",
                                  use_selection=False, export_apply=True, export_yup=True)
        log_lines.append("GLB written: " + glb_path)
    except Exception:
        log_lines.append("GLB EXPORT FAILED")
        for line in traceback.format_exc().rstrip().splitlines():
            log_lines.append("      " + line)

    with open(os.path.join(out_dir, "build_log.txt"), "w") as f:
        f.write("\n".join(log_lines) + "\n")
    print("\n".join(log_lines))


if __name__ == "__main__":
    main()
