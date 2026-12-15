"""Appendicular skeleton: shoulder girdles, upper limbs, pelvis, lower limbs.

Built on the right side and mirrored to the left. Joint centres are the
standard adult positions for a 1.70 m body, with the left column giving the
half-span values; measurements follow the Gray's plates.

Axes: +X the subject's right, +Y anterior, +Z superior.
"""

import math

import geo
from geo import Part, Vector, frame

R = 1.0
L = -1.0


def mirror(pts, side):
    return [(side * p[0], p[1], p[2]) for p in pts]


# --------------------------------------------------------------------------
# shoulder girdle and upper limb (right side; mirrored for the left)
# --------------------------------------------------------------------------

CLAVICLE_PATH = [
    (0.020, 0.050, 1.412),
    (0.048, 0.056, 1.414),
    (0.080, 0.048, 1.418),
    (0.110, 0.032, 1.424),
    (0.140, 0.012, 1.432),
    (0.158, -0.004, 1.437),
]
CLAVICLE_RADS = [(0.008, 0.008), (0.007, 0.007), (0.007, 0.006),
                 (0.007, 0.006), (0.008, 0.006), (0.010, 0.008)]

SCAPULA_OUTLINE = [
    (-0.034, 0.040), (0.006, 0.052), (0.042, 0.030), (0.052, 0.000),
    (0.044, -0.018), (0.004, -0.004), (-0.014, -0.030), (-0.026, -0.056),
    (-0.024, -0.070), (-0.006, -0.048), (0.012, -0.022), (0.000, 0.008),
    (-0.024, 0.026)
]

HUMERUS = {
    "head": Vector((0.140, -0.006, 1.412)),
    "neck": Vector((0.148, -0.004, 1.390)),
    "shaft": Vector((0.166, 0.002, 1.250)),
    "condyle": Vector((0.176, 0.004, 1.110)),
}
ELBOW = Vector((0.176, 0.004, 1.108))
WRIST = Vector((0.178, 0.014, 0.884))


def shoulder_girdle(coll, bone, side, suf):
    objs = []
    part = Part("Clavicle" + suf, coll, bone)
    part.sweep(mirror(CLAVICLE_PATH, side), CLAVICLE_RADS, sides=10)
    objs.append(part.done())

    part = Part("Scapula" + suf, coll, bone)
    origin = Vector((side * 0.090, -0.056, 1.300))
    mtx = frame(origin, (side * 0.94, 0.20, -0.06), (side * -0.12, 0.16, 0.98))
    part.plate([(u, v) for u, v in SCAPULA_OUTLINE], 0.006, mtx)
    # spine of the scapula, running back to the acromion
    spine = [origin + Vector((side * -0.020, 0.006, 0.044)),
             origin + Vector((side * 0.010, 0.030, 0.040)),
             origin + Vector((side * 0.036, 0.046, 0.030)),
             origin + Vector((side * 0.052, 0.052, 0.014))]
    part.sweep(spine, [(0.013, 0.005), (0.012, 0.005), (0.010, 0.006),
                       (0.010, 0.008)], sides=8)
    # acromion plate and coracoid
    part.ellipsoid((side * 0.144, 0.000, 1.438), (0.021, 0.016, 0.007), 12, 8)
    part.sweep([origin + Vector((side * 0.020, 0.030, 0.036)),
                origin + Vector((side * 0.032, 0.052, 0.030)),
                origin + Vector((side * 0.030, 0.062, 0.016))],
               [(0.008, 0.008), (0.007, 0.007), (0.006, 0.006)], sides=8)
    # glenoid rim
    part.ellipsoid((side * 0.128, -0.010, 1.408), (0.010, 0.014, 0.016), 12, 8)
    # glenoid neck joining the plate
    part.sweep([(side * 0.120, -0.020, 1.384),
                (side * 0.124, -0.014, 1.400),
                (side * 0.130, -0.008, 1.410)],
               [(0.012, 0.010), (0.011, 0.011), (0.009, 0.012)], sides=8)
    objs.append(part.done())
    return objs


def humerus(coll, bone, side, suf):
    part = Part("Humerus" + suf, coll, bone)
    head = Vector((side * HUMERUS["head"].x, -0.006, 1.412))
    part.ellipsoid(head, (0.022, 0.021, 0.021), 14, 10)
    pts = [
        (side * 0.142, -0.006, 1.424),
        (side * 0.146, -0.004, 1.402),
        (side * 0.152, 0.000, 1.372),
        (side * 0.158, 0.002, 1.330),
        (side * 0.164, 0.003, 1.280),
        (side * 0.168, 0.004, 1.230),
        (side * 0.171, 0.004, 1.180),
        (side * 0.174, 0.004, 1.140),
        (side * 0.176, 0.004, 1.120),
    ]
    rads = [(0.019, 0.019), (0.018, 0.018), (0.017, 0.017), (0.014, 0.015),
            (0.012, 0.013), (0.011, 0.013), (0.012, 0.014), (0.016, 0.018),
            (0.019, 0.021)]
    part.sweep(pts, rads, sides=12)
    # greater and lesser tubercles
    part.ellipsoid((side * 0.166, -0.014, 1.404), (0.013, 0.012, 0.015), 10, 8)
    part.ellipsoid((side * 0.150, 0.016, 1.398), (0.009, 0.010, 0.012), 10, 8)
    # capitulum and trochlea
    part.ellipsoid((side * 0.183, 0.004, 1.108), (0.013, 0.014, 0.014), 12, 8)
    part.ellipsoid((side * 0.168, 0.002, 1.106), (0.014, 0.016, 0.013), 12, 8)
    # medial and lateral epicondyles
    part.ellipsoid((side * 0.154, 0.000, 1.106), (0.007, 0.010, 0.009), 8, 6)
    part.ellipsoid((side * 0.196, 0.000, 1.106), (0.006, 0.010, 0.009), 8, 6)
    return [part.done()]


def radius_bone(coll, bone, side, suf):
    """Radius runs from the lateral epicondyle to the lateral wrist."""
    part = Part("Radius" + suf, coll, bone)
    pts = [
        (side * 0.188, 0.002, 1.106),
        (side * 0.189, 0.008, 1.078),
        (side * 0.191, 0.012, 1.030),
        (side * 0.193, 0.014, 0.976),
        (side * 0.194, 0.016, 0.932),
        (side * 0.195, 0.017, 0.900),
        (side * 0.196, 0.018, 0.883),
    ]
    rads = [(0.011, 0.011), (0.010, 0.010), (0.010, 0.009),
            (0.011, 0.010), (0.012, 0.010), (0.015, 0.011), (0.017, 0.012)]
    part.sweep(pts, rads, sides=10)
    part.ellipsoid((side * 0.188, 0.002, 1.104), (0.012, 0.013, 0.010), 12, 8)
    part.ellipsoid((side * 0.196, 0.018, 0.880), (0.017, 0.012, 0.008), 12, 8)
    return [part.done()]


def ulna(coll, bone, side, suf):
    part = Part("Ulna" + suf, coll, bone)
    # olecranon hook behind the elbow, then the shaft to the medial wrist
    pts = [
        (side * 0.172, -0.014, 1.126),
        (side * 0.170, -0.008, 1.114),
        (side * 0.169, 0.000, 1.102),
        (side * 0.168, 0.004, 1.070),
        (side * 0.166, 0.008, 1.020),
        (side * 0.164, 0.010, 0.966),
        (side * 0.163, 0.012, 0.920),
        (side * 0.162, 0.014, 0.890),
    ]
    rads = [(0.010, 0.010), (0.012, 0.012), (0.013, 0.011),
            (0.011, 0.010), (0.011, 0.009), (0.010, 0.009),
            (0.010, 0.008), (0.008, 0.007)]
    part.sweep(pts, rads, sides=10)
    part.ellipsoid((side * 0.164, 0.002, 1.104), (0.010, 0.014, 0.015), 12, 8)
    part.ellipsoid((side * 0.162, 0.014, 0.888), (0.007, 0.008, 0.008), 8, 6)
    return [part.done()]


# carpal rows, (name, x offset from wrist centre, y, z, radii)
CARPALS = [
    ("Scaphoid", 0.014, 0.012, -0.004, (0.0085, 0.010, 0.009)),
    ("Lunate", 0.000, 0.012, -0.004, (0.0080, 0.009, 0.008)),
    ("Triquetrum", -0.014, 0.011, -0.004, (0.0070, 0.008, 0.007)),
    ("Pisiform", -0.016, 0.000, -0.006, (0.0050, 0.005, 0.006)),
    ("Trapezium", 0.019, 0.006, -0.018, (0.0075, 0.007, 0.007)),
    ("Trapezoid", 0.008, 0.006, -0.018, (0.0065, 0.006, 0.006)),
    ("Capitate", -0.003, 0.007, -0.019, (0.0075, 0.007, 0.008)),
    ("Hamate", -0.014, 0.005, -0.018, (0.0075, 0.007, 0.007)),
]

FINGER_X = {"2": 0.021, "3": 0.006, "4": -0.008, "5": -0.021}
FINGER_LEN = {
    "2": (0.040, 0.025, 0.019),
    "3": (0.044, 0.027, 0.020),
    "4": (0.041, 0.026, 0.019),
    "5": (0.033, 0.020, 0.016),
}


def hand(coll, bone, side, suf):
    objs = []
    wrist = Vector((side * WRIST.x, WRIST.y, WRIST.z))
    for name, dx, dy, dz, radii in CARPALS:
        part = Part(name + suf, coll, bone)
        part.ellipsoid((wrist.x + side * dx, wrist.y + dy, wrist.z + dz),
                       radii, 12, 8)
        objs.append(part.done())

    # metacarpals: each from a carpal to its knuckle, 6.5-8.5 cm long
    for finger, dx in FINGER_X.items():
        base_z = wrist.z - 0.034
        knuckle_z = base_z - (0.062 + 0.004 * (int(finger) - 3))
        spread = dx * 1.30
        part = Part("Metacarpal%s%s" % (finger, suf), coll, bone)
        pts = [(wrist.x + side * dx, wrist.y + 0.006, base_z),
               (wrist.x + side * dx * 1.15, wrist.y + 0.008, base_z - 0.032),
               (wrist.x + side * spread, wrist.y + 0.010, knuckle_z)]
        rads = [(0.0070, 0.0070), (0.0058, 0.0062), (0.0080, 0.0085)]
        part.sweep(pts, rads, sides=8)
        part.ellipsoid(pts[-1], (0.0080, 0.0082, 0.0080), 10, 7)
        objs.append(part.done())

        # phalanges, fanning apart towards the tip and drawing forward
        x0 = wrist.x + side * spread
        lengths = FINGER_LEN[finger]
        z = knuckle_z
        for pidx, plen in enumerate(lengths, start=1):
            part = Part("Phalanx%s%d%s" % (finger, pidx, suf), coll, bone)
            z2 = z - plen
            x1 = x0 + side * (0.002 if side > 0 else -0.002) * pidx
            y1 = wrist.y + 0.010 - 0.0015 * pidx
            pts = [(x0, wrist.y + 0.010, z),
                   ((x0 + x1) * 0.5, (wrist.y + 0.010 + y1) * 0.5, (z + z2) * 0.5),
                   (x1, y1, z2)]
            r = 0.0072 - 0.0009 * pidx
            rads = [(r * 0.85, r * 0.85), (r * 0.78, r * 0.78), (r, r)]
            part.sweep(pts, rads, sides=8)
            part.ellipsoid(pts[-1], (r, r, r * 0.9), 8, 6)
            objs.append(part.done())
            x0, z = x1, z2

    # thumb: metacarpal off the trapezium, angled forward and laterally,
    # then two phalanges running on down and in towards the palm
    part = Part("Metacarpal1" + suf, coll, bone)
    pts = [(wrist.x + side * 0.020, wrist.y + 0.008, wrist.z - 0.040),
           (wrist.x + side * 0.035, wrist.y + 0.026, wrist.z - 0.058),
           (wrist.x + side * 0.045, wrist.y + 0.040, wrist.z - 0.072)]
    part.sweep(pts, [(0.0075, 0.0075), (0.0065, 0.0070), (0.0090, 0.0090)],
               sides=8)
    objs.append(part.done())
    tx = wrist.x + side * 0.045
    ty = wrist.y + 0.040
    tz = wrist.z - 0.072
    for pidx, (plen, ddx, ddy) in enumerate(((0.028, -0.004, 0.012),
                                             (0.022, -0.006, 0.008)), start=1):
        part = Part("Phalanx1%d%s" % (pidx, suf), coll, bone)
        pts = [(tx, ty, tz),
               (tx + side * ddx * 0.5, ty + ddy * 0.5, tz - plen * 0.5),
               (tx + side * ddx, ty + ddy, tz - plen)]
        r = 0.0085 - 0.0012 * pidx
        part.sweep(pts, [(r * 0.9, r * 0.9), (r * 0.85, r * 0.85), (r, r)],
                   sides=8)
        part.ellipsoid(pts[-1], (r, r, r * 0.9), 8, 6)
        objs.append(part.done())
        tx += side * ddx
        ty += ddy
        tz -= plen
    return objs


# --------------------------------------------------------------------------
# pelvis
# --------------------------------------------------------------------------

def os_coxae(coll, bone, side, suf):
    part = Part("OsCoxae" + suf, coll, bone)
    # iliac blade
    blade = [(-0.030, 0.052), (0.010, 0.060), (0.044, 0.050), (0.066, 0.026),
             (0.070, -0.004), (0.058, -0.024), (0.034, -0.030),
             (0.012, -0.022), (-0.010, -0.010), (-0.030, 0.020)]
    mtx = frame((side * 0.062, -0.032, 0.958), (side * 0.40, 0.86, 0.30),
                (side * -0.16, -0.20, 0.97))
    part.plate(blade, 0.008, mtx)

    # iliac crest
    crest = [(side * 0.030, 0.030, 0.988), (side * 0.060, 0.024, 0.996),
             (side * 0.090, 0.016, 0.998), (side * 0.112, 0.004, 0.992),
             (side * 0.124, -0.014, 0.978), (side * 0.126, -0.030, 0.962)]
    part.sweep(crest, [(0.009, 0.008), (0.008, 0.007), (0.008, 0.007),
                       (0.008, 0.007), (0.008, 0.007), (0.008, 0.007)],
               sides=8)

    # acetabulum
    part.ellipsoid((side * 0.078, 0.000, 0.878), (0.026, 0.026, 0.026), 16, 11)
    # pubic body and symphysis
    pubis = [(side * 0.074, -0.004, 0.860), (side * 0.060, 0.020, 0.836),
             (side * 0.040, 0.038, 0.816), (side * 0.018, 0.050, 0.806)]
    part.sweep(pubis, [(0.013, 0.013), (0.011, 0.011), (0.011, 0.010),
                       (0.011, 0.010)], sides=8)
    # ischium, down and back
    ischium = [(side * 0.078, -0.012, 0.868), (side * 0.070, -0.030, 0.820),
               (side * 0.056, -0.042, 0.790), (side * 0.042, -0.048, 0.782)]
    part.sweep(ischium, [(0.016, 0.016), (0.014, 0.014), (0.014, 0.014),
                         (0.013, 0.013)], sides=8)
    # ramus joining ischium up to the pubis
    part.sweep([(side * 0.044, -0.046, 0.784), (side * 0.034, -0.020, 0.792),
                (side * 0.024, 0.014, 0.800), (side * 0.019, 0.042, 0.804)],
               [(0.012, 0.012), (0.011, 0.011), (0.010, 0.010),
                (0.010, 0.010)], sides=8)
    # iliopubic ramus to the pubic body
    part.sweep([(side * 0.080, 0.006, 0.858), (side * 0.062, 0.028, 0.838),
                (side * 0.036, 0.040, 0.822)],
               [(0.014, 0.012), (0.012, 0.011), (0.011, 0.010)], sides=8)
    # join the blade down to the acetabulum
    part.sweep([(side * 0.070, -0.010, 0.940), (side * 0.076, -0.004, 0.906),
                (side * 0.078, 0.000, 0.888)],
               [(0.020, 0.014), (0.020, 0.016), (0.018, 0.016)], sides=8)
    return [part.done()]


# --------------------------------------------------------------------------
# lower limb
# --------------------------------------------------------------------------

FEMUR_PATH = [
    (0.078, 0.000, 0.876),
    (0.080, -0.004, 0.860),
    (0.082, -0.006, 0.826),
    (0.086, -0.010, 0.760),
    (0.089, -0.010, 0.690),
    (0.090, -0.008, 0.610),
    (0.089, -0.004, 0.545),
    (0.087, 0.000, 0.510),
    (0.086, 0.004, 0.492),
]
FEMUR_RADS = [(0.024, 0.022), (0.017, 0.017), (0.016, 0.016),
              (0.015, 0.016), (0.014, 0.016), (0.014, 0.016),
              (0.016, 0.018), (0.020, 0.022), (0.024, 0.026)]


def femur(coll, bone, side, suf):
    part = Part("Femur" + suf, coll, bone)
    # head, neck, greater trochanter
    part.ellipsoid((side * 0.088, 0.000, 0.884), (0.022, 0.022, 0.022), 14, 10)
    part.sweep([(side * 0.088, 0.000, 0.880), (side * 0.082, -0.004, 0.868),
                (side * 0.078, -0.004, 0.856)],
               [(0.017, 0.017), (0.016, 0.015), (0.018, 0.016)], sides=10)
    part.sweep(mirror(FEMUR_PATH, side), FEMUR_RADS, sides=12)
    part.ellipsoid((side * 0.096, -0.014, 0.856), (0.017, 0.016, 0.021), 12, 9)
    part.ellipsoid((side * 0.078, -0.012, 0.836), (0.010, 0.010, 0.014), 10, 7)
    # linea aspera, a subtle ridge down the back
    part.sweep([(side * 0.088, -0.026, 0.760), (side * 0.090, -0.026, 0.660),
                (side * 0.088, -0.024, 0.570)],
               [(0.006, 0.004), (0.006, 0.004), (0.006, 0.004)], sides=6)
    # condyles
    part.ellipsoid((side * 0.074, 0.004, 0.484), (0.020, 0.030, 0.020), 14, 10)
    part.ellipsoid((side * 0.100, 0.004, 0.484), (0.019, 0.028, 0.019), 14, 10)
    return [part.done()]


def patella(coll, bone, side, suf):
    part = Part("Patella" + suf, coll, bone)
    mtx = frame((side * 0.088, 0.036, 0.500), (1.0, 0.0, 0.0), (0.0, 0.25, 0.97))
    outline = [(0.000, 0.026), (0.018, 0.018), (0.022, 0.000),
               (0.014, -0.020), (0.000, -0.026), (-0.014, -0.020),
               (-0.022, 0.000), (-0.018, 0.018)]
    part.plate(outline, 0.016, mtx)
    return [part.done()]


def tibia(coll, bone, side, suf):
    part = Part("Tibia" + suf, coll, bone)
    pts = [
        (side * 0.086, 0.012, 0.462),
        (side * 0.086, 0.004, 0.436),
        (side * 0.086, -0.002, 0.390),
        (side * 0.084, -0.008, 0.320),
        (side * 0.082, -0.010, 0.250),
        (side * 0.080, -0.010, 0.180),
        (side * 0.079, -0.006, 0.110),
        (side * 0.078, -0.002, 0.072),
        (side * 0.078, 0.000, 0.056),
    ]
    rads = [(0.032, 0.026), (0.026, 0.022), (0.020, 0.019), (0.017, 0.016),
            (0.015, 0.015), (0.013, 0.013), (0.012, 0.013), (0.014, 0.015),
            (0.017, 0.018)]
    part.sweep(pts, rads, sides=12)
    # tibial plateau edges, tibial tuberosity, medial malleolus
    part.ellipsoid((side * 0.070, 0.010, 0.462), (0.014, 0.024, 0.012), 12, 8)
    part.ellipsoid((side * 0.086, 0.026, 0.420), (0.010, 0.010, 0.016), 10, 7)
    part.ellipsoid((side * 0.068, 0.000, 0.058), (0.012, 0.016, 0.014), 12, 8)
    return [part.done()]


def fibula(coll, bone, side, suf):
    part = Part("Fibula" + suf, coll, bone)
    pts = [
        (side * 0.106, -0.004, 0.440),
        (side * 0.108, -0.006, 0.410),
        (side * 0.109, -0.008, 0.340),
        (side * 0.108, -0.008, 0.270),
        (side * 0.106, -0.006, 0.190),
        (side * 0.102, -0.002, 0.110),
        (side * 0.100, 0.000, 0.060),
    ]
    rads = [(0.009, 0.009), (0.007, 0.007), (0.006, 0.006), (0.006, 0.006),
            (0.007, 0.007), (0.009, 0.009), (0.012, 0.012)]
    part.sweep(pts, rads, sides=10)
    part.ellipsoid((side * 0.100, -0.006, 0.048), (0.012, 0.014, 0.016), 12, 8)
    return [part.done()]


TARSALS = [
    ("Talus", 0.000, 0.008, 0.038, (0.019, 0.025, 0.017)),
    ("Calcaneus", 0.000, -0.026, 0.016, (0.020, 0.032, 0.018)),
    ("Navicular", -0.012, 0.028, 0.022, (0.013, 0.011, 0.010)),
    ("Cuboid", 0.012, 0.020, 0.014, (0.014, 0.014, 0.011)),
    ("CuneiformMedial", -0.022, 0.054, 0.016, (0.009, 0.013, 0.009)),
    ("CuneiformIntermediate", -0.006, 0.056, 0.018, (0.009, 0.013, 0.009)),
    ("CuneiformLateral", 0.010, 0.052, 0.015, (0.009, 0.013, 0.009)),
]

# ray, x offset, metatarsal head y, metatarsal length, phalanx lengths
TOES = [
    ("1", -0.026, 0.096, 0.052, (0.026, 0.020)),
    ("2", -0.010, 0.090, 0.062, (0.024, 0.014, 0.011)),
    ("3", 0.002, 0.086, 0.056, (0.022, 0.013, 0.010)),
    ("4", 0.013, 0.080, 0.050, (0.020, 0.012, 0.009)),
    ("5", 0.024, 0.070, 0.044, (0.018, 0.011, 0.008)),
]


def foot(coll, bone, side, suf):
    objs = []
    ankle = Vector((side * 0.078, 0.000, 0.050))
    for name, dx, dy, dz, radii in TARSALS:
        part = Part(name + suf, coll, bone)
        part.ellipsoid((ankle.x + side * dx, ankle.y + dy, ankle.z + dz),
                       radii, 12, 9)
        objs.append(part.done())

    # calcaneal tuberosity at the heel
    part = Part("CalcanealTuberosity" + suf, coll, bone)
    part.ellipsoid((ankle.x, -0.062, 0.024), (0.017, 0.020, 0.018), 12, 9)
    objs.append(part.done())

    for ray, dx, head_y, mt_len, phalanges in TOES:
        part = Part("Metatarsal%s%s" % (ray, suf), coll, bone)
        base = (ankle.x + side * dx, 0.048, 0.026)
        head = (ankle.x + side * dx * 1.05, head_y, 0.020)
        mid = ((base[0] + head[0]) * 0.5, 0.030, 0.028)
        r = 0.0075 if ray != "1" else 0.0095
        part.sweep([base, mid, head], [(r, r), (r * 0.8, r * 0.8),
                                       (r * 1.1, r * 1.1)], sides=8)
        part.ellipsoid(head, (r * 1.15, r * 1.15, r), 10, 7)
        objs.append(part.done())

        y = head_y
        for pidx, plen in enumerate(phalanges, start=1):
            part = Part("ToePhalanx%s%d%s" % (ray, pidx, suf), coll, bone)
            y2 = y + plen
            r = (0.0062 if ray != "1" else 0.0090) - 0.0008 * pidx
            part.sweep([(head[0], y, 0.018),
                        (head[0], (y + y2) * 0.5, 0.017),
                        (head[0], y2, 0.016)],
                       [(r * 0.9, r * 0.9), (r * 0.82, r * 0.82), (r, r)],
                       sides=8)
            part.ellipsoid((head[0], y2, 0.016), (r, r, r * 0.9), 8, 6)
            objs.append(part.done())
            y = y2
    return objs


def build(coll, bone):
    objs = []
    for side, suf in ((R, ".R"), (L, ".L")):
        objs += shoulder_girdle(coll, bone, side, suf)
        objs += humerus(coll, bone, side, suf)
        objs += radius_bone(coll, bone, side, suf)
        objs += ulna(coll, bone, side, suf)
        objs += hand(coll, bone, side, suf)
        objs += os_coxae(coll, bone, side, suf)
        objs += femur(coll, bone, side, suf)
        objs += patella(coll, bone, side, suf)
        objs += tibia(coll, bone, side, suf)
        objs += fibula(coll, bone, side, suf)
        objs += foot(coll, bone, side, suf)
    return objs
