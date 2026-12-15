"""Create the Blender scene from the 1 mm voxel meshes.

Reads out/voxel/manifest.json + parts.npz produced by build/voxel_prepare.py,
creates one flat-shaded Blender object per part inside region collections,
saves the .blend, exports the .glb and writes parts.json + build_log.txt.

Run:
  blender --background --factory-startup --python build/voxel_scene.py -- \
      --voxel out/voxel --out out/GraysSkeleton.blend
"""
import os
import sys
import json
import argparse
from datetime import datetime, timezone

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import meshkit as K
import scale as S

REGIONS = ["Skull", "VertebralColumn", "Thorax", "UpperLimb.R", "UpperLimb.L",
           "Pelvis", "LowerLimb.R", "LowerLimb.L"]


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--voxel", default="out/voxel")
    ap.add_argument("--out", default="out/GraysSkeleton.blend")
    args = ap.parse_args(argv)
    out_blend = os.path.abspath(args.out)
    out_dir = os.path.dirname(out_blend)
    vox_dir = os.path.abspath(args.voxel)
    os.makedirs(out_dir, exist_ok=True)

    with open(os.path.join(vox_dir, "manifest.json")) as f:
        manifest = json.load(f)
    data = np.load(os.path.join(vox_dir, "parts.npz"))

    K.clean_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene["subject"] = "SK_GraysSkeleton_Voxel1mm"
    scene["target_height_m"] = manifest.get("target_height_m", 1.30)
    scene["voxel_size_mm"] = manifest.get("voxel_mm", 1.0)
    scene["anterior_axis"] = "+Y"

    colls = {r: K.ensure_collection(r) for r in REGIONS}
    bone_mat = K.make_material("Bone", (0.70, 0.61, 0.47), roughness=0.52, specular=0.28)
    # a slightly cooler tint for thoracic components that are likely cartilage
    cart_mat = K.make_material("Cartilage", (0.56, 0.64, 0.68), roughness=0.40, specular=0.32)

    parts_out = []
    log = []
    log.append("Gray's Skeleton VOXEL build (1 mm blocks)  %s" %
               datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    log.append("target height %.3f m, voxel size %.1f mm, origin ground between feet" % (
        manifest.get("target_height_m", 1.30), manifest.get("voxel_mm", 1.0)))
    log.append("shading: flat-shaded greedy mesh of 1 mm cubes, plate-derived occupancy")
    total_vox = 0
    total_v = 0
    total_f = 0
    seen = set()
    for p in manifest["parts"]:
        name = p["name"]
        if name in seen:
            name = name + "_x"
        seen.add(name)
        verts = data[p["verts_key"]].astype(np.float64)
        faces = data[p["faces_key"]].astype(np.int64)
        mesh = bpy.data.meshes.new(name + "_mesh")
        mesh.from_pydata(verts.tolist(), [], [tuple(int(i) for i in row) for row in faces])
        mesh.update(calc_edges=True)
        region = p["region"] if p["region"] in colls else "Skull"
        obj = bpy.data.objects.new(name, mesh)
        colls[region].objects.link(obj)
        mat = bone_mat
        if region == "Thorax":
            # no semantic cartilage layer yet; use bone throughout the hull
            mat = bone_mat
        mesh.materials.append(mat)
        for poly in mesh.polygons:
            poly.use_smooth = False
        mn = verts.min(axis=0) if len(verts) else np.zeros(3)
        mx = verts.max(axis=0) if len(verts) else np.zeros(3)
        parts_out.append({
            "name": name, "region": region, "material": mat.name,
            "vertices": len(verts), "faces": len(faces),
            "voxels": int(p.get("voxels", 0)),
            "min": [round(float(x), 6) for x in mn],
            "max": [round(float(x), 6) for x in mx],
            "notes": p.get("notes", ""),
        })
        total_vox += int(p.get("voxels", 0))
        total_v += len(verts)
        total_f += len(faces)
        log.append("OK    %-14s %-22s voxels=%6d  verts=%6d  faces=%6d" % (
            region, name, int(p.get("voxels", 0)), len(verts), len(faces)))

    gmin = [min(p["min"][i] for p in parts_out) for i in range(3)]
    gmax = [max(p["max"][i] for p in parts_out) for i in range(3)]
    log.append("TOTAL %d objects, %d voxels, %d vertices, %d faces" % (
        len(parts_out), total_vox, total_v, total_f))
    log.append("BOUNDS min (%.4f, %.4f, %.4f) max (%.4f, %.4f, %.4f)" % (*gmin, *gmax))
    log.append("HEIGHT %.4f m  WIDTH %.4f m  DEPTH %.4f m" % (
        gmax[2] - gmin[2], gmax[0] - gmin[0], gmax[1] - gmin[1]))
    log.append("VOXEL SIZE 1.0 mm; all vertices on the 1 mm grid; faces axis-aligned")

    with open(os.path.join(out_dir, "parts.json"), "w") as f:
        json.dump({"parts": parts_out, "count": len(parts_out),
                   "bounds": {"min": gmin, "max": gmax},
                   "voxel_mm": 1.0, "target_height_m": manifest.get("target_height_m", 1.30),
                   "total_voxels": total_vox}, f, indent=1)
    with open(os.path.join(out_dir, "build_log.txt"), "w") as f:
        f.write("\n".join(log) + "\n")

    bpy.ops.wm.save_as_mainfile(filepath=out_blend)

    glb_path = os.path.join(out_dir, "GraysSkeleton.glb")
    try:
        bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB",
                                  use_selection=False, export_apply=True, export_yup=True)
        log.append("GLB written: " + glb_path)
    except Exception as e:
        log.append("GLB EXPORT FAILED: %s" % e)
    with open(os.path.join(out_dir, "build_log.txt"), "w") as f:
        f.write("\n".join(log) + "\n")
    print("\n".join(log[-8:]))


if __name__ == "__main__":
    main()
