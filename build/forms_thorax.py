"""Thorax: sternum, twelve pairs of ribs and the costal cartilages.
Measurements follow Gray 112 (anterior), 113 (posterior), 114 (lateral),
115 (sternum and cartilages) and 360 (lower ribs and costal arch).
"""
import math
import scale as S
import meshkit as K


def rib_spec(n):
    for row in S.RIBS:
        if row[0] == n:
            return row
    raise KeyError(n)


def rib_controls(n, sx):
    _, Xmax, x_cc, y_cc, z_cc, kind = rib_spec(n)
    _, zT, yT, rxb, ryb, rzT, _ = S.SPINE_BY_NAME["T%d" % n]
    z_post = zT + 0.004
    # head, neck/tubercle, angle
    p_head = (sx * 0.013, yT - ryb * 0.85, z_post)
    p_neck = (sx * 0.033, yT - 0.050, z_post + 0.001)
    p_ang = (sx * (0.052 if n <= 2 else 0.060), yT - 0.060, z_post - 0.004)
    drop = z_post - z_cc
    if kind == "floating" and n == 12:
        p3 = (sx * 0.066, yT - 0.038, z_post - drop * 0.42)
        p_tip = (sx * x_cc, y_cc, z_cc)
        path = [p_head, p_neck, p_ang, p3, p_tip]
        rw = [0.0040, 0.0036, 0.0034, 0.0030, 0.0022]
        rt = [0.0055, 0.0055, 0.0058, 0.0055, 0.0044]
        return path, rw, rt
    if kind == "floating" and n == 11:
        p3 = (sx * 0.086, yT - 0.010, z_post - drop * 0.42)
        p_tip = (sx * x_cc, y_cc, z_cc)
        path = [p_head, p_neck, p_ang, p3, p_tip]
        rw = [0.0040, 0.0036, 0.0034, 0.0030, 0.0022]
        rt = [0.0058, 0.0058, 0.0060, 0.0056, 0.0045]
        return path, rw, rt

    y_mid = 0.004 + 0.012 * math.exp(-((n - 1) / 2.0) ** 2)
    z_mid = z_post - drop * 0.40
    p_mid = (sx * Xmax, y_mid, z_mid)
    p_ant = (sx * Xmax * 0.78, min(0.087, y_cc + 0.008), z_cc + drop * 0.20)
    p_cc = (sx * x_cc, y_cc, z_cc)
    path = [p_head, p_neck, p_ang, p_mid, p_ant, p_cc]
    if n == 1:
        rw = [0.0050, 0.0050, 0.0046, 0.0042, 0.0038, 0.0034]
        rt = [0.0055, 0.0055, 0.0056, 0.0056, 0.0052, 0.0046]
    else:
        t = 1.0 - 0.05 * max(0, n - 7)
        rw = [0.0042 * t, 0.0038 * t, 0.0035 * t, 0.0031 * t, 0.0028 * t, 0.0024 * t]
        rt = [0.0070, 0.0074, 0.0082, 0.0086, 0.0078, 0.0064]
        rt = [r * (1.0 - 0.025 * max(0, n - 8)) for r in rt]
    return path, rw, rt


def build_rib(n, sx, coll, mat, log):
    path, rw, rt = rib_controls(n, sx)
    b = K.Builder("Rib.%02d.%s" % (n, "R" if sx > 0 else "L"))
    b.add(K.sweep(path, rw, rt, up_hint=(0, 0, 1), n=12, per_seg=5, e=0.86))
    obj = b.make_object(coll, mat, smooth=True)
    log.append(obj.name)
    return obj


def build_cartilage(n, sx, coll, mat, log):
    _, Xmax, x_cc, y_cc, z_cc, kind = rib_spec(n)
    start = (sx * x_cc, y_cc, z_cc)
    if n <= 7:
        xs, ys, zs = S.CARTILAGE_STERNAL[n]
        end = (sx * xs, ys, zs)
        # gentle anterior bow, dipping slightly before rising to the sternum
        mid1 = (sx * (0.68 * x_cc + 0.32 * xs), 0.5 * (y_cc + ys) + 0.006,
                z_cc + 0.25 * (zs - z_cc) - 0.0025)
        mid2 = (sx * (0.32 * x_cc + 0.68 * xs), 0.5 * (y_cc + ys) + 0.009,
                z_cc + 0.72 * (zs - z_cc))
        path = [start, mid1, mid2, end]
        rw = [0.0045, 0.0042, 0.0038, 0.0034]
        rt = [0.0074, 0.0070, 0.0064, 0.0058]
        if n <= 2:
            # first two cartilages are short and wide
            rw = [0.0050, 0.0046, 0.0042, 0.0038]
            rt = [0.0060, 0.0058, 0.0054, 0.0050]
        if n == 1:
            # first rib cartilage runs almost straight forward to the manubrium
            path = [start, ((start[0] + end[0]) * 0.5, (start[1] + end[1]) * 0.5 + 0.002,
                            (start[2] + end[2]) * 0.5 + 0.001), end]
            rw = [0.0050, 0.0044, 0.0038]
            rt = [0.0058, 0.0054, 0.0050]
    else:
        xj, yj, zj = S.CARTILAGE_MARGIN_JOIN[n]
        end = (sx * xj, yj, zj)
        mid1 = (sx * (0.72 * x_cc + 0.28 * xj), y_cc + 0.007, z_cc - 0.003)
        mid2 = (sx * (0.34 * x_cc + 0.66 * xj), y_cc + 0.011, z_cc + 0.58 * (zj - z_cc))
        path = [start, mid1, mid2, end]
        rw = [0.0048, 0.0044, 0.0040, 0.0036]
        rt = [0.0076, 0.0072, 0.0068, 0.0062]
    b = K.Builder("CostalCartilage.%02d.%s" % (n, "R" if sx > 0 else "L"))
    b.add(K.sweep(path, rw, rt, up_hint=(0, 0, 1), n=10, per_seg=5, e=0.88))
    obj = b.make_object(coll, mat, smooth=True)
    log.append(obj.name)
    return obj


def build_sternum(coll, mat, log):
    b = K.Builder("Sternum")
    zt = S.STERNUM_Z["top"]
    za = S.STERNUM_Z["angle"]
    zb = S.STERNUM_Z["body_bottom"]
    # manubrium (narrower and flatter than the first pass)
    stations = [
        (zt, 0.023, 0.0085, 0.080),
        (zt - 0.015, 0.026, 0.0090, 0.081),
        (zt - 0.040, 0.020, 0.0085, 0.082),
        (za, 0.017, 0.0085, 0.083),
        (za - 0.022, 0.017, 0.0085, 0.084),
        (za - 0.060, 0.018, 0.0085, 0.085),
        (za - 0.105, 0.016, 0.0080, 0.085),
        (zb, 0.013, 0.0078, 0.084),
    ]
    line = [(0.0, y, z) for z, rx, ry, y in stations]
    b.add(K.vertical_loft(line, [rx for _, rx, _, _ in stations],
                          [ry for _, _, ry, _ in stations], n=20, e=0.55))
    # xiphoid process
    xi = S.STERNUM_Z["xiphoid"]
    line2 = [(0.0, 0.083, zb + 0.003), (0.0, 0.081, zb - 0.020),
             (0.0, 0.078, xi)]
    b.add(K.vertical_loft(line2, [0.009, 0.0065, 0.0025], [0.0036, 0.0030, 0.0020], n=12, e=0.75))
    obj = b.make_object(coll, mat, smooth=True)
    log.append(obj.name)
    return obj


def build_thorax(coll, mats, log):
    build_sternum(coll, mats["Bone"], log)
    for n in range(1, 13):
        for sx, suf in ((1, "R"), (-1, "L")):
            build_rib(n, sx, coll, mats["Bone"], log)
    for n in range(1, 11):
        for sx, suf in ((1, "R"), (-1, "L")):
            build_cartilage(n, sx, coll, mats["Cartilage"], log)
