"""Render review views with Cycles (CPU, headless).

Every view is orthographic and saved with a transparent background as
RGBA. build/compose_review.py composites them onto paper and builds the
reference compare sheets.

Run:
  blender --background out/GraysSkeleton.blend --python build/render_views.py -- \
      --out out/review/raw --mode final
  blender --background out/blockout.blend --python build/render_views.py -- \
      --out out/review/blockout_raw --mode blockout
"""
import os
import sys
import math
import time
import argparse
import bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import scale as S


def V(x, y, z):
    return Vector((x, y, z))


FINAL_VIEWS = [
    dict(name="anterior", sel="all", loc=V(0, 5, 0.93), target=V(0, 0, 0.93), scale=1.92, res=(1000, 1550)),
    dict(name="posterior", sel="all", loc=V(0, -5, 0.93), target=V(0, 0, 0.93), scale=1.92, res=(1000, 1550)),
    dict(name="lateral", sel="all", loc=V(-5, 0, 0.93), target=V(0, 0, 0.93), scale=1.92, res=(1000, 1550)),
    dict(name="threequarter", sel="all", loc=V(3.0, 4.2, 1.95), target=V(0, 0, 0.93), scale=1.92, res=(1000, 1550)),
    dict(name="skull_anterior", sel="skull", loc=V(0, 4, 1.60), target=V(0, 0.0, 1.60), scale=0.245, res=(1000, 1050)),
    dict(name="skull_lateral", sel="skull", loc=V(-4, 0, 1.60), target=V(0, 0.0, 1.60), scale=0.245, res=(1000, 1050)),
    dict(name="thorax_anterior", sel="thorax", loc=V(0, 4, 1.23), target=V(0, 0.0, 1.23), scale=0.385, res=(1000, 1100)),
    dict(name="thorax_posterior", sel="thorax", loc=V(0, -4, 1.23), target=V(0, 0.0, 1.23), scale=0.385, res=(1000, 1100)),
    dict(name="thorax_lateral", sel="thorax", loc=V(4, 0, 1.23), target=V(0, 0.0, 1.23), scale=0.385, res=(1000, 1100)),
    dict(name="pelvis", sel="pelvis", loc=V(0, 4, 0.917), target=V(0, 0, 0.917), scale=0.34, res=(1000, 900)),
    dict(name="spine_lateral", sel="spine", loc=V(-4, 0, 1.17), target=V(0, 0.0, 1.17), scale=0.80, res=(500, 1300)),
    dict(name="hand_right", sel="hand_right", loc=V(0.192, 4, 0.74), target=V(0.192, 0, 0.74), scale=0.225, res=(800, 1100)),
    dict(name="foot_right", sel="foot_right", loc=V(0.090, 0.055, 4.0), target=V(0.090, 0.055, 0.03), scale=0.30, res=(800, 1100), top_down=True, up=(0, -1, 0)),
    dict(name="femur_right", sel="femur_right", loc=V(0.095, 4, 0.712), target=V(0.095, 0, 0.712), scale=0.52, res=(600, 1200)),
    dict(name="leg_right", sel="leg_right", loc=V(0.090, 4, 0.27), target=V(0.090, 0, 0.27), scale=0.45, res=(600, 1200)),
    dict(name="forearm_left", sel="forearm_left", loc=V(-0.185, 4, 0.972), target=V(-0.185, 0, 0.972), scale=0.335, res=(600, 1200)),
    dict(name="humerus_left", sel="humerus_left", loc=V(-0.185, 4, 1.258), target=V(-0.185, 0, 1.258), scale=0.385, res=(600, 1200)),
    dict(name="scapula_left", sel="scapula_left", loc=V(-0.110, -4, 1.28), target=V(-0.110, -0.05, 1.28), scale=0.36, res=(900, 1100)),
    dict(name="sacrum", sel="sacrum", loc=V(0, -4, 0.90), target=V(0, -0.02, 0.90), scale=0.22, res=(800, 900)),
]

BLOCKOUT_VIEW_NAMES = ("skull_anterior", "skull_lateral", "thorax_anterior",
                       "thorax_posterior", "thorax_lateral", "pelvis")
BLOCKOUT_SELECT = {
    "skull_anterior": {"BLOCK_Skull"},
    "skull_lateral": {"BLOCK_Skull"},
    "thorax_anterior": {"BLOCK_Thorax", "BLOCK_Spine"},
    "thorax_posterior": {"BLOCK_Thorax", "BLOCK_Spine"},
    "thorax_lateral": {"BLOCK_Thorax", "BLOCK_Spine"},
    "pelvis": {"BLOCK_Pelvis", "BLOCK_Spine"},
}

# The voxel model is built at 1.30 m; every review framing below is expressed
# for the original 1.70 m reference and scaled once here.
MODEL_SCALE = 1.30 / 1.70
for _v in FINAL_VIEWS:
    _v["loc"] = Vector((_v["loc"].x * MODEL_SCALE, _v["loc"].y * MODEL_SCALE, _v["loc"].z * MODEL_SCALE))
    _v["target"] = Vector((_v["target"].x * MODEL_SCALE, _v["target"].y * MODEL_SCALE, _v["target"].z * MODEL_SCALE))
    _v["scale"] = _v["scale"] * MODEL_SCALE


def region_of(obj):
    cs = obj.users_collection
    return cs[0].name if cs else ""


def selected_names(sel, objects):
    if sel == "all":
        return {o.name for o in objects}
    if sel == "skull":
        return {o.name for o in objects if region_of(o) == "Skull" and o.name != "Hyoid"}
    if sel == "thorax":
        return {o.name for o in objects if region_of(o) == "Thorax"}
    if sel == "pelvis":
        return {o.name for o in objects if o.name in ("OsCoxae.R", "OsCoxae.L", "Sacrum", "Coccyx")}
    if sel == "spine":
        return {o.name for o in objects
                if region_of(o) == "VertebralColumn" or o.name in ("Sacrum", "Coccyx")}
    if sel == "hand_right":
        skip = {"Clavicle.R", "Scapula.R", "Humerus.R", "Radius.R", "Ulna.R"}
        return {o.name for o in objects if region_of(o) == "UpperLimb.R" and o.name not in skip}
    if sel == "foot_right":
        skip = {"Femur.R", "Patella.R", "Tibia.R", "Fibula.R"}
        return {o.name for o in objects if region_of(o) == "LowerLimb.R" and o.name not in skip}
    if sel == "femur_right":
        return {"Femur.R"}
    if sel == "leg_right":
        return {"Tibia.R", "Fibula.R"}
    if sel == "forearm_left":
        return {"Radius.L", "Ulna.L"}
    if sel == "humerus_left":
        return {"Humerus.L"}
    if sel == "scapula_left":
        return {"Scapula.L"}
    if sel == "sacrum":
        return {"Sacrum", "Coccyx"}
    return set()


def setup_world(scene):
    world = bpy.data.worlds.get("ReviewWorld")
    if world is None:
        world = bpy.data.worlds.new("ReviewWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.62, 0.68, 0.76, 1.0)
        bg.inputs["Strength"].default_value = 0.24
    scene.world = world


def ensure_lights(scene):
    lights = {}
    specs = {
        "key": ((1.0, 0.88, 0.80), 480.0),
        "fill": ((0.78, 0.86, 1.0), 150.0),
        "rim": ((1.0, 0.95, 0.88), 300.0),
    }
    for name, (colour, power) in specs.items():
        lname = "ReviewLight_" + name
        data = bpy.data.lights.get(lname)
        if data is None:
            data = bpy.data.lights.new(lname, type="AREA")
            obj = bpy.data.objects.new(lname, data)
            bpy.context.scene.collection.objects.link(obj)
        else:
            obj = bpy.data.objects.get(lname)
        data.shape = "DISK"
        data.color = colour
        data.energy = power
        lights[name] = obj
    return lights


def place_lights(lights, view, right, up_cam, fwd):
    target = view["target"]
    R = max(view["scale"], 0.25)
    k = (R / 1.92) ** 2
    positions = {
        "key": target - fwd * (1.55 * R) + right * (1.25 * R) + up_cam * (1.00 * R),
        "fill": target - fwd * (1.20 * R) - right * (1.55 * R) + up_cam * (0.15 * R),
        "rim": target + fwd * (1.45 * R) - right * (0.35 * R) + up_cam * (1.30 * R),
    }
    base_power = {"key": 480.0, "fill": 85.0, "rim": 230.0}
    base_size = {"key": 0.85, "fill": 1.30, "rim": 0.95}
    for name, obj in lights.items():
        obj.location = positions[name]
        obj.data.energy = base_power[name] * k
        obj.data.size = max(0.06, base_size[name] * R)
        obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def render_view(scene, cam, lights, view, out_dir, samples):
    w, h = view["res"]
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    loc, target = view["loc"], view["target"]
    fwd = (target - loc).normalized()
    cam.location = loc
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = view["scale"]
    if view.get("top_down"):
        up_ref = Vector(view.get("up", (0, 1, 0)))
    else:
        up_ref = Vector((0, 0, 1))
    right = fwd.cross(up_ref)
    if right.length < 1e-6:
        right = Vector((1, 0, 0))
    right.normalize()
    up_cam = right.cross(fwd).normalized()
    # camera local axes: X = screen right, Y = screen up, -Z = view direction
    rot = Matrix(((right.x, up_cam.x, -fwd.x),
                  (right.y, up_cam.y, -fwd.y),
                  (right.z, up_cam.z, -fwd.z)))
    cam.rotation_euler = rot.to_euler()
    place_lights(lights, view, right, up_cam, fwd)
    path = os.path.join(out_dir, view["name"] + ".png")
    scene.render.filepath = path
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t0


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/review/raw")
    ap.add_argument("--mode", choices=("final", "blockout"), default="final")
    ap.add_argument("--samples", type=int, default=0)
    args = ap.parse_args(argv)
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.use_file_extension = True
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        pass
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    setup_world(scene)

    candidate_colls = [c for c in ("REF", "REVIEW", "CALIBRATION")]
    for cname in candidate_colls:
        c = bpy.data.collections.get(cname)
        if c is not None:
            c.hide_render = True
            
    # hide calibration/reference objects explicitly
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in meshes:
        if o.name.startswith("REF_") or o.name.startswith("CAL_"):
            o.hide_render = True
    # meshes eligible for the requested mode
    if args.mode == "blockout":
        pool = [o for o in meshes if o.name.startswith("BLOCK_")]
        views = [v for v in FINAL_VIEWS if v["name"] in BLOCKOUT_VIEW_NAMES]
        default_samples = 16
    else:
        pool = [o for o in meshes if not (o.name.startswith("REF_") or o.name.startswith("CAL_") or o.name.startswith("BLOCK_"))]
        views = FINAL_VIEWS
        default_samples = 24
    samples = args.samples or default_samples
    print("render mode", args.mode, "pool objects", len(pool), "views", len(views))

    cam_data = bpy.data.cameras.get("ReviewCamData") or bpy.data.cameras.new("ReviewCamData")
    cam = bpy.data.objects.get("ReviewCamRender")
    if cam is None:
        cam = bpy.data.objects.new("ReviewCamRender", cam_data)
        scene.collection.objects.link(cam)
    cam.data = cam_data
    scene.camera = cam
    lights = ensure_lights(scene)

    log = []
    for view in views:
        if args.mode == "blockout":
            names = BLOCKOUT_SELECT[view["name"]]
        else:
            names = selected_names(view["sel"], pool)
        counts = 0
        for o in pool:
            show = o.name in names
            o.hide_render = not show
            if show:
                counts += 1
        if counts == 0:
            log.append("WARN  %-18s no objects selected" % view["name"])
            print("WARN no objects for", view["name"])
            continue
        view2 = dict(view)
        if args.mode == "blockout":
            # lighter resolution for blockout gates
            w, h = view2["res"]
            view2["res"] = (max(600, int(w * 0.72)), max(600, int(h * 0.72)))
        dt = render_view(scene, cam, lights, view2, out_dir, samples)
        line = "OK    %-18s %3d objects  %5.1fs  %dx%d" % (
            view["name"], counts, dt, view2["res"][0], view2["res"][1])
        log.append(line)
        print(line)
    with open(os.path.join(out_dir, "render_log.txt"), "w") as f:
        f.write("\n".join(log) + "\n")
    print("renders done:", len(log))


if __name__ == "__main__":
    main()
