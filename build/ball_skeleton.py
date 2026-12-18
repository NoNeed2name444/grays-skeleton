"""Gray's Skeleton, 0.5 mm balls, 1.70 m tall.

Each bone is traced from its Gray's plate(s) onto a 0.5 mm grid:
  * several plates (skull, thorax): visual hull, a cell is solid only where
    every projection is solid;
  * one plate (pelvis, limbs, spine): the silhouette is inflated in depth with
    a distance transform, so the bone is a stack of parallel planes.
Every occupied cell is a ball of 0.5 mm diameter (0.52 mm radius with a 0.02 mm
weld). The balls of a bone are fused into one surface by marching cubes on the
ball distance field. All bones go into one GLB under SK_GraysSkeleton.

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

import numpy as np
from PIL import Image, ImageFilter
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
MIN_BALLS = 32                   # smaller detached pieces are dropped
TRIS_BUDGET = 2_400_000          # triangles kept in the delivery mesh

PARTS = []


# ---------------------------------------------------------------------------
# plate tracing
# ---------------------------------------------------------------------------

def _clean(key, holes):
    """Bone-only silhouette of one plate. holes: none | all | lower2."""
    name, crop, keep_frac = CR.PLATES[key]
    img = Image.open(os.path.join(PLATES_DIR, name)).convert("RGB")
    W, H = img.size
    img = img.crop((int(crop[0] * W), int(crop[1] * H), int(crop[2] * W), int(crop[3] * H)))
    if img.height > 1100:
        s = 1100.0 / img.height
        img = img.resize((max(1, int(img.width * s)), 1100), LANCZOS)
    arr = np.asarray(img).astype(np.int16)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    gray = r * 0.299 + g * 0.587 + b * 0.114
    sat = arr.max(axis=2) - arr.min(axis=2)
    red = (r > 105) & ((r - g) > 32) & ((r - b) > 32)
    ink = (((gray < 238) | (sat > 26)) & ~red).astype(np.uint8) * 255
    fg = np.asarray(Image.fromarray(ink).filter(ImageFilter.MaxFilter(3))
                    .filter(ImageFilter.MinFilter(3))) > 127
    h, w = fg.shape
    pad = np.zeros((h + 2, w + 2), dtype=bool)
    pad[1:-1, 1:-1] = fg
    lab, _ = ndimage.label(~pad)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    filled = ~np.isin(lab, border)[1:-1, 1:-1]
    enclosed = filled & ~fg

    hole = np.zeros_like(enclosed)
    if holes != "none":
        hl, n = ndimage.label(enclosed)
        min_hole = max(15, int(filled.size * 0.00002))
        cands = []
        for i in range(1, n + 1):
            m = hl == i
            sz = int(m.sum())
            if sz < min_hole:
                continue
            ys, _ = np.nonzero(m)
            if holes == "all" or ys.mean() > 0.45 * h:
                cands.append((sz, i))
        if holes == "lower2":
            cands = sorted(cands, reverse=True)[:2]
        for _, i in cands:
            hole |= hl == i
    sil = filled & ~hole

    def keep_big(mask, frac):
        lab2, n2 = ndimage.label(mask)
        if n2 == 0:
            return mask
        sizes = ndimage.sum(mask, lab2, range(1, n2 + 1))
        keep = [i + 1 for i, sz in enumerate(sizes) if sz >= max(40, frac * sizes.max())]
        return np.isin(lab2, keep)

    sil = keep_big(sil, max(0.02, keep_frac * 0.5))
    opened = Image.fromarray(sil.astype(np.uint8) * 255)
    opened = opened.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    sil = keep_big(np.asarray(opened) > 127, max(0.05, keep_frac * 0.6))
    ys, xs = np.nonzero(sil)
    if len(xs) == 0:
        raise RuntimeError("empty plate: " + key)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    return sil[y0:y1, x0:x1], np.clip(gray[y0:y1, x0:x1] / 255.0, 0.0, 1.0)


def grid(key, H, W=None, flip=False, holes="none"):
    """Plate onto H rows of 0.5 mm cells. Returns (z, x) arrays, row 0 = bottom.

    flip=True reverses the columns, so column index increases toward the
    subject's +X (anterior views) or +Y (lateral views with the face on the left).
    """
    sil, gray = _clean(key, holes)
    if W is None:
        W = max(8, int(round(H * sil.shape[1] / sil.shape[0])))
    m = Image.fromarray(sil.astype(np.uint8) * 255).resize((W, H), LANCZOS)
    m = np.asarray(m) >= 110
    gg = Image.fromarray((gray * 255).astype(np.uint8)).resize((W, H), LANCZOS)
    gg = np.asarray(gg).astype(np.float32) / 255.0
    if flip:
        m = m[:, ::-1]
        gg = gg[:, ::-1]
    return m[::-1], gg[::-1]


def inflate(m, depth_k=0.8, base=1, max_half=15.0):
    """Inflate a (z, x) silhouette into balls (x, y, z) along the depth axis y."""
    dt = ndimage.distance_transform_edt(m)
    mh = max(1, int(round(max_half / BALL)))
    half = np.clip(np.round(depth_k * dt + base), base, mh).astype(np.int32)
    occ = np.zeros((m.shape[1], 2 * mh + 1, m.shape[0]), dtype=bool)
    zs, xs = np.nonzero(m)
    for z, x in zip(zs, xs):
        h = half[z, x]
        occ[x, mh - h:mh + h + 1, z] = True
    return occ, mh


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


def carve_front(occ, gray_zx, max_carve_mm=18.0):
    """Carve the +Y (anterior) face of a visual hull from the plate engraving.

    occ is (x, y, z); gray_zx is the plate lightness with z rows bottom-up
    and x columns toward the subject's right. Dark engraving (orbits, nasal
    aperture, teeth, suture lines) is cut into the front surface in ball
    cells, the same way the 1 mm skull is carved.
    """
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


# ---------------------------------------------------------------------------
# placement and meshing
# ---------------------------------------------------------------------------

def cells(mm):
    return max(1, int(round(float(mm) / BALL)))


def ctr(n, centre_mm):
    """Ball-centre coordinate of index 0 so n cells are centred on centre_mm."""
    return float(centre_mm) - (n - 1) * BALL / 2.0


def zc(z0_mm):
    """Ball-centre coordinate of index 0 so the bottom of the bone sits on z0."""
    return float(z0_mm) + R_MM


def keep_components(occ):
    lab, n = ndimage.label(occ)
    if n <= 1:
        return occ
    sizes = ndimage.sum(occ, lab, range(1, n + 1))
    keep = [i + 1 for i, s in enumerate(sizes) if s >= MIN_BALLS]
    return np.isin(lab, keep)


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


def part(name, region, occ, origin, views=()):
    occ = keep_components(occ)
    idx = np.argwhere(occ)
    if len(idx) < MIN_BALLS:
        print("skip (too small)", name)
        return
    lo, hi = idx.min(axis=0), idx.max(axis=0) + 1
    sub = occ[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    org = np.asarray(origin, dtype=np.float64) + lo * BALL
    verts, faces = mesh_union(sub, org)
    PARTS.append({"name": name, "region": region, "balls": int(sub.sum()),
                  "verts": verts, "faces": faces, "views": list(views)})
    print("PART %-22s balls=%9d tris=%8d" % (name, int(sub.sum()), len(faces)))


def mirrored(name_r, region_r, name_l, region_l, occ, origin, views=()):
    part(name_r, region_r, occ, origin, views)
    n = occ.shape[0]
    part(name_l, region_l, occ[::-1], (-origin[0] - (n - 1) * BALL, origin[1], origin[2]), views)


def stamp(points_mm, radii_mm):
    """Balls along a curve: used for the clavicle, which has no plate."""
    pts = np.asarray(points_mm, dtype=np.float64)
    rad = np.asarray(radii_mm, dtype=np.float64)
    lo = pts.min(axis=0) - rad.max() - BALL
    hi = pts.max(axis=0) + rad.max() + BALL
    shape = np.ceil((hi - lo) / BALL).astype(int) + 1
    occ = np.zeros(tuple(shape), dtype=bool)
    for p, r in zip(pts, rad):
        c = (p - lo) / BALL
        rc = r / BALL
        ir = int(np.ceil(rc))
        ic = np.round(c).astype(int)
        a = np.maximum(ic - ir, 0)
        b = np.minimum(ic + ir + 1, shape)
        xs = np.arange(a[0], b[0]) - c[0]
        ys = np.arange(a[1], b[1]) - c[1]
        zs = np.arange(a[2], b[2]) - c[2]
        d = (xs[:, None, None] ** 2 + ys[None, :, None] ** 2 + zs[None, None, :] ** 2) <= rc * rc
        occ[a[0]:b[0], a[1]:b[1], a[2]:b[2]] |= d
    return occ, lo


# ---------------------------------------------------------------------------
# bones
# ---------------------------------------------------------------------------

def build_skull():
    print("== Skull ==")
    z0, z1 = 1486.0, 1700.0
    H = cells(z1 - z0)
    fz, fgray = grid("skull_anterior", H, flip=True)
    sz, _ = grid("skull_lateral", H, flip=True)
    occ = fz.T[:, None, :] & sz.T[None, :, :]          # visual hull (x, y, z)
    carve_front(occ, fgray)                              # orbits, nose, teeth
    origin = (ctr(occ.shape[0], 0.0), ctr(occ.shape[1], 0.0), zc(z0))
    part("Skull", "Skull", occ, origin, ["skull_anterior", "skull_lateral"])


def build_thorax():
    print("== Thorax ==")
    z0, z1 = 1082.0, 1332.0
    H = cells(z1 - z0)
    fz, _ = grid("thorax_anterior", H, flip=True, holes="all")
    lz, _ = grid("thorax_lateral", H, holes="all")        # (z, y), column -> +Y
    Wx, Wy = fz.shape[1], lz.shape[1]
    occ = np.zeros((Wx, Wy, H), dtype=bool)
    for iz in range(H):
        xs = np.where(fz[iz])[0]
        ys = np.where(lz[iz])[0]
        if len(xs) == 0 or len(ys) == 0:
            continue
        occ[xs, int(ys.min()):int(ys.max()) + 1, iz] = True
    origin = (ctr(Wx, 0.0), ctr(Wy, 5.0), zc(z0))
    part("Thorax", "Thorax", occ, origin, ["thorax_anterior", "thorax_lateral"])


def build_spine():
    print("== Spine ==")
    z0, z1 = 826.0, 1545.0
    H = cells(z1 - z0)
    m, _ = grid("spine_lateral", H, flip=True)          # (z, y)
    occ2, mh = inflate(m, depth_k=0.85, base=1, max_half=25.0)   # (y, depth, z)
    occ = occ2.transpose(1, 0, 2)                       # (depth, y, z)
    origin_x = ctr(occ.shape[0], 0.0)
    origin_y = ctr(occ.shape[1], -30.0)
    base_z = zc(z0)
    centres = [row[1] * 1000.0 for row in S.SPINE]
    top = z1
    bottom = (S.SPINE_BY_NAME["L5"][1] - S.SPINE_BY_NAME["L5"][5]) * 1000.0
    for i, row in enumerate(S.SPINE):
        up = (centres[i - 1] + centres[i]) / 2.0 if i > 0 else top
        lo_mm = (centres[i] + centres[i + 1]) / 2.0 if i < len(S.SPINE) - 1 else bottom
        k0 = max(0, int(round((lo_mm - base_z) / BALL)))
        k1 = min(H, int(round((up - base_z) / BALL)))
        if k1 <= k0:
            continue
        part(row[0], "VertebralColumn", occ[:, :, k0:k1],
             (origin_x, origin_y, base_z + k0 * BALL), ["spine_lateral"])


def build_pelvis():
    print("== Pelvis ==")
    z0, z1 = 790.0, 980.0
    H = cells(z1 - z0)
    m, gray = grid("pelvis", H, flip=True, holes="lower2")
    occ, mh = inflate(m, depth_k=0.55, base=1, max_half=58.0)
    carve_front(occ, gray, max_carve_mm=2.0)              # engraved surface lines
    W = occ.shape[0]
    for k in range(W // 2):                             # exact left/right symmetry
        occ[k] = occ[W - 1 - k]
    origin = (ctr(W, 0.0), ctr(occ.shape[1], -5.0), zc(z0))
    xs = origin[0] + np.arange(W) * BALL
    zs = origin[2] + np.arange(occ.shape[2]) * BALL
    central = (np.abs(xs) <= 40.0)[:, None, None]
    zz = zs[None, None, :]
    sac_apex = S.SACRUM_APEX * 1000.0
    sac_top = S.SACRUM_TOP * 1000.0
    coc_tip = S.COCCYX_TIP * 1000.0
    part("Sacrum", "Pelvis", occ & central & (zz >= sac_apex) & (zz <= sac_top), origin, ["pelvis"])
    part("Coccyx", "Pelvis", occ & central & (zz >= coc_tip - 6.0) & (zz < sac_apex), origin, ["pelvis"])
    part("OsCoxae.R", "Pelvis", occ & (xs > 40.0)[:, None, None], origin, ["pelvis"])
    part("OsCoxae.L", "Pelvis", occ & (xs < -40.0)[:, None, None], origin, ["pelvis"])


def build_scapula():
    print("== Scapula ==")
    z0, z1 = 1232.0, 1434.0
    H = cells(z1 - z0)
    m, _ = grid("scapula_left", H, flip=False)
    occ, mh = inflate(m, depth_k=0.30, base=1, max_half=16.0)
    origin = (ctr(occ.shape[0], -105.0), ctr(occ.shape[1], -107.0), zc(z0))
    mirrored("Scapula.L", "UpperLimb.L", "Scapula.R", "UpperLimb.R", occ, origin, ["scapula_left"])


def build_clavicle():
    print("== Clavicles ==")
    ctrl = np.array([(0.022, 0.078, 1.392), (0.046, 0.086, 1.398), (0.078, 0.070, 1.408),
                     (0.108, 0.038, 1.420), (0.132, 0.010, 1.428), (0.150, -0.008, 1.428)]) * 1000.0
    rad_ctrl = [8.5, 7.5, 6.5, 6.0, 6.8, 8.5]
    seg = 120
    pts, rad = [], []
    for i in range(len(ctrl) - 1):
        for k in range(seg):
            t = k / seg
            pts.append(ctrl[i] * (1 - t) + ctrl[i + 1] * t)
            rad.append(rad_ctrl[i] * (1 - t) + rad_ctrl[i + 1] * t)
    pts.append(ctrl[-1])
    rad.append(rad_ctrl[-1])
    occ, lo = stamp(pts, rad)
    mirrored("Clavicle.R", "UpperLimb.R", "Clavicle.L", "UpperLimb.L", occ, lo, ["clavicle_curve"])


def build_humerus():
    print("== Humerus ==")
    z0, z1 = 1079.0, 1433.0
    H = cells(z1 - z0)
    m, _ = grid("humerus_left", H, flip=True)
    occ, mh = inflate(m, depth_k=0.80, base=1, max_half=14.0)
    origin = (ctr(occ.shape[0], -185.0), ctr(occ.shape[1], 0.0), zc(z0))
    mirrored("Humerus.L", "UpperLimb.L", "Humerus.R", "UpperLimb.R", occ, origin, ["humerus_left"])


def build_forearm():
    print("== Forearm ==")
    z0, z1 = 826.0, 1116.0
    H = cells(z1 - z0)
    m, _ = grid("forearm_left", H, flip=True)
    a, b = split_mask(m)
    for mask, name in ((a, "Ulna"), (b, "Radius")):
        occ, mh = inflate(mask, depth_k=0.70, base=1, max_half=9.0)
        origin = (ctr(occ.shape[0], -185.0), ctr(occ.shape[1], 0.0), zc(z0))
        mirrored(name + ".L", "UpperLimb.L", name + ".R", "UpperLimb.R", occ, origin, ["forearm_left"])


def build_hand():
    print("== Hand ==")
    z0, z1 = 635.0, 838.0
    H = cells(z1 - z0)
    m, _ = grid("hand_right", H, flip=True)
    occ, mh = inflate(m, depth_k=0.55, base=1, max_half=12.0)
    origin = (ctr(occ.shape[0], 203.0), ctr(occ.shape[1], 6.0), zc(z0))
    for f0, f1, base in ((0.00, 0.52, "Phalanges"), (0.52, 0.78, "Metacarpals"), (0.78, 1.00, "Carpals")):
        lo, hi = int(round(f0 * H)), int(round(f1 * H))
        sub = occ[:, :, lo:hi]
        org = (origin[0], origin[1], origin[2] + lo * BALL)
        mirrored(base + ".R", "UpperLimb.R", base + ".L", "UpperLimb.L", sub, org, ["hand_right"])


def build_femur():
    print("== Femur ==")
    z0, z1 = 470.0, 953.0
    H = cells(z1 - z0)
    m, _ = grid("femur_right", H, flip=True)
    occ, mh = inflate(m, depth_k=0.80, base=1, max_half=16.0)
    origin = (ctr(occ.shape[0], 99.0), ctr(occ.shape[1], -2.0), zc(z0))
    mirrored("Femur.R", "LowerLimb.R", "Femur.L", "LowerLimb.L", occ, origin, ["femur_right"])


def build_leg():
    print("== Leg ==")
    z0, z1 = 53.0, 464.0
    H = cells(z1 - z0)
    m, _ = grid("leg_right", H, flip=True)
    a, b = split_mask(m)
    for mask, name in ((a, "Fibula"), (b, "Tibia")):
        occ, mh = inflate(mask, depth_k=0.70, base=1, max_half=15.0)
        origin = (ctr(occ.shape[0], 90.0), ctr(occ.shape[1], 0.0), zc(z0))
        mirrored(name + ".R", "LowerLimb.R", name + ".L", "LowerLimb.L", occ, origin, ["leg_right"])


def build_foot():
    print("== Foot ==")
    ny = cells(276.0)
    m, _ = grid("foot_right", ny, flip=True)           # bottom-first
    mt = m[::-1]                                       # heel (row 0) to toe
    W = mt.shape[1]
    dt = ndimage.distance_transform_edt(mt)
    max_h = cells(30.0)
    hgt = np.clip(np.round(0.95 * dt + 2), 2, max_h).astype(np.int32)
    occ = np.zeros((W, ny, 2 * max_h), dtype=bool)
    rs, cs = np.nonzero(mt)
    for iy, ix in zip(rs, cs):
        occ[ix, iy, :2 * hgt[iy, ix]] = True
    origin = (ctr(W, 92.0), -80.0, zc(0.0))
    for f0, f1, base in ((0.00, 0.56, "Tarsals"), (0.56, 0.78, "Metatarsals"), (0.78, 1.00, "Phalanges")):
        lo, hi = int(round(f0 * ny)), int(round(f1 * ny))
        sub = occ[:, lo:hi, :]
        org = (origin[0], origin[1] + lo * BALL, origin[2])
        mirrored(base + ".R", "LowerLimb.R", base + ".L", "LowerLimb.L", sub, org, ["foot_right"])


# ---------------------------------------------------------------------------
# output
# ---------------------------------------------------------------------------

def simplify_all():
    total = sum(len(p["faces"]) for p in PARTS)
    ratio = min(1.0, TRIS_BUDGET / max(1, total))
    if ratio >= 1.0:
        return
    for p in PARTS:
        target = int(len(p["faces"]) * ratio)
        if len(p["faces"]) < 40 or target < 40:
            continue
        s = pyfqmr.Simplify()
        s.setMesh(p["verts"].astype(np.float64), p["faces"].astype(np.int32))
        s.simplify_mesh(target_count=target, aggressiveness=5, preserve_border=True, verbose=False)
        v, f, _ = s.getMesh()
        p["verts"] = np.asarray(v, dtype=np.float32)
        p["faces"] = np.asarray(f, dtype=np.uint32)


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
        accs.append({"bufferView": vb, "componentType": 5126, "count": int(len(g)), "type": "VEC3",
                     "min": g.min(axis=0).tolist(), "max": g.max(axis=0).tolist()})
        pos = len(accs) - 1
        ib = view(p["faces"].astype(np.uint32).reshape(-1).tobytes(), 34963)
        accs.append({"bufferView": ib, "componentType": 5125, "count": int(p["faces"].size), "type": "SCALAR"})
        idx = len(accs) - 1
        meshes.append({"name": p["name"],
                       "primitives": [{"attributes": {"POSITION": pos}, "indices": idx, "material": 0}]})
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
    print("GLB written:", path, "bytes", total)


def write_manifest(path, height_m):
    rows = []
    for p in PARTS:
        rows.append({"name": p["name"], "region": p["region"], "balls": p["balls"],
                     "triangles": int(len(p["faces"])), "views": p["views"]})
    with open(path, "w") as f:
        json.dump({"ball_mm": BALL, "target_height_m": 1.70, "measured_height_m": round(height_m, 4),
                   "parts": rows, "total_balls": sum(p["balls"] for p in PARTS)}, f, indent=1)


PREVIEW_PX_PER_M = 720.0
BONE_RGB = np.array([178, 154, 116], dtype=np.uint8)
PAPER_RGB = np.array([246, 243, 236], dtype=np.uint8)


def write_previews(out_dir):
    """Front and side projections of every ball mesh vertex, as PNG images.

    These are dot projections of the delivery mesh, not Blender renders.
    """
    os.makedirs(out_dir, exist_ok=True)
    allv = np.concatenate([p["verts"] for p in PARTS], axis=0)
    cx = 0.5 * float(allv[:, 0].min() + allv[:, 0].max())
    cy = 0.5 * float(allv[:, 1].min() + allv[:, 1].max())
    W, H = 700, 1400
    for name, h_axis, centre in (("front", 0, cx), ("side", 1, cy)):
        canvas = np.empty((H, W, 3), dtype=np.uint8)
        canvas[:] = PAPER_RGB
        for p in PARTS:
            v = p["verts"]
            u = np.round((v[:, h_axis] - centre) * PREVIEW_PX_PER_M + W / 2.0).astype(np.int64)
            r = np.round(H - 40 - v[:, 2] * PREVIEW_PX_PER_M).astype(np.int64)
            ok = (u >= 0) & (u < W) & (r >= 0) & (r < H)
            canvas[r[ok], u[ok]] = BONE_RGB
        Image.fromarray(canvas).save(os.path.join(out_dir, name + ".png"))
        print("preview written:", name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/ball")
    ap.add_argument("--glb", default="out/GraysSkeleton_0p5mm.glb")
    ap.add_argument("--previews", default="out/previews")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    build_skull()
    build_thorax()
    build_spine()
    build_pelvis()
    build_scapula()
    build_clavicle()
    build_humerus()
    build_forearm()
    build_hand()
    build_femur()
    build_leg()
    build_foot()
    simplify_all()
    allv = np.concatenate([p["verts"] for p in PARTS], axis=0)
    height = float(allv[:, 2].max() - allv[:, 2].min())
    print("height %.4f m, width %.4f m, depth %.4f m" % (
        height, float(allv[:, 0].max() - allv[:, 0].min()), float(allv[:, 1].max() - allv[:, 1].min())))
    write_glb(args.glb)
    write_previews(args.previews)
    write_manifest(os.path.join(args.out, "manifest.json"), height)
    print("BALL BUILD: %d parts, %d balls, %.1fs" % (
        len(PARTS), sum(p["balls"] for p in PARTS), time.time() - t0))


if __name__ == "__main__":
    main()
