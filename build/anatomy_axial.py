"""Axial skeleton: cranium, facial bones, mandible, hyoid, vertebral column,
sacrum, ribs with costal cartilages, and the sternum.

Every measurement is in metres on a 1.70 m adult, read off the plates in
Gray's Anatomy (1918 Edition) and scaled: the plates show the bones at their
own sizes, and the joint levels here are the standard adult ones for that
height.

Axes: +X the subject's right, +Y anterior, +Z superior.
"""

import math

import geo
from geo import Part, Vector, frame

SIDES = ((1.0, ".R"), (-1.0, ".L"))


# --------------------------------------------------------------------------
# vertebral column landmarks (body centres)
# --------------------------------------------------------------------------

# (label, z of body centre, y of body centre, half-width, half-depth, half-height)
SPINE = [
    ("C1", 1.530, -0.030, 0.011, 0.009, 0.008),
    ("C2", 1.509, -0.032, 0.011, 0.010, 0.009),
    ("C3", 1.489, -0.033, 0.010, 0.009, 0.008),
    ("C4", 1.469, -0.034, 0.010, 0.009, 0.008),
    ("C5", 1.450, -0.035, 0.011, 0.009, 0.008),
    ("C6", 1.432, -0.036, 0.011, 0.010, 0.008),
    ("C7", 1.415, -0.037, 0.012, 0.010, 0.009),
    ("T1", 1.393, -0.042, 0.016, 0.012, 0.010),
    ("T2", 1.371, -0.048, 0.018, 0.013, 0.011),
    ("T3", 1.348, -0.053, 0.019, 0.014, 0.011),
    ("T4", 1.326, -0.057, 0.020, 0.015, 0.012),
    ("T5", 1.303, -0.060, 0.021, 0.016, 0.012),
    ("T6", 1.281, -0.061, 0.022, 0.016, 0.013),
    ("T7", 1.258, -0.060, 0.022, 0.017, 0.013),
    ("T8", 1.236, -0.058, 0.023, 0.017, 0.013),
    ("T9", 1.213, -0.055, 0.023, 0.017, 0.014),
    ("T10", 1.191, -0.052, 0.024, 0.017, 0.014),
    ("T11", 1.168, -0.048, 0.024, 0.017, 0.014),
    ("T12", 1.146, -0.044, 0.025, 0.018, 0.015),
    ("L1", 1.118, -0.040, 0.028, 0.019, 0.016),
    ("L2", 1.084, -0.037, 0.029, 0.020, 0.017),
    ("L3", 1.049, -0.035, 0.030, 0.021, 0.017),
    ("L4", 1.012, -0.034, 0.031, 0.021, 0.017),
    ("L5", 0.973, -0.034, 0.032, 0.021, 0.016),
]

SPINE_BY_NAME = {row[0]: row for row in SPINE}


def spine_landmark(name):
    row = SPINE_BY_NAME[name]
    return Vector((0.0, row[2], row[1]))


# --------------------------------------------------------------------------
# skull
# --------------------------------------------------------------------------

CRANIUM_CENTRE = Vector((0.0, -0.008, 1.610))
CRANIUM_RADII = (0.0725, 0.093, 0.090)

VAULT_PATCHES = {
    "Frontal": [(0, 0.85, 0.52), (0, 0.55, 0.86), (0.35, 0.72, 0.58), (-0.35, 0.72, 0.58)],
    "Parietal.R": [(0.80, 0.10, 0.62), (0.55, -0.45, 0.68), (0.92, -0.30, 0.25)],
    "Parietal.L": [(-0.80, 0.10, 0.62), (-0.55, -0.45, 0.68), (-0.92, -0.30, 0.25)],
    "Occipital": [(0, -0.92, 0.10), (0, -0.70, 0.70), (0.35, -0.88, -0.12), (-0.35, -0.88, -0.12)],
    "Temporal.R": [(0.95, 0.30, -0.25), (0.85, -0.12, -0.42), (0.80, 0.58, -0.10)],
    "Temporal.L": [(-0.95, 0.30, -0.25), (-0.85, -0.12, -0.42), (-0.80, 0.58, -0.10)],
    "Sphenoid.R": [(0.68, 0.72, 0.05), (0.52, 0.80, 0.22)],
    "Sphenoid.L": [(-0.68, 0.72, 0.05), (-0.52, 0.80, 0.22)],
}


def build_cranial_vault(coll, mat):
    """Cranial bones as separate plates with suture gaps between them."""
    quads = geo.shell_quads(CRANIUM_CENTRE, CRANIUM_RADII, 56, 30)
    kept = []
    for d, corners in quads:
        if d.z < -0.45:                       # cranial base is a separate plate
            continue
        if d.y > 0.42 and d.z < 0.02:         # face sits below the brow
            continue
        kept.append((d, corners))
    patches = geo.assign_patches(kept, VAULT_PATCHES, gap_deg=2.2)
    objs = []
    for name, faces in patches.items():
        if not faces:
            continue
        part = Part(name, coll, mat)
        part.quad_grid(faces)
        obj = part.done(thickness=0.0055)
        objs.append(obj)
    return objs


def build_cranial_base(coll, mat):
    part = Part("CranialBase", coll, mat)
    part.ellipsoid((0.0, -0.005, 1.548), (0.058, 0.080, 0.026), 20, 12)
    part.ellipsoid((0.0, 0.020, 1.548), (0.040, 0.048, 0.020), 16, 10)
    for s, suf in SIDES:
        # occipital condyles
        part.ellipsoid((s * 0.020, -0.030, 1.542), (0.011, 0.019, 0.008), 12, 8)
        # mastoid process
        part.ellipsoid((s * 0.058, -0.022, 1.548), (0.011, 0.012, 0.017), 12, 8)
        # styloid process
        part.sweep([(s * 0.050, 0.004, 1.552), (s * 0.050, 0.012, 1.528)],
                   [(0.004, 0.004), (0.0025, 0.0025)], sides=6)
    return [part.done()]


def build_brow(coll, mat):
    part = Part("SupraorbitalRidges", coll, mat)
    for s, suf in SIDES:
        pts = [(s * 0.006, 0.083, 1.618), (s * 0.022, 0.080, 1.622),
               (s * 0.040, 0.070, 1.620), (s * 0.052, 0.056, 1.614)]
        part.sweep(pts, [(0.006, 0.005), (0.007, 0.006), (0.007, 0.006),
                         (0.005, 0.005)], sides=8)
        # glabella
    part.ellipsoid((0.0, 0.082, 1.616), (0.014, 0.008, 0.012), 12, 8)
    return [part.done()]


def build_orbits(coll, mat):
    """Orbital margins as rings, with the orbital cone behind each."""
    part = Part("Orbits", coll, mat)
    for s, suf in SIDES:
        centre = Vector((s * 0.031, 0.066, 1.585))
        fwd = Vector((s * 0.30, 0.94, 0.14)).normalized()
        u = Vector((0.0, 0.0, 1.0))
        u = (u - fwd * u.dot(fwd)).normalized()
        v = u.cross(fwd).normalized()
        ring = []
        n = 28
        for k in range(n + 1):
            a = 2.0 * math.pi * k / n
            ring.append(centre + v * (math.cos(a) * 0.023)
                        + u * (math.sin(a) * 0.020))
        part.sweep(ring, [(0.005, 0.005)] * (n + 1), sides=8,
                   cap_a=False, cap_b=False)
        # orbital walls, a shallow cone running posteromedially
        apex = centre + Vector((-s * 0.008, -0.036, 0.000))
        for k in range(0, n, 4):
            a = 2.0 * math.pi * k / n
            rim = centre + v * (math.cos(a) * 0.020) + u * (math.sin(a) * 0.017)
            part.sweep([rim, rim * 0.5 + apex * 0.5, apex],
                       [(0.004, 0.004), (0.004, 0.004), (0.004, 0.004)],
                       sides=6, cap_a=False, cap_b=False)
    return [part.done()]


def dental_arch(u, upper=True):
    """A point on the dental arch; u from -1 (left molars) to 1 (right molars)."""
    x = 0.030 * u
    y = 0.079 - 0.030 * u * u
    return x, y


def build_face(coll, mat):
    objs = []
    # maxillae with the alveolar arch and palate
    part = Part("Maxilla", coll, mat)
    arch = []
    for k in range(17):
        u = -1.0 + 2.0 * k / 16.0
        x, y = dental_arch(u)
        arch.append((x, y, 1.520))
    part.sweep(arch, [(0.009 - 0.002 * abs(-1.0 + 2.0 * k / 16.0),
                       0.013) for k in range(17)], sides=8)
    for s, suf in SIDES:
        # body of the maxilla below the orbit
        part.ellipsoid((s * 0.030, 0.062, 1.552), (0.016, 0.013, 0.018), 14, 9)
        # frontal process rising to the nasal bone
        part.sweep([(s * 0.020, 0.072, 1.556), (s * 0.016, 0.079, 1.586)],
                   [(0.006, 0.006), (0.005, 0.005)], sides=8)
    # hard palate
    part.box((0.0, 0.062, 1.528), (0.062, 0.042, 0.006))
    obj = part.done()
    objs.append(obj)

    # zygomatic bones and arches
    part = Part("Zygomatic", coll, mat)
    for s, suf in SIDES:
        part.ellipsoid((s * 0.044, 0.064, 1.572), (0.013, 0.011, 0.014), 12, 8)
        part.sweep([(s * 0.050, 0.060, 1.574), (s * 0.064, 0.040, 1.578),
                    (s * 0.072, 0.014, 1.578), (s * 0.070, 0.000, 1.578)],
                   [(0.007, 0.008), (0.006, 0.007), (0.005, 0.006),
                    (0.005, 0.006)], sides=8)
    objs.append(part.done())

    # nasal bones, vomer, lacrimals, inferior conchae
    part = Part("NasalBones", coll, mat)
    for s, suf in SIDES:
        part.box((s * 0.007, 0.081, 1.588), (0.010, 0.010, 0.016),
                 rot=geo.rot_x(-14))
        part.box((s * 0.018, 0.074, 1.582), (0.006, 0.008, 0.010))
        part.ellipsoid((s * 0.014, 0.070, 1.556), (0.005, 0.014, 0.010), 10, 7)
    part.box((0.0, 0.070, 1.552), (0.003, 0.026, 0.032))
    objs.append(part.done())

    # teeth, upper and lower rows
    part = Part("TeethUpper", coll, mat)
    for s, suf in SIDES:
        for i, u in enumerate((0.10, 0.26, 0.42, 0.56, 0.70, 0.83, 0.93, 1.00)):
            x, y = dental_arch(u)
            w = 0.0055 + 0.0030 * u
            part.box((s * x, y, 1.512), (w, 0.007, 0.012))
    objs.append(part.done())
    return objs


def build_mandible(coll, mat):
    # The alveolar (upper) border of the mandible sits 1 cm below the
    # maxillary teeth at 1.512, so the two dental arches meet. The condyle is
    # at the temporomandibular joint under the zygomatic root.
    part = Part("Mandible", coll, mat)
    pts = [(0.060, 0.020, 1.548)]
    rads = [(0.009, 0.009)]
    tail = [(0.053, 0.038, 1.520), (0.051, 0.030, 1.498),
            (0.050, 0.012, 1.486), (0.046, 0.048, 1.490),
            (0.030, 0.072, 1.496), (0.014, 0.084, 1.500),
            (0.000, 0.087, 1.501)]
    tail_r = [(0.008, 0.008), (0.010, 0.009), (0.011, 0.010), (0.010, 0.010),
              (0.009, 0.010), (0.009, 0.011), (0.009, 0.011)]
    pts += tail
    rads += tail_r
    # mirror up the other side
    for p, r in zip(reversed(tail[:-1]), reversed(tail_r[:-1])):
        pts.append((-p[0], p[1], p[2]))
        rads.append(r)
    pts.append((-0.060, 0.020, 1.548))
    rads.append((0.009, 0.009))
    part.sweep(pts, rads, sides=10)

    for s, suf in SIDES:
        # ramus as a thin sheet
        ramus = [(s * 0.032, 0.014, 1.550), (s * 0.032, 0.020, 1.520),
                 (s * 0.033, 0.026, 1.490)]
        quads = []
        for i in range(len(ramus) - 1):
            a0, a1 = ramus[i], ramus[i + 1]
            inner0 = (a0[0] - s * 0.010, a0[1] - 0.008, a0[2])
            inner1 = (a1[0] - s * 0.010, a1[1] - 0.008, a1[2])
            quads.append([a0, a1, inner1, inner0])
        part.quad_grid(quads)
        # condyle and coronoid
        part.ellipsoid((s * 0.058, 0.018, 1.552), (0.010, 0.007, 0.006), 10, 7)
        part.sweep([(s * 0.038, 0.036, 1.512), (s * 0.035, 0.044, 1.538)],
                   [(0.006, 0.007), (0.003, 0.004)], sides=6)

    # lower teeth on the mandibular alveolar arch
    part_low = Part("TeethLower", coll, mat)
    for s, suf in SIDES:
        for u in (0.10, 0.26, 0.42, 0.56, 0.70, 0.83, 0.93, 1.00):
            x, y = dental_arch(u * 0.94)
            w = 0.0055 + 0.0030 * u
            part_low.box((s * x, y - 0.002, 1.499), (w, 0.007, 0.011))
    return [part.done(thickness=0.004), part_low.done()]


def build_hyoid(coll, mat):
    part = Part("Hyoid", coll, mat)
    pts = [(0.030, 0.000, 1.452), (0.022, 0.018, 1.448), (0.008, 0.026, 1.446),
           (0.0, 0.028, 1.446), (-0.008, 0.026, 1.446),
           (-0.022, 0.018, 1.448), (-0.030, 0.000, 1.452)]
    part.sweep(pts, [(0.003, 0.003)] * len(pts), sides=6)
    part.sweep([(0.010, 0.024, 1.446), (0.0, 0.030, 1.470)],
               [(0.004, 0.004), (0.003, 0.003)], sides=6)
    return [part.done()]


# --------------------------------------------------------------------------
# vertebral column
# --------------------------------------------------------------------------

def _vertebra_arch(part, y, z, w, d, h, sp_len, sp_drop, tp_len, tp_out, tp_up):
    for sgn in (1.0, -1.0):
        pt = [(sgn * w * 0.55, y - d * 0.35, z + h * 0.15),
              (sgn * w * 0.75, y - d * 0.85, z + h * 0.20),
              (sgn * w * 0.55, y - d * 1.55, z + h * 0.12),
              (sgn * w * 0.14, y - d * 1.85, z + h * 0.05)]
        part.sweep(pt, [(0.0042, 0.0050)] * 4, sides=8)
        # transverse process
        base = (sgn * w * 0.60, y - d * 0.45, z + h * 0.20)
        part.sweep([base,
                    (sgn * (w * 0.60 + tp_len * 0.6),
                     base[1] + tp_out * 0.6, base[2] + tp_up * 0.6),
                    (sgn * (w * 0.60 + tp_len),
                     base[1] + tp_out, base[2] + tp_up)],
                   [(0.0060, 0.0050), (0.0045, 0.0045), (0.0028, 0.0035)],
                   sides=8)
        # articular processes
        part.ellipsoid((sgn * w * 0.55, y - d * 0.95, z + h * 0.62),
                       (0.0055, 0.0060, 0.0080), 8, 6)
        part.ellipsoid((sgn * w * 0.55, y - d * 0.95, z - h * 0.62),
                       (0.0055, 0.0060, 0.0075), 8, 6)
    base_y = y - d * 1.80
    part.sweep([(0.0, base_y, z + h * 0.10),
                (0.0, base_y - sp_len * 0.55, z + h * 0.10 + sp_drop * 0.55),
                (0.0, base_y - sp_len, z + h * 0.10 + sp_drop)],
               [(0.0065, 0.0070), (0.0050, 0.0055), (0.0025, 0.0030)],
               sides=8)


def build_spine(coll, bone, disc_mat):
    objs = []
    discs = Part("IntervertebralDiscs", coll, disc_mat)
    for label, z, y, w, d, h in SPINE:
        if label == "C1":
            part = Part("Atlas", coll, bone)
            # ring of the atlas
            ring = []
            for k in range(21):
                a = 2.0 * math.pi * k / 20.0
                ring.append((math.cos(a) * 0.020, y + math.sin(a) * 0.016, z))
            part.sweep(ring, [(0.0055, 0.0055)] * 21, sides=8,
                       cap_a=False, cap_b=False)
            for s, suf in SIDES:
                part.sweep([(s * 0.022, y, z), (s * 0.042, y - 0.004, z - 0.002)],
                           [(0.006, 0.006), (0.003, 0.003)], sides=8)
            objs.append(part.done())
            continue
        part = Part("Vertebra" + label, coll, bone)
        part.ellipsoid((0.0, y, z), (w, d, h), 16, 10)
        if label == "C2":
            part.sweep([(0.0, y + 0.002, z + h * 0.6),
                        (0.0, y + 0.004, z + 0.022)],
                       [(0.010, 0.010), (0.007, 0.008)], sides=8)
        if label.startswith("C"):
            sp_len, sp_drop, tp_len, tp_out, tp_up = 0.030, -0.006, 0.018, 0.006, -0.004
        elif label.startswith("T"):
            n = int(label[1:])
            sp_len = 0.042 + 0.004 * n
            sp_drop = -0.026 - 0.001 * n
            tp_len, tp_out, tp_up = 0.020, 0.010, 0.004
        else:
            sp_len, sp_drop, tp_len, tp_out, tp_up = 0.040, -0.018, 0.026, 0.006, 0.000
        _vertebra_arch(part, y, z, w, d, h, sp_len, sp_drop, tp_len, tp_out, tp_up)
        objs.append(part.done())

        # disc below this vertebra
        idx = [row[0] for row in SPINE].index(label)
        if idx + 1 < len(SPINE):
            nxt = SPINE[idx + 1]
            discs.ellipsoid((0.0, (y + nxt[2]) * 0.5, (z + nxt[1]) * 0.5 - 0.0005),
                            (w * 1.02, d * 1.02, 0.0035), 14, 8)
    objs.append(discs.done())

    # sacrum and coccyx
    part = Part("Sacrum", coll, bone)
    rows = []
    base_z, base_y = 0.945, -0.038
    prof = [(0.000, 0.040, 0.014), (0.020, 0.036, 0.013),
            (0.040, 0.029, 0.011), (0.056, 0.020, 0.008),
            (0.072, 0.012, 0.006), (0.085, 0.007, 0.004)]
    for dz, half_w, half_d in prof:
        rows.append((base_z - dz, base_y - dz * 0.55, half_w, half_d))
    quads = []
    nseg = 8
    for i in range(len(rows) - 1):
        z0, y0, w0, d0 = rows[i]
        z1, y1, w1, d1 = rows[i + 1]
        for k in range(nseg):
            a0 = 2.0 * math.pi * k / nseg
            a1 = 2.0 * math.pi * (k + 1) / nseg
            quads.append([
                (math.cos(a0) * w0, y0 + math.sin(a0) * d0, z0),
                (math.cos(a1) * w0, y0 + math.sin(a1) * d0, z0),
                (math.cos(a1) * w1, y1 + math.sin(a1) * d1, z1),
                (math.cos(a0) * w1, y1 + math.sin(a0) * d1, z1)])
    part.quad_grid(quads)
    for s, suf in SIDES:
        # ala spreading to the sacroiliac joint
        part.sweep([(s * 0.030, -0.040, 0.940), (s * 0.048, -0.046, 0.930),
                    (s * 0.055, -0.052, 0.912)],
                   [(0.014, 0.010), (0.012, 0.009), (0.007, 0.006)], sides=8)
    objs.append(part.done())

    part = Part("Coccyx", coll, bone)
    part.sweep([(0.0, -0.060, 0.862), (0.0, -0.070, 0.848),
                (0.0, -0.078, 0.836)],
               [(0.008, 0.006), (0.006, 0.005), (0.003, 0.003)], sides=8)
    objs.append(part.done())
    return objs


# --------------------------------------------------------------------------
# ribs and sternum
# --------------------------------------------------------------------------

# rib, vertebra, half-width a, depth d, anterior end x, anterior end z,
# anterior end y offset from the vertebral body
RIB_TABLE = [
    (1, 0.055, 0.070, 0.026, 1.385, 0.062),
    (2, 0.078, 0.092, 0.028, 1.330, 0.070),
    (3, 0.095, 0.104, 0.031, 1.300, 0.074),
    (4, 0.110, 0.111, 0.035, 1.272, 0.076),
    (5, 0.122, 0.116, 0.043, 1.245, 0.077),
    (6, 0.131, 0.118, 0.053, 1.218, 0.078),
    (7, 0.137, 0.118, 0.063, 1.190, 0.078),
    (8, 0.139, 0.115, 0.072, 1.168, 0.078),
    (9, 0.137, 0.111, 0.078, 1.152, 0.076),
    (10, 0.130, 0.105, 0.080, 1.140, 0.072),
    (11, 0.112, 0.090, 0.085, 1.128, 0.050),
    (12, 0.096, 0.074, 0.078, 1.120, 0.024),
]

# profile of the rib as (fraction along, x factor of a, y offset in depths, z factor)
RIB_PROFILE = [
    (0.00, 0.10, 0.00, 0.00),
    (0.12, 0.26, -0.18, -0.05),
    (0.26, 0.45, -0.30, -0.16),
    (0.40, 0.66, -0.36, -0.32),
    (0.54, 0.86, -0.30, -0.50),
    (0.68, 0.97, -0.12, -0.66),
    (0.80, 1.00, 0.22, -0.80),
    (0.94, 0.96, 0.62, -0.95),
    (1.00, 0.92, 0.78, -1.00),
]

STERNUM_Z = {1: 1.400, 2: 1.335, 3: 1.305, 4: 1.278,
             5: 1.252, 6: 1.226, 7: 1.200}


def _rib_path(rib, a, d, end_x, end_z, y_vert, z_vert, side):
    """One rib, from its head at the vertebra round to the costochondral
    junction. A rib spirals: back at the head, out to its widest at the angle,
    then forward and down, ending forward of the spine beside the sternum."""
    pts = []
    rads = []
    for frac, fx, fy, fz in RIB_PROFILE:
        x = a * fx
        y = y_vert + 0.006 + d * fy
        z = z_vert + (end_z - z_vert) * fz
        pts.append((side * x, y, z))
        # a rib is flat: deep anteroposteriorly, thin through its width
        t = 0.012 - 0.0045 * frac
        rads.append((t, t * 0.6))
    return pts, rads


def y_vert_offset(rib):
    return 0.030 + 0.006 * rib


def build_ribs(coll, bone, cart):
    objs = []
    for rib, a, d, end_x, end_z, y_off in RIB_TABLE:
        label = "T%d" % rib
        z_vert = SPINE_BY_NAME[label][1]
        y_vert = SPINE_BY_NAME[label][2]
        for side, suf in SIDES:
            part = Part("Rib%d%s" % (rib, suf), coll, bone)
            pts, rads = _rib_path(rib, a, d, end_x, end_z, y_vert, z_vert, side)
            part.sweep(pts, rads, sides=9)
            # head and tubercle
            part.ellipsoid((side * 0.012, y_vert + 0.002, z_vert),
                           (0.007, 0.010, 0.008), 10, 7)
            part.ellipsoid((side * a * 0.26, y_vert + 0.006 - d * 0.18,
                            z_vert - 0.006), (0.007, 0.008, 0.007), 10, 7)
            objs.append(part.done())

            # costal cartilage
            if rib <= 10:
                cpart = Part("CostalCartilage%d%s" % (rib, suf), coll, cart)
                start = pts[-1]
                if rib <= 7:
                    target = (side * 0.014, 0.056, STERNUM_Z[rib])
                elif rib == 8:
                    target = (side * 0.030, 0.060, 1.212)
                elif rib == 9:
                    target = (side * 0.024, 0.058, 1.228)
                else:
                    target = (side * 0.018, 0.056, 1.244)
                mid = ((start[0] + target[0]) * 0.5,
                       (start[1] + target[1]) * 0.5 + 0.004,
                       (start[2] + target[2]) * 0.5)
                cpart.sweep([start, mid, target],
                            [(0.0055, 0.0035), (0.0055, 0.0035),
                             (0.0045, 0.0030)], sides=8)
                objs.append(cpart.done())
    return objs


def build_sternum(coll, mat):
    part = Part("Sternum", coll, mat)
    # outline in local millimetres about the centre of the manubrium and body,
    # so the plate's bevelled underside scales about its own centre
    z0 = 1.282
    outline = [(0.000, 1.412), (0.026, 1.404), (0.024, 1.360),
               (0.017, 1.336), (0.024, 1.310), (0.021, 1.260),
               (0.015, 1.205), (0.013, 1.186), (0.000, 1.152),
               (-0.013, 1.186), (-0.015, 1.205), (-0.021, 1.260),
               (-0.024, 1.310), (-0.017, 1.336), (-0.024, 1.360),
               (-0.026, 1.404)]
    local = [(u, v - z0) for u, v in outline]
    mtx = geo.trans(0.0, 0.058, z0) @ geo.Matrix(((1, 0, 0, 0), (0, 0, -1, 0),
                                                  (0, 1, 0, 0), (0, 0, 0, 1)))
    part.plate(local, 0.013, mtx)
    # manubrial clavicular notches
    for s, suf in SIDES:
        part.ellipsoid((s * 0.024, 0.056, 1.404), (0.006, 0.008, 0.008), 8, 6)
    return [part.done()]


def build(coll, bone, cart, disc):
    objs = []
    objs += build_cranial_vault(coll, bone)
    objs += build_cranial_base(coll, bone)
    objs += build_brow(coll, bone)
    objs += build_orbits(coll, bone)
    objs += build_face(coll, bone)
    objs += build_mandible(coll, bone)
    objs += build_hyoid(coll, bone)
    objs += build_spine(coll, bone, disc)
    objs += build_ribs(coll, bone, cart)
    objs += build_sternum(coll, bone)
    return objs
