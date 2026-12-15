"""Skull: cranial vault patches with sutures, facial skeleton, mandible,
hyoid and 32 individual teeth. Measured against Gray 188, 190 and 194.
"""
import math
from mathutils import Vector
import scale as S
import meshkit as K


# ---------------------------------------------------------------------------
# cranial vault surface (poles at the ears, so the top of the skull is a
# regular grid line and the sagittal suture is b = 0)
# ---------------------------------------------------------------------------

def cranium_point(a, b):
    cx, cy, cz = S.CRANIUM_CENTER
    rx, ry, rz = S.CRANIUM_RADII
    cb = math.cos(b)
    X = rx * math.sin(b)
    Y = ry * cb * math.sin(a)
    Z = rz * cb * math.cos(a)
    # forehead and occipital fullness
    sa = math.sin(a)
    if sa > 0:
        Y += 0.0040 * cb * sa * math.exp(-((a - 1.15) / 0.45) ** 2)
    else:
        Y -= 0.0032 * cb * (-sa) * math.exp(-((a + 1.30) / 0.50) ** 2)
    # slight temporal flattening
    X *= 1.0 - 0.040 * (abs(math.sin(b)) ** 1.5) * math.exp(-((a + 0.20) / 0.90) ** 2)
    return Vector((cx + X, cy + Y, cz + Z))


def cranium_normal(p):
    cx, cy, cz = S.CRANIUM_CENTER
    rx, ry, rz = S.CRANIUM_RADII
    n = Vector(((p.x - cx) / (rx * rx), (p.y - cy) / (ry * ry), (p.z - cz) / (rz * rz)))
    if n.length < 1e-12:
        return Vector((0, 0, 1))
    return n.normalized()


def cranium_region(a, b):
    au = abs(b)
    a_cor = 0.35 + 0.70 * (min(au, 1.30) / 1.30) ** 1.6
    a_low = 1.25 + 0.33 * math.exp(-(au / 0.30) ** 2) + 0.10 * max(au - 0.8, 0.0)
    a_lam = -0.45 - 0.75 * (min(au, 1.70) / 1.60) ** 1.2
    a_sq = 1.00 * (1.0 - (min(au, 1.5708) / 1.5708) ** 2.0)

    if au <= 1.38 and a >= a_cor and a <= a_low:
        return "Frontal"
    # facial opening (orbits, nasal cavity, maxilla live here)
    if au < 0.80 and a > a_low:
        return None
    if a <= a_lam and au <= 1.15:
        return "Occipital"
    if abs(a) < a_sq:
        return "Parietal.R" if b > 0 else "Parietal.L"
    if 0.80 <= au <= 1.08 and a > 1.15:
        return "Sphenoid"
    if au >= 0.95:
        return "Temporal.R" if b > 0 else "Temporal.L"
    return "Sphenoid"


def build_vault():
    NU, NV = 64, 41
    da = K.TAU / NU
    eps = 0.02
    bmax = math.pi / 2 - eps
    a_vals = [-math.pi + da * i for i in range(NU)]
    b_vals = [-bmax + 2 * bmax * j / (NV - 1) for j in range(NV)]
    grid = [[cranium_point(a, b) for b in b_vals] for a in a_vals]

    regions = {}
    for i in range(NU):
        for j in range(NV - 1):
            a_mid = a_vals[i] + da * 0.5
            if a_mid > math.pi:
                a_mid -= K.TAU
            b_mid = 0.5 * (b_vals[j] + b_vals[j + 1])
            reg = cranium_region(a_mid, b_mid)
            if reg is not None:
                regions.setdefault(reg, []).append((i, j))

    out = {}
    for reg, cells in regions.items():
        vidx = {}
        order = []

        def add_v(i, j):
            key = (i, j)
            if key not in vidx:
                vidx[key] = len(order)
                order.append(grid[i][j])
            return vidx[key]

        faces = []
        for (i, j) in cells:
            i2 = (i + 1) % NU
            faces.append((add_v(i, j), add_v(i2, j), add_v(i2, j + 1), add_v(i, j + 1)))
        n = len(order)
        outer = [tuple(p) for p in order]
        inner = []
        for p in order:
            q = p - cranium_normal(p) * S.CRANIUM_THICKNESS
            inner.append((q.x, q.y, q.z))
        verts = outer + inner
        all_faces = list(faces)
        for f in faces:
            all_faces.append(tuple(n + i for i in reversed(f)))
        edge_count = {}
        for f in faces:
            for k in range(4):
                a, b = f[k], f[(k + 1) % 4]
                key = (a, b) if a < b else (b, a)
                edge_count[key] = edge_count.get(key, 0) + 1
        for (a, b), c in edge_count.items():
            if c == 1:
                all_faces.append((a, b, n + b, n + a))
        out[reg] = (verts, all_faces)
    return out


# ---------------------------------------------------------------------------
# small helpers for the face
# ---------------------------------------------------------------------------

def orbit_bowl(cx, cy, cz, rx, rz, depth):
    """Open concave bowl representing the orbital cavity (open anteriorly)."""
    rings = []
    nr = 5
    segs = 20
    for k in range(nr):
        t = k / (nr - 1)          # 0 = back, 1 = opening
        rad = 0.20 + 0.80 * t
        y = cy - depth * 0.5 + depth * t
        rings.append(K.ring_points((cx, y, cz), rx * rad, rz * rad, n=segs,
                                   U=(1, 0, 0), V=(0, 0, 1)))
    return K.loft_rings(rings, cap_start=True, cap_end=False)


def build_maxilla(sx):
    b = K.Builder("Maxilla." + ("R" if sx > 0 else "L"))
    # body
    b.add(K.superellipsoid((sx * 0.028, 0.061, 1.574), (0.026, 0.020, 0.036),
                           e=0.55, segs=22, rings=12))
    # frontal process against the nasal bridge
    b.add(K.superellipsoid((sx * 0.011, 0.068, 1.610), (0.006, 0.010, 0.030),
                           e=0.80, segs=14, rings=10))
    # zygomatic process
    b.add(K.superellipsoid((sx * 0.049, 0.054, 1.600), (0.018, 0.015, 0.014),
                           e=0.75, segs=16, rings=10))
    # alveolar arch half
    arch = [
        (sx * 0.001, 0.0845, 1.547),
        (sx * 0.012, 0.0840, 1.547),
        (sx * 0.024, 0.0775, 1.547),
        (sx * 0.034, 0.0650, 1.547),
        (sx * 0.039, 0.0510, 1.547),
        (sx * 0.040, 0.0380, 1.547),
    ]
    b.add(K.sweep(arch, [0.0050, 0.0055, 0.0060, 0.0065, 0.0065, 0.0060],
                  [0.0070, 0.0070, 0.0075, 0.0080, 0.0080, 0.0080],
                  up_hint=(0, 0, 1), n=12, per_seg=4))
    # hard palate (palatine process)
    rows = []
    for r in range(5):
        y = 0.034 + (0.078 - 0.034) * r / 4.0
        row = []
        for c in range(5):
            x = sx * (0.0005 + 0.047 * c / 4.0)
            z = S.PALATE_Z + 0.002 - 0.006 * (r / 4.0) ** 1.5 + 0.002 * (c / 4.0)
            row.append((x, y, z))
        rows.append(row)
    b.add(K.sheet_shell(rows, 0.0055))
    # infraorbital margin
    ridge = [
        (sx * 0.012, 0.0785, 1.613),
        (sx * 0.034, 0.0770, 1.612),
        (sx * 0.052, 0.0640, 1.612),
    ]
    b.add(K.sweep(ridge, [0.0032, 0.0036, 0.0034], [0.0038, 0.0042, 0.0040],
                  up_hint=(0, 0, 1), n=10, per_seg=5))
    return b


def build_zygomatic(sx):
    b = K.Builder("Zygomatic." + ("R" if sx > 0 else "L"))
    b.add(K.superellipsoid((sx * 0.052, 0.050, 1.607), (0.017, 0.016, 0.017),
                           e=0.75, segs=18, rings=10))
    # frontal process along the lateral orbit
    b.add(K.superellipsoid((sx * 0.047, 0.060, 1.630), (0.008, 0.008, 0.016),
                           e=0.80, segs=14, rings=8, rot=(0, sx * -8, 0)))
    # temporal process (zygomatic arch) running back to the temporal bone
    arch = [
        (sx * 0.058, 0.038, 1.606),
        (sx * 0.067, 0.020, 1.604),
        (sx * 0.070, 0.002, 1.603),
        (sx * 0.069, -0.012, 1.601),
    ]
    b.add(K.sweep(arch, [0.0060, 0.0048, 0.0042, 0.0038],
                  [0.0080, 0.0060, 0.0055, 0.0050],
                  up_hint=(0, 0, 1), n=10, per_seg=5))
    return b


def build_nasal(sx):
    b = K.Builder("Nasal." + ("R" if sx > 0 else "L"))
    line = [
        (sx * 0.0035, 0.0815, 1.618),
        (sx * 0.0060, 0.0850, 1.606),
        (sx * 0.0090, 0.0875, 1.594),
    ]
    b.add(K.vertical_loft(line, [0.0045, 0.0060, 0.0070], [0.0028, 0.0032, 0.0034], n=12, e=0.85))
    return b


def build_lacrimal(sx):
    b = K.Builder("Lacrimal." + ("R" if sx > 0 else "L"))
    b.add(K.superellipsoid((sx * 0.0205, 0.0675, 1.607), (0.0042, 0.0080, 0.0115),
                           e=0.80, segs=12, rings=8))
    return b


def build_concha(sx):
    b = K.Builder("InferiorConcha." + ("R" if sx > 0 else "L"))
    path = [
        (sx * 0.0085, 0.0710, 1.580),
        (sx * 0.0125, 0.0625, 1.574),
        (sx * 0.0165, 0.0530, 1.571),
        (sx * 0.0140, 0.0485, 1.577),
    ]
    b.add(K.sweep(path, [0.0025, 0.0030, 0.0030, 0.0024],
                  [0.0050, 0.0058, 0.0058, 0.0045],
                  up_hint=(0, 0, 1), n=10, per_seg=5))
    return b


def build_vomer():
    b = K.Builder("Vomer")
    b.add(K.superellipsoid((0.0, 0.056, 1.578), (0.0025, 0.012, 0.022),
                           e=0.55, segs=12, rings=8))
    return b


def build_palatine(sx):
    b = K.Builder("Palatine." + ("R" if sx > 0 else "L"))
    b.add(K.superellipsoid((sx * 0.014, 0.041, S.PALATE_Z - 0.002), (0.012, 0.010, 0.004),
                           e=0.55, segs=12, rings=6))
    b.add(K.superellipsoid((sx * 0.016, 0.043, 1.575), (0.004, 0.008, 0.020),
                           e=0.70, segs=10, rings=8))
    return b


def build_ethmoid():
    b = K.Builder("Ethmoid")
    # perpendicular plate in the nasal septum
    b.add(K.superellipsoid((0.0, 0.065, 1.592), (0.0022, 0.009, 0.022),
                           e=0.6, segs=10, rings=8))
    # cribriform plate
    b.add(K.superellipsoid((0.0, 0.055, 1.616), (0.018, 0.012, 0.0030),
                           e=0.55, segs=14, rings=6))
    # ethmoidal labyrinths (medial orbital walls)
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.0175, 0.059, 1.607), (0.0055, 0.010, 0.012),
                               e=0.8, segs=10, rings=8))
    return b


def build_frontal_extra(b):
    # glabella and supraorbital ridges
    b.add(K.superellipsoid((0.0, 0.086, 1.636), (0.012, 0.006, 0.010), e=0.8, segs=14, rings=8))
    for sx in (-1, 1):
        ridge = [
            (sx * 0.008, 0.0845, 1.646),
            (sx * 0.026, 0.0880, 1.652),
            (sx * 0.047, 0.0785, 1.651),
            (sx * 0.059, 0.0640, 1.644),
        ]
        b.add(K.sweep(ridge, [0.0040, 0.0045, 0.0045, 0.0040],
                      [0.0045, 0.0050, 0.0050, 0.0045],
                      up_hint=(0, 0, 1), n=10, per_seg=5))
        # orbital roof
        b.add(K.superellipsoid((sx * 0.033, 0.058, 1.646), (0.022, 0.023, 0.0032),
                               e=0.65, segs=16, rings=6, rot=(sx * -4, 0, 0)))


def build_occipital_extra(b):
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.018, -0.006, 1.546), (0.013, 0.019, 0.0090),
                               e=0.8, segs=14, rings=8, rot=(sx * 4, 0, 0)))
    # external occipital protuberance
    b.add(K.superellipsoid((0.0, -0.101, 1.570), (0.011, 0.008, 0.013),
                           e=0.8, segs=14, rings=8))
    # basilar part in front of the foramen magnum
    b.add(K.superellipsoid((0.0, 0.006, 1.536), (0.017, 0.024, 0.010),
                           e=0.65, segs=14, rings=8))


def build_temporal_extra(b, sx):
    # mastoid process
    b.add(K.superellipsoid((sx * 0.061, -0.014, 1.535), (0.011, 0.013, 0.022),
                           e=0.85, segs=14, rings=10, rot=(sx * -4, sx * 6, 0)))
    # styloid process
    b.add(K.sweep([(sx * 0.048, 0.006, 1.548), (sx * 0.046, 0.014, 1.522), (sx * 0.045, 0.020, 1.499)],
                  [0.0034, 0.0024, 0.0014], [0.0034, 0.0024, 0.0014],
                  up_hint=(0, 1, 0), n=8, per_seg=4))
    # external acoustic meatus rim
    b.add(K.tube_ring((sx * 0.0705, -0.010, 1.590), (sx, 0.15, 0.0), 0.0085, 0.0026, segs=18, sides=8))
    # zygomatic process of the temporal bone
    b.add(K.sweep([(sx * 0.064, -0.006, 1.600), (sx * 0.068, 0.004, 1.603), (sx * 0.069, 0.011, 1.602)],
                  [0.0058, 0.0048, 0.0040], [0.0065, 0.0055, 0.0050],
                  up_hint=(0, 0, 1), n=10, per_seg=4))


def build_sphenoid_extra(b):
    # body of sphenoid
    b.add(K.superellipsoid((0.0, 0.042, 1.583), (0.016, 0.018, 0.016),
                           e=0.8, segs=16, rings=10))
    for sx in (-1, 1):
        # lesser wing
        b.add(K.superellipsoid((sx * 0.018, 0.049, 1.628), (0.010, 0.013, 0.004),
                               e=0.7, segs=12, rings=6))
        # pterygoid plates
        b.add(K.superellipsoid((sx * 0.015, 0.030, 1.552), (0.0035, 0.009, 0.020),
                               e=0.6, segs=10, rings=8))
        # orbital cavity
        b.add(orbit_bowl(sx * S.ORBIT_X, S.ORBIT_Y, S.ORBIT_CENTER_Z,
                         S.ORBIT_RX, S.ORBIT_RZ, 0.032))


def build_mandible():
    b = K.Builder("Mandible")
    # body: one continuous horseshoe sweep from left angle through chin to right angle
    body_ctl = [
        (-0.053, -0.010, 1.498),
        (-0.050, 0.018, 1.497),
        (-0.044, 0.047, 1.496),
        (-0.031, 0.067, 1.496),
        (-0.016, 0.079, 1.497),
        (0.000, 0.084, 1.498),
        (0.016, 0.079, 1.497),
        (0.031, 0.067, 1.496),
        (0.044, 0.047, 1.496),
        (0.050, 0.018, 1.497),
        (0.053, -0.010, 1.498),
    ]
    rw = [0.0078, 0.0072, 0.0068, 0.0065, 0.0066, 0.0072, 0.0066, 0.0065, 0.0068, 0.0072, 0.0078]
    rt = [0.0140, 0.0150, 0.0160, 0.0160, 0.0155, 0.0155, 0.0155, 0.0160, 0.0160, 0.0150, 0.0140]
    b.add(K.sweep(body_ctl, rw, rt, up_hint=(0, 0, 1), n=14, per_seg=5, e=0.92))
    # mental protuberance
    b.add(K.superellipsoid((0.0, 0.0885, 1.490), (0.016, 0.0065, 0.0080),
                           e=0.80, segs=16, rings=8))
    # rami (concave outline with coronoid and condylar processes)
    outline = [
        (-0.014, 1.492),   # gonion
        (-0.015, 1.545),
        (-0.017, 1.578),
        (-0.019, 1.592),   # condylar neck
        (-0.012, 1.606),   # condyle top
        (-0.001, 1.602),
        (0.000, 1.586),
        (0.006, 1.580),    # mandibular notch
        (0.011, 1.591),
        (0.015, 1.604),    # coronoid tip
        (0.019, 1.590),
        (0.028, 1.551),
        (0.036, 1.516),
        (0.006, 1.486),
    ]
    for sx in (-1, 1):
        def place(u, v, w, sx=sx):
            return (sx * (0.0525 + w), u, v)
        b.add(K.thick_plate(outline, place, 0.0075, inset=0.90))
        # condylar head
        b.add(K.superellipsoid((sx * 0.0525, -0.010, 1.600), (0.0105, 0.0075, 0.0068),
                               e=0.85, segs=14, rings=8))
        # angle mass joining body and ramus
        b.add(K.superellipsoid((sx * 0.051, -0.010, 1.496), (0.008, 0.010, 0.015),
                               e=0.85, segs=14, rings=8))
    return b


def build_hyoid():
    b = K.Builder("Hyoid")
    z = 1.472
    b.add(K.superellipsoid((0.0, 0.034, z), (0.014, 0.006, 0.006),
                           e=0.70, segs=16, rings=8))
    for sx in (-1, 1):
        path = [
            (sx * 0.012, 0.032, z),
            (sx * 0.028, 0.016, z + 0.004),
            (sx * 0.041, -0.006, z + 0.012),
            (sx * 0.046, -0.020, z + 0.018),
        ]
        b.add(K.sweep(path, [0.0040, 0.0036, 0.0030, 0.0022],
                      [0.0040, 0.0036, 0.0030, 0.0022],
                      up_hint=(0, 0, 1), n=8, per_seg=4))
        b.add(K.superellipsoid((sx * 0.011, 0.029, z + 0.010), (0.003, 0.003, 0.006),
                               e=0.8, segs=8, rings=6))
    return b


def build_tooth(name, x, y, z_occ, crown_h, root_h, rx, ry, kind, upper, side, coll, mats, log):
    sx = side
    b = K.Builder(name)
    sgn = -1.0 if upper else 1.0  # direction from occlusal surface toward root
    zc = z_occ - sgn * crown_h * 0.5
    # crown
    e = 0.55 if kind in ("molar", "premolar") else 0.65
    b.add(K.superellipsoid((sx * x, y, zc), (rx, ry, crown_h * 0.5),
                           e=e, segs=14, rings=8))
    # root
    z_gum = z_occ - sgn * crown_h
    z_apex = z_gum - sgn * root_h
    line = [
        (sx * x, y, z_gum + sgn * 0.0015),
        (sx * x, y, z_gum - sgn * root_h * 0.35),
        (sx * x, y, z_gum - sgn * root_h * 0.72),
        (sx * x, y, z_apex),
    ]
    b.add(K.vertical_loft(line, [rx * 0.82, rx * 0.72, rx * 0.55, rx * 0.25],
                          [ry * 0.82, ry * 0.70, ry * 0.55, ry * 0.25], n=10, e=0.9))
    # occlusal cusps for cheek teeth
    if kind in ("molar", "premolar"):
        for dx in (-0.42 * rx, 0.42 * rx):
            b.add(K.superellipsoid((sx * x + dx, y - 0.25 * ry, z_occ + sgn * 0.0005),
                                   (rx * 0.42, ry * 0.45, 0.0018), e=0.8, segs=8, rings=6))
    obj = b.make_object(coll, mats["Enamel"], smooth=True)
    log.append(obj.name)


def build_skull(coll, mats, log):
    vault = build_vault()

    # ---- cranial vault bones
    vault_specs = {
        "Frontal": build_frontal_extra,
        "Occipital": build_occipital_extra,
        "Temporal.R": lambda b: build_temporal_extra(b, 1),
        "Temporal.L": lambda b: build_temporal_extra(b, -1),
        "Sphenoid": build_sphenoid_extra,
    }
    for reg in ("Frontal", "Parietal.R", "Parietal.L", "Occipital",
                "Temporal.R", "Temporal.L", "Sphenoid"):
        b = K.Builder(reg)
        b.add_mesh(*vault[reg])
        extra = vault_specs.get(reg)
        if extra is not None:
            extra(b)
        obj = b.make_object(coll, mats["Bone"], smooth=True)
        log.append(obj.name)

    # ---- facial bones
    for sx, suf in ((1, "R"), (-1, "L")):
        for fn in (build_maxilla, build_zygomatic, build_nasal, build_lacrimal,
                   build_concha, build_palatine):
            b = fn(sx)
            obj = b.make_object(coll, mats["Bone"], smooth=True)
            log.append(obj.name)
    for fn in (build_vomer, build_ethmoid, build_mandible, build_hyoid):
        b = fn()
        obj = b.make_object(coll, mats["Bone"], smooth=True)
        log.append(obj.name)

    # ---- teeth
    for label, x, y, z_occ, ch, rh, rx, ry, kind in S.UPPER_TEETH:
        for sx, suf in ((1, "R"), (-1, "L")):
            name = "Tooth_Upper_%s.%s" % (label, suf)
            build_tooth(name, x, y, z_occ, ch, rh, rx, ry, kind, True, sx, coll, mats, log)
    for label, x, y, z_occ, ch, rh, rx, ry, kind in S.LOWER_TEETH:
        for sx, suf in ((1, "R"), (-1, "L")):
            name = "Tooth_Lower_%s.%s" % (label, suf)
            build_tooth(name, x, y, z_occ, ch, rh, rx, ry, kind, False, sx, coll, mats, log)
