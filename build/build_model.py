"""Build the complete adult skeleton from the measurements in the anatomy modules.

Run headless:
    blender --background --python build/build_model.py -- --out out

Writes out/GraysSkeleton.blend, out/GraysSkeleton.glb, out/parts.json and
out/build_log.txt. Each region is built inside its own try/except so one
failing region never takes the whole build down; the log records what broke.
"""

import argparse
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import geo  # noqa: E402
import anatomy_axial  # noqa: E402
import anatomy_appendicular  # noqa: E402

REGION_COLLECTIONS = [
    "Skull",
    "VertebralColumn",
    "Thorax",
    "UpperLimb.R",
    "UpperLimb.L",
    "Pelvis",
    "LowerLimb.R",
    "LowerLimb.L",
]


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="out")
    return p.parse_args(argv)


def main():
    args = parse_args()
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    log = []
    geo.clean_scene()
    root = geo.collection("Skeleton")
    colls = {name: geo.collection(name, root) for name in REGION_COLLECTIONS}

    bone = geo.material("Bone", (0.855, 0.800, 0.690), roughness=0.42)
    cart = geo.material("Cartilage", (0.700, 0.745, 0.775), roughness=0.28)
    disc = geo.material("IntervertebralDisc", (0.660, 0.640, 0.580), roughness=0.55)

    built = []

    def run(label, fn):
        try:
            objs = fn()
            built.extend(objs)
            log.append("OK    %-14s %d objects" % (label, len(objs)))
        except Exception:
            log.append("FAIL  %-14s\n%s" % (label, traceback.format_exc()))

    # --- axial, split so a failure in one block leaves the rest -------------
    def skull():
        objs = []
        objs += anatomy_axial.build_cranial_vault(colls["Skull"], bone)
        objs += anatomy_axial.build_cranial_base(colls["Skull"], bone)
        objs += anatomy_axial.build_brow(colls["Skull"], bone)
        objs += anatomy_axial.build_orbits(colls["Skull"], bone)
        objs += anatomy_axial.build_face(colls["Skull"], bone)
        objs += anatomy_axial.build_mandible(colls["Skull"], bone)
        objs += anatomy_axial.build_hyoid(colls["Skull"], bone)
        return objs

    def spine():
        return anatomy_axial.build_spine(colls["VertebralColumn"], bone, disc)

    def thorax():
        objs = []
        objs += anatomy_axial.build_ribs(colls["Thorax"], bone, cart)
        objs += anatomy_axial.build_sternum(colls["Thorax"], bone)
        return objs

    def upper(side, suf):
        objs = []
        c = colls["UpperLimb" + suf]
        objs += anatomy_appendicular.shoulder_girdle(c, bone, side, suf)
        objs += anatomy_appendicular.humerus(c, bone, side, suf)
        objs += anatomy_appendicular.radius_bone(c, bone, side, suf)
        objs += anatomy_appendicular.ulna(c, bone, side, suf)
        objs += anatomy_appendicular.hand(c, bone, side, suf)
        return objs

    def pelvis():
        objs = []
        for side, suf in ((1.0, ".R"), (-1.0, ".L")):
            objs += anatomy_appendicular.os_coxae(colls["Pelvis"], bone, side, suf)
        return objs

    def lower(side, suf):
        objs = []
        c = colls["LowerLimb" + suf]
        objs += anatomy_appendicular.femur(c, bone, side, suf)
        objs += anatomy_appendicular.patella(c, bone, side, suf)
        objs += anatomy_appendicular.tibia(c, bone, side, suf)
        objs += anatomy_appendicular.fibula(c, bone, side, suf)
        objs += anatomy_appendicular.foot(c, bone, side, suf)
        return objs

    run("Skull", skull)
    run("VertebralColumn", spine)
    run("Thorax", thorax)
    run("UpperLimb.R", lambda: upper(1.0, ".R"))
    run("UpperLimb.L", lambda: upper(-1.0, ".L"))
    run("Pelvis", pelvis)
    run("LowerLimb.R", lambda: lower(1.0, ".R"))
    run("LowerLimb.L", lambda: lower(-1.0, ".L"))

    # --- index ------------------------------------------------------------
    index = []
    for ob in built:
        if ob.name not in bpy.data.objects:
            continue
        coords = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        mins = [min(c[i] for c in coords) for i in range(3)]
        maxs = [max(c[i] for c in coords) for i in range(3)]
        index.append({
            "name": ob.name,
            "region": ob.users_collection[0].name if ob.users_collection else "",
            "material": ob.data.materials[0].name if ob.data.materials else "",
            "vertices": len(ob.data.vertices),
            "faces": len(ob.data.polygons),
            "min": [round(v, 3) for v in mins],
            "max": [round(v, 3) for v in maxs],
        })

    total_v = sum(i["vertices"] for i in index)
    total_f = sum(i["faces"] for i in index)
    log.append("TOTAL %d objects, %d vertices, %d faces"
               % (len(index), total_v, total_f))

    with open(os.path.join(out_dir, "parts.json"), "w") as fh:
        json.dump({"parts": index, "count": len(index)}, fh, indent=1)
    with open(os.path.join(out_dir, "build_log.txt"), "w") as fh:
        fh.write("\n".join(log) + "\n")

    print("\n".join(log))

    blend = os.path.join(out_dir, "GraysSkeleton.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)

    glb = os.path.join(out_dir, "GraysSkeleton.glb")
    try:
        bpy.ops.export_scene.gltf(
            filepath=glb,
            export_format='GLB',
            use_selection=False,
            export_apply=True,
            export_yup=True,
        )
        log.append("GLB written: %s" % glb)
    except Exception:
        log.append("GLB export failed:\n" + traceback.format_exc())

    with open(os.path.join(out_dir, "build_log.txt"), "w") as fh:
        fh.write("\n".join(log) + "\n")


main()
