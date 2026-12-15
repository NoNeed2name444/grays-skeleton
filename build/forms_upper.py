"""Upper limb: clavicle, scapula, humerus, radius, ulna and the 27 bones
of the hand, per side. Measured against Gray 202, 203, 204, 207, 213
and 220. Right side x > 0, left side is built from the same numbers.
"""
import math
from mathutils import Vector
import scale as S
import meshkit as K


def add_sweep(b, path, rw, rt, n=12, per_seg=5, e=0.9, up_hint=(0, 0, 1)):
    b.add(K.sweep(path, rw, rt, up_hint=up_hint, n=n, per_seg=per_seg, e=e))


# ---------------------------------------------------------------------------
# shoulder girdle
# ---------------------------------------------------------------------------

def build_clavicle(sx):
    b = K.Builder("Clavicle." + ("R" if sx > 0 else "L"))
    path = [
        (sx * 0.022, 0.078, 1.392),
        (sx * 0.046, 0.086, 1.398),
        (sx * 0.078, 0.070, 1.408),
        (sx * 0.108, 0.038, 1.420),
        (sx * 0.132, 0.010, 1.428),
        (sx * 0.150, -0.008, 1.428),
    ]
    rw = [0.0105, 0.0095, 0.0080, 0.0075, 0.0085, 0.0110]
    rt = [0.0110, 0.0095, 0.0080, 0.0065, 0.0055, 0.0045]
    add_sweep(b, path, rw, rt, n=12, per_seg=5, e=0.86)
    b.add(K.superellipsoid((sx * 0.022, 0.078, 1.390), (0.011, 0.013, 0.012),
                           e=0.82, segs=14, rings=8))
    b.add(K.superellipsoid((sx * 0.150, -0.008, 1.428), (0.012, 0.011, 0.0050),
                           e=0.75, segs=14, rings=6))
    return b


def _scapula_medial(t):
    pts = [(0.070, -0.084, 1.426), (0.072, -0.086, 1.380),
           (0.075, -0.087, 1.310), (0.079, -0.082, 1.225),
           (0.082, -0.075, 1.135)]
    return _poly_interp(pts, t)


def _scapula_lateral(t):
    pts = [(0.140, -0.040, 1.420), (0.134, -0.050, 1.360),
           (0.122, -0.059, 1.285), (0.105, -0.066, 1.215),
           (0.083, -0.074, 1.140)]
    return _poly_interp(pts, t)


def _poly_interp(pts, t):
    n = len(pts) - 1
    x = min(max(t, 0.0), 1.0) * n
    k = min(int(x), n - 1)
    f = x - k
    a, b = pts[k], pts[k + 1]
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f)


def build_scapula(sx):
    b = K.Builder("Scapula." + ("R" if sx > 0 else "L"))
    R, C = 9, 9
    rows = []
    for r in range(R):
        t = r / (R - 1)
        m = _scapula_medial(t)
        l = _scapula_lateral(t)
        row = []
        for c in range(C):
            u = c / (C - 1)
            x = m[0] + (l[0] - m[0]) * u
            y = m[1] + (l[1] - m[1]) * u
            z = m[2] + (l[2] - m[2]) * u
            # dorsal convexity, costal concavity and a slight sweep forward at the lateral border
            y -= 0.0065 * math.sin(math.pi * u) * math.sin(math.pi * min(t * 0.95, 0.5))
            z += 0.004 * math.sin(math.pi * u) * (1.0 - t) * t * 4.0
            row.append((sx * x, y, z))
        rows.append(row)
    b.add(K.sheet_shell(rows, 0.0065))
    # spine of the scapula on the dorsal surface
    spine_path = [
        (sx * 0.071, -0.094, 1.362),
        (sx * 0.090, -0.088, 1.386),
        (sx * 0.116, -0.075, 1.412),
        (sx * 0.136, -0.058, 1.430),
    ]
    add_sweep(b, spine_path, [0.0065, 0.0080, 0.0090, 0.0100],
              [0.0075, 0.0095, 0.0110, 0.0110], n=12, per_seg=5, e=0.85)
    # acromion: flattened process from the spine end over the shoulder joint
    b.add(K.superellipsoid((sx * 0.160, -0.026, 1.438), (0.034, 0.014, 0.0075),
                           e=0.72, segs=20, rings=10, rot=(0, 0, sx * 40)))
    # coracoid process hooking forward and laterally
    cor = [
        (sx * 0.142, -0.038, 1.418),
        (sx * 0.148, -0.018, 1.424),
        (sx * 0.156, 0.004, 1.423),
        (sx * 0.160, 0.020, 1.418),
    ]
    add_sweep(b, cor, [0.0078, 0.0072, 0.0064, 0.0050],
              [0.0095, 0.0085, 0.0072, 0.0050], n=12, per_seg=5, e=0.88)
    # glenoid cavity and neck
    b.add(K.superellipsoid((sx * 0.150, -0.024, 1.398), (0.0080, 0.0160, 0.0230),
                           e=0.80, segs=18, rings=10))
    b.add(K.superellipsoid((sx * 0.141, -0.036, 1.398), (0.0150, 0.0195, 0.0230),
                           e=0.75, segs=16, rings=10))
    return b


# ---------------------------------------------------------------------------
# long bones of the arm and forearm
# ---------------------------------------------------------------------------

def build_humerus(sx):
    b = K.Builder("Humerus." + ("R" if sx > 0 else "L"))
    # head and tubercles
    b.add(K.ellipsoid((sx * 0.174, -0.005, 1.402), (0.0225, 0.0225, 0.0225), segs=22, rings=12))
    b.add(K.superellipsoid((sx * 0.182, -0.003, 1.394), (0.019, 0.021, 0.018),
                           e=0.90, segs=18, rings=10))
    b.add(K.superellipsoid((sx * 0.194, -0.001, 1.416), (0.012, 0.015, 0.017),
                           e=0.88, segs=18, rings=10))
    b.add(K.superellipsoid((sx * 0.174, 0.012, 1.405), (0.009, 0.008, 0.011),
                           e=0.88, segs=14, rings=8))
    # shaft
    line = [
        (sx * 0.186, -0.002, 1.378),
        (sx * 0.189, 0.000, 1.330),
        (sx * 0.190, 0.001, 1.270),
        (sx * 0.189, 0.000, 1.210),
        (sx * 0.186, 0.000, 1.155),
        (sx * 0.184, 0.002, 1.128),
    ]
    b.add(K.vertical_loft(line, [0.0170, 0.0145, 0.0120, 0.0115, 0.0135, 0.0185],
                          [0.0175, 0.0155, 0.0130, 0.0125, 0.0130, 0.0145], n=18, e=0.92))
    # deltoid tuberosity
    b.add(K.superellipsoid((sx * 0.195, 0.004, 1.255), (0.008, 0.007, 0.019),
                           e=0.85, segs=12, rings=8))
    # distal flared block and blended condyles
    b.add(K.superellipsoid((sx * 0.183, 0.002, 1.116), (0.029, 0.015, 0.022),
                           e=0.75, segs=20, rings=10))
    b.add(K.superellipsoid((sx * 0.199, 0.000, 1.098), (0.0115, 0.0135, 0.0125),
                           e=0.90, segs=18, rings=10))
    b.add(K.superellipsoid((sx * 0.174, 0.002, 1.095), (0.0135, 0.0150, 0.0135),
                           e=0.88, segs=18, rings=10))
    b.add(K.superellipsoid((sx * 0.152, -0.003, 1.092), (0.0080, 0.0090, 0.0100),
                           e=0.90, segs=14, rings=8))
    b.add(K.superellipsoid((sx * 0.209, -0.002, 1.103), (0.0065, 0.0070, 0.0075),
                           e=0.90, segs=14, rings=8))
    return b


def build_radius(sx):
    b = K.Builder("Radius." + ("R" if sx > 0 else "L"))
    # head and neck
    b.add(K.superellipsoid((sx * 0.196, 0.000, 1.082), (0.0125, 0.0125, 0.0065),
                           e=0.86, segs=18, rings=8))
    b.add(K.vertical_loft([(sx * 0.196, 0.000, 1.079), (sx * 0.1945, 0.002, 1.058)],
                          [0.0088, 0.0082], [0.0088, 0.0082], n=14, e=0.95))
    # radial tuberosity
    b.add(K.superellipsoid((sx * 0.189, 0.008, 1.050), (0.0075, 0.0075, 0.0110),
                           e=0.86, segs=12, rings=8))
    # shaft (thicker and flared at both ends)
    line = [
        (sx * 0.194, 0.000, 1.062),
        (sx * 0.196, -0.001, 1.000),
        (sx * 0.199, -0.002, 0.940),
        (sx * 0.202, -0.003, 0.885),
        (sx * 0.204, -0.004, 0.858),
    ]
    b.add(K.vertical_loft(line, [0.0090, 0.0078, 0.0075, 0.0095, 0.0150],
                          [0.0100, 0.0088, 0.0085, 0.0100, 0.0110], n=16, e=0.92))
    # distal expansion and styloid process
    b.add(K.superellipsoid((sx * 0.203, -0.004, 0.847), (0.0165, 0.0115, 0.0135),
                           e=0.85, segs=18, rings=10))
    b.add(K.superellipsoid((sx * 0.211, -0.006, 0.836), (0.0065, 0.0075, 0.0085),
                           e=0.90, segs=12, rings=8))
    return b


def build_ulna(sx):
    b = K.Builder("Ulna." + ("R" if sx > 0 else "L"))
    # olecranon and coronoid process
    b.add(K.superellipsoid((sx * 0.160, -0.010, 1.100), (0.0115, 0.0145, 0.0165),
                           e=0.80, segs=18, rings=10))
    b.add(K.superellipsoid((sx * 0.166, 0.010, 1.078), (0.0100, 0.0110, 0.0090),
                           e=0.86, segs=14, rings=8))
    # shaft
    line = [
        (sx * 0.166, 0.002, 1.070),
        (sx * 0.168, 0.001, 1.010),
        (sx * 0.170, 0.000, 0.940),
        (sx * 0.172, -0.001, 0.880),
        (sx * 0.173, -0.002, 0.850),
    ]
    b.add(K.vertical_loft(line, [0.0115, 0.0095, 0.0085, 0.0078, 0.0095],
                          [0.0115, 0.0095, 0.0086, 0.0080, 0.0095], n=16, e=0.92))
    # head and styloid process
    b.add(K.superellipsoid((sx * 0.173, -0.003, 0.841), (0.0105, 0.0110, 0.0075),
                           e=0.86, segs=16, rings=8))
    b.add(K.superellipsoid((sx * 0.164, -0.008, 0.834), (0.0045, 0.0050, 0.0085),
                           e=0.90, segs=10, rings=8))
    return b


# ---------------------------------------------------------------------------
# hand
# ---------------------------------------------------------------------------

def small_long_bone(b, base, head, rb, rs, rh, sx, bow=0.0, dense=False):
    """Metacarpal / phalanx built as a shaft plus base and head shells."""
    bx, by, bz = sx * base[0], base[1], base[2]
    hx, hy, hz = sx * head[0], head[1], head[2]
    vs = [(bx, by, bz)]
    ts = [0.12, 0.30, 0.52, 0.74, 0.88]
    for t in ts:
        x = bx + (hx - bx) * t
        y = by + (hy - by) * t - bow * math.sin(math.pi * t)
        z = bz + (hz - bz) * t
        vs.append((x, y, z))
    vs.append((hx, hy, hz))
    rx = [rb * 0.95, rb, rb * 0.88, rs, rs * 0.98, rs * 1.02, rh]
    ry = [rb * 0.86, rb * 0.86, rb * 0.78, rs * 0.92, rs * 0.94, rs * 0.96, rh * 0.92]
    n = 14 if dense else 12
    b.add(K.vertical_loft(vs, rx, ry, n=n, e=0.88))
    b.add(K.superellipsoid((bx, by, bz), (rb * 1.02, rb * 0.90, rb * 0.82),
                           e=0.86, segs=14, rings=8))
    b.add(K.superellipsoid((hx, hy, hz), (rh * 1.04, rh * 0.95, rh * 0.95),
                           e=0.86, segs=14, rings=8))


def build_hand(sx, coll, mats, log):
    suf = "R" if sx > 0 else "L"
    # carpals
    for name, c, r in S.CARPALS:
        b = K.Builder(name + "." + suf)
        b.add(K.superellipsoid((sx * c[0], c[1], c[2]), r, e=0.82, segs=14, rings=8))
        obj = b.make_object(coll, mats["Bone"], smooth=True)
        log.append(obj.name)
    # metacarpals
    for name, base, head, rb, rs, rh in S.METACARPALS:
        b = K.Builder(name + "." + suf)
        small_long_bone(b, base, head, rb, rs, rh, sx, bow=0.0012)
        obj = b.make_object(coll, mats["Bone"], smooth=True)
        log.append(obj.name)
    # phalanges
    for digit, segs in S.PHALANGES:
        for label, base, head, rb, rs, rh, is_tip in segs:
            b = K.Builder("Phalanx_%s_%s.%s" % (digit, label, suf))
            small_long_bone(b, base, head, rb, rs, rh, sx, bow=0.0006)
            if is_tip:
                # ungual tuft at the distal end
                hx, hy, hz = sx * head[0], head[1], head[2]
                bx, by, bz = sx * base[0], base[1], base[2]
                dx, dy, dz = hx - bx, hy - by, hz - bz
                L = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
                tx, ty, tz = hx + 0.10 * dx, hy + 0.10 * dy, hz + 0.10 * dz
                b.add(K.superellipsoid((tx, ty, tz), (rh * 1.12, rh * 0.82, rh * 0.95),
                                       e=0.78, segs=12, rings=8,
                                       rot=K.rot_y(math.degrees(math.atan2(dx, -dz)))))
            obj = b.make_object(coll, mats["Bone"], smooth=True)
            log.append(obj.name)


def build_upper_limb(sx, coll, mats, log):
    for fn in (build_clavicle, build_scapula, build_humerus, build_radius, build_ulna):
        obj = fn(sx).make_object(coll, mats["Bone"], smooth=True)
        log.append(obj.name)
    build_hand(sx, coll, mats, log)
