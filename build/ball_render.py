"""Render the 0.5 mm ball skeleton GLB with Cycles (CPU, headless).

Imports the ball GLB as built by build/ball_skeleton.py and renders the same
orthographic review views as the voxel pipeline, plus a 1:1 macro of the balls.
Renders land as RGBA in --raw and are composited onto warm paper in --out.

Run:
  blender --background --factory-startup --python build/ball_render.py -- \
      --glb out/GraysSkeleton_0p5mm.glb --out out/render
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
import compose_review as CR

MODEL_H = 1.70          # metres, the ball model is built at full size


def V(x, y, z):
    return Vector((x, y, z))


# name prefix tests: (name, region) -> bool
def is_all(name, region):
    return True


def is_skull(name, region):
    return region == "Skull" or name.startswith("Skull")


def is_thorax(name, region):
    return region == "Thorax" or name.startswith(("Rib.", "Thorax")) or name == "Sternum"


def is_pelvis(name, region):
    return name in ("OsCoxae.R", "OsCoxae.L", "Sacrum", "Coccyx")


SPINE_NAMES = set(["C%d" % i for i in range(1, 8)] + ["T%d" % i for i in range(1, 13)]
                   + ["L%d" % i for i in range(1, 6)] + ["Sacrum", "Coccyx"])


def is_spine(name, region):
    return region == "VertebralColumn" or name in SPINE_NAMES


def is_hand_right(name, region):
    return name in ("Carpals.R", "Metacarpals.R", "Phalanges.R")


def is_foot_right(name, region):
    return name in ("Tarsals.R", "Metatarsals.R", "Phalanges.R")


def is_femur_right(name, region):
    return name == "Femur.R"


def is_leg_right(name, region):
    return name in ("Tibia.R", "Fibula.R")


def is_forearm_left(name, region):
    return name in ("Radius.L", "Ulna.L")


def is_humerus_left(name, region):
    return name == "Humerus.L"


def is_scapula_left(name, region):
    return name == "Scapula.L"


def is_ribs(name, region):
    return name.startswith("Rib.") or name == "Sternum"


VIEWS = [
    dict(name="anterior", sel=is_all, loc=V(0, 5, 0.85), target=V(0, 0, 0.85),
         scale=1.92, res=(1000, 1550)),
    dict(name="posterior", sel=is_all, loc=V(0, -5, 0.85), target=V(0, 0, 0.85),
         scale=1.92, res=(1000, 1550)),
    dict(name="lateral", sel=is_all, loc=V(-5, 0, 0.85), target=V(0, 0, 0.85),
         scale=1.92, res=(1000, 1550)),
    dict(name="threequarter", sel=is_all, loc=V(3.0, 4.2, 1.85), target=V(0, 0, 0.85),
         scale=1.92, res=(1000, 1550)),
    dict(name="skull_anterior", sel=is_skull, loc=V(0, 4, 1.60), target=V(0, 0, 1.60),
         scale=0.245, res=(1000, 1050)),
    dict(name="skull_lateral", sel=is_skull, loc=V(-4, 0, 1.60), target=V(0, 0, 1.60),
         scale=0.245, res=(1000, 1050)),
    dict(name="thorax_anterior", sel=is_thorax, loc=V(0, 4, 1.23), target=V(0, 0, 1.23),
         scale=0.385, res=(1000, 1100)),
    dict(name="thorax_posterior", sel=is_thorax, loc=V(0, -4, 1.23), target=V(0, 0, 1.23),
         scale=0.385, res=(1000, 1100)),
    dict(name="thorax_lateral", sel=is_thorax, loc=V(4, 0, 1.23), target=V(0, 0, 1.23),
         scale=0.385, res=(1000, 1100)),
    dict(name="ribs_threequarter", sel=is_ribs, loc=V(2.6, 3.4, 1.55), target=V(0, 0, 1.22),
         scale=0.40, res=(1000, 900)),
    dict(name="pelvis", sel=is_pelvis, loc=V(0, 4, 0.917), target=V(0, 0, 0.917),
         scale=0.34, res=(1000, 900)),
    dict(name="pelvis_side", sel=is_pelvis, loc=V(-4, 0, 0.917), target=V(0, 0, 0.917),
         scale=0.34, res=(1000, 900)),
    dict(name="spine_lateral", sel=is_spine, loc=V(-4, 0, 1.17), target=V(0, 0, 1.17),
         scale=0.80, res=(500, 1300)),
    dict(name="hand_right", sel=is_hand_right, loc=V(0.192, 4, 0.74), target=V(0.192, 0, 0.74),
         scale=0.225, res=(800, 1100)),
    dict(name="foot_right", sel=is_foot_right, loc=V(0.090, 4, 0.03), target=V(0.090, 0, 0.03),
         scale=0.30, res=(800, 700)),
    dict(name="foot_top", sel=is_foot_right, loc=V(0.090, 0.055, 4.0), target=V(0.090, 0.055, 0.03),
         scale=0.30, res=(800, 1100), top_down=True, up=(0, -1, 0)),
    dict(name="femur_right", sel=is_femur_right, loc=V(0.095, 4, 0.712), target=V(0.095, 0, 0.712),
         scale=0.52, res=(600, 1200)),
    dict(name="leg_right", sel=is_leg_right, loc=V(0.090, 4, 0.27), target=V(0.090, 0, 0.27),
         scale=0.45, res=(600, 1200)),
    dict(name="forearm_left", sel=is_forearm_left, loc=V(-0.185, 4, 0.972), target=V(-0.185, 0, 0.972),
         scale=0.335, res=(600, 1200)),
    dict(name="humerus_left", sel=is_humerus_left, loc=V(-0.185, 4, 1.258), target=V(-0.185, 0, 1.258),
         scale=0.385, res=(600, 1200)),
    dict(name="scapula_left", sel=is_scapula_left, loc=V(-0.110, -4, 1.28), target=V(-0.110, -0.05, 1.28),
         scale=0.36, res=(900, 1100)),
    dict(name="balls_macro", sel=is_humerus_left, loc=V(-0.168, 4, 1.398), target=V(-0.168, 0, 1.398),
         scale=0.024, res=(900, 900)),
]


def setup_scene(scene):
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
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    world = bpy.data.worlds.new("BallWorld") if not bpy.data.worlds else bpy.data.worlds[0]
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.62, 0.68, 0.76, 1.0)
        bg.inputs["Strength"].default_value = 0.26
    scene.world = world


def ensure_lights(scene):
    lights = {}
    for name, colour in (("key", (1.0, 0.88, 0.80)), ("fill", (0.78, 0.86, 1.0)),
                         ("rim", (1.0, 0.95, 0.88))):
        lname = "BallLight_" + name
        data = bpy.data.lights.get(lname)
        if data is None:
            data = bpy.data.lights.new(lname, type="AREA")
            obj = bpy.data.objects.new(lname, data)
            scene.collection.objects.link(obj)
        else:
            obj = bpy.data.objects.get(lname)
        data.shape = "DISK"
        data.color = colour
        lights[name] = obj
    return lights


def place_lights(lights, view, right, up_cam, fwd):
    target = view["target"]
    R = max(view["scale"], 0.02)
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
        obj.data.size = max(0.004, base_size[name] * R)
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
    up_ref = Vector(view.get("up", (0, 0, 1))) if view.get("top_down") else Vector((0, 0, 1))
    right = fwd.cross(up_ref)
    if right.length < 1e-6:
        right = Vector((1, 0, 0))
    right.normalize()
    up_cam = right.cross(fwd).normalized()
    rot = Matrix(((right.x, up_cam.x, -fwd.x),
                  (right.y, up_cam.y, -fwd.y),
                  (right.z, up_cam.z, -fwd.z)))
    cam.rotation_euler = rot.to_euler()
    place_lights(lights, view, right, up_cam, fwd)
    scene.render.filepath = os.path.join(out_dir, view["name"] + ".png")
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t0


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--glb", default="out/GraysSkeleton_0p5mm.glb")
    ap.add_argument("--out", default="out/render")
    ap.add_argument("--raw", default="out/render/raw")
    ap.add_argument("--samples", type=int, default=24)
    args = ap.parse_args(argv)

    glb = os.path.abspath(args.glb)
    if not os.path.exists(glb):
        raise SystemExit("missing GLB: " + glb)
    out_dir = os.path.abspath(args.out)
    raw_dir = os.path.abspath(args.raw)
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(raw_dir, exist_ok=True)

    scene = bpy.context.scene
    setup_scene(scene)
    bpy.ops.import_scene.gltf(filepath=glb)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    print("imported meshes:", len(meshes))
    tris = 0
    for o in meshes:
        o.hide_render = False
        me = o.data
        if len(me.polygons):
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            me.update()
        tris += len(me.polygons)
    print("triangles:", tris)

    region_of = {}
    for o in meshes:
        region_of[o.name] = (o.get("region") or "")

    cam_data = bpy.data.cameras.get("BallCamData") or bpy.data.cameras.new("BallCamData")
    cam = bpy.data.objects.get("BallCam")
    if cam is None:
        cam = bpy.data.objects.new("BallCam", cam_data)
        scene.collection.objects.link(cam)
    cam.data = cam_data
    scene.camera = cam
    lights = ensure_lights(scene)

    log = []
    for view in VIEWS:
        sel = view["sel"]
        count = 0
        for o in meshes:
            show = bool(sel(o.name, region_of.get(o.name, "")))
            o.hide_render = not show
            count += 1 if show else 0
        if count == 0:
            log.append("WARN  %-18s no objects" % view["name"])
            print("WARN no objects for", view["name"])
            continue
        dt = render_view(scene, cam, lights, view, raw_dir, args.samples)
        line = "OK    %-18s %3d objects %5.1fs %dx%d" % (view["name"], count, dt,
                                                          view["res"][0], view["res"][1])
        log.append(line)
        print(line)
    with open(os.path.join(raw_dir, "render_log.txt"), "w") as f:
        f.write("\n".join(log) + "\n")

    # composite onto warm paper so the pages match the rest of the review set
    from PIL import Image
    for fn in sorted(os.listdir(raw_dir)):
        if not fn.endswith(".png"):
            continue
        img = Image.open(os.path.join(raw_dir, fn)).convert("RGBA")
        bg = Image.new("RGBA", img.size, (*CR.PAPER, 255))
        Image.alpha_composite(bg, img).convert("RGB").save(os.path.join(out_dir, fn))
    print("renders done:", len(log))


if __name__ == "__main__":
    main()
