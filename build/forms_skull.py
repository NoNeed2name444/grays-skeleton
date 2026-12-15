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
    # temporal fossa: narrow the lateral walls around ear/orbit level while
    # keeping the parietal eminences at full width
    zn = Z / rz
    lat = abs(math.sin(b))
    X *= 1.0 - 0.20 * (lat ** 2) * math.exp(-((zn - 0.05) / 0.25) ** 2)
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
# facial shell: one continuous viscerocranium surface with real orbital and
# nasal openings, split into named bones along sutures
# ---------------------------------------------------------------------------

_FACE_Z = [1.650, 1.640, 1.630, 1.620, 1.610, 1.600, 1.590, 1.578, 1.564, 1.550, 1.538]
_FACE_W = [0.054, 0.060, 0.065, 0.067, 0.067, 0.066, 0.063, 0.059, 0.054, 0.048, 0.043]
_FACE_YF = [0.087, 0.089, 0.090, 0.092, 0.094, 0.095, 0.095, 0.094, 0.0935, 0.0935, 0.093]
_FACE_YS = [0.052, 0.045, 0.041, 0.040, 0.040, 0.040, 0.038, 0.034, 0.029, 0.024, 0.019]


def _face_profile(z, vals):
    zs = _FACE_Z
    if z >= zs[0]:
        return vals[0]
    if z <= zs[-1]:
        return vals[-1]
    for k in range(len(zs) - 1):
        if zs[k] >= z >= zs[k + 1]:
            f = (zs[k] - z) / (zs[k] - zs[k + 1])
            return vals[k] + (vals[k + 1] - vals[k]) * f
    return vals[-1]


def face_point(u, v):
    z = _FACE_Z[0] + (_FACE_Z[-1] - _FACE_Z[0]) * v
    W = _face_profile(z, _FACE_W)
    Yf = _face_profile(z, _FACE_YF)
    Ys = _face_profile(z, _FACE_YS)
    au = min(abs(u), 1.0)
    arc = max(0.0, 1.0 - au ** 2.2) ** (1.0 / 2.2)
    x = W * u
    y = Ys + (Yf - Ys) * arc
    # nasal bridge swell
    if 1.586 < z < 1.625 and au < 0.24:
        t = min(abs(z - 1.605) / 0.020, 1.0)
        y += 0.0042 * (math.cos(t * math.pi * 0.5) ** 2) * (1.0 - (au / 0.24) ** 2)
    # malar (cheekbone) prominence
    y += 0.0030 * math.exp(-((au - 0.62) / 0.20) ** 2) * math.exp(-((z - 1.606) / 0.020) ** 2)
    return Vector((x, y, z))


def face_region(x, z):
    ax = abs(x)
    side = "R" if x > 0 else "L"
    # orbital opening (rounded quadrilateral)
    odx = (ax - 0.0325) / 0.0195
    odz = (z - 1.629) / 0.0170
    if abs(odx) ** 2.4 + abs(odz) ** 2.4 < 1.0:
        return None
    # piriform nasal aperture
    if 1.562 < z < 1.612:
        half = 0.007 + 0.010 * ((1.612 - z) / 0.050) ** 0.8
        if ax < half:
            return None
    if z >= 1.640:
        return "Frontal"
    # paired nasal bones: narrow at the nasion, widening toward the aperture
    if 1.590 <= z <= 1.620:
        nbound = 0.004 + 0.55 * (1.620 - z)
        if ax <= nbound:
            return "Nasal." + side
    if z >= 1.620 and ax < 0.021:
        return "Frontal"
    # zygomatic bone: lateral to the curved zygomaticomaxillary suture
    if 1.578 <= z <= 1.634:
        zbound = 0.040 + 0.55 * (z - 1.580)
        if ax >= zbound:
            return "Zygomatic." + side
    return "Maxilla." + side


def _face_patch(grid, normals, cells, thickness):
    vidx = {}
    order = []
    nrm = []

    def add_v(i, j):
        key = (i, j)
        if key not in vidx:
            vidx[key] = len(order)
            order.append(grid[i][j])
            nrm.append(normals[i][j])
        return vidx[key]

    faces = []
    for (i, j) in cells:
        faces.append((add_v(i, j), add_v(i + 1, j), add_v(i + 1, j + 1), add_v(i, j + 1)))
    n = len(order)
    outer = [tuple(p) for p in order]
    inner = []
    for p, nn in zip(order, nrm):
        q = p - nn * thickness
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
    return verts, all_faces


def build_face_shell():
    NU, NV = 121, 91
    us = [-1.0 + 2.0 * i / (NU - 1) for i in range(NU)]
    vs = [j / (NV - 1) for j in range(NV)]
    grid = [[face_point(u, v) for v in vs] for u in us]
    normals = []
    for i in range(NU):
        i0 = max(0, i - 1)
        i1 = min(NU - 1, i + 1)
        col = []
        for j in range(NV):
            j0 = max(0, j - 1)
            j1 = min(NV - 1, j + 1)
            du = grid[i1][j] - grid[i0][j]
            dv = grid[i][j1] - grid[i][j0]
            nn = du.cross(dv)
            if nn.length < 1e-10:
                nn = Vector((0, -1, 0))
            col.append(nn.normalized())
        normals.append(col)
    regions = {}
    for i in range(NU - 1):
        for j in range(NV - 1):
            u_mid = 0.5 * (us[i] + us[i + 1])
            v_mid = 0.5 * (vs[j] + vs[j + 1])
            p = face_point(u_mid, v_mid)
            reg = face_region(p.x, p.z)
            if reg is not None:
                regions.setdefault(reg, []).append((i, j))
    out = {}
    for reg, cells in regions.items():
        out[reg] = _face_patch(grid, normals, cells, 0.0060)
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
    # body: sits lateral to the nasal aperture and supports the infraorbital region
    b.add(K.superellipsoid((sx * 0.032, 0.073, 1.574), (0.019, 0.017, 0.030),
                           e=0.82, segs=22, rings=12))
    # frontal process against the nasal bridge
    b.add(K.superellipsoid((sx * 0.013, 0.079, 1.612), (0.0060, 0.0095, 0.028),
                           e=0.82, segs=16, rings=10))
    # zygomatic process joining the cheekbone
    b.add(K.superellipsoid((sx * 0.048, 0.068, 1.600), (0.017, 0.014, 0.013),
                           e=0.80, segs=16, rings=10))
    # infraorbital and medial orbital rim (smooth arc around the socket)
    rim = [
        (sx * 0.0510, 0.0805, 1.611),
        (sx * 0.0440, 0.0840, 1.608),
        (sx * 0.0320, 0.0860, 1.607),
        (sx * 0.0200, 0.0870, 1.610),
        (sx * 0.0135, 0.0875, 1.620),
    ]
    b.add(K.sweep(rim, [0.0036, 0.0038, 0.0036, 0.0034, 0.0032],
                  [0.0038, 0.0040, 0.0038, 0.0036, 0.0034],
                  up_hint=(0, 0, 1), n=10, per_seg=4))
    # alveolar arch half following the upper teeth and burying their roots
    arch = [
        (sx * 0.0010, 0.0930, 1.547),
        (sx * 0.0120, 0.0928, 1.547),
        (sx * 0.0240, 0.0855, 1.547),
        (sx * 0.0340, 0.0740, 1.547),
        (sx * 0.0390, 0.0605, 1.547),
        (sx * 0.0400, 0.0480, 1.547),
    ]
    b.add(K.sweep(arch, [0.0050, 0.0055, 0.0060, 0.0062, 0.0062, 0.0058],
                  [0.0075, 0.0080, 0.0085, 0.0088, 0.0088, 0.0085],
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
    # cheekbone body
    b.add(K.superellipsoid((sx * 0.054, 0.064, 1.607), (0.0155, 0.0150, 0.0160),
                           e=0.80, segs=18, rings=10))
    # frontal process along the lateral orbit
    b.add(K.superellipsoid((sx * 0.047, 0.072, 1.630), (0.0070, 0.0080, 0.0150),
                           e=0.80, segs=14, rings=8, rot=(0, sx * -8, 0)))
    # lateral orbital rim arc
    rim = [
        (sx * 0.0530, 0.0780, 1.638),
        (sx * 0.0555, 0.0800, 1.628),
        (sx * 0.0540, 0.0800, 1.618),
        (sx * 0.0500, 0.0805, 1.611),
    ]
    b.add(K.sweep(rim, [0.0034, 0.0038, 0.0036, 0.0034],
                  [0.0036, 0.0040, 0.0038, 0.0036],
                  up_hint=(0, 0, 1), n=10, per_seg=4))
    # temporal process (zygomatic arch) standing lateral to the temporal squama
    arch = [
        (sx * 0.059, 0.042, 1.605),
        (sx * 0.064, 0.020, 1.604),
        (sx * 0.065, 0.002, 1.603),
        (sx * 0.064, -0.008, 1.602),
    ]
    b.add(K.sweep(arch, [0.0048, 0.0040, 0.0036, 0.0034],
                  [0.0076, 0.0060, 0.0052, 0.0046],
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
    # subtle glabella and smooth supraorbital rims
    b.add(K.superellipsoid((0.0, 0.094, 1.634), (0.010, 0.0045, 0.008),
                           e=0.80, segs=14, rings=8))
    for sx in (-1, 1):
        rim = [
            (sx * 0.0115, 0.0870, 1.630),
            (sx * 0.0150, 0.0890, 1.641),
            (sx * 0.0320, 0.0895, 1.648),
            (sx * 0.0460, 0.0850, 1.646),
            (sx * 0.0530, 0.0780, 1.638),
        ]
        b.add(K.sweep(rim, [0.0034, 0.0038, 0.0042, 0.0038, 0.0034],
                      [0.0036, 0.0040, 0.0044, 0.0040, 0.0036],
                      up_hint=(0, 0, 1), n=10, per_seg=4))
    return b


def build_occipital_extra(b):
    for sx in (-1, 1):
        b.add(K.superellipsoid((sx * 0.018, -0.003, 1.545), (0.012, 0.018, 0.0090),
                               e=0.8, segs=14, rings=8, rot=(sx * 4, 0, 0)))
    # external occipital protuberance (embedded in the occipital squama)
    b.add(K.superellipsoid((0.0, -0.099, 1.576), (0.008, 0.005, 0.010),
                           e=0.8, segs=14, rings=8))
    # basilar part in front of the foramen magnum
    b.add(K.superellipsoid((0.0, 0.010, 1.536), (0.017, 0.024, 0.010),
                           e=0.65, segs=14, rings=8))


def build_temporal_extra(b, sx):
    # plug the tiny pole opening at the lateral side of the vault
    b.add(K.superellipsoid((sx * 0.0588, -0.006, 1.608), (0.0015, 0.0035, 0.0035),
                           e=0.9, segs=10, rings=6))
    # mastoid process
    b.add(K.superellipsoid((sx * 0.055, -0.006, 1.535), (0.0080, 0.0100, 0.0130),
                           e=0.88, segs=14, rings=10, rot=(sx * -4, sx * 6, 0)))
    # styloid process
    b.add(K.sweep([(sx * 0.046, 0.010, 1.548), (sx * 0.045, 0.018, 1.522), (sx * 0.044, 0.024, 1.500)],
                  [0.0032, 0.0022, 0.0012], [0.0032, 0.0022, 0.0012],
                  up_hint=(0, 1, 0), n=8, per_seg=4))
    # external acoustic meatus rim
    b.add(K.tube_ring((sx * 0.0585, -0.010, 1.590), (sx, 0.15, 0.0), 0.0080, 0.0024, segs=18, sides=8))
    # zygomatic process of the temporal bone
    b.add(K.sweep([(sx * 0.059, -0.006, 1.601), (sx * 0.062, 0.004, 1.603), (sx * 0.062, 0.012, 1.603)],
                  [0.0048, 0.0040, 0.0034], [0.0056, 0.0048, 0.0044],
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
        # orbital cavity, opening just behind the facial shell
        b.add(orbit_bowl(sx * 0.0325, 0.069, 1.629, 0.0215, 0.0185, 0.028))


def build_mandible():
    b = K.Builder("Mandible")
    # body: continuous horseshoe sweep, lower border rising toward the angles
    body_ctl = [
        (-0.053, -0.004, 1.512),
        (-0.050, 0.024, 1.508),
        (-0.044, 0.054, 1.505),
        (-0.031, 0.075, 1.504),
        (-0.016, 0.086, 1.504),
        (0.000, 0.092, 1.504),
        (0.016, 0.086, 1.504),
        (0.031, 0.075, 1.504),
        (0.044, 0.054, 1.505),
        (0.050, 0.024, 1.508),
        (0.053, -0.004, 1.512),
    ]
    rw = [0.0068, 0.0064, 0.0060, 0.0058, 0.0060, 0.0066, 0.0060, 0.0058, 0.0060, 0.0064, 0.0068]
    rt = [0.0125, 0.0135, 0.0155, 0.0160, 0.0165, 0.0170, 0.0165, 0.0160, 0.0155, 0.0135, 0.0125]
    b.add(K.sweep(body_ctl, rw, rt, up_hint=(0, 0, 1), n=14, per_seg=5, e=0.92))
    # mental protuberance
    b.add(K.superellipsoid((0.0, 0.0965, 1.495), (0.0150, 0.0065, 0.0085),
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


def build_ossicles(coll, mats, log):
    """Auditory ossicles (malleus, incus, stapes), tiny bones of the middle ear."""
    for sx, suf in ((1, "R"), (-1, "L")):
        # Malleus
        b = K.Builder("Malleus." + suf)
        b.add(K.superellipsoid((sx * 0.0305, -0.001, 1.589), (0.0022, 0.0028, 0.0034),
                               e=0.85, segs=12, rings=8))
        b.add(K.sweep([(sx * 0.0300, 0.000, 1.588), (sx * 0.0290, 0.006, 1.584),
                       (sx * 0.0280, 0.011, 1.580)],
                      [0.0014, 0.0011, 0.0008], [0.0014, 0.0011, 0.0008],
                      up_hint=(0, 0, 1), n=8, per_seg=3))
        b.add(K.superellipsoid((sx * 0.0315, 0.001, 1.588), (0.0015, 0.0015, 0.0012),
                               e=0.85, segs=8, rings=6))
        log.append(b.make_object(coll, mats["Bone"], smooth=True).name)
        # Incus
        b = K.Builder("Incus." + suf)
        b.add(K.superellipsoid((sx * 0.0315, -0.004, 1.588), (0.0026, 0.0030, 0.0030),
                               e=0.85, segs=12, rings=8))
        b.add(K.sweep([(sx * 0.0320, -0.005, 1.589), (sx * 0.0350, -0.009, 1.587),
                       (sx * 0.0360, -0.012, 1.586)],
                      [0.0016, 0.0012, 0.0008], [0.0016, 0.0012, 0.0008],
                      up_hint=(0, 0, 1), n=8, per_seg=3))
        b.add(K.sweep([(sx * 0.0310, -0.003, 1.586), (sx * 0.0300, 0.002, 1.583),
                       (sx * 0.0290, 0.006, 1.581)],
                      [0.0015, 0.0011, 0.0008], [0.0015, 0.0011, 0.0008],
                      up_hint=(0, 0, 1), n=8, per_seg=3))
        log.append(b.make_object(coll, mats["Bone"], smooth=True).name)
        # Stapes
        b = K.Builder("Stapes." + suf)
        b.add(K.superellipsoid((sx * 0.0305, 0.003, 1.582), (0.0012, 0.0015, 0.0012),
                               e=0.85, segs=8, rings=6))
        for dz in (-0.0018, 0.0018):
            b.add(K.sweep([(sx * 0.0305, 0.0025, 1.582),
                           (sx * 0.0310, -0.0010, 1.581 + dz * 0.6),
                           (sx * 0.0310, -0.0050, 1.580 + dz)],
                          [0.0008, 0.0007, 0.0006], [0.0008, 0.0007, 0.0006],
                          up_hint=(0, 0, 1), n=6, per_seg=3))
        b.add(K.superellipsoid((sx * 0.0310, -0.0055, 1.580), (0.0010, 0.0008, 0.0022),
                               e=0.70, segs=12, rings=6))
        log.append(b.make_object(coll, mats["Bone"], smooth=True).name)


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

    # ---- facial bones (smooth sculpted primitives plus orbital rims)
    for sx, suf in ((1, "R"), (-1, "L")):
        for fn in (build_maxilla, build_zygomatic, build_nasal, build_lacrimal,
                   build_concha, build_palatine):
            b = fn(sx)
            log.append(b.make_object(coll, mats["Bone"], smooth=True).name)

    for fn in (build_vomer, build_ethmoid, build_mandible, build_hyoid):
        b = fn()
        log.append(b.make_object(coll, mats["Bone"], smooth=True).name)

    build_ossicles(coll, mats, log)

    # ---- teeth
    for label, x, y, z_occ, ch, rh, rx, ry, kind in S.UPPER_TEETH:
        for sx, suf in ((1, "R"), (-1, "L")):
            name = "Tooth_Upper_%s.%s" % (label, suf)
            build_tooth(name, x, y, z_occ, ch, rh, rx, ry, kind, True, sx, coll, mats, log)
    for label, x, y, z_occ, ch, rh, rx, ry, kind in S.LOWER_TEETH:
        for sx, suf in ((1, "R"), (-1, "L")):
            name = "Tooth_Lower_%s.%s" % (label, suf)
            build_tooth(name, x, y, z_occ, ch, rh, rx, ry, kind, False, sx, coll, mats, log)
