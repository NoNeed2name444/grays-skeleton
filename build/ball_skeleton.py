"""Gray's skeleton, every bone filled with 0.5 mm balls, 1.70 m tall.

For each bone:
  * the Gray's plate(s) are cleaned into a bone-only mask;
  * the mask is traced onto a 0.5 mm lattice: two-view bones are the visual
    hull of their plates, ribs are swept as measured 3-D arcs (the anterior
    plate gives the arc in the frontal plane, the lateral plate its depth),
    single-view bones are inflated with a distance transform and engraved with
    the plate's own shading;
  * every occupied lattice cell holds one ball of 0.5 mm (0.52 mm with the weld
    overlap), so the bone is exactly the traced volume filled with balls;
  * the balls of a bone are fused into one surface by marching cubes on the
    ball distance field.
All bones go into one GLB under SK_GraysSkeleton. A trace sheet per plate puts
the plate, the cleaned mask and the built balls side by side.

Needs numpy, scipy, Pillow, scikit-image, pyfqmr. System Python only.

Run:
  python3 build/ball_skeleton.py --out out/ball --glb out/GraysSkeleton_0p5mm.glb
"""
import os
import sys
import json
import time
import struct
import argparse
import traceback

import numpy as np
from PIL import Image, ImageFilter, ImageDraw, ImageFont
from scipy import ndimage
from skimage import measure
import pyfqmr

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import compose_review as CR
import scale as S

PLATES_DIR = os.path.join(HERE, "..", "reference", "plates")
LANCZOS = getattr(Image, "Resampling", Image).LANCZOS

BALL = 0.5                       # mm: ball diameter and lattice pitch
R_MM = 0.25 + 0.01               # ball radius plus 0.02 mm weld overlap
R_CELL = R_MM / BALL
MIN_BALLS = 24                   # smaller detached pieces are dropped
TRIS_BUDGET = 2_400_000          # triangles kept in the delivery mesh

PARTS = []
TRACED = {}                      # plate key -> cleaned plate
VIEW_MASKS = {}                  # plate key -> (mask, axes)


# ---------------------------------------------------------------------------
# plate tracing
# ---------------------------------------------------------------------------

def plate(key, holes="none"):
    """Bone-only silhouette of one plate: mask, lightness and the crop."""
    if key in TRACED:
        return TRACED[key]
    name, crop, keep_frac = CR.PLATES[key]
    img = Image.open(os.path.join(PLATES_DIR, name)).convert("RGB")
    W, H = img.size
    img = img.crop((int(crop[0] * W), int(crop[1] * H), int(crop[2] * W), int(crop[3] * H)))
    if img.height > 900:
        s = 900.0 / img.height
        img = img.resize((max(1, int(img.width * s)), 900), LANCZOS)
    arr = np.asarray(img).astype(np.int16)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    gray = r * 0.299 + g * 0.587 + b * 0.114
    sat = arr.max(axis=2) - arr.min(axis=2)
    red = (r > 105) & ((r - g) > 32) & ((r - b) > 32)       # editorial red ink
    ink = (((gray < 238) | (sat > 26)) & ~red).astype(np.uint8) * 255
    fg = np.asarray(Image.fromarray(ink).filter(ImageFilter.MaxFilter(3))
                    .filter(ImageFilter.MinFilter(3))) > 127
    filled = ndimage.binary_fill_holes(fg)
    enclosed = filled & ~fg

    hole = np.zeros_like(enclosed)
    if holes != "none":
        hl, n = ndimage.label(enclosed)
        if n:
            sizes = ndimage.sum(enclosed, hl, range(1, n + 1))
            if holes == "all":
                min_hole = max(30, int(filled.size * 0.0006))
                keep = [i + 1 for i, sz in enumerate(sizes) if sz >= min_hole]
            else:                                           # "two": lower pockets
                cands = []
                for i, sz in enumerate(sizes, start=1):
                    if sz < max(80, int(filled.size * 0.001)):
                        continue
                    ys, _ = np.nonzero(hl == i)
                    if ys.mean() > 0.45 * fg.shape[0]:
                        cands.append((float(sz), i))
                cands.sort(reverse=True)
                keep = [i for _, i in cands[:2]]
            for i in keep:
                hole |= hl == i
    sil = filled & ~hole

    def keep_big(mask, frac):
        lab, n = ndimage.label(mask)
        if n == 0:
            return mask
        sizes = ndimage.sum(mask, lab, range(1, n + 1))
        keep = [i + 1 for i, sz in enumerate(sizes) if sz >= max(40, frac * sizes.max())]
        return np.isin(lab, keep)

    sil = keep_big(sil, keep_frac)
    sil = np.asarray(Image.fromarray(sil.astype(np.uint8) * 255)
                     .filter(ImageFilter.MinFilter(5))
                     .filter(ImageFilter.MaxFilter(5))) > 127
    sil = keep_big(sil, max(0.05, keep_frac * 0.6))
    ys, xs = np.nonzero(sil)
    if len(xs) == 0:
        raise RuntimeError("empty plate mask: " + key)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    out = {"sil": sil[y0:y1, x0:x1],
           "gray": np.clip(gray[y0:y1, x0:x1] / 255.0, 0.0, 1.0),
           "img": img.crop((int(x0), int(y0), int(x1), int(y1)))}
    TRACED[key] = out
    return out


def size_for(p, H):
    """Column count for H rows, keeping the plate's aspect."""
    return max(8, int(round(H * p["sil"].shape[1] / p["sil"].shape[0])))


def fit_mask(p, H, W, flip_x=True):
    """Plate mask as (z, x) cells: row 0 is the bottom, column 0 is -X (or -Y)."""
    im = Image.fromarray(p["sil"].astype(np.uint8) * 255).resize((W, H), LANCZOS)
    m = np.asarray(im) > 110
    if flip_x:
        m = m[:, ::-1]
    return m[::-1]


def fit_gray(p, H, W, flip_x=True):
    """Plate lightness as (z, x), row 0 bottom, 0 = black ink."""
    g = p["gray"][:, ::-1] if flip_x else p["gray"]
    im = Image.fromarray((np.clip(g, 0.0, 1.0) * 255).astype(np.uint8)).resize((W, H), LANCZOS)
    return (np.asarray(im).astype(np.float32) / 255.0)[::-1]


def note_view(key, mask, axes):
    VIEW_MASKS[key] = {"mask": mask, "axes": axes}


# ---------------------------------------------------------------------------
# occupancy helpers
# ---------------------------------------------------------------------------

def cells(mm):
    return max(1, int(round(float(mm) / BALL)))


def ctr(n, centre_mm):
    """Ball-centre coordinate of index 0 so n cells are centred on centre_mm."""
    return float(centre_mm) - (n - 1) * BALL / 2.0


def zc(z0_mm):
    """Ball-centre coordinate of index 0 so the bottom of the bone sits on z0."""
    return float(z0_mm) + R_MM


def keep_components(occ, min_balls=MIN_BALLS):
    lab, n = ndimage.label(occ)
    if n <= 1:
        return occ
    sizes = ndimage.sum(occ, lab, range(1, n + 1))
    keep = [i + 1 for i, s in enumerate(sizes) if s >= min_balls]
    return np.isin(lab, keep)


def inflate(m, depth_k=0.8, base_mm=0.5, max_half_mm=14.0):
    """Inflate a (z, x) silhouette into balls (x, y, z) along the depth axis y."""
    dt = ndimage.distance_transform_edt(m)
    base = max(1, cells(base_mm))
    mh = max(1, cells(max_half_mm))
    half = np.clip(np.round(depth_k * dt + base), base, mh).astype(np.int32)
    occ = np.zeros((m.shape[1], 2 * mh + 1, m.shape[0]), dtype=bool)
    zs, xs = np.nonzero(m)
    for z, x in zip(zs, xs):
        h = half[z, x]
        occ[x, mh - h:mh + h + 1, z] = True
    return occ, mh


def inflate_front(m, depth_k=0.8, base_mm=0.5, max_half_mm=14.0, front_y_mm=0.0):
    """Inflate backwards from a flat front face at front_y_mm (sternum, scapula)."""
    dt = ndimage.distance_transform_edt(m)
    base = max(1, cells(base_mm))
    mh = max(1, cells(max_half_mm))
    depth = np.clip(np.round(depth_k * dt + base), base, mh).astype(np.int32)
    occ = np.zeros((m.shape[1], mh + 1, m.shape[0]), dtype=bool)
    zs, xs = np.nonzero(m)
    for z, x in zip(zs, xs):
        d = depth[z, x]
        occ[x, mh - d:mh + 1, z] = True              # index mh = front face
    return occ, front_y_mm - mh * BALL


def carve_front(occ, gray_zx, max_carve_mm=18.0):
    """Carve the +Y face from the plate engraving (dark = recessed)."""
    d = ndimage.gaussian_filter(1.0 - gray_zx, sigma=1.1)
    max_carve = cells(max_carve_mm)
    nx, _, nz = occ.shape
    for ix in range(nx):
        for iz in range(nz):
            col = np.where(occ[ix, :, iz])[0]
            if len(col) == 0:
                continue
            frac = min(max((float(d[iz, ix]) - 0.32) / 0.36, 0.0), 1.0)
            carve = int(round(frac * max_carve))
            carve = min(carve, max(0, int(len(col) * 0.62)))
            if carve > 0:
                hi = col.max()
                occ[ix, hi - carve + 1:hi + 1, iz] = False


def carve_slots(occ, dark, gate, axis=1):
    """Cut thin slots where the plate draws a dark separation line.

    dark is (rows, cols) with row 0 the bottom of the part; gate selects which
    rows may be cut. axis=1 cuts through the depth, axis=2 through the height.
    Unused by the current builders; kept for plates with merged phalanges.
    """
    rows = np.nonzero(gate)[0]
    if len(rows) == 0:
        return
    rr, cc = np.nonzero(dark[rows])
    for r, c in zip(rows[rr], cc):
        if axis == 1 and c < occ.shape[0] and r < occ.shape[2]:
            occ[c, :, r] = False
        elif axis == 2 and c < occ.shape[0] and r < occ.shape[1]:
            occ[c, r, :] = False


def stamp(points_mm, radii_mm, pad_mm=1.0):
    """Balls along a 3-D curve: used for ribs and the clavicle."""
    pts = np.asarray(points_mm, dtype=np.float64)
    rad = np.broadcast_to(np.asarray(radii_mm, dtype=np.float64), (len(pts),)).copy()
    lo = pts.min(axis=0) - rad.max() - pad_mm
    hi = pts.max(axis=0) + rad.max() + pad_mm
    shape = tuple((np.ceil((hi - lo) / BALL).astype(int) + 1).tolist())
    occ = np.zeros(shape, dtype=bool)
    for p, r in zip(pts, rad):
        c = (p - lo) / BALL
        rc = max(float(r) / BALL, 0.5)
        ir = int(np.ceil(rc))
        a = np.maximum(np.floor(c - ir).astype(int), 0)
        b = np.minimum(np.ceil(c + ir).astype(int) + 1, np.asarray(shape))
        xs = np.arange(a[0], b[0]) - c[0]
        ys = np.arange(a[1], b[1]) - c[1]
        zs = np.arange(a[2], b[2]) - c[2]
        d = xs[:, None, None] ** 2 + ys[None, :, None] ** 2 + zs[None, None, :] ** 2
        occ[a[0]:b[0], a[1]:b[1], a[2]:b[2]] |= d <= rc * rc
    return occ, lo


def split_mask(m):
    """Split a two-bone silhouette (z, x) into its two bones, left first."""
    lab, n = ndimage.label(m)
    if n >= 2:
        sizes = ndimage.sum(m, lab, range(1, n + 1))
        top = np.argsort(-sizes)[:2] + 1
        parts = []
        for i in top:
            mm = lab == i
            parts.append((np.nonzero(mm)[1].mean(), mm))
        parts.sort(key=lambda t: t[0])
        return parts[0][1], parts[1][1]
    colsum = m.sum(axis=0).astype(np.float32)
    w = m.shape[1]
    a, b = int(w * 0.22), int(w * 0.48)
    cut = a + int(np.argmin(colsum[a:b]))
    left, right = np.zeros_like(m), np.zeros_like(m)
    left[:, :cut] = m[:, :cut]
    right[:, cut:] = m[:, cut:]
    return left, right


# ---------------------------------------------------------------------------
# placement and meshing
# ---------------------------------------------------------------------------

def mesh_union(occ, origin):
    """Surface of the union of 0.5 mm balls. Returns metres and int faces."""
    pad = 2
    o = np.pad(occ, pad, constant_values=False)
    dist = ndimage.distance_transform_edt(~o).astype(np.float32)
    phi = np.float32(R_CELL) - dist
    del dist
    v, f, _, _ = measure.marching_cubes(phi, 0.0, spacing=(BALL, BALL, BALL),
                                        allow_degenerate=False)
    del phi
    v = v + (np.asarray(origin, dtype=np.float64) - pad * BALL)
    return (v / 1000.0).astype(np.float32), f.astype(np.int32)


def _bbox(occ):
    """Tight bounding box of the occupied cells, as three (lo, hi) pairs."""
    xs = np.flatnonzero(occ.any(axis=(1, 2)))
    ys = np.flatnonzero(occ.any(axis=(0, 2)))
    zs = np.flatnonzero(occ.any(axis=(0, 1)))
    if len(xs) == 0 or len(ys) == 0 or len(zs) == 0:
        return None
    return ((int(xs[0]), int(xs[-1]) + 1), (int(ys[0]), int(ys[-1]) + 1),
            (int(zs[0]), int(zs[-1]) + 1))


def part(name, region, occ, origin, views=()):
    if occ.size == 0:
        print("skip (empty)", name)
        return
    box = _bbox(occ)
    if box is None:
        print("skip (empty)", name)
        return
    (x0, x1), (y0, y1), (z0, z1) = box
    sub = np.ascontiguousarray(occ[x0:x1, y0:y1, z0:z1])
    del occ
    org = np.asarray(origin, dtype=np.float64) + np.array([x0, y0, z0]) * BALL
    sub = keep_components(sub)
    balls = int(sub.sum())
    if balls < MIN_BALLS:
        print("skip (too small)", name)
        return
    box2 = _bbox(sub)
    (a0, a1), (b0, b1), (c0, c1) = box2
    sub = np.ascontiguousarray(sub[a0:a1, b0:b1, c0:c1])
    org = org + np.array([a0, b0, c0]) * BALL
    verts, faces = mesh_union(sub, org)
    PARTS.append({"name": name, "region": region, "balls": balls,
                  "verts": verts, "faces": faces, "views": list(views)})
    print("PART %-20s balls=%9d tris=%8d  x %7.1f..%7.1f  y %7.1f..%7.1f  z %7.1f..%7.1f" % (
        name, balls, len(faces),
        org[0], org[0] + (sub.shape[0] - 1) * BALL,
        org[1], org[1] + (sub.shape[1] - 1) * BALL,
        org[2], org[2] + (sub.shape[2] - 1) * BALL))


def mirrored(name_r, region_r, name_l, region_l, occ, origin, views=()):
    """Build the right-side part, then its exact mirror on the left."""
    part(name_r, region_r, occ, origin, views)
    n = occ.shape[0]
    part(name_l, region_l, occ[::-1], (-origin[0] - (n - 1) * BALL, origin[1], origin[2]), views)


def band_slice(occ, origin, axis, lo_mm, hi_mm):
    """Zero cells whose world coordinate on axis is outside [lo_mm, hi_mm)."""
    o = origin[axis]
    n = occ.shape[axis]
    idx = o + np.arange(n) * BALL
    keep = (idx >= lo_mm) & (idx < hi_mm)
    shape = [1, 1, 1]
    shape[axis] = n
    return occ & keep.reshape(shape)


# ---------------------------------------------------------------------------
# bones
# ---------------------------------------------------------------------------

def build_skull():
    print("== Skull ==")
    z0, z1 = 1486.0, 1700.0
    H = cells(z1 - z0)
    fa = plate("skull_anterior")
    la = plate("skull_lateral")
    Wf, Wl = size_for(fa, H), size_for(la, H)
    fx = fit_mask(fa, H, Wf, flip_x=True)          # (z, x)
    ly = fit_mask(la, H, Wl, flip_x=True)          # (z, y)
    occ = fx.T[:, None, :] & ly.T[None, :, :]      # visual hull (x, y, z)
    carve_front(occ, fit_gray(fa, H, Wf, flip_x=True), max_carve_mm=18.0)
    origin = (ctr(Wf, 0.0), ctr(Wl, 0.0), zc(z0))
    note_view("skull_anterior", fx, (0, 2))
    note_view("skull_lateral", ly, (1, 2))
    part("Skull", "Skull", occ, origin, ["skull_anterior", "skull_lateral"])


def spine_half_mm(z_mm):
    """Frontal half-width of a vertebra at height z, from the scale table."""
    best = min(S.SPINE, key=lambda row: abs(row[1] * 1000.0 - z_mm))
    return max(6.0, best[3] * 1000.0)


def build_spine():
    print("== Spine ==")
    z0, z1 = 826.0, 1545.0
    H = cells(z1 - z0)
    p = plate("spine_lateral")
    W = size_for(p, H)
    m = fit_mask(p, H, W, flip_x=True)             # (z, y)
    mx = cells(34.0)
    occ = np.zeros((2 * mx + 1, W, H), dtype=bool)
    for z in range(H):
        row = np.nonzero(m[z])[0]
        if len(row) == 0:
            continue
        z_mm = z0 + (z + 0.5) * BALL
        y_mid = 0.5 * (row.min() + row.max())      # body anterior, arch posterior
        body = spine_half_mm(z_mm) / BALL
        arch = 4.5 / BALL
        for yi in row:
            h = int(round(body if yi >= y_mid else arch))
            occ[max(0, mx - h):mx + h + 1, int(yi), z] = True
    origin = (ctr(2 * mx + 1, 0.0), ctr(W, -30.0), zc(z0))
    note_view("spine_lateral", m, (1, 2))
    centres = [row[1] * 1000.0 for row in S.SPINE]
    top = z1
    bottom = (S.SPINE_BY_NAME["L5"][1] - S.SPINE_BY_NAME["L5"][5]) * 1000.0
    for i, row in enumerate(S.SPINE):
        up = (centres[i - 1] + centres[i]) / 2.0 if i > 0 else top
        lo_mm = (centres[i] + centres[i + 1]) / 2.0 if i < len(S.SPINE) - 1 else bottom
        part(row[0], "VertebralColumn", band_slice(occ, origin, 2, lo_mm, up), origin,
             ["spine_lateral"])


def rib_from_cells(xs_idx, zs_idx, x0_mm, z0_mm, y_post, y_ant, side=1.0):
    """One rib swept from the cells of its traced band on the anterior plate.

    The band fixes the arc in the frontal plane (its centre line and its
    thickness, which sets the ball radius); the lateral plate sets the depth
    from y_post at the vertebra to y_ant at the sternum. The two arcs share the
    rib's medial column and meet at its lateral angle, so the rib is a real
    curved bar instead of a slab through the thorax.
    """
    if len(xs_idx) < 30:
        return None
    x_lo, x_hi = int(xs_idx.min()), int(xs_idx.max())
    span = max(1, x_hi - x_lo)
    y_mid = 0.5 * (y_post + y_ant) - 3.0
    cols, zc, thick = [], [], []
    for x in range(x_lo, x_hi + 1):
        sel = xs_idx == x
        if not sel.any():
            continue
        zz = zs_idx[sel]
        cols.append(x)
        zc.append(0.5 * (zz.min() + zz.max()))
        thick.append(float(zz.max() - zz.min() + 1))
    if len(cols) < 20:
        return None
    # smooth the drawn band's centre line and thickness so the rib is a bar,
    # not a chain of lumps
    col_arr = np.asarray(cols, dtype=np.float64)
    z_arr = ndimage.uniform_filter1d(np.asarray(zc, dtype=np.float64), 15)
    r_arr = ndimage.uniform_filter1d(np.asarray(thick, dtype=np.float64), 15) * BALL
    pts, rad = [], []
    for c, zz, tt in zip(col_arr, z_arr, r_arr):
        r = min(max(0.5 * tt, 3.2), 6.5)
        t = (c - x_lo) / float(span)
        x_mm = side * (x0_mm + c * BALL)
        z_mm = z0_mm + (zz + 0.5) * BALL
        pts.append((x_mm, y_post + (y_mid - y_post) * t, z_mm))
        rad.append(r)
        pts.append((x_mm, y_ant + (y_mid - y_ant) * t, z_mm))
        rad.append(r)
    return stamp(pts, rad)


def build_thorax():
    print("== Thorax ==")
    z0, z1 = 1074.0, 1400.0
    H = cells(z1 - z0)
    pa = plate("thorax_anterior", holes="all")
    pl = plate("thorax_lateral", holes="all")
    Wx, Wy = size_for(pa, H), size_for(pl, H)
    ax = fit_mask(pa, H, Wx, flip_x=True)          # (z, x), column 0 = -X
    ly = fit_mask(pl, H, Wy, flip_x=False)         # (z, y), column 0 = -Y
    ly = ndimage.gaussian_filter(ly.astype(np.float32), sigma=2.0) > 0.5
    note_view("thorax_anterior", ax, (0, 2))
    note_view("thorax_lateral", ly, (1, 2))
    x0_mm = ctr(Wx, 0.0)
    z_base = zc(z0)

    y0_side = -62.0
    depth_lo = np.full(H, -40.0, dtype=np.float32)
    depth_hi = np.full(H, 60.0, dtype=np.float32)
    for z in range(H):
        idx = np.nonzero(ly[z])[0]
        if len(idx):
            depth_lo[z] = y0_side + idx.min() * BALL
            depth_hi[z] = y0_side + idx.max() * BALL

    xs_mm = x0_mm + np.arange(Wx) * BALL
    right_cols = np.nonzero(xs_mm > 22.0)[0]
    central_cols = np.nonzero(np.abs(xs_mm) <= 22.0)[0]

    # sternum: the plate's central column from the sternal notch to the xiphoid
    smask = np.zeros_like(ax)
    smask[:, central_cols] = ax[:, central_cols]
    smask[:max(0, cells(1150.0 - z0))] = False
    if smask.any():
        z_mid = int(np.nonzero(smask)[0].mean())
        occ, oy = inflate_front(smask, depth_k=0.45, base_mm=1.0, max_half_mm=12.0,
                                front_y_mm=S.STERNUM_Y * 1000.0)
        part("Sternum", "Thorax", occ, (x0_mm, oy, z_base), ["thorax_anterior"])

    prof = ndimage.uniform_filter1d(ax[:, right_cols].sum(axis=1).astype(np.float64), 9)
    sep = max(4, cells(9.0))
    thr = 0.30 * float(prof.max()) if prof.max() > 0 else 1.0
    cand = [r for r in range(sep, H - sep)
            if prof[r] >= thr and prof[r] >= float(prof[r - sep:r + sep].max()) - 1e-9]
    peaks = []
    for r in sorted(cand):
        if peaks and r - peaks[-1] <= sep:
            if prof[r] > prof[peaks[-1]]:
                peaks[-1] = r
        else:
            peaks.append(r)
    peaks.sort(reverse=True)                       # topmost rib first
    print("rib bands:", len(peaks), "at", [round(z_base + r * BALL, 1) for r in peaks])
    for k, row in enumerate(peaks, start=1):
        r0, r1 = max(0, row - cells(9.0)), min(H, row + cells(9.0) + 1)
        zs_i, xs_i = np.nonzero(ax[r0:r1])
        keep = np.isin(xs_i, right_cols)
        zs_i, xs_i = zs_i[keep], xs_i[keep]
        y_post = float(depth_lo[row]) + 4.0
        y_ant = float(depth_hi[row]) - 2.0
        if y_ant - y_post < 26.0:
            y_ant = y_post + 26.0
        built = rib_from_cells(xs_i, zs_i, x0_mm, z_base + r0 * BALL, y_post, y_ant)
        if built is None:
            continue
        occ, lo_xyz = built
        nm = "Rib.%02d" % k
        mirrored(nm + ".R", "Thorax", nm + ".L", "Thorax", occ, lo_xyz,
                 ["thorax_anterior"])


def build_pelvis():
    print("== Pelvis ==")
    z0, z1 = 792.0, 1042.0
    H = cells(z1 - z0)
    pa = plate("pelvis", holes="two")
    ph = plate("hip_bone", holes="all")
    Wx, Wy = size_for(pa, H), size_for(ph, H)
    ax = fit_mask(pa, H, Wx, flip_x=True)          # (z, x)
    ly = fit_mask(ph, H, Wy, flip_x=False)         # (z, y), column 0 = -Y
    # round off the half-millimetre staircase of the plate's columns, so the
    # hull does not terrace every few rows
    ly = ndimage.gaussian_filter(ly.astype(np.float32), sigma=2.5) > 0.5
    note_view("pelvis", ax, (0, 2))
    note_view("hip_bone", ly, (1, 2))

    oy = -58.0
    ox = ctr(Wx, 0.0)
    oz = zc(z0)
    xs_mm = ox + np.arange(Wx) * BALL
    ys_mm = oy + np.arange(Wy) * BALL
    xc = int(np.argmax(xs_mm > 10.0))
    hull = ax.T[xc:, None, :] & ly.T[None, :, :]   # two-view hull of the right hip bone
    hull &= ((ys_mm >= -62.0) & (ys_mm <= 42.0))[None, :, None]
    ox_r = ox + xc * BALL
    nx = hull.shape[0]
    part("OsCoxae.R", "Pelvis", hull, (ox_r, oy, oz), ["pelvis", "hip_bone"])
    part("OsCoxae.L", "Pelvis", hull[::-1], (-ox_r - (nx - 1) * BALL, oy, oz),
         ["pelvis", "hip_bone"])

    cmask = np.zeros_like(ax)
    sel = np.abs(xs_mm) <= 42.0
    cmask[:, sel] = ax[:, sel]
    for name, zlo, zhi, half in (("Sacrum", S.SACRUM_APEX * 1000.0 - 4.0,
                                  S.SACRUM_TOP * 1000.0, 17.0),
                                 ("Coccyx", S.COCCYX_TIP * 1000.0 - 3.0,
                                  S.SACRUM_APEX * 1000.0 - 2.0, 6.0)):
        occ, mh = inflate(cmask, depth_k=0.5, base_mm=1.0, max_half_mm=half)
        oy2 = ctr(occ.shape[1], -8.0)
        sub = band_slice(occ, (ox, oy2, oz), 2, zlo, zhi)
        part(name, "Pelvis", sub, (ox, oy2, oz), ["pelvis"])


def build_scapula():
    print("== Scapula ==")
    z0, z1 = 1130.0, 1434.0
    H = cells(z1 - z0)
    p = plate("scapula_left")
    W = size_for(p, H)
    m = fit_mask(p, H, W, flip_x=False)
    occ, oy = inflate_front(m, depth_k=0.40, base_mm=1.0, max_half_mm=9.0,
                            front_y_mm=-74.0)
    origin = (ctr(W, -106.0), oy, zc(z0))
    xs_mm = origin[0] + np.arange(W) * BALL
    occ &= ((xs_mm >= -156.0) & (xs_mm <= -58.0))[:, None, None]
    note_view("scapula_left", m, (0, 2))
    mirrored("Scapula.L", "UpperLimb.L", "Scapula.R", "UpperLimb.R", occ, origin,
             ["scapula_left"])


def build_clavicle():
    print("== Clavicles ==")
    a = np.array(S.CLAVICLE_MEDIAL) * 1000.0
    b = np.array(S.CLAVICLE_LATERAL) * 1000.0
    t = np.linspace(0.0, 1.0, 160)
    pts = a[None, :] * (1 - t)[:, None] + b[None, :] * t[:, None]
    bow = np.sin(np.pi * t)
    pts[:, 1] += 13.0 * bow                        # convex forward
    pts[:, 2] += 5.0 * bow - 1.5 * t
    rad = 6.0 + 2.2 * np.cos(np.pi * t)
    occ, lo = stamp(pts, rad)
    mirrored("Clavicle.R", "UpperLimb.R", "Clavicle.L", "UpperLimb.L", occ, lo,
             ["clavicle_curve"])


def build_humerus():
    print("== Humerus ==")
    z0, z1 = 1079.0, 1433.0
    H = cells(z1 - z0)
    p = plate("humerus_left")
    W = size_for(p, H)
    m = fit_mask(p, H, W, flip_x=True)
    occ, mh = inflate(m, depth_k=0.80, base_mm=1.0, max_half_mm=14.0)
    origin = (ctr(W, -185.0), ctr(occ.shape[1], 0.0), zc(z0))
    note_view("humerus_left", m, (0, 2))
    mirrored("Humerus.L", "UpperLimb.L", "Humerus.R", "UpperLimb.R", occ, origin,
             ["humerus_left"])


def build_forearm():
    print("== Forearm ==")
    z0, z1 = 826.0, 1116.0
    H = cells(z1 - z0)
    p = plate("forearm_left")
    W = size_for(p, H)
    m = fit_mask(p, H, W, flip_x=True)
    a, b = split_mask(m)
    note_view("forearm_left", m, (0, 2))
    for mask, name in ((a, "Ulna"), (b, "Radius")):
        occ, mh = inflate(mask, depth_k=0.70, base_mm=1.0, max_half_mm=9.0)
        origin = (ctr(W, -185.0), ctr(occ.shape[1], 0.0), zc(z0))
        mirrored(name + ".L", "UpperLimb.L", name + ".R", "UpperLimb.R", occ, origin,
                 ["forearm_left"])


def build_hand():
    print("== Hand ==")
    z0, z1 = 635.0, 838.0
    H = cells(z1 - z0)
    p = plate("hand_right")
    W = size_for(p, H)
    m = fit_mask(p, H, W, flip_x=True)             # row 0 = finger tips
    Wm = min(W, cells(92.0))                       # the plate's labels widen it
    c0 = max(0, (W - Wm) // 2)
    m = m[:, c0:c0 + Wm]
    W = Wm
    occ, mh = inflate(m, depth_k=0.55, base_mm=1.0, max_half_mm=10.0)
    origin = (ctr(W, 190.0), ctr(occ.shape[1], 6.0), zc(z0))
    note_view("hand_right", m, (0, 2))
    for f0, f1, base in ((0.00, 0.52, "Phalanges"), (0.52, 0.78, "Metacarpals"),
                         (0.78, 1.00, "Carpals")):
        lo, hi = int(round(f0 * H)), int(round(f1 * H))
        sub = np.zeros_like(occ)
        sub[:, :, lo:hi] = occ[:, :, lo:hi]
        mirrored(base + ".R", "UpperLimb.R", base + ".L", "UpperLimb.L", sub,
                 origin, ["hand_right"])


def build_femur():
    print("== Femur ==")
    z0, z1 = 470.0, 953.0
    H = cells(z1 - z0)
    p = plate("femur_right")
    W = size_for(p, H)
    m = fit_mask(p, H, W, flip_x=True)
    occ, mh = inflate(m, depth_k=0.80, base_mm=1.0, max_half_mm=16.0)
    origin = (ctr(W, 99.0), ctr(occ.shape[1], -2.0), zc(z0))
    note_view("femur_right", m, (0, 2))
    mirrored("Femur.R", "LowerLimb.R", "Femur.L", "LowerLimb.L", occ, origin,
             ["femur_right"])


def build_leg():
    print("== Leg ==")
    z0, z1 = 53.0, 464.0
    H = cells(z1 - z0)
    p = plate("leg_right")
    W = size_for(p, H)
    m = fit_mask(p, H, W, flip_x=True)
    a, b = split_mask(m)
    note_view("leg_right", m, (0, 2))
    for mask, name in ((a, "Fibula"), (b, "Tibia")):
        occ, mh = inflate(mask, depth_k=0.70, base_mm=1.0, max_half_mm=15.0)
        origin = (ctr(W, 90.0), ctr(occ.shape[1], 0.0), zc(z0))
        mirrored(name + ".R", "LowerLimb.R", name + ".L", "LowerLimb.L", occ, origin,
                 ["leg_right"])


FOOT_PROFILE = ((0.00, 46.0), (0.10, 43.0), (0.22, 34.0), (0.34, 56.0),
                (0.46, 38.0), (0.62, 25.0), (0.80, 17.0), (1.00, 11.0))


def foot_height_mm(t, x_mm, mid_x_mm):
    """Height above the ground at toe fraction t and lateral position x.

    A dorsal plate has no side view, so the profile follows the bones it draws:
    a tall heel, the talus bump under the ankle, low metatarsals, thin toes.
    """
    h = float(np.interp(t, [p[0] for p in FOOT_PROFILE], [p[1] for p in FOOT_PROFILE]))
    if t < 0.34:
        h = max(h, 46.0 * (1.0 - t / 0.34) + 19.0)
    medial = 1.0 - min(1.0, abs(x_mm - mid_x_mm) / 34.0)
    if 0.22 <= t <= 0.56:
        h = max(h, 42.0 + 16.0 * medial * np.sin(np.pi * (t - 0.22) / 0.34))
    edge = min(1.0, abs(x_mm - mid_x_mm) / 42.0)
    return max(6.0, h * (1.04 - 0.26 * edge * edge))


def build_foot():
    print("== Foot ==")
    y0, y1 = -84.0, 192.0
    ny = cells(y1 - y0)
    p = plate("foot_right")
    W = size_for(p, ny)
    m = fit_mask(p, ny, W, flip_x=True)[::-1]      # row 0 = heel
    nz = cells(66.0)
    occ = np.zeros((W, ny, nz), dtype=bool)
    mid_x = 92.0
    rows, cols = np.nonzero(m)
    for iy, ix in zip(rows, cols):
        t = iy / float(ny - 1)
        h = foot_height_mm(t, ctr(W, mid_x) + ix * BALL, mid_x)
        occ[ix, iy, :max(1, cells(h))] = True
    origin = (ctr(W, mid_x), y0, zc(0.0))
    note_view("foot_right", m, (0, 1))
    for f0, f1, base in ((0.00, 0.56, "Tarsals"), (0.56, 0.78, "Metatarsals"),
                         (0.78, 1.00, "Phalanges")):
        lo, hi = int(round(f0 * ny)), int(round(f1 * ny))
        sub = np.zeros_like(occ)
        sub[:, lo:hi, :] = occ[:, lo:hi, :]
        mirrored(base + ".R", "LowerLimb.R", base + ".L", "LowerLimb.L", sub,
                 origin, ["foot_right"])


# ---------------------------------------------------------------------------
# output
# ---------------------------------------------------------------------------

def simplify_all():
    total = sum(len(p["faces"]) for p in PARTS)
    ratio = min(1.0, TRIS_BUDGET / max(1, total))
    print("simplify: %d triangles -> target %d (%.3f)" % (total, TRIS_BUDGET, ratio))
    if ratio >= 1.0:
        return
    for p in PARTS:
        target = int(len(p["faces"]) * ratio)
        if len(p["faces"]) < 40 or target < 40:
            continue
        s = pyfqmr.Simplify()
        s.setMesh(p["verts"].astype(np.float64), p["faces"].astype(np.int32))
        s.simplify_mesh(target_count=target, aggressiveness=5, preserve_border=True,
                        verbose=False)
        v, f, _ = s.getMesh()
        p["verts"] = np.asarray(v, dtype=np.float32)
        p["faces"] = np.asarray(f, dtype=np.uint32)
    print("simplify: kept %d triangles" % sum(len(p["faces"]) for p in PARTS))


def write_glb(path):
    blob = bytearray()
    views, accs, meshes = [], [], []
    nodes = [{"name": "SK_GraysSkeleton", "children": []}]

    def view(b, target):
        off = len(blob)
        blob.extend(b)
        blob.extend(b"\0" * ((-len(b)) % 4))
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(b), "target": target})
        return len(views) - 1

    for p in PARTS:
        v = p["verts"]
        g = np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1).astype(np.float32)   # Z-up to Y-up
        vb = view(g.tobytes(), 34962)
        accs.append({"bufferView": vb, "componentType": 5126, "count": int(len(g)),
                     "type": "VEC3", "min": g.min(axis=0).tolist(),
                     "max": g.max(axis=0).tolist()})
        pos = len(accs) - 1
        ib = view(p["faces"].astype(np.uint32).reshape(-1).tobytes(), 34963)
        accs.append({"bufferView": ib, "componentType": 5125,
                     "count": int(p["faces"].size), "type": "SCALAR"})
        idx = len(accs) - 1
        meshes.append({"name": p["name"],
                       "primitives": [{"attributes": {"POSITION": pos}, "indices": idx,
                                       "material": 0}]})
        nodes.append({"name": p["name"], "mesh": len(meshes) - 1,
                      "extras": {"region": p["region"], "balls": p["balls"]}})
        nodes[0]["children"].append(len(nodes) - 1)

    gltf = {
        "asset": {"version": "2.0", "generator": "grays-skeleton ball_skeleton"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": [{"name": "Bone", "pbrMetallicRoughness": {
            "baseColorFactor": [0.70, 0.605, 0.455, 1.0], "metallicFactor": 0.0,
            "roughnessFactor": 0.58}}],
        "accessors": accs,
        "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
    }
    js = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    js += b" " * ((-len(js)) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack("<II", len(blob), 0x004E4942))
        f.write(bytes(blob))
    print("GLB written: %s bytes %d (%.1f MB)" % (path, total, total / 1e6))


def write_manifest(path, height_m):
    rows = [{"name": p["name"], "region": p["region"], "balls": p["balls"],
             "triangles": int(len(p["faces"])), "views": p["views"]} for p in PARTS]
    with open(path, "w") as f:
        json.dump({"ball_mm": BALL, "target_height_m": 1.70,
                   "measured_height_m": round(height_m, 4),
                   "parts": rows, "total_balls": sum(p["balls"] for p in PARTS)}, f, indent=1)


PREVIEW_PX_PER_M = 900.0
BONE_RGB = np.array([176, 152, 112], dtype=np.uint8)
PAPER_RGB = np.array([246, 243, 236], dtype=np.uint8)


def _project(canvas, verts, h_axis, centre, ppm, flip=1.0):
    H, W = canvas.shape[:2]
    u = np.round((flip * verts[:, h_axis] - centre) * ppm + W / 2.0).astype(np.int64)
    r = np.round(H - 30 - verts[:, 2] * ppm).astype(np.int64)
    ok = (u >= 0) & (u < W) & (r >= 0) & (r < H)
    canvas[r[ok], u[ok]] = BONE_RGB


def write_previews(out_dir):
    """Front, side and three-quarter projections of the delivery mesh."""
    os.makedirs(out_dir, exist_ok=True)
    allv = np.concatenate([p["verts"] for p in PARTS], axis=0)
    cx = 0.5 * float(allv[:, 0].min() + allv[:, 0].max())
    cy = 0.5 * float(allv[:, 1].min() + allv[:, 1].max())
    W, H = 780, 1600
    views = (("front", 0, cx, 1.0), ("side", 1, cy, 1.0), ("front_left", 0, cx, -1.0))
    for name, h_axis, centre, flip in views:
        canvas = np.empty((H, W, 3), dtype=np.uint8)
        canvas[:] = PAPER_RGB
        for p in PARTS:
            _project(canvas, p["verts"], h_axis, centre, PREVIEW_PX_PER_M, flip)
        Image.fromarray(canvas).save(os.path.join(out_dir, name + ".png"))
        print("preview written:", name)


def _font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _panel_image(pts, height, dot=(235, 235, 235)):
    """Rasterise 2-D points into an image of the given height, aspect kept."""
    if len(pts) == 0:
        im = Image.new("RGB", (120, height), (26, 28, 31))
        ImageDraw.Draw(im).text((8, 8), "none", fill=(200, 90, 90), font=_font(18))
        return im
    x, y = pts[:, 0], pts[:, 1]
    x0, x1 = float(x.min()), float(x.max())
    y0, y1 = float(y.min()), float(y.max())
    span = max(1e-6, y1 - y0)
    W = int(min(1800, max(120, round((x1 - x0) / span * (height - 16)) + 16)))
    s = (height - 16) / span
    u = np.round((x - x0) * s + (W - (x1 - x0) * s) / 2.0).astype(np.int64)
    r = np.round(height - 8 - (y - y0) * s).astype(np.int64)
    ok = (u >= 0) & (u < W) & (r >= 0) & (r < height)
    arr = np.zeros((height, W, 3), dtype=np.uint8)
    arr[:] = (26, 28, 31)
    arr[r[ok], u[ok]] = dot
    return Image.fromarray(arr)


def write_trace_sheets(out_dir):
    """One sheet per plate: the plate, its cleaned mask and the balls built from it."""
    os.makedirs(out_dir, exist_ok=True)
    by_view = {}
    for p in PARTS:
        for v in p["views"]:
            by_view.setdefault(v, []).append(p)
    H = 760
    for key in sorted(VIEW_MASKS):
        if key not in TRACED or key not in by_view:
            continue
        info = VIEW_MASKS[key]
        ref = TRACED[key]["img"].convert("RGB")
        ref = ref.resize((max(1, int(ref.width * H / ref.height)), H), LANCZOS)
        mask = info["mask"]
        mimg = Image.fromarray(mask.astype(np.uint8) * 255).convert("RGB")
        mimg = mimg.resize((max(1, int(mimg.width * H / mimg.height)), H), LANCZOS)
        ax = info["axes"]
        chunks = []
        for p in by_view[key]:
            v = p["verts"]
            chunks.append(np.stack([v[:, ax[0]] * 1000.0, v[:, ax[1]] * 1000.0], axis=1))
        pimg = _panel_image(np.concatenate(chunks, axis=0), H)
        gap, top = 14, 36
        W = ref.width + mimg.width + pimg.width + gap * 4
        sheet = Image.new("RGB", (W, H + top + gap), (30, 32, 36))
        d = ImageDraw.Draw(sheet)
        d.text((gap, 10), "plate  |  cleaned trace  |  balls built  (%s)" % key,
               fill=(238, 238, 238), font=_font(20))
        x = gap
        for im, label, col in ((ref, "PLATE", (150, 200, 230)),
                               (mimg, "TRACE", (150, 200, 230)),
                               (pimg, "BALLS", (150, 200, 230))):
            sheet.paste(im, (x, top))
            d.text((x + 6, top + 6), label, fill=col, font=_font(18))
            x += im.width + gap
        sheet.save(os.path.join(out_dir, "trace_" + key + ".png"))
        print("trace sheet:", key)


BUILDERS = [
    build_skull, build_thorax, build_spine, build_pelvis, build_scapula,
    build_clavicle, build_humerus, build_forearm, build_hand, build_femur,
    build_leg, build_foot,
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/ball")
    ap.add_argument("--glb", default="out/GraysSkeleton_0p5mm.glb")
    ap.add_argument("--previews", default="out/previews")
    ap.add_argument("--trace", default="out/trace")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    failed = []
    for fn in BUILDERS:
        try:
            fn()
        except Exception:
            failed.append(fn.__name__)
            print("FAIL %s" % fn.__name__)
            traceback.print_exc()
    if not PARTS:
        raise SystemExit("no parts built")
    allv = np.concatenate([p["verts"] for p in PARTS], axis=0)
    height = float(allv[:, 2].max() - allv[:, 2].min())
    print("height %.4f m, width %.4f m, depth %.4f m" % (
        height, float(allv[:, 0].max() - allv[:, 0].min()),
        float(allv[:, 1].max() - allv[:, 1].min())))
    simplify_all()
    write_glb(args.glb)
    write_previews(args.previews)
    write_trace_sheets(args.trace)
    write_manifest(os.path.join(args.out, "manifest.json"), height)
    print("BALL BUILD: %d parts, %d balls, %.1fs, failed %s" % (
        len(PARTS), sum(p["balls"] for p in PARTS), time.time() - t0, failed or "none"))


if __name__ == "__main__":
    main()
