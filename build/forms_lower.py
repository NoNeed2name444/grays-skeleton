"""Pelvis and lower limb: os coxae (hip bone), femur, patella, tibia,
fibula and the 26 bones of the foot, per side. Measured against Gray
235, 241, 244, 258 and 268.
"""
import math
import scale as S
import meshkit as K


def _interp_pts(pts, u):
    n = len(pts) - 1
    x = min(max(u, 0.0), 1.0) * n
    k = min(int(x), n - 1)
    f = x - k
    a, b = pts[k], pts[k + 1]
    return (a[0] + (b[0] - a[0]) * f,
            a[1] + (b[1] - a[1]) * f,
            a[2] + (b[2] - a[2]) * f)


# ---------------------------------------------------------------------------
# hip bone
# ---------------------------------------------------------------------------

def build_os_coxae(sx):
    b = K.Builder("OsCoxae." + ("R" if sx > 0 else "L"))
    # iliac wing: flared curved sheet from crest to the acetabular region
    top = [(0.036, -0.074, 0.998), (0.064, -0.056, 1.030), (0.096, -0.026, 1.040),
           (0.124, 0.006, 1.028), (0.148, 0.034, 0.994)]
    bot = [(0.046, -0.054, 0.925), (0.062, -0.040, 0.914), (0.080, -0.026, 0.905),
           (0.097, -0.010, 0.903), (0.113, 0.018, 0.910)]
    R, C = 8, 7
    rows = []
    for r in range(R):
        t = r / (R - 1)
        row = []
        for c in range(C):
            u = c / (C - 1)
            pt = _interp_pts(top, u)
            pb = _interp_pts(bot, u)
            x = pt[0] + (pb[0] - pt[0]) * t
            y = pt[1] + (pb[1] - pt[1]) * t
            z = pt[2] + (pb[2] - pt[2]) * t
            y -= 0.008 * math.sin(math.pi * u) * math.sin(math.pi * t)
            x += 0.004 * math.sin(math.pi * u) * math.sin(math.pi * t)
            row.append((sx * x, y, z))
        rows.append(row)
    b.add(K.sheet_shell(rows, 0.0080))
    # iliac crest ridge
    crest = [(sx * p[0], p[1] - 0.0015, p[2] + 0.0015) for p in top]
    b.add(K.sweep(crest, [0.0088, 0.0092, 0.0092, 0.0090, 0.0080],
                  [0.0065, 0.0075, 0.0078, 0.0076, 0.0066],
                  up_hint=(0, 0, 1), n=12, per_seg=4, e=0.86))
    # spines
    b.add(K.superellipsoid((sx * 0.148, 0.034, 0.994), (0.011, 0.010, 0.010),
                           e=0.85, segs=14, rings=8))     # ASIS
    b.add(K.superellipsoid((sx * 0.133, 0.030, 0.942), (0.009, 0.008, 0.010),
                           e=0.85, segs=12, rings=8))     # AIIS
    b.add(K.superellipsoid((sx * 0.036, -0.074, 0.998), (0.010, 0.008, 0.009),
                           e=0.85, segs=12, rings=8))     # PSIS
    # acetabulum: open bowl facing laterally with a raised rim
    rings = []
    nr, segs = 6, 22
    for k in range(nr):
        t = k / (nr - 1)
        x = 0.064 + 0.050 * t
        rad = 0.010 + 0.024 * (t ** 0.85)
        rings.append(K.ring_points((sx * x, 0.002, 0.900), rad, rad, n=segs,
                                   U=(0, 1, 0), V=(0, 0, 1)))
    b.add(K.loft_rings(rings, cap_start=True, cap_end=False))
    b.add(K.tube_ring((sx * 0.113, 0.002, 0.900), (sx, 0.0, 0.0),
                      0.0325, 0.0045, segs=24, sides=8))
    # ischium: body, tuberosity, ramus and spine (slimmer rami -> open foramen)
    isch = [(sx * 0.090, -0.027, 0.888), (sx * 0.079, -0.045, 0.850),
            (sx * 0.066, -0.055, 0.814)]
    b.add(K.sweep(isch, [0.0110, 0.0115, 0.0110], [0.0130, 0.0130, 0.0120],
                  up_hint=(0, 0, 1), n=14, per_seg=4, e=0.86))
    b.add(K.superellipsoid((sx * 0.064, -0.052, 0.803), (0.014, 0.018, 0.013),
                           e=0.80, segs=18, rings=10))
    ramus = [(sx * 0.064, -0.048, 0.804), (sx * 0.053, -0.020, 0.812),
             (sx * 0.040, 0.008, 0.824)]
    b.add(K.sweep(ramus, [0.0068, 0.0068, 0.0072], [0.0088, 0.0084, 0.0084],
                  up_hint=(0, 0, 1), n=12, per_seg=4, e=0.86))
    b.add(K.superellipsoid((sx * 0.071, -0.062, 0.868), (0.0065, 0.0085, 0.0075),
                           e=0.88, segs=12, rings=8))     # ischial spine
    # pubis: superior ramus, body, inferior ramus
    sup = [(sx * 0.088, 0.020, 0.888), (sx * 0.060, 0.045, 0.887),
           (sx * 0.032, 0.056, 0.882), (sx * 0.013, 0.058, 0.878)]
    b.add(K.sweep(sup, [0.0072, 0.0076, 0.0082, 0.0086],
                  [0.0082, 0.0086, 0.0092, 0.0096],
                  up_hint=(0, 0, 1), n=14, per_seg=4, e=0.86))
    b.add(K.superellipsoid((sx * 0.010, 0.058, 0.876), (0.0075, 0.012, 0.015),
                           e=0.78, segs=16, rings=8))     # pubic body
    inf = [(sx * 0.012, 0.052, 0.862), (sx * 0.024, 0.032, 0.842),
           (sx * 0.040, 0.008, 0.824)]
    b.add(K.sweep(inf, [0.0068, 0.0068, 0.0072], [0.0082, 0.0080, 0.0084],
                  up_hint=(0, 0, 1), n=12, per_seg=4, e=0.86))
    return b


# ---------------------------------------------------------------------------
# femur, patella, tibia, fibula
# ---------------------------------------------------------------------------

def build_femur(sx):
    b = K.Builder("Femur." + ("R" if sx > 0 else "L"))
    # head, neck, trochanters
    b.add(K.ellipsoid((sx * 0.092, 0.002, 0.900), (0.0225, 0.0225, 0.0225), segs=22, rings=12))
    neck = [(sx * 0.100, 0.002, 0.906), (sx * 0.116, -0.002, 0.918),
            (sx * 0.130, -0.006, 0.928)]
    b.add(K.sweep(neck, [0.0145, 0.0155, 0.0170], [0.0150, 0.0165, 0.0180],
                  up_hint=(0, 0, 1), n=14, per_seg=4, e=0.9))
    b.add(K.superellipsoid((sx * 0.136, -0.008, 0.929), (0.016, 0.020, 0.024),
                           e=0.86, segs=20, rings=12))
    b.add(K.superellipsoid((sx * 0.117, -0.020, 0.848), (0.0085, 0.0095, 0.0115),
                           e=0.88, segs=14, rings=8))
    # intertrochanteric crest hint
    b.add(K.sweep([(sx * 0.132, -0.022, 0.925), (sx * 0.124, -0.024, 0.890),
                   (sx * 0.117, -0.023, 0.856)],
                  [0.0045, 0.0045, 0.0040], [0.0070, 0.0070, 0.0060],
                  up_hint=(0, 0, 1), n=10, per_seg=4, e=0.88))
    # shaft (anatomical valgus: hip centre x=0.092, knee centre x=0.090;
    # the greater trochanter flares laterally)
    line = [
        (sx * 0.124, -0.004, 0.905),
        (sx * 0.122, -0.005, 0.840),
        (sx * 0.118, -0.004, 0.760),
        (sx * 0.111, -0.001, 0.680),
        (sx * 0.103, 0.002, 0.600),
        (sx * 0.096, 0.002, 0.545),
        (sx * 0.092, 0.001, 0.525),
    ]
    b.add(K.vertical_loft(line, [0.019, 0.018, 0.016, 0.0145, 0.0145, 0.018, 0.025],
                          [0.021, 0.020, 0.018, 0.0165, 0.016, 0.018, 0.022],
                          n=18, e=0.92))
    # distal metaphysis and blended condyles (bottom at z=0.470)
    b.add(K.superellipsoid((sx * 0.091, 0.002, 0.522), (0.029, 0.021, 0.032),
                           e=0.78, segs=20, rings=10))
    b.add(K.superellipsoid((sx * 0.073, -0.006, 0.493), (0.019, 0.024, 0.023),
                           e=0.90, segs=20, rings=12))
    b.add(K.superellipsoid((sx * 0.107, -0.006, 0.493), (0.019, 0.024, 0.023),
                           e=0.90, segs=20, rings=12))
    b.add(K.superellipsoid((sx * 0.090, 0.016, 0.515), (0.022, 0.017, 0.022),
                           e=0.82, segs=18, rings=10))
    b.add(K.superellipsoid((sx * 0.052, -0.002, 0.500), (0.0065, 0.0085, 0.0095),
                           e=0.88, segs=14, rings=8))
    b.add(K.superellipsoid((sx * 0.127, -0.004, 0.503), (0.0065, 0.0075, 0.0085),
                           e=0.88, segs=14, rings=8))
    b.add(K.superellipsoid((sx * 0.054, -0.004, 0.512), (0.0035, 0.0045, 0.0050),
                           e=0.88, segs=10, rings=6))
    return b


def build_patella(sx):
    b = K.Builder("Patella." + ("R" if sx > 0 else "L"))
    b.add(K.superellipsoid((sx * 0.090, 0.042, 0.512), (0.019, 0.009, 0.022),
                           e=0.68, segs=20, rings=12))
    return b


def build_tibia(sx):
    b = K.Builder("Tibia." + ("R" if sx > 0 else "L"))
    # condyles / plateau (top at z=0.462), blended into one smooth plateau
    b.add(K.superellipsoid((sx * 0.090, -0.003, 0.446), (0.028, 0.024, 0.016),
                           e=0.78, segs=20, rings=10))
    b.add(K.superellipsoid((sx * 0.071, -0.004, 0.447), (0.019, 0.023, 0.014),
                           e=0.88, segs=20, rings=10))
    b.add(K.superellipsoid((sx * 0.108, -0.004, 0.447), (0.018, 0.022, 0.014),
                           e=0.88, segs=20, rings=10))
    # intercondylar eminence
    for dx in (-0.0050, 0.0050):
        b.add(K.superellipsoid((sx * (0.090 + dx), -0.005, 0.460), (0.0040, 0.0065, 0.0045),
                               e=0.85, segs=10, rings=6))
    # tibial tuberosity
    b.add(K.superellipsoid((sx * 0.090, 0.028, 0.416), (0.011, 0.009, 0.022),
                           e=0.85, segs=16, rings=8))
    # shaft (slender midshaft, flaring gently at both ends)
    line = [
        (sx * 0.090, 0.000, 0.440),
        (sx * 0.090, 0.002, 0.370),
        (sx * 0.090, 0.002, 0.290),
        (sx * 0.090, 0.001, 0.200),
        (sx * 0.090, 0.000, 0.110),
        (sx * 0.090, -0.001, 0.089),
    ]
    b.add(K.vertical_loft(line, [0.023, 0.018, 0.0145, 0.0135, 0.016, 0.020],
                          [0.021, 0.018, 0.016, 0.0155, 0.016, 0.017], n=18, e=0.84))
    # distal end and medial malleolus
    b.add(K.superellipsoid((sx * 0.090, -0.001, 0.089), (0.022, 0.018, 0.014),
                           e=0.82, segs=18, rings=10))
    b.add(K.superellipsoid((sx * 0.071, -0.004, 0.070), (0.009, 0.013, 0.016),
                           e=0.88, segs=16, rings=10))
    return b


def build_fibula(sx):
    b = K.Builder("Fibula." + ("R" if sx > 0 else "L"))
    b.add(K.superellipsoid((sx * 0.109, -0.008, 0.448), (0.0095, 0.010, 0.012),
                           e=0.86, segs=16, rings=8))
    b.add(K.vertical_loft([(sx * 0.109, -0.007, 0.442), (sx * 0.112, -0.005, 0.418)],
                          [0.0078, 0.0074], [0.0078, 0.0074], n=12, e=0.92))
    line = [
        (sx * 0.112, -0.005, 0.420),
        (sx * 0.113, -0.003, 0.340),
        (sx * 0.111, -0.002, 0.250),
        (sx * 0.107, -0.003, 0.160),
        (sx * 0.104, -0.004, 0.092),
        (sx * 0.104, -0.004, 0.074),
    ]
    b.add(K.vertical_loft(line, [0.0075, 0.0070, 0.0065, 0.0068, 0.0085, 0.0085],
                          [0.0078, 0.0072, 0.0066, 0.0069, 0.0088, 0.0092], n=14, e=0.92))
    b.add(K.superellipsoid((sx * 0.105, -0.006, 0.068), (0.0080, 0.0100, 0.0170),
                           e=0.86, segs=16, rings=10))
    return b


# ---------------------------------------------------------------------------
# foot
# ---------------------------------------------------------------------------

_FX, _FY, _FZ = S.FOOT_ORIGIN
_A = math.radians(S.FOOT_TOE_OUT_DEG)
_CA, _SA = math.cos(_A), math.sin(_A)


def foot_pt(v, sx):
    x, y, z = v
    xr = x * _CA + y * _SA
    yr = -x * _SA + y * _CA
    return (sx * (_FX + xr), _FY + yr, z + _FZ)


def worldize(builder, sx):
    out = K.Builder(builder.name)
    out.verts = [foot_pt(v, sx) for v in builder.verts]
    out.faces = list(builder.faces)
    return out


def _local_long_bone(b, base, head, rb, rs, rh, bow=0.0, tip=False, dense=False):
    bx, by, bz = base
    hx, hy, hz = head
    ctl = [base]
    for t in (0.25, 0.50, 0.75):
        x = bx + (hx - bx) * t
        y = by + (hy - by) * t
        z = bz + (hz - bz) * t - bow * math.sin(math.pi * t)
        ctl.append((x, y, z))
    ctl.append(head)
    rw = [rb * 0.95, rb * 0.90, rs, rs * 1.02, rh * 1.05, rh]
    rt = [rb * 0.92, rb * 0.85, rs * 0.95, rs * 0.98, rh * 0.98, rh * 0.92]
    b.add(K.sweep(ctl, rw, rt, up_hint=(0, 0, 1), n=14 if dense else 12, per_seg=4, e=0.86))
    b.add(K.superellipsoid(base, (rb * 1.02, rb * 0.95, rb * 0.90),
                           e=0.85, segs=14, rings=8))
    b.add(K.superellipsoid(head, (rh * 1.05, rh * 1.00, rh * 0.95),
                           e=0.85, segs=14, rings=8))
    if tip:
        dx, dy, dz = hx - bx, hy - by, hz - bz
        b.add(K.superellipsoid((hx + 0.10 * dx, hy + 0.10 * dy, hz + 0.08 * dz),
                               (rh * 1.15, rh * 0.90, rh * 0.95),
                               e=0.78, segs=12, rings=8))


def build_foot(sx, coll, mat, log):
    suf = "R" if sx > 0 else "L"

    # talus
    b = K.Builder("Talus." + suf)
    b.add(K.superellipsoid((0.000, 0.006, 0.051), (0.0185, 0.024, 0.020),
                           e=0.85, segs=18, rings=10))
    b.add(K.superellipsoid((0.000, 0.008, 0.054), (0.0170, 0.019, 0.017),
                           e=0.82, segs=16, rings=8))
    b.add(K.superellipsoid((-0.005, 0.030, 0.042), (0.0120, 0.014, 0.012),
                           e=0.85, segs=14, rings=8))
    b.add(K.superellipsoid((-0.008, 0.039, 0.041), (0.0100, 0.010, 0.010),
                           e=0.85, segs=12, rings=8))
    b.add(K.superellipsoid((0.012, 0.012, 0.042), (0.0070, 0.009, 0.007),
                           e=0.85, segs=10, rings=8))
    obj = worldize(b, sx).make_object(coll, mat, smooth=True)
    log.append(obj.name)

    # calcaneus
    b = K.Builder("Calcaneus." + suf)
    b.add(K.superellipsoid((0.000, -0.018, 0.034), (0.022, 0.047, 0.025),
                           e=0.72, segs=22, rings=12, rot=(10, 0, 0)))
    b.add(K.superellipsoid((0.000, -0.060, 0.024), (0.018, 0.020, 0.022),
                           e=0.82, segs=18, rings=10))
    b.add(K.superellipsoid((-0.014, -0.006, 0.045), (0.010, 0.014, 0.009),
                           e=0.85, segs=14, rings=8))    # sustentaculum tali
    obj = worldize(b, sx).make_object(coll, mat, smooth=True)
    log.append(obj.name)

    # navicular
    b = K.Builder("Navicular." + suf)
    b.add(K.superellipsoid((-0.010, 0.044, 0.044), (0.017, 0.013, 0.015),
                           e=0.82, segs=16, rings=10))
    b.add(K.superellipsoid((-0.023, 0.038, 0.036), (0.006, 0.007, 0.008),
                           e=0.85, segs=10, rings=8))
    obj = worldize(b, sx).make_object(coll, mat, smooth=True)
    log.append(obj.name)

    # cuboid
    b = K.Builder("Cuboid." + suf)
    b.add(K.superellipsoid((0.018, 0.041, 0.038), (0.015, 0.017, 0.016),
                           e=0.76, segs=16, rings=10))
    obj = worldize(b, sx).make_object(coll, mat, smooth=True)
    log.append(obj.name)

    # cuneiforms
    for name, c, r in S.CUNEIFORMS:
        b = K.Builder(name + "." + suf)
        b.add(K.superellipsoid(c, r, e=0.78, segs=16, rings=10))
        obj = worldize(b, sx).make_object(coll, mat, smooth=True)
        log.append(obj.name)

    # metatarsals
    for name, base, head, rb, rs, rh in S.METATARSALS:
        b = K.Builder(name + "." + suf)
        _local_long_bone(b, base, head, rb, rs, rh, bow=0.0020, dense=True)
        if name == "Metatarsal5":
            # styloid tuberosity at the base of the fifth metatarsal
            b.add(K.superellipsoid((0.040, 0.052, 0.035), (0.007, 0.009, 0.007),
                                   e=0.85, segs=10, rings=8))
        obj = worldize(b, sx).make_object(coll, mat, smooth=True)
        log.append(obj.name)

    # toes
    for toe, segs in S.TOE_PHALANGES:
        for label, base, head, rb, rs, rh, is_tip in segs:
            b = K.Builder("Phalanx_%s_%s.%s" % (toe, label, suf))
            _local_long_bone(b, base, head, rb, rs, rh, bow=0.0007, tip=is_tip)
            obj = worldize(b, sx).make_object(coll, mat, smooth=True)
            log.append(obj.name)


def build_pelvis(coll, mats, log):
    for sx, suf in ((1, "R"), (-1, "L")):
        obj = build_os_coxae(sx).make_object(coll, mats["Bone"], smooth=True)
        log.append(obj.name)


def build_lower_limb(sx, coll, mats, log):
    for fn in (build_femur, build_patella, build_tibia, build_fibula):
        obj = fn(sx).make_object(coll, mats["Bone"], smooth=True)
        log.append(obj.name)
    build_foot(sx, coll, mats["Bone"], log)
