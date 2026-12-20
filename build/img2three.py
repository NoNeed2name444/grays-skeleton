"""Run the img2threejs repository's tools on the Gray's Skeleton plates.

img2threejs (github.com/img2threejs/img2threejs) builds procedural Three.js
models from orthographic silhouettes. This script feeds it two things:

1. visualHull descriptors for forge/stage3_build/visual_hull.py: the skull
   (anterior + lateral plates) and the thorax (anterior ribs + lateral depth
   envelope) on the ball lattice, resampled to at most 256x256 and expressed in
   img2threejs's image-axis convention (top: columns +x, rows +z; side: columns +z,
   rows -y with +y at the top) at the repository's maximum resolution (32 voxels
   per axis).
2. Comparison crops of the 0.5 mm build's front and side previews for
   forge/stage4_review/make_comparison_sheet.py.

Needs numpy + Pillow (for the silhouette masks). The img2threejs scripts
themselves are pure Python standard library and are cloned in the workflow.

Run:
  python3 build/img2three.py --out docs/img2threejs \
      --previews docs/ball/previews
"""
import os
import sys
import json
import argparse

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import ball_001 as B

MAXDIM = 256
RES = 32
TRI_BUDGET = 400000            # resolution**3 * 12 = 393216


def mask_strings(m):
    """Resample a bool mask so both dims are 4..256 and return binary rows."""
    h, w = m.shape
    s = min(1.0, MAXDIM / float(max(h, w)))
    nh, nw = max(4, int(round(h * s))), max(4, int(round(w * s)))
    im = Image.fromarray(m.astype(np.uint8) * 255).resize((nw, nh), Image.BOX)
    a = np.asarray(im).astype(np.float32) / 255.0
    a = a > 0.04
    return ["".join("1" if v else "0" for v in row) for row in a]


def bounds_of(nx, ny, nz, ox, oy, oz):
    mn = [ox / 1000.0, oy / 1000.0, oz / 1000.0]
    mx = [(ox + (nx - 1) * B.BALL) / 1000.0,
          (oy + (ny - 1) * B.BALL) / 1000.0,
          (oz + (nz - 1) * B.BALL) / 1000.0]
    return {"min": mn, "max": mx}


def skull_descriptor():
    z0, z1 = 1486.0, 1700.0
    H = B.cells(z1 - z0)
    fz, _ = B.grid("skull_anterior", H, flip=True)
    sz, _ = B.grid("skull_lateral", H, flip=True)
    Wx, Wy = fz.shape[1], sz.shape[1]
    # top view: columns +x, rows +z (row 0 = low z) == fz
    top = fz
    # side view: columns +z, rows -y (row 0 = high y) == flipud(lateral.T)
    side = np.flipud(sz.T)
    ox, oy, oz = B.ctr(Wx, 0.0), B.ctr(Wy, 0.0), B.zc(z0)
    return {
        "projection": "orthographic",
        "boundsSpace": "component-local",
        "bounds": bounds_of(Wx, Wy, H, ox, oy, oz),
        "resolution": RES,
        "triangleBudget": TRI_BUDGET,
        "views": [
            {"axis": "top", "confidence": 0.9, "mask": mask_strings(top)},
            {"axis": "side", "confidence": 0.85, "mask": mask_strings(side)},
        ],
        "hiddenRegions": ["the plate engraving is shading, not depth"],
    }


def thorax_descriptor():
    z0, z1 = 1082.0, 1332.0
    H = B.cells(z1 - z0)
    fz, _ = B.grid("thorax_anterior", H, flip=True, holes="all")
    lz, _ = B.grid("thorax_lateral", H, holes="all")
    Wx, Wy = fz.shape[1], lz.shape[1]
    top = fz
    env = np.zeros((Wy, H), dtype=bool)
    for iz in range(H):
        ys = np.where(lz[iz])[0]
        if len(ys):
            env[int(ys.min()):int(ys.max()) + 1, iz] = True
    side = np.flipud(env)
    ox, oy, oz = B.ctr(Wx, 0.0), B.ctr(Wy, 5.0), B.zc(z0)
    return {
        "projection": "orthographic",
        "boundsSpace": "component-local",
        "bounds": bounds_of(Wx, Wy, H, ox, oy, oz),
        "resolution": RES,
        "triangleBudget": TRI_BUDGET,
        "views": [
            {"axis": "top", "confidence": 0.9, "mask": mask_strings(top)},
            {"axis": "side", "confidence": 0.8, "mask": mask_strings(side)},
        ],
        "hiddenRegions": ["rib depth comes from the lateral plate envelope, not a section"],
    }


CROPS = {
    # name: (preview, box x0, y0, x1, y1) from the 700x1400 preview layout
    "skull_front": ("front", (270, 125, 435, 315)),
    "thorax_front": ("front", (205, 385, 495, 595)),
    "pelvis_front": ("front", (220, 640, 480, 805)),
    "hand_front": ("front", (440, 740, 560, 925)),
    "foot_front": ("front", (340, 1270, 495, 1375)),
    "spine_side": ("side", (280, 230, 420, 795)),
}


PLATES = ("Gray190_skull_anterior.png", "Gray112_thorax_anterior.png", "Gray220_hand_volar.png",
          "Gray111_vertebral_column_lateral.png", "Gray241_pelvis.png", "Gray268_foot_dorsal.png")
PLATES_DIR = os.path.join(HERE, "..", "reference", "plates")


def write_refs(out_dir):
    """Convert the reference plates to 8-bit RGB PNGs the sheet tool can decode."""
    refs = os.path.join(out_dir, "refs")
    os.makedirs(refs, exist_ok=True)
    for name in PLATES:
        im = Image.open(os.path.join(PLATES_DIR, name)).convert("RGB")
        im.save(os.path.join(refs, name))
        print("reference converted:", name, im.size)


def write_crops(previews_dir, crop_dir):
    os.makedirs(crop_dir, exist_ok=True)
    wrote = 0
    for name, (view, box) in CROPS.items():
        src = os.path.join(previews_dir, view + ".png")
        if not os.path.exists(src):
            continue
        im = Image.open(src).convert("RGB")
        if im.size != (700, 1400):
            # the crop boxes below are fractions of the preview layout
            fx = [box[0] / 700.0, box[1] / 1400.0, box[2] / 700.0, box[3] / 1400.0]
            im = im.crop((int(fx[0] * im.width), int(fx[1] * im.height),
                          int(fx[2] * im.width), int(fx[3] * im.height)))
        else:
            im = im.crop(box)
        im.save(os.path.join(crop_dir, name + ".png"))
        wrote += 1
    print("comparison crops written:", wrote, "from", previews_dir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/img2threejs")
    ap.add_argument("--previews", default="docs/ball/previews")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    for name, fn in (("skull", skull_descriptor), ("thorax", thorax_descriptor)):
        desc = fn()
        path = os.path.join(args.out, "visual_hull_%s.json" % name)
        with open(path, "w") as f:
            json.dump(desc, f)
        rows = len(desc["views"][0]["mask"])
        cols = len(desc["views"][0]["mask"][0])
        print("visualHull descriptor", name, "top mask %dx%d" % (rows, cols),
              "views", [v["axis"] for v in desc["views"]])
    preceding = args.previews if os.path.isdir(args.previews) else os.path.join(HERE, "..", "docs", "ball", "previews")
    write_crops(preceding, os.path.join(args.out, "crops"))
    write_refs(args.out)


if __name__ == "__main__":
    main()
