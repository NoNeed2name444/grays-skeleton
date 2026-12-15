"""Phase 1: calibration master file.

Creates the working .blend with metric units, the region collections, a
1.70 m ruler, joint-level markers, real-scale reference planes and the
review camera. Nothing here ships: it is the scale reference every later
phase opens.

Run:
  blender --background --factory-startup --python build/00_master.py -- --out out/master.blend
"""
import os
import sys
import argparse
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import scale as S
import meshkit as K


REGIONS = [
    "Skull", "VertebralColumn", "Thorax",
    "UpperLimb.R", "UpperLimb.L", "Pelvis",
    "LowerLimb.R", "LowerLimb.L",
]

REF_PLANES = [
    # name, file, height (m), centre xyz
    ("REF_SkullAnterior_Gray190", "Gray190_skull_anterior.png", 0.220, (0.0, -0.22, 1.598)),
    ("REF_SkullLateral_Gray188", "Gray188_skull_lateral.png", 0.220, (-0.22, 0.0, 1.592)),
    ("REF_ThoraxAnterior_Gray112", "Gray112_thorax_anterior.png", 0.345, (0.0, -0.34, 1.232)),
    ("REF_PelvisAnterior_Gray241", "Gray241_pelvis.png", 0.245, (0.0, -0.30, 0.902)),
    ("REF_FemurAnterior_Gray244", "Gray244_femur_anterior.png", 0.470, (0.098, -0.25, 0.700)),
]


def build_ref_planes(ref_coll, plates_dir):
    for name, fname, height, centre in REF_PLANES:
        path = os.path.join(plates_dir, fname)
        if not os.path.exists(path):
            print("WARN missing plate:", path)
            continue
        img = bpy.data.images.load(path, check_existing=True)
        width = height * img.size[0] / max(1, img.size[1])
        mat = bpy.data.materials.new(name + "_mat")
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        if bsdf is not None:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            bsdf.inputs["Roughness"].default_value = 0.9
        cx, cy, cz = centre
        # plane is vertical; skull lateral faces +X, others face +Y (camera side)
        if "Lateral" in name:
            verts = [(cx, cy - width / 2, cz - height / 2),
                     (cx, cy + width / 2, cz - height / 2),
                     (cx, cy + width / 2, cz + height / 2),
                     (cx, cy - width / 2, cz + height / 2)]
        else:
            verts = [(cx - width / 2, cy, cz - height / 2),
                     (cx + width / 2, cy, cz - height / 2),
                     (cx + width / 2, cy, cz + height / 2),
                     (cx - width / 2, cy, cz + height / 2)]
        mesh = bpy.data.meshes.new(name + "_mesh")
        mesh.from_pydata(verts, [], [(0, 1, 2, 3)])
        mesh.update()
        uv = mesh.uv_layers.new(name="UVMap")
        for loop, co in zip(uv.data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            loop.uv = co
        obj = bpy.data.objects.new(name, mesh)
        mesh.materials.append(mat)
        ref_coll.objects.link(obj)
        obj.hide_render = True


def build_ruler(ref_coll, mat):
    b = K.Builder("CAL_Ruler")
    # vertical 1.70 m rule at the left of the body with 0.10 m ticks
    x, y = -0.42, 0.0
    b.add(K.superellipsoid((x, y, S.HEIGHT / 2), (0.0025, 0.0025, S.HEIGHT / 2), e=0.5, segs=8, rings=2))
    for i in range(0, 17):
        z = i * 0.10
        ln = 0.040 if i % 5 == 0 else 0.022
        b.add(K.superellipsoid((x + ln / 2, y, z), (ln / 2, 0.0015, 0.0012), e=0.5, segs=8, rings=2))
    b.make_object(ref_coll, mat, smooth=False)

    # plumb line / centre axis
    b2 = K.Builder("CAL_CentreAxis")
    b2.add(K.superellipsoid((0, 0, S.HEIGHT / 2), (0.0012, 0.0012, S.HEIGHT / 2), e=0.5, segs=8, rings=2))
    b2.make_object(ref_coll, mat, smooth=False)

    # ground plane cross at z=0
    b3 = K.Builder("CAL_Ground")
    b3.add(K.superellipsoid((0, 0, -0.001), (0.45, 0.35, 0.001), e=0.3, segs=8, rings=2))
    b3.make_object(ref_coll, mat, smooth=False)

    # joint level markers (empty spheres)
    levels = {
        "vertex": S.VERTEX_Z, "chin": S.CHIN_Z, "C1": S.C1_Z,
        "shoulder": S.SHOULDER_JOINT[2], "elbow": S.ELBOW_JOINT_Z,
        "wrist": S.WRIST_Z, "hip": S.HIP_JOINT[2],
        "knee": S.KNEE_JOINT[2], "ankle": S.ANKLE_Z,
    }
    bm = K.Builder("CAL_JointLevels")
    for name, z in levels.items():
        for sx in (-1, 1):
            bm.add(K.ellipsoid((sx * 0.36, 0.0, z), (0.007, 0.007, 0.007), segs=10, rings=6))
    bm.make_object(ref_coll, mat, smooth=True)


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/GraysSkeleton_master.blend")
    ap.add_argument("--plates", default=os.path.join(HERE, "..", "reference", "plates"))
    args = ap.parse_args(argv)

    K.clean_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 24

    ref = K.ensure_collection("REF")
    for r in REGIONS:
        K.ensure_collection(r)
    K.ensure_collection("BLOCKOUT")
    K.ensure_collection("REVIEW")

    mat = K.make_material("Calibration", (0.24, 0.42, 0.60), roughness=0.5)
    build_ruler(ref, mat)
    build_ref_planes(ref, os.path.abspath(args.plates))

    # review camera (orthographic front) in REVIEW
    cam_data = bpy.data.cameras.new("ReviewCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 1.92
    cam = bpy.data.objects.new("ReviewCam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = (0.0, 5.0, 0.93)
    cam.rotation_euler = (Vector((0, 0.93, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam

    # store the subject contract on the scene
    scene["subject"] = S.SUBJECT
    scene["height_m"] = S.HEIGHT
    scene["up_axis"] = "Z"
    scene["anterior_axis"] = "+Y"

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.out))
    print("MASTER written:", args.out)


if __name__ == "__main__":
    main()
