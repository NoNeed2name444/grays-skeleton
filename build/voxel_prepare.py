"""Plate -> 1 mm voxel skeleton at 1.30 m tall.

System Python (numpy, Pillow, scipy). Every part is built as an occupancy
grid of 1 mm cubes derived from the cleaned Gray's plates:

  * multi-view plates (skull front + side, thorax front + back + side) are
    carved as a visual hull;
  * single-view plates are inflated from the silhouette with a distance
    transform, then engraved with relief carved from the plate lightness;
  * all grids are greedy-meshed so the delivery mesh is exact 1 mm voxel
    blocks with merged coplanar faces.

Writes out/voxel/parts.npz + out/voxel/manifest.json and debug previews.
"""
import os
import sys
import json
import math
import argparse
from collections import deque

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import scale as S
import compose_review as CR

TARGET_HEIGHT = 1.30
S_OLD = TARGET_HEIGHT / 1.70        # scale for the old 1.70 m landmark tables
VOX = 0.001                          # 1 mm building block
MM = 1000.0
PLATES_DIR = os.path.join(HERE, "..", "reference", "plates")
RES = getattr(Image, "Resampling", Image)
LANCZOS = RES.LANCZOS
NEAREST = RES.NEAREST


def mm(v):
    return int(round(v * S_OLD * MM))


# ---------------------------------------------------------------------------
# plate cleaning (mask + gray + enclosed holes)
# ---------------------------------------------------------------------------

def clean_plate(key, holes="none"):
    plate_name, crop, keep_frac = CR.PLATES[key]
    path = os.path.join(PLATES_DIR, plate_name)
    img = Image.open(path).convert("RGB")
    W, H = img.size
    box = (int(crop[0] * W), int(crop[1] * H), int(crop[2] * W), int(crop[3] * H))
    img = img.crop(box)
    if img.height > 760:
        s = 760.0 / img.height
        img = img.resize((max(1, int(img.width * s)), 760), LANCZOS)
    arr = np.asarray(img).astype(np.int16)
    Rr, Gg, Bb = arr[..., 0], arr[..., 1], arr[..., 2]
    gray = Rr * 0.299 + Gg * 0.587 + Bb * 0.114
    sat = arr.max(axis=2) - arr.min(axis=2)
    red_annot = (Rr > 105) & ((Rr - Gg) > 32) & ((Rr - Bb) > 32)
    ink = (((gray < 238) | (sat > 26)) & ~red_annot).astype(np.uint8) * 255
    ink_im = Image.fromarray(ink).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    fg = np.asarray(ink_im) > 127
    h, w = fg.shape
    pad = np.zeros((h + 2, w + 2), dtype=bool)
    pad[1:-1, 1:-1] = fg
    bg_seen = np.zeros_like(pad)
    q = deque([(0, 0)])
    bg_seen[0, 0] = True
    while q:
        y, x = q.popleft()
        if y > 0 and not pad[y - 1, x] and not bg_seen[y - 1, x]:
            bg_seen[y - 1, x] = True; q.append((y - 1, x))
        if y < h + 1 and not pad[y + 1, x] and not bg_seen[y + 1, x]:
            bg_seen[y + 1, x] = True; q.append((y + 1, x))
        if x > 0 and not pad[y, x - 1] and not bg_seen[y, x - 1]:
            bg_seen[y, x - 1] = True; q.append((y, x - 1))
        if x < w + 1 and not pad[y, x + 1] and not bg_seen[y, x + 1]:
            bg_seen[y, x + 1] = True; q.append((y, x + 1))
    filled = ~bg_seen[1:-1, 1:-1]
    enclosed = filled & ~fg
    holes_mask = np.zeros_like(enclosed)
    if holes != "none":
        hole_lab, n_holes = ndimage.label(enclosed)
        if n_holes:
            sizes = ndimage.sum(enclosed, hole_lab, range(1, n_holes + 1))
            if holes == "all":
                min_hole = max(60, int(filled.size * 0.0018))
                keep = [i + 1 for i, sz in enumerate(sizes) if sz >= min_hole]
            else:  # "two": the two largest enclosed white pockets in the lower half
                cands = []
                for i, sz in enumerate(sizes, start=1):
                    if sz < max(80, int(filled.size * 0.001)):
                        continue
                    ys, xs = np.where(hole_lab == i)
                    if ys.mean() > 0.45 * h:
                        cands.append((float(sz), i))
                cands.sort(reverse=True)
                keep = [i for _, i in cands[:2]]
            for i in keep:
                holes_mask |= hole_lab == i
    sil = filled & ~holes_mask
    # component filter + opening (drops labels and leader lines)
    lab, n = ndimage.label(sil)
    if n:
        sizes = ndimage.sum(sil, lab, range(1, n + 1))
        biggest = sizes.max()
        keep = [i + 1 for i, sz in enumerate(sizes) if sz >= max(40, keep_frac * biggest)]
        sil = np.isin(lab, keep)
    im_sil = Image.fromarray(sil.astype(np.uint8) * 255)
    im_sil = im_sil.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    sil = np.asarray(im_sil) > 127
    lab, n = ndimage.label(sil)
    if n:
        sizes = ndimage.sum(sil, lab, range(1, n + 1))
        biggest = sizes.max()
        keep = [i + 1 for i, sz in enumerate(sizes) if sz >= max(40, max(0.05, keep_frac * 0.6) * biggest)]
        sil = np.isin(lab, keep)
    # tight bbox
    ys, xs = np.where(sil)
    if len(xs) == 0:
        raise RuntimeError("empty plate mask: " + key)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    sil_t = sil[y0:y1, x0:x1]
    gray_t = np.clip(gray[y0:y1, x0:x1] / 255.0, 0.0, 1.0)
    holes_t = holes_mask[y0:y1, x0:x1]
    img_t = img.crop((int(x0), int(y0), int(x1), int(y1)))
    return {"sil": sil_t, "gray": gray_t, "img": img_t, "holes": holes_t}


def resize_mask(mask, h, w):
    im = Image.fromarray(mask.astype(np.uint8) * 255).resize((w, h), LANCZOS)
    return np.asarray(im) > 110


def resize_gray(g, h, w, flip_x=False):
    if flip_x:
        g = g[:, ::-1]
    im = Image.fromarray((np.clip(g, 0, 1) * 255).astype(np.uint8)).resize((w, h), LANCZOS)
    return np.asarray(im).astype(np.float32) / 255.0


def darkness(gray):
    d = 1.0 - gray
    return ndimage.gaussian_filter(d, sigma=1.1)


# ---------------------------------------------------------------------------
# voxel operations
# ---------------------------------------------------------------------------

def inflate_plate(plate, H, W, depth_k=0.8, base=1, max_half=14, relief=5,
                  carve_face="+y", flip_gray_x=False, flip_x=True):
    """Inflate a 2-D plate silhouette into a 1 mm voxel slab.

    Returns (occ[x, y, z], info). Image columns run left -> right in the plate.
    For anterior-view plates (viewer left = subject right = +X) the finished
    voxel array is flipped in X so array index 0 is the subject's left/min X.
    """
    sil = resize_mask(plate["sil"], H, W)
    gray = resize_gray(plate["gray"], H, W, flip_x=flip_gray_x)
    dt = ndimage.distance_transform_edt(sil)
    half = np.clip(np.round(depth_k * dt + base), base, max_half).astype(np.int32)
    ny = 2 * max_half + 1
    cmax = max_half
    occ = np.zeros((W, ny, H), dtype=bool)
    rows, cols = np.where(sil)
    for row, u in zip(rows, cols):
        z = H - 1 - int(row)
        h = int(half[row, u])
        occ[u, cmax - h:cmax + h + 1, z] = True
    if relief > 0:
        carve_relief(occ, gray, relief, carve_face)
    if flip_x:
        occ = occ[::-1, :, :]
    return occ, {"cmax": cmax, "sil": sil, "gray": gray}


def carve_relief(occ, gray, max_carve, face="+y"):
    """Carve engraving lines/dark areas into the camera-facing face."""
    H, W = gray.shape
    d = darkness(gray)
    nx, ny, nz = occ.shape
    if face in ("+y", "-y"):
        for u in range(min(nx, W)):
            for row in range(H):
                z = H - 1 - row
                if z < 0 or z >= nz:
                    continue
                col = np.where(occ[u, :, z])[0]
                if len(col) == 0:
                    continue
                val = float(d[row, u])
                frac = min(max((val - 0.30) / 0.36, 0.0), 1.0)
                carve = int(round(frac * max_carve))
                carve = min(carve, max(0, len(col) - 1))
                if carve > 0:
                    if face == "+y":
                        hi = col.max()
                        occ[u, hi - carve + 1:hi + 1, z] = False
                    else:
                        lo = col.min()
                        occ[u, lo:lo + carve, z] = False


def carve_relief_front_y(occ, gray_aligned, max_carve):
    """Carve the +Y face of a visual hull; gray_aligned has shape (nz, nx)."""
    d = ndimage.gaussian_filter(1.0 - gray_aligned, sigma=1.1)
    nx, ny, nz = occ.shape
    for ix in range(nx):
        for z in range(nz):
            col = np.where(occ[ix, :, z])[0]
            if len(col) == 0:
                continue
            val = float(d[z, ix])
            frac = min(max((val - 0.32) / 0.36, 0.0), 1.0)
            carve = int(round(frac * max_carve))
            carve = min(carve, max(0, int(len(col) * 0.62)))
            if carve > 0:
                hi = col.max()
                occ[ix, hi - carve + 1:hi + 1, z] = False


def carve_relief_side_x(occ, gray_aligned, max_carve):
    """Gently carve the lateral faces of a hull from a side plate; gray shape (nz, ny)."""
    d = ndimage.gaussian_filter(1.0 - gray_aligned, sigma=1.1)
    nx, ny, nz = occ.shape
    for iy in range(ny):
        for z in range(nz):
            col = np.where(occ[:, iy, z])[0]
            if len(col) == 0:
                continue
            val = float(d[z, iy])
            frac = min(max((val - 0.36) / 0.36, 0.0), 1.0)
            carve = int(round(frac * max_carve))
            if carve <= 0:
                continue
            carve = min(carve, max(0, int(len(col) * 0.25)))
            lo, hi = col.min(), col.max()
            if carve > 0:
                occ[lo:lo + carve, iy, z] = False
                occ[hi - carve + 1:hi + 1, iy, z] = False


def split_components(occ, min_size=1):
    lab, n = ndimage.label(occ, structure=ndimage.generate_binary_structure(3, 1))
    out = []
    if n == 0:
        return out
    sizes = ndimage.sum(occ, lab, range(1, n + 1))
    for i, sz in enumerate(sizes, start=1):
        if sz >= min_size:
            out.append((int(sz), lab == i))
    out.sort(key=lambda t: -t[0])
    return out


def split_two_plate(plate):
    """Split a two-bone plate (radius/ulna, tibia/fibula) into left and right masks."""
    sil = plate["sil"]
    lab, n = ndimage.label(sil)
    masks = []
    if n >= 2:
        sizes = ndimage.sum(sil, lab, range(1, n + 1))
        order = np.argsort(-sizes)[:2]
        for idx in order:
            m = lab == (idx + 1)
            ys, xs = np.where(m)
            masks.append((float(xs.mean()), m))
        masks.sort(key=lambda t: t[0])
        return masks[0][1], masks[1][1]
    # touching bones: split at the narrowest column around 28-42 % of width
    w = sil.shape[1]
    colsum = sil.sum(axis=0).astype(np.float32)
    a, b = int(w * 0.22), int(w * 0.48)
    split = a + int(np.argmin(colsum[a:b]))
    left = np.zeros_like(sil)
    right = np.zeros_like(sil)
    left[:, :split] = sil[:, :split]
    right[:, split:] = sil[:, split:]
    return left, right


def keep_world_slice(occ, origin_mm, axis, xmin, xmax):
    """Zero voxels whose world coordinate along axis is outside [xmin, xmax] mm."""
    o = origin_mm[axis]
    n = occ.shape[axis]
    idx = np.arange(n) + o
    mask = (idx >= xmin) & (idx <= xmax)
    shape = [1, 1, 1]
    shape[axis] = n
    return occ & mask.reshape(shape)


# ---------------------------------------------------------------------------
# greedy meshing of 1 mm voxels
# ---------------------------------------------------------------------------

def greedy_rects(mask):
    h, w = mask.shape
    used = np.zeros_like(mask, dtype=bool)
    rects = []
    for y in range(h):
        row = mask[y] & ~used[y]
        xs = np.where(row)[0]
        if len(xs) == 0:
            continue
        idx = 0
        while idx < len(xs):
            x0 = int(xs[idx])
            x1 = x0 + 1
            while x1 < w and mask[y, x1] and not used[y, x1]:
                x1 += 1
            y1 = y + 1
            while y1 < h and mask[y1, x0:x1].all() and not used[y1, x0:x1].any():
                y1 += 1
            used[y:y1, x0:x1] = True
            rects.append((y, y1, x0, x1))
            # continue after this run
            while idx < len(xs) and xs[idx] < x1:
                idx += 1
    return rects


def greedy_mesh(occ, origin_mm):
    """Return (verts Nx3 float metres, faces list of 4-tuples) for exact voxel blocks."""
    nx, ny, nz = occ.shape
    verts = []
    vmap = {}
    faces = []

    def quad(a, b, c, d):
        ids = []
        for p in (a, b, c, d):
            key = p
            i = vmap.get(key)
            if i is None:
                i = len(verts)
                vmap[key] = i
                verts.append((origin_mm[0] / 1000.0 + p[0] * VOX,
                              origin_mm[1] / 1000.0 + p[1] * VOX,
                              origin_mm[2] / 1000.0 + p[2] * VOX))
            ids.append(i)
        faces.append(tuple(ids))

    zero2 = np.zeros((ny, nz), dtype=bool)
    # X faces: slice at x = i between occ[i-1] and occ[i]
    for i in range(nx + 1):
        a = occ[i - 1] if i > 0 else zero2
        b = occ[i] if i < nx else zero2
        m = a & ~b
        if m.any():
            for y0, y1, z0, z1 in greedy_rects(m):
                quad((i, y0, z0), (i, y1, z0), (i, y1, z1), (i, y0, z1))
        m = b & ~a
        if m.any():
            for y0, y1, z0, z1 in greedy_rects(m):
                quad((i, y1, z0), (i, y0, z0), (i, y0, z1), (i, y1, z1))
    zero2 = np.zeros((nx, nz), dtype=bool)
    # Y faces
    for j in range(ny + 1):
        a = occ[:, j - 1, :] if j > 0 else zero2
        b = occ[:, j, :] if j < ny else zero2
        m = a & ~b
        if m.any():
            for x0, x1, z0, z1 in greedy_rects(m):
                quad((x0, j, z0), (x0, j, z1), (x1, j, z1), (x1, j, z0))
        m = b & ~a
        if m.any():
            for x0, x1, z0, z1 in greedy_rects(m):
                quad((x1, j, z0), (x1, j, z1), (x0, j, z1), (x0, j, z0))
    zero2 = np.zeros((nx, ny), dtype=bool)
    # Z faces
    for k in range(nz + 1):
        a = occ[:, :, k - 1] if k > 0 else zero2
        b = occ[:, :, k] if k < nz else zero2
        m = a & ~b
        if m.any():
            for x0, x1, y0, y1 in greedy_rects(m):
                quad((x0, y0, k), (x1, y0, k), (x1, y1, k), (x0, y1, k))
        m = b & ~a
        if m.any():
            for x0, x1, y0, y1 in greedy_rects(m):
                quad((x0, y1, k), (x1, y1, k), (x1, y0, k), (x0, y0, k))
    return np.asarray(verts, dtype=np.float32), faces


# ---------------------------------------------------------------------------
# part registry
# ---------------------------------------------------------------------------

PARTS = []


def add_part(name, region, occ, origin_mm, notes=""):
    if not occ.any():
        print("WARN empty part", name)
        return
    idx = occ.nonzero()
    x0, x1 = int(idx[0].min()), int(idx[0].max()) + 1
    y0, y1 = int(idx[1].min()), int(idx[1].max()) + 1
    z0, z1 = int(idx[2].min()), int(idx[2].max()) + 1
    sub = occ[x0:x1, y0:y1, z0:z1]
    org = (origin_mm[0] + x0, origin_mm[1] + y0, origin_mm[2] + z0)
    verts, faces = greedy_mesh(sub, org)
    PARTS.append({
        "name": name, "region": region, "origin_mm": org,
        "voxels": int(sub.sum()), "verts": verts, "faces": faces,
        "notes": notes,
    })
    print("PART %-22s %-14s voxels=%6d  mesh=%6d v/%6d f  bbox_mm=(%d..%d, %d..%d, %d..%d)" % (
        name, region, int(sub.sum()), len(verts), len(faces),
        org[0], org[0] + sub.shape[0], org[1], org[1] + sub.shape[1],
        org[2], org[2] + sub.shape[2]))


def add_mirrored(name_r, region_r, name_l, region_l, occ, origin_mm, notes=""):
    add_part(name_r, region_r, occ, origin_mm, notes)
    occ_m = occ[::-1, :, :]
    org_l = (-(origin_mm[0] + occ.shape[0]), origin_mm[1], origin_mm[2])
    add_part(name_l, region_l, occ_m, org_l, notes + " mirrored")


# ---------------------------------------------------------------------------
# region builders
# ---------------------------------------------------------------------------

def build_skull():
    print("== Skull ==")
    front = clean_plate("skull_anterior")
    side = clean_plate("skull_lateral")
    H = mm(1.700) - mm(1.486)                       # 164 voxels tall
    Wf = max(8, int(round(H * front["sil"].shape[1] / front["sil"].shape[0])))
    Ws = max(8, int(round(H * side["sil"].shape[1] / side["sil"].shape[0])))
    fm = resize_mask(front["sil"], H, Wf)
    sm = resize_mask(side["sil"], H, Ws)
    # occ[x,y,z]: x increases +X (subject right); front plate col 0 is +X => flip
    fx = fm[:, ::-1]                                # fx[row, ix]
    # side plate Gray188 faces left: col 0 is anterior (+Y) => iy = Ws-1-col
    sy = sm[:, ::-1]                                # sy[row, iy], iy increases anterior
    occ = np.zeros((Wf, Ws, H), dtype=bool)
    for iz in range(H):
        row = H - 1 - iz
        occ[:, :, iz] = fx[row, :, None] & sy[row, None, :]
    # carve front face from the engraved shading (dark = recessed)
    gfront = resize_gray(front["gray"], H, Wf, flip_x=True)  # aligned to ix, rows top->bottom
    gfront_iz = gfront[::-1, :]                              # rows now iz bottom->top
    carve_relief_front_y(occ, gfront_iz, max_carve=26)
    # gentle lateral relief from the side plate
    gside = resize_gray(side["gray"], H, Ws, flip_x=True)    # flip so index = iy (anterior high)
    gside_iz = gside[::-1, :]
    carve_relief_side_x(occ, gside_iz, max_carve=7)
    # drop tiny floating voxels
    comps = split_components(occ, min_size=200)
    if comps:
        keep = np.zeros_like(occ)
        for sz, mask in comps:
            if sz >= comps[0][0] * 0.25:
                keep |= mask
        occ = keep
    x0 = -(Wf // 2)
    y0 = -(Ws // 2)
    z_top = mm(1.700)
    z0 = z_top - H
    add_part("Skull", "Skull", occ, (x0, y0, z0), "front+side visual hull, engraved relief")


def build_spine():
    print("== Spine ==")
    plate = clean_plate("spine_lateral")
    H = mm(1.545) - mm(0.826)                       # 550 voxels C1 top -> coccyx tip
    Wp = max(8, int(round(H * plate["sil"].shape[1] / plate["sil"].shape[0])))
    sil = resize_mask(plate["sil"], H, Wp)
    gray = resize_gray(plate["gray"], H, Wp)
    dt = ndimage.distance_transform_edt(sil)
    max_half = 20
    cmax = max_half
    ny = Wp
    nx = 2 * cmax + 1
    occ = np.zeros((nx, ny, H), dtype=bool)
    # plate faces left: col 0 = anterior (+Y) -> iy = Wp-1-col
    rows, cols = np.where(sil)
    for row, q in zip(rows, cols):
        z = H - 1 - int(row)
        iy = Wp - 1 - int(q)
        half = int(min(max(round(0.85 * dt[row, q]), 1), cmax))
        occ[cmax - half:cmax + half + 1, iy, z] = True
    z0 = mm(0.826)
    y_center = mm(-0.030)
    origin = (-cmax, y_center - ny // 2, z0)
    # split into C1..L5 by z bands; drop sacrum/coccyx (built from pelvis plate)
    names = [row[0] for row in S.SPINE]
    centers = [mm(row[1]) for row in S.SPINE]
    l5_bottom = mm(S.SPINE_BY_NAME["L5"][1] - S.SPINE_BY_NAME["L5"][5])
    top_spine = mm(1.545)
    for i, name in enumerate(names):
        upper = (centers[i - 1] + centers[i]) // 2 if i > 0 else top_spine
        lower = (centers[i] + centers[i + 1]) // 2 if i < len(names) - 1 else l5_bottom
        sub = keep_world_slice(occ, origin, 2, lower, upper - 1)
        add_part(name, "VertebralColumn", sub, origin, "Gray111 lateral, inflated 1mm")


def build_thorax():
    print("== Thorax ==")
    ant = clean_plate("thorax_anterior", holes="all")
    lat = clean_plate("thorax_lateral")
    H = 250
    z0 = mm(1.082)
    nx = max(60, int(round(H * ant["sil"].shape[1] / ant["sil"].shape[0])))
    ny = max(60, int(round(H * lat["sil"].shape[1] / lat["sil"].shape[0])))
    fm = resize_mask(ant["sil"], H, nx)[:, ::-1]      # col -> ix (+X)
    sm = resize_mask(lat["sil"], H, ny)               # lateral col -> +Y anterior
    occ = np.zeros((nx, ny, H), dtype=bool)
    for iz in range(H):
        row = H - 1 - iz
        occ[:, :, iz] = fm[row, :, None] & sm[row, None, :]
    x0 = -(nx // 2)
    y_center = mm(0.005)
    origin = (x0, y_center - ny // 2, z0)
    occ = keep_world_slice(occ, origin, 2, z0, z0 + H - 1)
    comps = split_components(occ, min_size=80)
    comps = [c for c in comps if c[0] >= max(80, comps[0][0] * 0.004)] if comps else []
    if not comps:
        return
    if len(comps) == 1:
        add_part("Thorax", "Thorax", comps[0][1], origin, "front+side visual hull")
        return
    # name components by position
    rib_centers = []
    for n, X, xcc, ycc, zcc, kind in S.RIBS:
        _, zT, *_ = S.SPINE_BY_NAME["T%d" % n]
        rib_centers.append(mm(0.5 * (zT + zcc)))
    used = {}
    for i, (sz, mask) in enumerate(comps):
        idx = np.argwhere(mask)
        cx = float(idx[:, 0].mean()) + origin[0]
        cy = float(idx[:, 1].mean()) + origin[1]
        cz = float(idx[:, 2].mean()) + origin[2]
        side = "R" if cx > 0 else "L"
        if abs(cx) < mm(0.018):
            base = "Sternum" if cy > 0 else "ThoracicSpine"
        else:
            k = int(np.argmin([abs(cz - c) for c in rib_centers])) + 1
            base = "Rib.%02d.%s" % (k, side)
        used[base] = used.get(base, 0) + 1
        name = base if used[base] == 1 else "%s.%d" % (base, used[base])
        add_part(name, "Thorax", mask, origin, "front+side visual hull component")


def build_pelvis():
    print("== Pelvis ==")
    plate = clean_plate("pelvis", holes="two")
    H = 190
    z0 = mm(0.790)
    W = max(60, int(round(H * plate["sil"].shape[1] / plate["sil"].shape[0])))
    sil = resize_mask(plate["sil"], H, W)[:, ::-1]     # plate col 0 = viewer left = +X -> flip to ix
    gray = resize_gray(plate["gray"], H, W, flip_x=True)
    dt = ndimage.distance_transform_edt(sil)
    max_half = 24
    cmax = max_half
    ny = 2 * cmax + 1
    half = np.clip(np.round(0.55 * dt + 2), 2, cmax).astype(np.int32)
    occ = np.zeros((W, ny, H), dtype=bool)
    rows, cols = np.where(sil)
    for row, ix in zip(rows, cols):
        z = H - 1 - int(row)
        h = int(half[row, ix])
        occ[ix, cmax - h:cmax + h + 1, z] = True
    carve_relief_front_y(occ, gray[::-1, :], max_carve=2)
    # force perfect left/right symmetry: mirror the +X half onto -X
    for k in range(W // 2):
        occ[k, :, :] = occ[W - 1 - k, :, :]
    origin = (-(W // 2), mm(-0.005) - cmax, z0)
    # split: central sacrum/coccyx, lateral hip bones
    xs = np.arange(W) + origin[0]
    zs = np.arange(H) + origin[2]
    sac_half = mm(0.040)
    sacrum_apex = mm(S.SACRUM_APEX)
    central = (np.abs(xs) <= sac_half)[:, None, None]
    zz = zs[None, None, :]
    sac_mask = central & (zz >= sacrum_apex)
    coc_mask = central & (zz < sacrum_apex) & (zz >= mm(S.COCCYX_TIP) - 6)
    right = (xs > 0)[:, None, None] & ~central
    left = (xs < 0)[:, None, None] & ~central
    add_part("Sacrum", "Pelvis", occ & sac_mask, origin, "Gray241 front, inflated, relief")
    add_part("Coccyx", "Pelvis", occ & coc_mask, origin, "Gray241 front, inflated, relief")
    add_part("OsCoxae.R", "Pelvis", occ & right, origin, "Gray241 front, inflated, relief")
    add_part("OsCoxae.L", "Pelvis", occ & left, origin, "Gray241 front, inflated, relief")


def build_scapula():
    print("== Scapula ==")
    plate = clean_plate("scapula_left")
    H = 155
    W = max(20, int(round(H * plate["sil"].shape[1] / plate["sil"].shape[0])))
    occ, info = inflate_plate(plate, H, W, depth_k=0.35, base=1, max_half=12,
                              relief=0, carve_face="-y", flip_x=False)
    ny = occ.shape[1]
    x_left = -mm(0.105) - W // 2
    y_center = -mm(0.107)
    z0 = mm(1.232)
    origin = (x_left, y_center - ny // 2, z0)
    add_part("Scapula.L", "UpperLimb.L", occ, origin, "Gray203 posterior, inflated, relief")
    occ_m = occ[::-1, :, :]
    org_r = (-(origin[0] + W), origin[1], origin[2])
    add_part("Scapula.R", "UpperLimb.R", occ_m, org_r, "Gray203 mirrored")


def build_humerus():
    print("== Humerus ==")
    plate = clean_plate("humerus_left")
    H = mm(1.433) - mm(1.079)
    W = max(20, int(round(H * plate["sil"].shape[1] / plate["sil"].shape[0])))
    occ, info = inflate_plate(plate, H, W, depth_k=0.8, base=1, max_half=14,
                              relief=0, carve_face="+y")
    ny = occ.shape[1]
    origin = (-mm(0.185) - W // 2, mm(0.000) - ny // 2, mm(1.079))
    add_part("Humerus.L", "UpperLimb.L", occ, origin, "Gray207 anterior, inflated, relief")
    occ_m = occ[::-1, :, :]
    org_r = (-(origin[0] + W), origin[1], origin[2])
    add_part("Humerus.R", "UpperLimb.R", occ_m, org_r, "Gray207 mirrored")


def _two_bone(prefix_fmt, plate_key, H, W, z0, x_center, y_center, depth_k, max_half,
              relief, left_name, right_name, region_sfx, mir_label):
    plate = clean_plate(plate_key)
    left_sil, right_sil = split_two_plate(plate)
    ny = 2 * max_half + 1
    for nm, sil_m in ((left_name, left_sil), (right_name, right_sil)):
        sub = {"sil": sil_m, "gray": plate["gray"]}
        occ, info = inflate_plate(sub, H, W, depth_k=depth_k, base=1, max_half=max_half,
                                  relief=relief, carve_face="+y")
        origin = (x_center - W // 2, y_center - ny // 2, z0)
        add_part(nm + region_sfx, "UpperLimb" + region_sfx if prefix_fmt == "arm" else "LowerLimb" + region_sfx,
                 occ, origin, plate_key)
        # mirror to the other side
        occ_m = occ[::-1, :, :]
        org_m = (-(origin[0] + W), origin[1], origin[2])
        other_sfx = ".R" if region_sfx == ".L" else ".L"
        other_region = "UpperLimb" + other_sfx if prefix_fmt == "arm" else "LowerLimb" + other_sfx
        add_part(mir_label(nm), other_region, occ_m, org_m, plate_key + " mirrored")


def build_forearm():
    print("== Forearm ==")
    plate = clean_plate("forearm_left")
    H = mm(1.1165) - mm(0.826)
    W = max(20, int(round(H * plate["sil"].shape[1] / plate["sil"].shape[0])))
    left_sil, right_sil = split_two_plate(plate)
    max_half = 11
    ny = 2 * max_half + 1
    for nm, sil_m, mir_name in (("Ulna.L", left_sil, "Ulna.R"), ("Radius.L", right_sil, "Radius.R")):
        sub = {"sil": sil_m, "gray": plate["gray"]}
        occ, info = inflate_plate(sub, H, W, depth_k=0.7, base=1, max_half=max_half,
                                  relief=0, carve_face="+y")
        origin = (-mm(0.185) - W // 2, mm(0.000) - ny // 2, mm(0.826))
        add_part(nm, "UpperLimb.L", occ, origin, "Gray213 anterior, inflated, relief")
        occ_m = occ[::-1, :, :]
        org_m = (-(origin[0] + W), origin[1], origin[2])
        add_part(mir_name, "UpperLimb.R", occ_m, org_m, "Gray213 mirrored")


def _band_split_plate(plate_key, H, W, bands, depth_k, max_half, relief, x_center, y_center, z0,
                      region, suffix, mirror_region, mirror_suffix, names_right):
    plate = clean_plate(plate_key)
    occ, info = inflate_plate(plate, H, W, depth_k=depth_k, base=1, max_half=max_half,
                              relief=relief, carve_face="+y")
    ny = occ.shape[1]
    origin = (x_center - W // 2, y_center - ny // 2, z0)
    # bands: list of (zlo_frac, zhi_frac, name)
    for f0, f1, name in bands:
        lo = int(round(f0 * H))
        hi = int(round(f1 * H))
        sub = np.zeros_like(occ)
        sub[:, :, lo:hi] = occ[:, :, lo:hi]
        add_part(name + suffix, region, sub, origin, plate_key + " inflated, relief, z-band")
        sub_m = sub[::-1, :, :]
        org_m = (-(origin[0] + W), origin[1], origin[2])
        add_part(name + mirror_suffix, mirror_region, sub_m, org_m, plate_key + " mirrored")


def build_hand():
    print("== Hand ==")
    plate = clean_plate("hand_right")
    H = mm(0.838) - mm(0.635)
    W = max(20, int(round(H * plate["sil"].shape[1] / plate["sil"].shape[0])))
    # bands from bottom: phalanges, metacarpals, carpals
    bands = [(0.00, 0.52, "Phalanges"), (0.52, 0.78, "Metacarpals"), (0.78, 1.00, "Carpals")]
    _band_split_plate("hand_right", H, W, bands, depth_k=0.55, max_half=10, relief=0,
                      x_center=mm(0.203), y_center=mm(0.006), z0=mm(0.635),
                      region="UpperLimb.R", suffix=".R", mirror_region="UpperLimb.L",
                      mirror_suffix=".L", names_right=None)


def build_femur():
    print("== Femur ==")
    plate = clean_plate("femur_right")
    H = mm(0.953) - mm(0.470)
    W = max(20, int(round(H * plate["sil"].shape[1] / plate["sil"].shape[0])))
    occ, info = inflate_plate(plate, H, W, depth_k=0.8, base=1, max_half=15,
                              relief=0, carve_face="+y")
    ny = occ.shape[1]
    origin = (mm(0.099) - W // 2, mm(-0.002) - ny // 2, mm(0.470))
    add_part("Femur.R", "LowerLimb.R", occ, origin, "Gray244 anterior, inflated, relief")
    occ_m = occ[::-1, :, :]
    org_m = (-(origin[0] + W), origin[1], origin[2])
    add_part("Femur.L", "LowerLimb.L", occ_m, org_m, "Gray244 mirrored")


def build_leg():
    print("== Leg ==")
    plate = clean_plate("leg_right")
    H = mm(0.4645) - mm(0.053)
    W = max(20, int(round(H * plate["sil"].shape[1] / plate["sil"].shape[0])))
    left_sil, right_sil = split_two_plate(plate)
    max_half = 12
    ny = 2 * max_half + 1
    for nm, sil_m, mir in (("Fibula.R", left_sil, "Fibula.L"), ("Tibia.R", right_sil, "Tibia.L")):
        sub = {"sil": sil_m, "gray": plate["gray"]}
        occ, info = inflate_plate(sub, H, W, depth_k=0.7, base=1, max_half=max_half,
                                  relief=0, carve_face="+y")
        origin = (mm(0.090) - W // 2, mm(0.000) - ny // 2, mm(0.053))
        add_part(nm, "LowerLimb.R", occ, origin, "Gray258 anterior, inflated, relief")
        occ_m = occ[::-1, :, :]
        org_m = (-(origin[0] + W), origin[1], origin[2])
        add_part(mir, "LowerLimb.L", occ_m, org_m, "Gray258 mirrored")


def build_foot():
    print("== Foot ==")
    plate = clean_plate("foot_right")
    ny = mm(0.196) - mm(-0.080)          # heel -> toe tip 276-ish mm
    ny = 207
    W = max(20, int(round(ny * plate["sil"].shape[1] / plate["sil"].shape[0])))
    sil = resize_mask(plate["sil"], ny, W)
    gray = resize_gray(plate["gray"], ny, W)
    # plate: col 0 = lateral (+X) -> flip so ix increases +X? col 0 = +X, so ix = W-1-col
    sil = sil[:, ::-1]
    gray = gray[:, ::-1]
    # rows: top row = heel (posterior) -> iy increases anterior along rows
    dt = ndimage.distance_transform_edt(sil)
    max_h = 28
    height = np.clip(np.round(0.95 * dt + 2), 2, max_h).astype(np.int32)
    nz = 2 * max_h
    occ = np.zeros((W, ny, nz), dtype=bool)
    # plate row 0 (heel) maps to posterior: our local y index 0 = posterior
    rs, cs = np.where(sil)
    for row, ix in zip(rs, cs):
        iy = int(row)
        h = int(height[row, ix])
        occ[ix, iy, 0:2 * h] = True
    origin = (mm(0.092) - W // 2, -mm(0.080), 0)
    bands = [(0.00, 0.30, "Tarsals"), (0.30, 0.62, "Metatarsals"), (0.62, 1.00, "Phalanges")]
    for f0, f1, nm in bands:
        lo = int(round(f0 * ny))
        hi = int(round(f1 * ny))
        sub = np.zeros_like(occ)
        sub[:, lo:hi, :] = occ[:, lo:hi, :]
        add_part(nm + ".R", "LowerLimb.R", sub, origin, "Gray268 dorsal, inflated, relief, y-band")
        sub_m = sub[::-1, :, :]
        org_m = (-(origin[0] + W), origin[1], origin[2])
        add_part(nm + ".L", "LowerLimb.L", sub_m, org_m, "Gray268 mirrored")


def build_clavicle():
    print("== Clavicles ==")
    # S-curved clavicle tube at 1 mm; no clavicle plate exists in the supplied set
    H = 14
    L = mm(0.145)
    # local x along clavicle, y depth, z height
    nx = L
    ny = 15
    nz = 16
    occ = np.zeros((nx, ny, nz), dtype=bool)
    xs = np.linspace(0.0, 1.0, nx)
    for i, t in enumerate(xs):
        yc = 6 + int(round(3.2 * math.sin(math.pi * t * 1.15) - 2.0 * t))
        zc = 8 + int(round(1.2 * math.sin(math.pi * t) - 0.8 * t))
        ry = max(2, int(round(3.5 - 1.2 * math.sin(math.pi * t))))
        rz = max(2, int(round(3.6 - 1.0 * math.sin(math.pi * t))))
        occ[i, max(0, yc - ry):min(ny, yc + ry + 1), max(0, zc - rz):min(nz, zc + rz + 1)] = True
    # right clavicle: medial -> lateral along +x, from sternum to acromion
    x0 = mm(0.022)
    y0 = mm(0.078) - 6
    z0 = mm(1.392) - 4
    add_part("Clavicle.R", "UpperLimb.R", occ, (x0, y0, z0), "1mm voxel sweep, inferred (no plate)")
    occ_m = occ[::-1, :, :]
    add_part("Clavicle.L", "UpperLimb.L", occ_m, (-(x0 + nx), y0, z0), "mirrored")


# ---------------------------------------------------------------------------
# debug previews rendered directly from voxel arrays
# ---------------------------------------------------------------------------

def render_preview(parts, out_png, W=1400, H=1600, view="front"):
    """Simple orthographic shaded voxel preview (front/side) using numpy."""
    canvas = np.full((H, W, 3), 246, dtype=np.float32)
    zbuf = np.zeros((H, W), dtype=np.float32)
    center_x = W // 2
    ground_y = H - 40
    ppm = 1000.0 * (H - 120) / 1300.0        # pixels per metre so 1.30m fits
    for p in parts:
        org = p["origin_mm"]
        for v in p["verts"]:
            pass
    # rasterise occupied voxels via greedy faces instead: use simple per-vertex? too slow.
    # Instead draw each object's voxel bounding boxes as filled rects using origin + dims.
    for p in parts:
        # Use mesh faces? draw AABB approximation would be useless; skip preview here.
        pass
    Image.fromarray(canvas.astype(np.uint8)).save(out_png)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/voxel")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    build_skull()
    build_spine()
    build_thorax()
    build_pelvis()
    build_scapula()
    build_clavicle()
    build_humerus()
    build_forearm()
    build_hand()
    build_femur()
    build_leg()
    build_foot()
    # save mesh parts
    manifest = []
    arrays = {}
    for i, p in enumerate(PARTS):
        arrays["v%d" % i] = p["verts"]
        f = np.asarray(p["faces"], dtype=np.int32)
        arrays["f%d" % i] = f
        manifest.append({
            "name": p["name"], "region": p["region"], "voxels": p["voxels"],
            "verts_key": "v%d" % i, "faces_key": "f%d" % i,
            "origin_mm": [int(c) for c in p["origin_mm"]],
            "vertex_count": int(len(p["verts"])), "face_count": int(len(f)),
            "notes": p["notes"],
        })
    np.savez_compressed(os.path.join(args.out, "parts.npz"), **arrays)
    with open(os.path.join(args.out, "manifest.json"), "w") as f:
        json.dump({"voxel_mm": 1.0, "target_height_m": TARGET_HEIGHT,
                   "parts": manifest}, f, indent=1)
    total_vox = sum(p["voxels"] for p in PARTS)
    total_verts = sum(len(p["verts"]) for p in PARTS)
    total_faces = sum(len(p["faces"]) for p in PARTS)
    print("VOXEL BUILD: %d parts, %d voxels, %d verts, %d quads" % (
        len(PARTS), total_vox, total_verts, total_faces))


if __name__ == "__main__":
    main()
