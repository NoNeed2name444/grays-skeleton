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
    NU, NV = 80, 51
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
    # body: sits lateral to the nasal aperture so the opening stays open
    b.add(K.superellipsoid((sx * 0.032, 0.072, 1.572), (0.019, 0.017, 0.030),
                           e=0.82, segs=22, rings=12))
    # frontal process against the nasal bridge
    b.add(K.superellipsoid((sx * 0.0125, 0.078, 1.612), (0.0058, 0.009, 0.028),
                           e=0.80, segs=14, rings=10))
    # zygomatic process
    b.add(K.superellipsoid((sx * 0.048, 0.064, 1.600), (0.017, 0.014, 0.013),
                           e=0.80, segs=16, rings=10))
    # infraorbital margin
    ridge = [
        (sx * 0.013, 0.0855, 1.613),
        (sx * 0.034, 0.0850, 1.612),
        (sx * 0.050, 0.0740, 1.611),
    ]
    b.add(K.sweep(ridge, [0.0028, 0.0032, 0.0030], [0.0034, 0.0038, 0.0036],
                  up_hint=(0, 0, 1), n=10, per_seg=5))
    # alveolar arch half following the upper teeth
    arch = [
        (sx * 0.0010, 0.0945, 1.543),
        (sx * 0.0120, 0.0940, 1.543),
        (sx * 0.0240, 0.0865, 1.543),
        (sx * 0.0340, 0.0745, 1.543),
        (sx * 0.0390, 0.0605, 1.543),
        (sx * 0.0400, 0.0480, 1.543),
    ]
    b.add(K.sweep(arch, [0.0050, 0.0055, 0.0060, 0.0065, 0.0065, 0.0060],
                  [0.0050, 0.0050, 0.0055, 0.0060, 0.0060, 0.0060],
                  up_hint=(0, 0, 1), n=12, per_seg=4))
    # hard palate (palatine process)
    rows = []
    for r in range(5):
        y = 0.040 + (0.089 - 0.040) * r / 4.0
        row = []
        for c in range(5):
            x = sx * (0.0005 + 0.045 * c / 4.0)
            z = S.PALATE_Z + 0.002 - 0.005 * (r / 4.0) ** 1.5 + 0.002 * (c / 4.0)
            row.append((x, y, z))
        rows.append(row)
    b.add(K.sheet_shell(rows, 0.0050))
    return b


def build_zygomatic(sx):
    b = K.Builder("Zygomatic." + ("R" if sx > 0 else "L"))
    b.add(K.superellipsoid((sx * 0.0525, 0.062, 1.606), (0.0155, 0.014, 0.0155),
                           e=0.78, segs=18, rings=10))
    # frontal process along the lateral orbit
    b.add(K.superellipsoid((sx * 0.047, 0.071, 1.630), (0.0070, 0.0080, 0.0150),
                           e=0.80, segs=14, rings=8, rot=(0, sx * -8, 0)))
    # temporal process (zygomatic arch) running back to the temporal bone
    arch = [
        (sx * 0.058, 0.046, 1.606),
        (sx * 0.064, 0.026, 1.604),
        (sx * 0.065, 0.008, 1.603),
        (sx * 0.064, -0.006, 1.602),
    ]
    b.add(K.sweep(arch, [0.0055, 0.0045, 0.0040, 0.0036],
                  [0.0075, 0.0058, 0.0052, 0.0048],
                  up_hint=(0, 0, 1), n=10, per_seg=5))
    return b


def build_nasal(sx):
    b = K.Builder("Nasal." + ("R" if sx > 0 else "L"))
    line = [
        (sx * 0.0035, 0.0905, 1.620),
        (sx * 0.0065, 0.0940, 1.607),
        (sx * 0.0100, 0.0965, 1.593),
    ]
    b.add(K.vertical_loft(line, [0.0048, 0.0065, 0.0080], [0.0028, 0.0032, 0.0036], n=12, e=0.85))
    return b


def build_lacrimal(sx):
    b = K.Builder("Lacrimal." + ("R" if sx > 0 else "L"))
    b.add(K.superellipsoid((sx * 0.0200, 0.0765, 1.607), (0.0040, 0.0075, 0.0110),
                           e=0.80, segs=12, rings=8))
    return b


def build_concha(sx):
    b = K.Builder("InferiorConcha." + ("R" if sx > 0 else "L"))
    path = [
        (sx * 0.0090, 0.0790, 1.580),
        (sx * 0.0130, 0.0710, 1.574),
        (sx * 0.0170, 0.0610, 1.571),
        (sx * 0.0140, 0.0560, 1.577),
    ]
    b.add(K.sweep(path, [0.0025, 0.0030, 0.0030, 0.0024],
                  [0.0050, 0.0058, 0.0058, 0.0045],
                  up_hint=(0, 0, 1), n=10, per_seg=5))
    return b


def build_vomer():
    b = K.Builder("Vomer")
    b.add(K.superellipsoid((0.0, 0.064, 1.578), (0.0022, 0.011, 0.021),
                           e=0.55, segs=12, rings=8))
    return b


def build_palatine(sx):
    b = K.Builder("Palatine." + ("R" if sx > 0 else "L"))
    b.add(K.superellipsoid((sx * 0.015, 0.048, S.PALATE_Z - 0.002), (0.011, 0.009, 0.0035),
                           e=0.55, segs=12, rings=6))
    b.add(K.superellipsoid((sx * 0.017, 0.050, 1.575), (0.0038, 0.0075, 0.019),
                           e=0.70, segs=10, rings=8))
    return b


def build_ethmoid():
    b = K.Builder("Ethmoid")
    # perpendicular plate in the nasal septum
    b.add(K.superellipsoid((0.0, 0.074, 1.592), (0.0020, 0.0085, 0.021),
                           e=0.6, segs=10, rings=8))
    # cribriform plate
    b.add(K.superellipsoid((0.0, 0.063, 1.616), (0.017, 0.011, 0.0028),
                           e=0.55, segs=14, rings=6))
    # ethmoidal labyrinths (medial orbital walls)
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.017, 0.068, 1.607), (0.0052, 0.0095, 0.0115),
                               e=0.8, segs=10, rings=8))
    return b


def build_frontal_extra(b):
    # glabella and supraorbital ridges
    b.add(K.superellipsoid((0.0, 0.094, 1.638), (0.010, 0.0055, 0.009), e=0.8, segs=14, rings=8))
    for sx in (-1, 1):
        ridge = [
            (sx * 0.008, 0.0935, 1.647),
            (sx * 0.026, 0.0955, 1.652),
            (sx * 0.047, 0.0855, 1.651),
            (sx * 0.059, 0.0700, 1.644),
        ]
        b.add(K.sweep(ridge, [0.0032, 0.0038, 0.0038, 0.0032],
                      [0.0038, 0.0044, 0.0044, 0.0038],
                      up_hint=(0, 0, 1), n=10, per_seg=5))
        # orbital roof (tucked over the top of the socket)
        b.add(K.superellipsoid((sx * 0.032, 0.064, 1.647), (0.021, 0.022, 0.0028),
                               e=0.65, segs=16, rings=6, rot=(sx * -4, 0, 0)))


def build_occipital_extra(b):
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.018, -0.003, 1.545), (0.012, 0.018, 0.0090),
                               e=0.8, segs=14, rings=8, rot=(sx * 4, 0, 0)))
    # external occipital protuberance
    b.add(K.superellipsoid((0.0, -0.108, 1.572), (0.010, 0.007, 0.012),
                           e=0.8, segs=14, rings=8))
    # basilar part in front of the foramen magnum
    b.add(K.superellipsoid((0.0, 0.010, 1.536), (0.017, 0.024, 0.010),
                           e=0.65, segs=14, rings=8))


def build_temporal_extra(b, sx):
    # plug the tiny pole opening at the lateral side of the vault
    b.add(K.superellipsoid((sx * 0.0708, -0.006, 1.608), (0.0022, 0.0035, 0.0035),
                           e=0.9, segs=10, rings=6))
    # mastoid process
    b.add(K.superellipsoid((sx * 0.057, -0.015, 1.537), (0.0085, 0.010, 0.0135),
                           e=0.88, segs=14, rings=10, rot=(sx * -4, sx * 6, 0)))
    # styloid process
    b.add(K.sweep([(sx * 0.046, 0.010, 1.548), (sx * 0.045, 0.018, 1.522), (sx * 0.044, 0.024, 1.500)],
                  [0.0032, 0.0022, 0.0012], [0.0032, 0.0022, 0.0012],
                  up_hint=(0, 1, 0), n=8, per_seg=4))
    # external acoustic meatus rim
    b.add(K.tube_ring((sx * 0.0685, -0.010, 1.590), (sx, 0.15, 0.0), 0.0080, 0.0024, segs=18, sides=8))
    # zygomatic process of the temporal bone
    b.add(K.sweep([(sx * 0.061, -0.006, 1.601), (sx * 0.064, 0.004, 1.603), (sx * 0.064, 0.012, 1.603)],
                  [0.0052, 0.0044, 0.0038], [0.0060, 0.0052, 0.0048],
                  up_hint=(0, 0, 1), n=10, per_seg=4))


def build_sphenoid_extra(b):
    # body of sphenoid
    b.add(K.superellipsoid((0.0, 0.052, 1.583), (0.015, 0.017, 0.015),
                           e=0.8, segs=16, rings=10))
    for sx in (-1, 1):
        # lesser wing
        b.add(K.superellipsoid((sx * 0.017, 0.058, 1.628), (0.010, 0.012, 0.0035),
                               e=0.7, segs=12, rings=6))
        # pterygoid plates
        b.add(K.superellipsoid((sx * 0.014, 0.038, 1.552), (0.0032, 0.009, 0.019),
                               e=0.6, segs=10, rings=8))
        # orbital cavity (opening at y = 0.077, recessed behind the orbital rim)
        b.add(orbit_bowl(sx * S.ORBIT_X, S.ORBIT_Y, S.ORBIT_CENTER_Z,
                         S.ORBIT_RX, S.ORBIT_RZ, 0.030))


def build_mandible():
    b = K.Builder("Mandible")
    # body: continuous horseshoe sweep, lower border rising toward the angles
    body_ctl = [
        (-0.053, -0.004, 1.512),
        (-0.050, 0.024, 1.507),
        (-0.044, 0.054, 1.503),
        (-0.031, 0.075, 1.501),
        (-0.016, 0.086, 1.500),
        (0.000, 0.092, 1.500),
        (0.016, 0.086, 1.500),
        (0.031, 0.075, 1.501),
        (0.044, 0.054, 1.503),
        (0.050, 0.024, 1.507),
        (0.053, -0.004, 1.512),
    ]
    rw = [0.0068, 0.0064, 0.0060, 0.0058, 0.0060, 0.0066, 0.0060, 0.0058, 0.0060, 0.0064, 0.0068]
    rt = [0.0125, 0.0135, 0.0150, 0.0155, 0.0160, 0.0170, 0.0160, 0.0155, 0.0150, 0.0135, 0.0125]
    b.add(K.sweep(body_ctl, rw, rt, up_hint=(0, 0, 1), n=14, per_seg=5, e=0.92))
    # mental protuberance
    b.add(K.superellipsoid((0.0, 0.0965, 1.491), (0.0150, 0.0065, 0.0085),
                           e=0.80, segs=16, rings=8))
    # rami (concave outline with coronoid and condylar processes)
    outline = [
        (-0.008, 1.505),   # gonion
        (-0.009, 1.550),
        (-0.011, 1.580),
        (-0.012, 1.593),   # condylar neck
        (-0.004, 1.606),   # condyle top
        (0.005, 1.600),
        (0.005, 1.584),
        (0.011, 1.578),    # mandibular notch
        (0.016, 1.590),
        (0.020, 1.604),    # coronoid tip
        (0.025, 1.590),
        (0.035, 1.552),
        (0.043, 1.520),
        (0.012, 1.494),
    ]
    for sx in (-1, 1):
        def place(u, v, w, sx=sx):
            return (sx * (0.0525 + w), u, v)
        b.add(K.thick_plate(outline, place, 0.0070, inset=0.90))
        # condylar head
        b.add(K.superellipsoid((sx * 0.0525, -0.003, 1.600), (0.0100, 0.0075, 0.0065),
                               e=0.85, segs=14, rings=8))
        # angle mass joining body and ramus
        b.add(K.superellipsoid((sx * 0.051, -0.004, 1.508), (0.0075, 0.0095, 0.0130),
                               e=0.85, segs=14, rings=8))
    return b


def build_hyoid():
    b = K.Builder("Hyoid")
    z = 1.470
    b.add(K.superellipsoid((0.0, 0.040, z), (0.013, 0.006, 0.0055),
                           e=0.70, segs=16, rings=8))
    for sx in (-1, 1):
        path = [
            (sx * 0.011, 0.038, z),
            (sx * 0.026, 0.022, z + 0.004),
            (sx * 0.038, 0.000, z + 0.011),
            (sx * 0.043, -0.014, z + 0.017),
        ]
        b.add(K.sweep(path, [0.0038, 0.0032, 0.0026, 0.0020],
                      [0.0038, 0.0032, 0.0026, 0.0020],
                      up_hint=(0, 0, 1), n=8, per_seg=4))
        b.add(K.superellipsoid((sx * 0.010, 0.035, z + 0.009), (0.0028, 0.0028, 0.0055),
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
