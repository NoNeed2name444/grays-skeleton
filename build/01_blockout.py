"""Phase 2: blockout and silhouette masses.

Opens the calibration master, replaces the BLOCKOUT collection with the
primary masses of the skeleton (skull, jaw, spine, ribcage, pelvis,
girdles, long bones, hands, feet) and saves a separate blockout file.
These masses are reviewed against the Gray's plates before any detail
is built.

Run:
  blender --background out/master.blend --python build/01_blockout.py -- --out out/blockout.blend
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


def clear_collection(coll):
    for obj in list(coll.objects):
        mesh = obj.data if obj.type == "MESH" else None
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh is not None and mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def build_skull(b, clay):
    b.add(K.superellipsoid(S.CRANIUM_CENTER, S.CRANIUM_RADII, e=1.0, segs=28, rings=16))
    # facial mask and mandible mass
    b.add(K.superellipsoid((0.0, 0.050, 1.568), (0.056, 0.045, 0.070), e=0.85, segs=24, rings=14))
    b.add(K.superellipsoid((0.0, 0.046, 1.505), (0.050, 0.050, 0.034), e=0.70, segs=20, rings=10))
    b.make_object(bpy.data.collections["BLOCKOUT"], clay, smooth=True)


def build_spine(b, clay):
    for label, z, y, rx, ry, rz, kind in S.SPINE:
        if kind == "atlas":
            b.add(K.superellipsoid((0, y - 0.006, z), (rx + 0.008, ry + 0.006, rz), e=0.6, segs=14, rings=8))
        else:
            b.add(K.superellipsoid((0, y, z), (rx, ry, rz + 0.002), e=0.55, segs=16, rings=8))
        # posterior arch mass
        b.add(K.superellipsoid((0, y - ry - 0.012, z), (rx * 0.55, 0.018, rz * 0.8), e=0.7, segs=10, rings=6))
    # sacrum wedge and coccyx
    b.add(K.superellipsoid((0, -0.020, 0.920), (0.050, 0.041, 0.048), e=0.7, segs=20, rings=10, rot=(-12, 0, 0)))
    b.add(K.superellipsoid((0, -0.050, 0.845), (0.018, 0.016, 0.030), e=0.8, segs=12, rings=6, rot=(-22, 0, 0)))
    b.make_object(bpy.data.collections["BLOCKOUT"], clay, smooth=True)


def build_thorax(b, clay):
    # ribcage envelope and sternum plate
    b.add(K.superellipsoid((0, 0.006, 1.245), (0.132, 0.090, 0.158), e=0.88, segs=28, rings=16))
    b.add(K.superellipsoid((0, S.STERNUM_Y + 0.004, 1.282), (0.022, 0.011, 0.112), e=0.50, segs=16, rings=8))
    b.make_object(bpy.data.collections["BLOCKOUT"], clay, smooth=True)


def build_pelvis(b, clay):
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.086, -0.022, 0.963), (0.050, 0.055, 0.082), e=0.80, segs=22, rings=12, rot=(-8, sx * -10, 0)))
        b.add(K.superellipsoid((sx * 0.092, 0.000, 0.900), (0.033, 0.040, 0.040), e=0.85, segs=16, rings=8))
        b.add(K.superellipsoid((sx * 0.044, 0.030, 0.838), (0.034, 0.046, 0.038), e=0.75, segs=18, rings=10))
        b.add(K.superellipsoid((sx * 0.022, 0.052, 0.884), (0.018, 0.016, 0.022), e=0.7, segs=12, rings=6))
    b.make_object(bpy.data.collections["BLOCKOUT"], clay, smooth=True)


def build_upper_limb(side, coll, clay):
    s = side
    name = "BLOCK_UpperLimb." + ("R" if s > 0 else "L")
    b = K.Builder(name)
    # scapula mass
    b.add(K.superellipsoid((s * 0.105, -0.070, 1.295), (0.036, 0.020, 0.125), e=0.65, segs=20, rings=10, rot=(0, s * -12, 0)))
    # clavicle bar
    b.add(K.sweep([(s * x, y, z) for (x, y, z) in (S.CLAVICLE_MEDIAL, (0.070, 0.065, 1.408), (0.115, 0.028, 1.421), S.CLAVICLE_LATERAL)],
                  [0.010, 0.008, 0.008, 0.010], [0.010, 0.008, 0.006, 0.006], per_seg=4, n=10))
    # shoulder + humerus
    sh = S.SHOULDER_JOINT
    b.add(K.ellipsoid((s * sh[0], sh[1], sh[2]), (0.025, 0.025, 0.025), segs=18, rings=10))
    b.add(K.sweep([(s * 0.176, -0.002, 1.385), (s * 0.184, 0.000, 1.250), (s * 0.181, 0.000, 1.120)],
                  [0.017, 0.012, 0.018], [0.018, 0.013, 0.015], per_seg=5, n=14))
    b.add(K.ellipsoid((s * 0.186, 0.000, 1.095), (0.026, 0.020, 0.022), segs=16, rings=8))
    # radius + ulna
    b.add(K.sweep([(s * 0.196, 0.000, 1.075), (s * 0.202, -0.002, 0.960), (s * 0.202, -0.004, 0.842)],
                  [0.012, 0.009, 0.014], [0.012, 0.009, 0.010], per_seg=5, n=12))
    b.add(K.sweep([(s * 0.168, -0.004, 1.085), (s * 0.170, 0.000, 0.960), (s * 0.173, -0.003, 0.838)],
                  [0.013, 0.010, 0.010], [0.014, 0.010, 0.009], per_seg=5, n=12))
    # hand paddle + thumb
    b.add(K.superellipsoid((s * 0.189, 0.006, 0.742), (0.036, 0.014, 0.088), e=0.72, segs=20, rings=12, rot=(0, s * -6, 0)))
    b.add(K.superellipsoid((s * 0.233, 0.011, 0.755), (0.014, 0.012, 0.048), e=0.8, segs=14, rings=8, rot=(0, s * -28, 0)))
    b.make_object(coll, clay, smooth=True)


def build_lower_limb(side, coll, clay):
    s = side
    name = "BLOCK_LowerLimb." + ("R" if s > 0 else "L")
    b = K.Builder(name)
    # femur
    b.add(K.ellipsoid((s * S.HIP_JOINT[0], S.HIP_JOINT[1], S.HIP_JOINT[2]), (0.024, 0.024, 0.024), segs=18, rings=10))
    b.add(K.superellipsoid((s * 0.132, -0.006, 0.928), (0.020, 0.024, 0.028), e=0.9, segs=16, rings=8))
    b.add(K.sweep([(s * 0.120, -0.002, 0.895), (s * 0.113, 0.000, 0.760), (s * 0.100, 0.000, 0.600), (s * 0.090, 0.000, 0.492)],
                  [0.022, 0.018, 0.018, 0.030], [0.023, 0.019, 0.018, 0.027], per_seg=5, n=16))
    b.add(K.ellipsoid((s * 0.090, -0.004, 0.477), (0.039, 0.029, 0.024), segs=18, rings=10))
    # patella
    b.add(K.superellipsoid((s * 0.090, 0.038, 0.488), (0.022, 0.010, 0.025), e=0.8, segs=14, rings=8))
    # tibia
    b.add(K.sweep([(s * 0.090, -0.002, 0.462), (s * 0.090, 0.000, 0.300), (s * 0.090, 0.000, 0.080)],
                  [0.028, 0.017, 0.022], [0.022, 0.018, 0.018], per_seg=6, n=14))
    b.add(K.ellipsoid((s * 0.070, -0.004, 0.060), (0.011, 0.015, 0.018), segs=12, rings=8))
    # fibula
    b.add(K.sweep([(s * 0.110, -0.008, 0.446), (s * 0.111, -0.003, 0.300), (s * 0.105, -0.003, 0.070)],
                  [0.011, 0.008, 0.011], [0.011, 0.008, 0.011], per_seg=6, n=10))
    b.add(K.ellipsoid((s * 0.104, -0.004, 0.058), (0.010, 0.012, 0.019), segs=12, rings=8))
    # foot wedge (rotated toe-out about ankle)
    fx, fy, fz = S.FOOT_ORIGIN
    verts, faces = K.superellipsoid((0.0, 0.052, 0.030), (0.043, 0.132, 0.030), e=0.80, segs=22, rings=10)
    R = K.rot_z(-S.FOOT_TOE_OUT_DEG if s > 0 else S.FOOT_TOE_OUT_DEG)
    rv = []
    for v in verts:
        p = Vector(v)
        q = R @ Vector((p.x, p.y, 0.0))
        rv.append((fx * s + q.x, fy + q.y, p.z))
    b.add_mesh(rv, faces)
    b.make_object(coll, clay, smooth=True)


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/GraysSkeleton_blockout.blend")
    args = ap.parse_args(argv)

    coll = K.ensure_collection("BLOCKOUT")
    clear_collection(coll)
    clay = K.make_material("Clay", S.COL_CLAY, roughness=0.62)
    for m in list(bpy.data.materials):
        if m.name.startswith("Clay") and m.name != "Clay":
            pass

    b = K.Builder("BLOCK_Skull")
    build_skull(b, clay)
    b = K.Builder("BLOCK_Spine")
    build_spine(b, clay)
    b = K.Builder("BLOCK_Thorax")
    build_thorax(b, clay)
    b = K.Builder("BLOCK_Pelvis")
    build_pelvis(b, clay)
    for side in (1, -1):
        suff = "R" if side > 0 else "L"
        build_upper_limb(side, K.ensure_collection("BLOCKOUT"), clay)
        build_lower_limb(side, K.ensure_collection("BLOCKOUT"), clay)

    # put blockout in its own collection linked in the scene
    cnt = len(coll.objects)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.out))
    print("BLOCKOUT written:", args.out, "objects:", cnt)


if __name__ == "__main__":
    main()
