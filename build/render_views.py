"""Render review views of the skeleton with Cycles on the CPU.

    blender --background out/GraysSkeleton.blend --python build/render_views.py -- \
        --out out/review

Orthographic anterior, posterior, right lateral and a three-quarter view, plus
close-ups of the skull, thorax, hand and foot. Cycles is used because a
headless Linux runner has no OpenGL for Workbench.
"""

import argparse
import math
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

BODY_HEIGHT = 1.74
BODY_CENTRE = Vector((0.0, 0.0, 0.87))


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="out/review")
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--width", type=int, default=1100)
    p.add_argument("--height", type=int, default=1700)
    return p.parse_args(argv)


def setup_world():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'Filmic' if hasattr(scene.view_settings, "view_transform") else 'Standard'
    try:
        scene.view_settings.view_transform = 'AgX'
    except TypeError:
        scene.view_settings.view_transform = 'Standard'

    world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.050, 0.058, 1.0)
        bg.inputs[1].default_value = 1.0


def add_lights():
    def area(name, loc, rot, size, energy, colour=(1.0, 1.0, 1.0)):
        data = bpy.data.lights.new(name, 'AREA')
        data.size = size
        data.energy = energy
        data.color = colour
        ob = bpy.data.objects.new(name, data)
        ob.location = loc
        ob.rotation_euler = rot
        bpy.context.scene.collection.objects.link(ob)
        return ob

    area("Key", (-1.9, -2.4, 2.6), (math.radians(52), 0.0, math.radians(-38)),
         3.0, 900)
    area("Fill", (2.4, -1.9, 1.4), (math.radians(78), 0.0, math.radians(52)),
         3.5, 380, (0.86, 0.90, 1.0))
    area("Rim", (0.4, 2.6, 2.2), (math.radians(-58), 0.0, math.radians(8)),
         2.5, 520, (1.0, 0.96, 0.90))


def make_camera():
    data = bpy.data.cameras.new("ReviewCam")
    data.type = 'ORTHO'
    ob = bpy.data.objects.new("ReviewCam", data)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    return ob


def place_ortho(cam, azimuth_deg, centre, scale, elevation_deg=0.0, dist=6.0):
    """Point an orthographic camera at `centre` from an azimuth (0 = front)."""
    az = math.radians(azimuth_deg)
    el = math.radians(elevation_deg)
    direction = Vector((math.sin(az) * math.cos(el),
                        -math.cos(az) * math.cos(el),
                        math.sin(el)))
    cam.location = centre + direction * dist
    # look back at the centre
    look = (centre - cam.location).normalized()
    rot = look.to_track_quat('-Z', 'Y').to_euler()
    cam.rotation_euler = rot
    cam.data.ortho_scale = scale


VIEWS = [
    ("anterior", 0.0, 0.0, 1.90, BODY_CENTRE),
    ("posterior", 180.0, 0.0, 1.90, BODY_CENTRE),
    ("lateral", 90.0, 0.0, 1.90, BODY_CENTRE),
    ("threequarter", 34.0, 8.0, 1.90, BODY_CENTRE),
    ("skull_anterior", 0.0, 0.0, 0.28, Vector((0.0, 0.02, 1.60))),
    ("skull_lateral", 90.0, 0.0, 0.28, Vector((0.0, 0.02, 1.60))),
    ("thorax", 0.0, 0.0, 0.46, Vector((0.0, 0.01, 1.28))),
    ("hand", 0.0, 0.0, 0.26, Vector((0.18, 0.01, 0.79))),
    ("foot", 90.0, 0.0, 0.30, Vector((0.08, 0.02, 0.06))),
]


def main():
    args = parse_args()
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    log = []
    setup_world()
    bpy.context.scene.cycles.samples = args.samples
    add_lights()
    cam = make_camera()
    scene = bpy.context.scene

    for name, az, el, scale, centre in VIEWS:
        try:
            scene.render.resolution_x = args.width
            scene.render.resolution_y = args.height
            if name in ("skull_anterior", "skull_lateral", "hand", "foot"):
                scene.render.resolution_x = 1200
                scene.render.resolution_y = 1200
            elif name == "thorax":
                scene.render.resolution_x = 1200
                scene.render.resolution_y = 1300
            place_ortho(cam, az, centre, scale, el)
            scene.render.filepath = os.path.join(out_dir, "%s.png" % name)
            bpy.ops.render.render(write_still=True)
            log.append("OK    %s" % name)
        except Exception:
            log.append("FAIL  %s\n%s" % (name, traceback.format_exc()))
            print(log[-1])

    with open(os.path.join(out_dir, "render_log.txt"), "w") as fh:
        fh.write("\n".join(log) + "\n")
    print("\n".join(log))


main()
