"""Vertebral column: C1-L5 as separate vertebrae, sacrum, coccyx and the
intervertebral discs. Curvature and segment levels follow Gray 111
(lateral column); individual shapes follow Gray 84, 93, 95 and 96.
"""
import math
import scale as S
import meshkit as K


def build_atlas():
    b = K.Builder("C1")
    _, z, y, rx, ry, rz, kind = S.SPINE_BY_NAME["C1"]
    # lateral masses
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.016, -0.004, z), (0.0095, 0.011, 0.0070),
                               e=0.72, segs=16, rings=8))
        # superior articular facet for the occipital condyle
        b.add(K.superellipsoid((sx * 0.0155, -0.002, z + 0.0062), (0.0090, 0.0115, 0.0028),
                               e=0.8, segs=14, rings=6))
        # transverse process
        path = [(sx * 0.020, -0.004, z), (sx * 0.032, -0.003, z), (sx * 0.042, -0.002, z)]
        b.add(K.sweep(path, [0.0048, 0.0044, 0.0038], [0.0048, 0.0044, 0.0038],
                      up_hint=(0, 0, 1), n=8, per_seg=3))
    # anterior arch
    ant = [(-0.016, 0.002, z), (-0.009, 0.012, z), (0.0, 0.016, z),
           (0.009, 0.012, z), (0.016, 0.002, z)]
    b.add(K.sweep(ant, [0.0036, 0.0038, 0.0040, 0.0038, 0.0036],
                  [0.0045, 0.0048, 0.0050, 0.0048, 0.0045],
                  up_hint=(0, 0, 1), n=10, per_seg=4))
    # posterior arch
    post = [(-0.016, -0.008, z), (-0.009, -0.021, z), (0.0, -0.029, z),
            (0.009, -0.021, z), (0.016, -0.008, z)]
    b.add(K.sweep(post, [0.0035, 0.0036, 0.0038, 0.0036, 0.0035],
                  [0.0042, 0.0042, 0.0045, 0.0042, 0.0042],
                  up_hint=(0, 0, 1), n=10, per_seg=4))
    # posterior tubercle
    b.add(K.superellipsoid((0.0, -0.031, z), (0.0045, 0.0050, 0.0050),
                           e=0.8, segs=10, rings=6))
    return b


def build_axis():
    b = K.Builder("C2")
    _, z, y, rx, ry, rz, kind = S.SPINE_BY_NAME["C2"]
    b.add(K.superellipsoid((0, y, z), (rx, ry, rz), e=0.62, segs=20, rings=10))
    # dens (odontoid process) rising behind the anterior arch of the atlas
    dens = [(0, 0.001, z + 0.004), (0, 0.001, z + 0.015), (0, 0.000, z + 0.025)]
    b.add(K.vertical_loft(dens, [0.0075, 0.0064, 0.0056], [0.0075, 0.0064, 0.0056],
                          n=12, e=0.9))
    # pedicles and laminae
    for sx in (-1, 1):
        b.add(K.sweep([(sx * rx * 0.65, y - ry * 0.6, z + rz * 0.2),
                       (sx * rx * 0.75, y - ry * 1.5, z + rz * 0.1)],
                      [0.0050, 0.0050], [0.0055, 0.0055], up_hint=(0, 0, 1), n=8, per_seg=3))
        b.add(K.sweep([(sx * rx * 0.72, y - ry * 1.4, z + rz * 0.1),
                       (sx * 0.004, y - ry * 2.4, z)],
                      [0.0060, 0.0070], [0.0070, 0.0080], up_hint=(0, 0, 1), n=8, per_seg=3))
        # superior articular facets
        b.add(K.superellipsoid((sx * 0.014, y - ry * 0.2, z + rz * 0.85),
                               (0.0070, 0.0090, 0.0038), e=0.85, segs=12, rings=6))
        # transverse processes
        b.add(K.superellipsoid((sx * 0.023, y - 0.005, z), (0.0085, 0.0065, 0.0060),
                               e=0.85, segs=10, rings=6))
        # inferior articular processes
        b.add(K.superellipsoid((sx * 0.012, y - ry * 1.3, z - rz * 0.95),
                               (0.0050, 0.0060, 0.0065), e=0.85, segs=10, rings=6))
    # large bifid spinous process
    spin = [(0, y - ry * 2.0, z + 0.001), (0, y - 0.032, z - 0.001), (0, y - 0.048, z - 0.005)]
    b.add(K.sweep(spin, [0.0090, 0.0080, 0.0065], [0.0075, 0.0070, 0.0060],
                  up_hint=(0, 0, 1), n=10, per_seg=4))
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.0045, y - 0.049, z - 0.006),
                               (0.0040, 0.0060, 0.0040), e=0.85, segs=8, rings=6))
    return b


def build_generic(label):
    _, z, y, rx, ry, rz, kind = S.SPINE_BY_NAME[label]
    b = K.Builder(label)
    e_body = {"cervical": 0.66, "thoracic": 0.64, "lumbar": 0.62}[kind]
    b.add(K.superellipsoid((0, y, z), (rx, ry, rz), e=e_body, segs=20, rings=12))

    if kind == "cervical":
        ped_r, ped_h = 0.0042, 0.0048
        lam_r = (0.0048, 0.0055)
        spin_len = {"C3": 0.019, "C4": 0.020, "C5": 0.020, "C6": 0.024, "C7": 0.038}[label]
        spin_dz = -0.004 if label != "C7" else 0.000
        spin_rw = (0.0052, 0.0042)
        spin_rt = (0.0050, 0.0038)
        tp_x = {"C3": 0.021, "C4": 0.022, "C5": 0.022, "C6": 0.023, "C7": 0.027}[label]
        tp_y = y - 0.014
        tp_z = z + 0.001
        tp_rw = (0.0045, 0.0040)
        tp_rt = (0.0050, 0.0044)
        art_r = (0.0045, 0.0055, 0.0065)
        art_y = y - ry * 1.35
    elif kind == "thoracic":
        ped_r, ped_h = 0.0046, 0.0052
        lam_r = (0.0050, 0.0058)
        # spinous processes slope steeply down in the mid-thorax
        t = int(label[1:])
        spin_len = 0.028 + 0.020 * math.sin(math.pi * (t - 1) / 11.0)
        spin_dz = -0.012 - 0.026 * math.sin(math.pi * (t - 1) / 11.0)
        spin_rw = (0.0050, 0.0042)
        spin_rt = (0.0058, 0.0048)
        tp_x = rx + 0.012 + 0.008 * math.sin(math.pi * (t - 1) / 11.0)
        tp_y = y - 0.020
        tp_z = z - 0.003 + 0.008 * math.sin(math.pi * (t - 1) / 11.0)
        tp_rw = (0.0055, 0.0068)
        tp_rt = (0.0055, 0.0062)
        art_r = (0.0050, 0.0060, 0.0080)
        art_y = y - ry * 1.35
    else:
        ped_r, ped_h = 0.0068, 0.0078
        lam_r = (0.0070, 0.0082)
        t = int(label[1:])
        spin_len = 0.034 + 0.003 * t
        spin_dz = 0.001 + 0.001 * (t - 1)
        spin_rw = (0.0085, 0.0072)   # hatchet-shaped, tall in Z, thin in X
        spin_rt = (0.0070, 0.0105)
        tp_x = rx + 0.013 + 0.0015 * t
        tp_y = y - 0.009
        tp_z = z + 0.001
        tp_rw = (0.0060, 0.0048)
        tp_rt = (0.0058, 0.0045)
        art_r = (0.0068, 0.0078, 0.0105)
        art_y = y - ry * 1.30

    for sx in (-1, 1):
        # pedicle
        p0 = (sx * rx * 0.66, y - ry * 0.58, z + rz * 0.30)
        p1 = (sx * rx * 0.72, y - ry * 1.48, z + rz * 0.08)
        b.add(K.sweep([p0, p1], [ped_r, ped_r], [ped_r, ped_h],
                      up_hint=(0, 0, 1), n=8, per_seg=2))
        # lamina
        l0 = (sx * rx * 0.68, y - ry * 1.42, z + rz * 0.04)
        l1 = (sx * 0.0015, y - ry * 2.15, z + spin_dz * 0.25)
        b.add(K.sweep([l0, l1], [lam_r[0], lam_r[1]], [lam_r[0], lam_r[1]],
                      up_hint=(0, 0, 1), n=8, per_seg=3))
        # transverse process
        t0 = (sx * (rx * 0.62), y - ry * 1.05, z + 0.001)
        t1 = (sx * tp_x, tp_y, tp_z)
        b.add(K.sweep([t0, t1], [tp_rw[0], tp_rw[1]], [tp_rt[0], tp_rt[1]],
                      up_hint=(0, 0, 1), n=8, per_seg=3))
        # superior articular process
        b.add(K.superellipsoid((sx * rx * 0.72, art_y, z + rz * 1.05),
                               (art_r[0], art_r[1], art_r[2]),
                               e=0.85, segs=12, rings=6))
        # inferior articular process
        b.add(K.superellipsoid((sx * rx * 0.62, art_y - 0.0015, z - rz * 1.02),
                               (art_r[0] * 0.9, art_r[1] * 0.9, art_r[2] * 0.85),
                               e=0.85, segs=12, rings=6))
        if kind == "lumbar":
            # mammillary process on the back of the superior articular process
            b.add(K.superellipsoid((sx * rx * 0.80, art_y - 0.008, z + rz * 1.0),
                                   (0.0035, 0.0035, 0.0045), e=0.9, segs=8, rings=6))

    # spinous process
    s0 = (0, y - ry * 2.00, z + spin_dz * 0.10)
    s1 = (0, y - ry * 2.00 - spin_len * 0.55, z + spin_dz * 0.45)
    s2 = (0, y - ry * 2.00 - spin_len, z + spin_dz)
    b.add(K.sweep([s0, s1, s2], [spin_rw[0], spin_rw[0] * 0.9, spin_rw[1]],
                  [spin_rt[0], spin_rt[0], spin_rt[1]],
                  up_hint=(0, 0, 1), n=10, per_seg=4))
    if label in ("C3", "C4", "C5"):
        # bifid tip
        for sx in (-1, 1):
            b.add(K.superellipsoid((sx * 0.0030, y - ry * 2.0 - spin_len, z + spin_dz - 0.001),
                                   (0.0032, 0.0040, 0.0032), e=0.9, segs=8, rings=6))
    return b


def build_sacrum():
    b = K.Builder("Sacrum")
    # wedge body built from horizontal rings
    ts = [0.0, 0.16, 0.36, 0.60, 0.82, 1.0]
    ys = [-0.006, -0.011, -0.019, -0.029, -0.038, -0.044]
    zs = [S.SACRUM_TOP - (S.SACRUM_TOP - S.SACRUM_APEX) * t for t in ts]
    rxs = [0.052, 0.051, 0.046, 0.036, 0.025, 0.016]
    rys = [0.024, 0.022, 0.019, 0.015, 0.012, 0.009]
    line = [(0.0, ys[i], zs[i]) for i in range(len(ts))]
    b.add(K.vertical_loft(line, rxs, rys, n=22, e=0.62))
    # sacral promontory
    b.add(K.superellipsoid((0.0, 0.019, 0.944), (0.032, 0.016, 0.013),
                           e=0.75, segs=18, rings=8))
    # lateral masses (alae) articulating with the ilia
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.040, -0.024, 0.929), (0.020, 0.021, 0.034),
                               e=0.70, segs=16, rings=10, rot=(-8, 0, sx * 8)))
    # median sacral crest with tubercles
    crest = [(0, -0.031, 0.948), (0, -0.035, 0.930), (0, -0.041, 0.910),
             (0, -0.047, 0.890)]
    b.add(K.sweep(crest, [0.0055, 0.0050, 0.0048, 0.0040],
                  [0.0050, 0.0052, 0.0050, 0.0040],
                  up_hint=(0, 0, 1), n=10, per_seg=4))
    for zc, yc in ((0.943, -0.032), (0.925, -0.037), (0.906, -0.043), (0.888, -0.049)):
        b.add(K.superellipsoid((0.0, yc - 0.001, zc), (0.0065, 0.0050, 0.0050),
                               e=0.8, segs=10, rings=6))
    # sacral cornua and hiatus edges
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.009, -0.049, 0.877), (0.0045, 0.0065, 0.0080),
                               e=0.85, segs=10, rings=6))
        # intermediate crest hint
        b.add(K.sweep([(sx * 0.017, -0.029, 0.940), (sx * 0.014, -0.040, 0.912),
                       (sx * 0.010, -0.046, 0.884)],
                      [0.0032, 0.0030, 0.0026], [0.0032, 0.0030, 0.0026],
                      up_hint=(0, 0, 1), n=8, per_seg=3))
    return b


def build_coccyx():
    b = K.Builder("Coccyx")
    segs = [
        ((0.0, -0.049, 0.862), (0.0135, 0.0090, 0.0065)),
        ((0.0, -0.048, 0.852), (0.0110, 0.0080, 0.0055)),
        ((0.0, -0.045, 0.843), (0.0080, 0.0065, 0.0050)),
        ((0.0, -0.040, 0.834), (0.0050, 0.0050, 0.0045)),
    ]
    for (c, r) in segs:
        b.add(K.superellipsoid(c, r, e=0.8, segs=12, rings=8))
    # small transverse processes of the first coccygeal segment
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.014, -0.048, 0.860), (0.0060, 0.0045, 0.0040),
                               e=0.85, segs=8, rings=6))
    return b


def disc_name(upper, lower):
    return "Disc_%s_%s" % (upper, lower)


def build_disc(upper_label, lower_label, lower_y, lower_rz, custom=None):
    _, zu, yu, rxu, ryu, rzu, _ = S.SPINE_BY_NAME[upper_label]
    if lower_label == "S1":
        zl, rzl, rxl, ryl = S.SACRUM_TOP, 0.0, 0.050, 0.023
        yl = S.SACRUM_PROMONTORY_Y - 0.004
    else:
        _, zl, yl, rxl, ryl, rzl, _ = S.SPINE_BY_NAME[lower_label]
    zc = 0.5 * (zu + zl)
    yc = 0.5 * (yu + yl)
    gap = (zu - rzu) - (zl + rzl)
    half_t = max(0.0020, gap * 0.5 + 0.0006)
    rx = 0.94 * 0.5 * (rxu + rxl)
    ry = 0.94 * 0.5 * (ryu + ryl)
    b = K.Builder(disc_name(upper_label, lower_label))
    line = [(0.0, yc - 0.0004, zc - half_t), (0.0, yc, zc), (0.0, yc + 0.0004, zc + half_t)]
    b.add(K.vertical_loft(line, [rx * 0.96, rx, rx * 0.96],
                          [ry * 0.96, ry, ry * 0.96], n=20, e=0.68))
    return b


def build_vertebral_column(coll, mats, log):
    # C1 and C2
    for fn in (build_atlas, build_axis):
        obj = fn().make_object(coll, mats["Bone"], smooth=True)
        log.append(obj.name)
    # C3-L5
    for label, *_ in S.SPINE[2:]:
        obj = build_generic(label).make_object(coll, mats["Bone"], smooth=True)
        log.append(obj.name)
    # sacrum and coccyx
    for fn in (build_sacrum, build_coccyx):
        obj = fn().make_object(coll, mats["Bone"], smooth=True)
        log.append(obj.name)
    # discs C2-C3 ... L5-S1
    labels = [row[0] for row in S.SPINE] + ["S1"]
    for i in range(1, len(labels) - 1):
        upper = labels[i]
        lower = labels[i + 1]
        obj = build_disc(upper, lower, None, None).make_object(coll, mats["Disc"], smooth=True)
        log.append(obj.name)
    return
