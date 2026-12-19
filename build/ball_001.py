"""Gray's Skeleton, 0.1 mm balls, 1.70 m tall.

The 0.5 mm build traced the Gray's plates onto a 0.5 mm lattice. This build
evaluates the same construction at 0.1 mm pitch, so every ball is 0.1 mm across
and the traced silhouette, depth profile and carving are sampled 5x finer:

  * several plates (skull, thorax): per-height slices of the visual hull; the
    skull face is carved from the anterior plate engraving;
  * one plate (pelvis, spine, limbs): the silhouette is inflated in depth with
    a distance transform, so every height slice is a filled ball slice;
  * pelvis: the plate silhouette is carved 2 mm from the front face and mirrored
    left/right; paired bones are mirrored as whole meshes.

The lattice is never held whole: it is processed one 3.2 mm slab of height
slices at a time (marching cubes on the ball distance field, 0.4 mm of empty
context on each side). Slabs are welded into 128-slice chunks (their interior
seam rings coincide exactly), each chunk is simplified with pyfqmr while only
its two outer cut rings are preserved, then the chunks are welded again and the
closed parts are simplified under a 2.4M-triangle budget and GitHub's 100 MB
file limit. All bones go into one GLB under SK_GraysSkeleton.

Needs numpy, scipy, Pillow, scikit-image, pyfqmr. System Python only.

Run:
  python3 build/ball_001.py --out out/ball01 --glb out/GraysSkeleton_0p1mm.glb
"""
import os
import sys
import json
import time
import math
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

BALL = 0.1                        # mm: ball diameter and lattice pitch
R_MM = 0.05 + 0.01                # ball radius plus 0.02 mm weld overlap
R_CELL = R_MM / BALL              # 0.6 cells
SLAB = 32                         # height slices meshed per marching-cubes pass
PAD = 4                           # empty context slices on each side of a slab
CHUNK = 128                       # slices welded and simplified together (4 slabs)
SIMPLIFY_RATIO = 0.005            # keeps about 2.3M triangles of ~460M
TRIS_BUDGET = 2_400_000
MAX_GLB_BYTES = 95_000_000        # GitHub rejects files over 100 MB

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
    """Plate onto H rows of 0.1 mm cells. Returns (z, x) arrays, row 0 = bottom."""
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


def cells(mm):
    return max(1, int(round(float(mm) / BALL)))


def ctr(n, centre_mm):
    """Ball-centre coordinate of index 0 so n cells are centred on centre_mm."""
    return float(centre_mm) - (n - 1) * BALL / 2.0


def zc(z0_mm):
    """Ball-centre coordinate of index 0 so the bottom ball sits on z0."""
    return float(z0_mm) + R_MM


# ---------------------------------------------------------------------------
# slice helpers
# ---------------------------------------------------------------------------

def inflate_half(m, depth_k, base, max_half_mm):
    """Half-thickness in cells for every (z, x) of a silhouette, as the 0.5 mm build."""
    dt = ndimage.distance_transform_edt(m)
    mh = max(1, int(round(max_half_mm / BALL)))
    half = np.clip(np.round(depth_k * dt + base), base, mh).astype(np.int32)
    return half, mh


def inflated_fn(m, half, mh):
    """slice_fn(iz) -> (x, y) bool slice of an inflated silhouette."""
    yy = np.arange(2 * mh + 1)

    def fn(iz):
        row = m[iz]
        if not row.any():
            return None
        h = half[iz]
        return row[:, None] & (np.abs(yy[None, :] - mh) <= h[:, None])

    return fn


def stamp_slices(pts, rad, origin, nx, ny, nz):
    """slice_fn(iz) -> (x, y) bool slice of balls swept along a curve."""
    c = (pts - np.asarray(origin, dtype=np.float64)[None, :]) / BALL
    rc = np.asarray(rad, dtype=np.float64) / BALL
    n = len(c)
    xx_all = np.arange(nx, dtype=np.float64)[:, None]
    yy_all = np.arange(ny, dtype=np.float64)[None, :]

    def fn(iz):
        msk = np.zeros((nx, ny), dtype=bool)
        for j in range(n):
            dz = iz - c[j, 2]
            r = rc[j]
            if abs(dz) >= r:
                continue
            rr = math.sqrt(r * r - dz * dz)
            x0 = max(0, int(math.floor(c[j, 0] - rr)))
            x1 = min(nx, int(math.ceil(c[j, 0] + rr)) + 1)
            y0 = max(0, int(math.floor(c[j, 1] - rr)))
            y1 = min(ny, int(math.ceil(c[j, 1] + rr)) + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            dx = xx_all[x0:x1] - c[j, 0]
            dy = yy_all[:, y0:y1] - c[j, 1]
            msk[x0:x1, y0:y1] |= (dx * dx + dy * dy) <= rr * rr
        return msk

    return fn


# ---------------------------------------------------------------------------
# mesh a plan, one slab of height slices at a time
# ---------------------------------------------------------------------------

def weld(verts, faces):
    """Merge vertices with identical float32 positions (slab seam rings)."""
    key = np.ascontiguousarray(verts, dtype=np.float32).view(np.uint32).reshape(-1, 3)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    if len(uniq) == len(verts):
        return verts, faces
    v = uniq.view(np.float32).reshape(-1, 3).astype(np.float32)
    f = inv[faces].astype(np.int32)
    return v, f


def simplify(v, f, target, preserve_border):
    if len(f) <= 48 or target >= len(f):
        return v, f
    s = pyfqmr.Simplify()
    s.setMesh(np.ascontiguousarray(v, dtype=np.float64),
              np.ascontiguousarray(f, dtype=np.int32))
    s.simplify_mesh(target_count=int(target), aggressiveness=5,
                    preserve_border=preserve_border, verbose=False)
    v2, f2, _ = s.getMesh()
    return np.asarray(v2, dtype=np.float64), np.asarray(f2, dtype=np.int32)


def build_mesh(plan):
    name = plan["name"]
    nx, ny, nz = plan["nx"], plan["ny"], plan["nz"]
    ox, oy, oz = plan["origin"]
    fn = plan["slice_fn"]
    views = plan.get("views", [])
    ratio = plan.get("ratio", SIMPLIFY_RATIO)
    parts_v = []
    parts_f = []
    chunk_v = []
    chunk_f = []
    chunk_slices = 0
    vcount = 0
    balls = 0

    def flush_chunk():
        nonlocal chunk_slices, vcount
        if not chunk_v:
            chunk_slices = 0
            return
        v = np.concatenate(chunk_v, axis=0)
        f = np.concatenate(chunk_f, axis=0)
        chunk_v.clear()
        chunk_f.clear()
        chunk_slices = 0
        # weld the interior slab seams (their rings coincide exactly); the
        # chunk's two outer cut rings stay as the only preserved border
        v, f = weld(v.astype(np.float32), f)
        target = max(24, int(round(len(f) * ratio)))
        v, f = simplify(v.astype(np.float64), f, target, preserve_border=True)
        v = (v / 1000.0).astype(np.float32)
        parts_v.append(v)
        parts_f.append(f + vcount)
        vcount += len(v)

    for k0 in range(0, nz, SLAB):
        k1 = min(nz, k0 + SLAB)
        zlo = k0 - PAD
        K = (k1 + PAD) - zlo
        occ = np.zeros((nx + 4, ny + 4, K), dtype=bool)
        for j in range(K):
            iz = zlo + j
            if iz < 0 or iz >= nz:
                continue
            sl = fn(iz)
            if sl is None:
                continue
            if k0 <= iz < k1:
                balls += int(sl.sum())
            occ[2:2 + nx, 2:2 + ny, j] = sl
        if not occ.any():
            continue
        dist = ndimage.distance_transform_edt(~occ).astype(np.float32)
        phi = (R_CELL - dist).astype(np.float32)
        del dist
        v, f, _, _ = measure.marching_cubes(phi, 0.0, spacing=(BALL, BALL, BALL),
                                             allow_degenerate=False)
        del phi
        if len(f) == 0:
            continue
        cz = (v[f[:, 0], 2] + v[f[:, 1], 2] + v[f[:, 2], 2]) / 3.0 / BALL
        layer = np.floor(cz + 1e-6).astype(np.int32)
        keep = (layer >= PAD) & (layer <= PAD + (k1 - k0) - 1)
        if not keep.any():
            continue
        f = f[keep]
        used = np.unique(f)
        remap = np.full(len(v), -1, dtype=np.int32)
        remap[used] = np.arange(len(used), dtype=np.int32)
        v = v[used]
        f = remap[f]
        # array cell 0 sits at (ox - 2*BALL, oy - 2*BALL, oz + zlo*BALL); v is in mm
        v[:, 0] += ox - 2.0 * BALL
        v[:, 1] += oy - 2.0 * BALL
        v[:, 2] += oz + zlo * BALL
        chunk_v.append(v.astype(np.float32))
        chunk_f.append(f.astype(np.int32))
        chunk_slices += k1 - k0
        if chunk_slices >= CHUNK:
            flush_chunk()
    flush_chunk()

    if not parts_v:
        print("skip (empty)", name)
        return None
    # weld the chunk seams: their preserved rings coincide exactly
    verts, faces = weld(np.concatenate(parts_v, axis=0), np.concatenate(parts_f, axis=0))
    return {"name": name, "region": plan["region"], "balls": balls, "verts": verts,
            "faces": faces, "views": views}


def simplify_all():
    """Bring the welded parts under the triangle budget and GitHub's 100 MB limit.

    The parts are closed after the chunk-seam weld, so this pass may collapse
    anywhere (preserve_border=False) and has no seam rings to keep.
    """
    total = sum(len(p["faces"]) for p in PARTS)
    est = sum(len(p["verts"]) * 12 + len(p["faces"]) * 12 for p in PARTS) + 2_000_000
    print("before final simplify: %d triangles, about %.1f MB" % (total, est / 1e6))
    for _ in range(4):
        if total <= TRIS_BUDGET and est <= MAX_GLB_BYTES:
            break
        ratio = min(TRIS_BUDGET / max(1, total), MAX_GLB_BYTES / max(1, est)) * 0.97
        for p in PARTS:
            target = max(40, int(round(len(p["faces"]) * ratio)))
            v, f = simplify(p["verts"].astype(np.float64), p["faces"], target,
                            preserve_border=False)
            p["verts"] = v.astype(np.float32)
            p["faces"] = f.astype(np.int32)
        total = sum(len(p["faces"]) for p in PARTS)
        est = sum(len(p["verts"]) * 12 + len(p["faces"]) * 12 for p in PARTS) + 2_000_000
    print("after final simplify: %d triangles, about %.1f MB" % (total, est / 1e6))


def add_part(plan, mirror=None):
    res = build_mesh(plan)
    if res is None:
        return
    PARTS.append(res)
    print("PART %-22s balls=%10d tris=%9d" % (res["name"], res["balls"], len(res["faces"])))
    if mirror:
        name, region = mirror
        v = res["verts"].copy()
        v[:, 0] = -v[:, 0]
        f = res["faces"][:, ::-1].copy()
        PARTS.append({"name": name, "region": region, "balls": res["balls"], "verts": v,
                      "faces": f, "views": res["views"]})
        print("PART %-22s balls=%10d tris=%9d" % (name, res["balls"], len(f)))


# ---------------------------------------------------------------------------
# bones
# ---------------------------------------------------------------------------

def part_skull():
    print("== Skull ==")
    z0, z1 = 1486.0, 1700.0
    H = cells(z1 - z0)
    fz, fgray = grid("skull_anterior", H, flip=True)
    sz, _ = grid("skull_lateral", H, flip=True)
    Wx, Wy = fz.shape[1], sz.shape[1]
    dmap = ndimage.gaussian_filter(1.0 - fgray, sigma=1.1 / BALL).astype(np.float32)
    max_carve = cells(18.0)
    yy = np.arange(Wy)

    def fn(iz):
        fr = fz[iz]
        if not fr.any():
            return None
        sr = sz[iz]
        if not sr.any():
            return None
        ys = np.where(sr)[0]
        hi, cnt = int(ys.max()), int(sr.sum())
        msk = np.zeros((Wx, Wy), dtype=bool)
        msk[fr] = sr
        frac = np.clip((dmap[iz, fr] - 0.32) / 0.36, 0.0, 1.0)
        carve = np.minimum(np.round(frac * max_carve).astype(np.int32), int(0.62 * cnt))
        msk[fr] &= (yy[None, :] <= (hi - carve)[:, None])
        return msk

    add_part({"name": "Skull", "region": "Skull", "nx": Wx, "ny": Wy, "nz": H,
              "origin": (ctr(Wx, 0.0), ctr(Wy, 0.0), zc(z0)), "slice_fn": fn,
              "views": ["skull_anterior", "skull_lateral"]})


def part_thorax():
    print("== Thorax ==")
    z0, z1 = 1082.0, 1332.0
    H = cells(z1 - z0)
    fz, _ = grid("thorax_anterior", H, flip=True, holes="all")
    lz, _ = grid("thorax_lateral", H, holes="all")
    Wx, Wy = fz.shape[1], lz.shape[1]

    def fn(iz):
        fr = fz[iz]
        if not fr.any():
            return None
        lr = lz[iz]
        ys = np.where(lr)[0]
        if len(ys) == 0:
            return None
        lo, hi = int(ys.min()), int(ys.max()) + 1
        msk = np.zeros((Wx, Wy), dtype=bool)
        msk[:, lo:hi] = fr[:, None]
        return msk

    add_part({"name": "Thorax", "region": "Thorax", "nx": Wx, "ny": Wy, "nz": H,
              "origin": (ctr(Wx, 0.0), ctr(Wy, 5.0), zc(z0)), "slice_fn": fn,
              "views": ["thorax_anterior", "thorax_lateral"]})


def part_spine():
    print("== Spine ==")
    z0, z1 = 826.0, 1545.0
    H = cells(z1 - z0)
    m, _ = grid("spine_lateral", H, flip=True)      # (H, Wy): lateral silhouette
    half, mh = inflate_half(m, 0.85, 1, 25.0)
    Wy, nx = m.shape[1], 2 * mh + 1
    xx = np.arange(nx)
    ox, oy, oz = ctr(nx, 0.0), ctr(Wy, -30.0), zc(z0)

    def full_fn(iz):
        row = m[iz]
        if not row.any():
            return None
        h = half[iz]
        return row[None, :] & (np.abs(xx[:, None] - mh) <= h[None, :])

    centres = [row[1] * 1000.0 for row in S.SPINE]
    bottom = (S.SPINE_BY_NAME["L5"][1] - S.SPINE_BY_NAME["L5"][5]) * 1000.0
    for i, row in enumerate(S.SPINE):
        up = (centres[i - 1] + centres[i]) / 2.0 if i > 0 else z1
        lo_mm = (centres[i] + centres[i + 1]) / 2.0 if i < len(S.SPINE) - 1 else bottom
        k0 = max(0, int(round((lo_mm - oz) / BALL)))
        k1 = min(H, int(round((up - oz) / BALL)))
        if k1 <= k0:
            continue

        def fn(iz, k0=k0):
            return full_fn(k0 + iz)

        add_part({"name": row[0], "region": "VertebralColumn", "nx": nx, "ny": Wy,
                  "nz": k1 - k0, "origin": (ox, oy, oz + k0 * BALL), "slice_fn": fn,
                  "views": ["spine_lateral"]})


def part_pelvis():
    print("== Pelvis ==")
    z0, z1 = 790.0, 980.0
    H = cells(z1 - z0)
    m, gray = grid("pelvis", H, flip=True, holes="lower2")
    half, mh = inflate_half(m, 0.55, 1, 58.0)
    W, ny = m.shape[1], 2 * mh + 1
    yy = np.arange(ny)
    dmap = ndimage.gaussian_filter(1.0 - gray, sigma=1.1 / BALL).astype(np.float32)
    max_carve = cells(2.0)
    ox, oy, oz = ctr(W, 0.0), ctr(ny, -5.0), zc(z0)
    xs = ox + np.arange(W) * BALL
    zs = oz + np.arange(H) * BALL
    half_w = W // 2

    def base_fn(iz):
        row = m[iz]
        if not row.any():
            return None
        h = half[iz]
        msk = row[:, None] & (np.abs(yy[None, :] - mh) <= h[:, None])
        cols = np.where(row)[0]
        hi = ny - 1 - np.argmax(msk[cols][:, ::-1], axis=1)
        cnt = msk[cols].sum(axis=1)
        frac = np.clip((dmap[iz, cols] - 0.32) / 0.36, 0.0, 1.0)
        carve = np.minimum(np.round(frac * max_carve).astype(np.int32),
                           (0.62 * cnt).astype(np.int32))
        msk[cols] &= (yy[None, :] <= (hi - carve)[:, None])
        msk[:half_w] = msk[::-1][:half_w]              # exact left/right symmetry
        return msk

    def sub_plan(name, zlo, zhi, xmask):
        if zhi <= zlo:
            return

        def fn(iz, zlo=zlo, xmask=xmask):
            msk = base_fn(zlo + iz)
            if msk is None:
                return None
            return msk & xmask[:, None]

        add_part({"name": name, "region": "Pelvis", "nx": W, "ny": ny, "nz": zhi - zlo,
                  "origin": (ox, oy, oz + zlo * BALL), "slice_fn": fn, "views": ["pelvis"]})

    sac_top = S.SACRUM_TOP * 1000.0
    sac_apex = S.SACRUM_APEX * 1000.0
    coc_tip = S.COCCYX_TIP * 1000.0
    k_sac0 = int(np.searchsorted(zs, sac_apex, side="left"))
    k_sac1 = int(np.searchsorted(zs, sac_top, side="right"))
    k_coc0 = int(np.searchsorted(zs, coc_tip - 6.0, side="left"))
    central = np.abs(xs) <= 40.0
    sub_plan("Sacrum", k_sac0, k_sac1, central)
    sub_plan("Coccyx", k_coc0, k_sac0, central)
    sub_plan("OsCoxae.R", 0, H, xs > 40.0)
    sub_plan("OsCoxae.L", 0, H, xs < -40.0)


def part_scapula():
    print("== Scapula ==")
    z0, z1 = 1232.0, 1434.0
    H = cells(z1 - z0)
    m, _ = grid("scapula_left", H, flip=False)
    half, mh = inflate_half(m, 0.30, 1, 16.0)
    W, ny = m.shape[1], 2 * mh + 1
    add_part({"name": "Scapula.L", "region": "UpperLimb.L", "nx": W, "ny": ny, "nz": H,
              "origin": (ctr(W, -105.0), ctr(ny, -107.0), zc(z0)),
              "slice_fn": inflated_fn(m, half, mh), "views": ["scapula_left"]},
             mirror=("Scapula.R", "UpperLimb.R"))


def part_clavicle():
    print("== Clavicles ==")
    ctrl = np.array([(0.022, 0.078, 1.392), (0.046, 0.086, 1.398), (0.078, 0.070, 1.408),
                     (0.108, 0.038, 1.420), (0.132, 0.010, 1.428), (0.150, -0.008, 1.428)]) * 1000.0
    rad_ctrl = [8.5, 7.5, 6.5, 6.0, 6.8, 8.5]
    seg = 480
    pts, rad = [], []
    for i in range(len(ctrl) - 1):
        for k in range(seg):
            t = k / seg
            pts.append(ctrl[i] * (1 - t) + ctrl[i + 1] * t)
            rad.append(rad_ctrl[i] * (1 - t) + rad_ctrl[i + 1] * t)
    pts.append(ctrl[-1])
    rad.append(rad_ctrl[-1])
    pts = np.asarray(pts, dtype=np.float64)
    rad = np.asarray(rad, dtype=np.float64)
    lo = pts.min(axis=0) - rad.max() - BALL
    hi = pts.max(axis=0) + rad.max() + BALL
    nx, ny, nz = (int(v) for v in np.ceil((hi - lo) / BALL).astype(int) + 1)
    fn = stamp_slices(pts, rad, lo, nx, ny, nz)
    add_part({"name": "Clavicle.R", "region": "UpperLimb.R", "nx": nx, "ny": ny, "nz": nz,
              "origin": tuple(float(v) for v in lo), "slice_fn": fn, "views": ["clavicle_curve"]},
             mirror=("Clavicle.L", "UpperLimb.L"))


def part_humerus():
    print("== Humerus ==")
    z0, z1 = 1079.0, 1433.0
    H = cells(z1 - z0)
    m, _ = grid("humerus_left", H, flip=True)
    half, mh = inflate_half(m, 0.80, 1, 14.0)
    W, ny = m.shape[1], 2 * mh + 1
    add_part({"name": "Humerus.L", "region": "UpperLimb.L", "nx": W, "ny": ny, "nz": H,
              "origin": (ctr(W, -185.0), ctr(ny, 0.0), zc(z0)),
              "slice_fn": inflated_fn(m, half, mh), "views": ["humerus_left"]},
             mirror=("Humerus.R", "UpperLimb.R"))


def part_forearm():
    print("== Forearm ==")
    z0, z1 = 826.0, 1116.0
    H = cells(z1 - z0)
    m, _ = grid("forearm_left", H, flip=True)
    a, b = split_mask(m)
    for mask, name, mir in ((a, "Ulna", "Ulna.R"), (b, "Radius", "Radius.R")):
        half, mh = inflate_half(mask, 0.70, 1, 9.0)
        W, ny = mask.shape[1], 2 * mh + 1
        add_part({"name": name + ".L", "region": "UpperLimb.L", "nx": W, "ny": ny, "nz": H,
                  "origin": (ctr(W, -185.0), ctr(ny, 0.0), zc(z0)),
                  "slice_fn": inflated_fn(mask, half, mh), "views": ["forearm_left"]},
                 mirror=(mir, "UpperLimb.R"))


def part_hand():
    print("== Hand ==")
    z0, z1 = 635.0, 838.0
    H = cells(z1 - z0)
    m, _ = grid("hand_right", H, flip=True)
    half, mh = inflate_half(m, 0.55, 1, 12.0)
    W, ny = m.shape[1], 2 * mh + 1
    ifn = inflated_fn(m, half, mh)
    for f0, f1, base in ((0.00, 0.52, "Phalanges"), (0.52, 0.78, "Metacarpals"),
                         (0.78, 1.00, "Carpals")):
        lo, hi = int(round(f0 * H)), int(round(f1 * H))

        def fn(iz, lo=lo):
            return ifn(lo + iz)

        add_part({"name": base + ".R", "region": "UpperLimb.R", "nx": W, "ny": ny,
                  "nz": hi - lo, "origin": (ctr(W, 203.0), ctr(ny, 6.0), zc(z0) + lo * BALL),
                  "slice_fn": fn, "views": ["hand_right"]},
                 mirror=(base + ".L", "UpperLimb.L"))


def part_femur():
    print("== Femur ==")
    z0, z1 = 470.0, 953.0
    H = cells(z1 - z0)
    m, _ = grid("femur_right", H, flip=True)
    half, mh = inflate_half(m, 0.80, 1, 16.0)
    W, ny = m.shape[1], 2 * mh + 1
    add_part({"name": "Femur.R", "region": "LowerLimb.R", "nx": W, "ny": ny, "nz": H,
              "origin": (ctr(W, 99.0), ctr(ny, -2.0), zc(z0)),
              "slice_fn": inflated_fn(m, half, mh), "views": ["femur_right"]},
             mirror=("Femur.L", "LowerLimb.L"))


def part_leg():
    print("== Leg ==")
    z0, z1 = 53.0, 464.0
    H = cells(z1 - z0)
    m, _ = grid("leg_right", H, flip=True)
    a, b = split_mask(m)
    for mask, name, mir in ((a, "Fibula", "Fibula.L"), (b, "Tibia", "Tibia.L")):
        half, mh = inflate_half(mask, 0.70, 1, 15.0)
        W, ny = mask.shape[1], 2 * mh + 1
        add_part({"name": name + ".R", "region": "LowerLimb.R", "nx": W, "ny": ny, "nz": H,
                  "origin": (ctr(W, 90.0), ctr(ny, 0.0), zc(z0)),
                  "slice_fn": inflated_fn(mask, half, mh), "views": ["leg_right"]},
                 mirror=(mir, "LowerLimb.L"))


def part_foot():
    print("== Foot ==")
    ny_len = cells(276.0)
    m, _ = grid("foot_right", ny_len, flip=True)        # (rows=foot length, cols=W)
    mt = m[::-1]                                         # heel row 0 to toe
    W = mt.shape[1]
    dt = ndimage.distance_transform_edt(mt)
    max_h = cells(30.0)
    hgt = np.clip(np.round(0.95 * dt + 2), 2, max_h).astype(np.int32)
    nz = 2 * max_h
    mt_t = mt.T                                          # (W, ny_len)
    hgt2 = 2 * hgt.T                                     # (W, ny_len)
    origin_x, origin_y, origin_z = ctr(W, 92.0), -80.0, zc(0.0)

    def full_fn(iz):
        return mt_t & (hgt2 > iz)

    for f0, f1, base in ((0.00, 0.56, "Tarsals"), (0.56, 0.78, "Metatarsals"),
                         (0.78, 1.00, "Phalanges")):
        lo, hi = int(round(f0 * ny_len)), int(round(f1 * ny_len))

        def fn(iz, lo=lo, hi=hi):
            return full_fn(iz)[:, lo:hi]

        add_part({"name": base + ".R", "region": "LowerLimb.R", "nx": W, "ny": hi - lo,
                  "nz": nz, "origin": (origin_x, origin_y + lo * BALL, origin_z),
                  "slice_fn": fn, "views": ["foot_right"]},
                 mirror=(base + ".L", "LowerLimb.L"))


# ---------------------------------------------------------------------------
# output
# ---------------------------------------------------------------------------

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
        accs.append({"bufferView": ib, "componentType": 5125, "count": int(p["faces"].size),
                     "type": "SCALAR"})
        idx = len(accs) - 1
        meshes.append({"name": p["name"],
                       "primitives": [{"attributes": {"POSITION": pos}, "indices": idx,
                                       "material": 0}]})
        nodes.append({"name": p["name"], "mesh": len(meshes) - 1,
                      "extras": {"region": p["region"], "balls": p["balls"]}})
        nodes[0]["children"].append(len(nodes) - 1)

    gltf = {
        "asset": {"version": "2.0", "generator": "grays-skeleton ball_001"},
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
    """Front and side projections of every bone mesh vertex, as PNG images."""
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
    ap.add_argument("--out", default="out/ball01")
    ap.add_argument("--glb", default="out/GraysSkeleton_0p1mm.glb")
    ap.add_argument("--previews", default="out/previews")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    part_skull()
    part_thorax()
    part_spine()
    part_pelvis()
    part_scapula()
    part_clavicle()
    part_humerus()
    part_forearm()
    part_hand()
    part_femur()
    part_leg()
    part_foot()
    simplify_all()
    allv = np.concatenate([p["verts"] for p in PARTS], axis=0)
    height = float(allv[:, 2].max() - allv[:, 2].min())
    print("height %.4f m, width %.4f m, depth %.4f m" % (
        height, float(allv[:, 0].max() - allv[:, 0].min()), float(allv[:, 1].max() - allv[:, 1].min())))
    print("total triangles %d, budget %d" % (sum(len(p["faces"]) for p in PARTS), TRIS_BUDGET))
    write_glb(args.glb)
    write_previews(args.previews)
    write_manifest(os.path.join(args.out, "manifest.json"), height)
    print("BALL BUILD 0.1 mm: %d parts, %d balls, %.1fs" % (
        len(PARTS), sum(p["balls"] for p in PARTS), time.time() - t0))


if __name__ == "__main__":
    main()
