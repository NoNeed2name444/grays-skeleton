"""Shared measurements for the Gray's Skeleton build.

Everything is metres, in the model frame:
    Z up, +Y anterior, +X the subject's right, origin on the ground
    between the feet. The subject is a 1.70 m adult in the anatomical
    position (palms forward, feet slightly apart and turned out 7 degrees).

The numbers below are the single source of truth for the master file,
the blockout and the final forms. Plate references are Gray's Anatomy
(1918) figures named in reference/plates/.
"""

HEIGHT = 1.700
SUBJECT = "SK_GraysSkeleton_Rig"

# Overall landmarks (measured against Gray's plates; see asset-brief.md)
VERTEX_Z = 1.700
CHIN_Z = 1.482
SKULL_BASE_Z = 1.540
C1_Z = 1.532

# Skull (Gray 190 anterior, Gray 188 lateral, Gray 194 sagittal)
CRANIUM_CENTER = (0.0, -0.006, 1.608)
CRANIUM_RADII = (0.075, 0.099, 0.092)       # x half-width, y half-depth, z half-height
CRANIUM_THICKNESS = 0.0050
ORBIT_CENTER_Z = 1.630
ORBIT_X = 0.032
ORBIT_Y = 0.062
ORBIT_RX = 0.0180
ORBIT_RZ = 0.0155
NASION_Z = 1.618
NASAL_FLOOR_Z = 1.560
PALATE_Z = 1.555
OCCLUSAL_Z = 1.532
MANDIBLE_BOTTOM_Z = 1.482
MANDIBLE_BODY_Z = 1.500
CONDYLE_Z = 1.598
HYOID_Z = 1.476

# Spine: body centres from Gray 111 (lateral column), Gray 84, Gray 93, Gray 95, Gray 96
# (label, z, y, rx, ry, rz, kind)
SPINE = [
    ("C1", 1.532, -0.010, 0.016, 0.014, 0.0070, "atlas"),
    ("C2", 1.512, -0.001, 0.018, 0.015, 0.0090, "axis"),
    ("C3", 1.493, 0.006, 0.015, 0.013, 0.0070, "cervical"),
    ("C4", 1.474, 0.010, 0.016, 0.013, 0.0070, "cervical"),
    ("C5", 1.455, 0.011, 0.016, 0.014, 0.0070, "cervical"),
    ("C6", 1.437, 0.007, 0.017, 0.014, 0.0072, "cervical"),
    ("C7", 1.419, 0.000, 0.019, 0.015, 0.0075, "cervical"),
    ("T1", 1.397, -0.009, 0.019, 0.017, 0.0080, "thoracic"),
    ("T2", 1.374, -0.016, 0.019, 0.018, 0.0082, "thoracic"),
    ("T3", 1.351, -0.023, 0.019, 0.018, 0.0082, "thoracic"),
    ("T4", 1.328, -0.028, 0.020, 0.019, 0.0082, "thoracic"),
    ("T5", 1.305, -0.031, 0.020, 0.019, 0.0084, "thoracic"),
    ("T6", 1.282, -0.031, 0.021, 0.020, 0.0085, "thoracic"),
    ("T7", 1.259, -0.029, 0.021, 0.020, 0.0087, "thoracic"),
    ("T8", 1.236, -0.025, 0.022, 0.021, 0.0090, "thoracic"),
    ("T9", 1.213, -0.019, 0.023, 0.022, 0.0092, "thoracic"),
    ("T10", 1.190, -0.015, 0.024, 0.023, 0.0095, "thoracic"),
    ("T11", 1.167, -0.010, 0.025, 0.024, 0.0098, "thoracic"),
    ("T12", 1.144, -0.005, 0.026, 0.024, 0.0100, "thoracic"),
    ("L1", 1.113, 0.002, 0.026, 0.019, 0.0115, "lumbar"),
    ("L2", 1.081, 0.009, 0.027, 0.020, 0.0118, "lumbar"),
    ("L3", 1.049, 0.014, 0.028, 0.020, 0.0120, "lumbar"),
    ("L4", 1.017, 0.016, 0.029, 0.021, 0.0122, "lumbar"),
    ("L5", 0.985, 0.015, 0.030, 0.021, 0.0130, "lumbar"),
]
SPINE_BY_NAME = {row[0]: row for row in SPINE}

# Sacrum + coccyx (Gray 96, Gray 95, Gray 241)
SACRUM_TOP = 0.958
SACRUM_APEX = 0.868
SACRUM_PROMONTORY_Y = 0.008
SACRUM_BACK_Y = -0.060
COCCYX_TOP = 0.862
COCCYX_TIP = 0.826

# Pelvis (Gray 235 external hip bone, Gray 241 articulated pelvis)
ILIUM_CREST_Z = 1.036
ASIS_Z = 0.995
ACETABULUM_CENTER = (0.092, 0.002, 0.900)
HIP_JOINT = (0.092, 0.002, 0.900)
PUBIS_Z = 0.900
ISCHIAL_TUBER_Z = 0.798

# Thorax (Gray 112 anterior, Gray 113 posterior, Gray 114 lateral, Gray 115 sternum, Gray 360 ribs)
STERNUM_Z = {"top": 1.392, "angle": 1.337, "body_bottom": 1.200, "xiphoid": 1.158}
STERNUM_Y = 0.083

# (n, Xmax half-width, x_cc, y_cc, z_cc, kind)
RIBS = [
    (1, 0.074, 0.026, 0.072, 1.386, "true"),
    (2, 0.092, 0.040, 0.080, 1.336, "true"),
    (3, 0.106, 0.052, 0.082, 1.305, "true"),
    (4, 0.117, 0.060, 0.080, 1.280, "true"),
    (5, 0.124, 0.068, 0.078, 1.252, "true"),
    (6, 0.129, 0.075, 0.076, 1.225, "true"),
    (7, 0.132, 0.080, 0.074, 1.198, "true"),
    (8, 0.132, 0.092, 0.070, 1.165, "false"),
    (9, 0.128, 0.096, 0.068, 1.135, "false"),
    (10, 0.122, 0.096, 0.064, 1.106, "false"),
    (11, 0.110, 0.106, 0.045, 1.112, "floating"),
    (12, 0.096, 0.088, 0.016, 1.082, "floating"),
]

# Costal cartilage sternal ends: (n, x, y, z) on the sternum margin
CARTILAGE_STERNAL = {
    1: (0.017, 0.080, 1.384),
    2: (0.020, 0.087, 1.336),
    3: (0.022, 0.088, 1.305),
    4: (0.023, 0.088, 1.280),
    5: (0.023, 0.088, 1.252),
    6: (0.022, 0.088, 1.225),
    7: (0.020, 0.087, 1.198),
}
# 8-10 rise medially to the costal margin and join the cartilage above
CARTILAGE_MARGIN_JOIN = {
    8: (0.056, 0.084, 1.196),
    9: (0.064, 0.082, 1.180),
    10: (0.070, 0.080, 1.162),
}

# Shoulder girdle and upper limb (Gray 202, 203, 204, 207, 213, 220)
CLAVICLE_MEDIAL = (0.022, 0.078, 1.392)
CLAVICLE_LATERAL = (0.150, -0.008, 1.428)
SCAPULA_SUPERIOR_ANGLE = (0.070, -0.084, 1.426)
SCAPULA_INFERIOR_ANGLE = (0.082, -0.075, 1.135)
GLENOID_CENTER = (0.151, -0.024, 1.398)
SHOULDER_JOINT = (0.170, -0.005, 1.403)
ELBOW_JOINT_Z = 1.095
WRIST_Z = 0.835
HUMERUS_DISTAL_X = 0.181
RADIUS_HEAD = (0.196, 0.000, 1.082)
ULNA_OLECRANON = (0.160, -0.010, 1.098)
ULNA_HEAD = (0.173, -0.003, 0.838)
RADIUS_STYLOID = (0.210, -0.006, 0.826)

# Hand (right; mirror x for left). Wrist pivot, fingers hanging in anatomical position.
HAND_ORIGIN = (0.184, 0.000, 0.820)
CARPALS = [
    # name, centre, radii
    ("Scaphoid", (0.202, 0.004, 0.818), (0.0115, 0.0105, 0.0125)),
    ("Lunate", (0.185, 0.003, 0.816), (0.0105, 0.0105, 0.0115)),
    ("Triquetrum", (0.169, 0.000, 0.820), (0.0095, 0.0095, 0.0105)),
    ("Pisiform", (0.162, 0.008, 0.820), (0.0065, 0.0065, 0.0075)),
    ("Trapezium", (0.205, 0.006, 0.803), (0.0105, 0.0095, 0.0095)),
    ("Trapezoid", (0.191, 0.006, 0.801), (0.0085, 0.0085, 0.0085)),
    ("Capitate", (0.179, 0.005, 0.800), (0.0105, 0.0105, 0.0105)),
    ("Hamate", (0.166, 0.004, 0.803), (0.0095, 0.0105, 0.0105)),
]
METACARPALS = [
    # name, base, head, r_base, r_shaft, r_head
    ("Metacarpal1", (0.213, 0.006, 0.800), (0.244, 0.016, 0.770), 0.0090, 0.0078, 0.0095),
    ("Metacarpal2", (0.201, 0.005, 0.797), (0.212, 0.008, 0.738), 0.0080, 0.0064, 0.0085),
    ("Metacarpal3", (0.190, 0.005, 0.796), (0.193, 0.008, 0.733), 0.0080, 0.0064, 0.0085),
    ("Metacarpal4", (0.178, 0.004, 0.795), (0.174, 0.008, 0.738), 0.0072, 0.0058, 0.0076),
    ("Metacarpal5", (0.167, 0.004, 0.797), (0.157, 0.007, 0.746), 0.0068, 0.0054, 0.0070),
]
# Each finger: (digit, [(bone label, base, head, r_base, r_shaft, r_head, tip)])
PHALANGES = [
    ("Thumb", [
        ("Proximal", (0.245, 0.016, 0.768), (0.256, 0.019, 0.742), 0.0092, 0.0078, 0.0082, False),
        ("Distal", (0.256, 0.019, 0.742), (0.262, 0.020, 0.718), 0.0080, 0.0068, 0.0070, True),
    ]),
    ("Index", [
        ("Proximal", (0.212, 0.008, 0.738), (0.216, 0.010, 0.698), 0.0080, 0.0064, 0.0072, False),
        ("Middle", (0.216, 0.010, 0.698), (0.219, 0.012, 0.672), 0.0072, 0.0058, 0.0064, False),
        ("Distal", (0.219, 0.012, 0.672), (0.221, 0.014, 0.650), 0.0064, 0.0056, 0.0060, True),
    ]),
    ("Middle", [
        ("Proximal", (0.193, 0.008, 0.733), (0.194, 0.010, 0.691), 0.0082, 0.0065, 0.0074, False),
        ("Middle", (0.194, 0.010, 0.691), (0.195, 0.012, 0.664), 0.0074, 0.0058, 0.0065, False),
        ("Distal", (0.195, 0.012, 0.664), (0.196, 0.014, 0.641), 0.0065, 0.0056, 0.0060, True),
    ]),
    ("Ring", [
        ("Proximal", (0.174, 0.008, 0.738), (0.170, 0.010, 0.700), 0.0078, 0.0062, 0.0070, False),
        ("Middle", (0.170, 0.010, 0.700), (0.167, 0.012, 0.675), 0.0070, 0.0056, 0.0062, False),
        ("Distal", (0.167, 0.012, 0.675), (0.164, 0.014, 0.653), 0.0062, 0.0054, 0.0058, True),
    ]),
    ("Little", [
        ("Proximal", (0.157, 0.007, 0.746), (0.151, 0.009, 0.713), 0.0070, 0.0056, 0.0062, False),
        ("Middle", (0.151, 0.009, 0.713), (0.147, 0.011, 0.690), 0.0062, 0.0050, 0.0056, False),
        ("Distal", (0.147, 0.011, 0.690), (0.144, 0.013, 0.669), 0.0056, 0.0048, 0.0052, True),
    ]),
]

# Lower limb (Gray 235, 244, 258, 268)
KNEE_JOINT = (0.090, 0.000, 0.470)
TIBIA_PLATEAU_Z = 0.466
TIBIA_TUBEROSITY_Z = 0.415
ANKLE_Z = 0.075
FIBULA_HEAD = (0.110, -0.008, 0.448)
LATERAL_MALLEOLUS = (0.104, -0.004, 0.064)
MEDIAL_MALLEOLUS = (0.069, -0.004, 0.064)
FOOT_ORIGIN = (0.090, 0.000, 0.0)
FOOT_TOE_OUT_DEG = 7.0

# Foot bones in foot-local coordinates relative to FOOT_ORIGIN (right foot:
# -X medial / big toe, +X lateral, +Y anterior).
TALUS_CENTER = (0.000, 0.006, 0.050)
CALCANEUS_CENTER = (0.000, -0.020, 0.032)
NAVICULAR_CENTER = (-0.010, 0.044, 0.044)
CUBOID_CENTER = (0.018, 0.041, 0.038)
CUNEIFORMS = [
    ("CuneiformMedial", (-0.021, 0.064, 0.047), (0.011, 0.014, 0.016)),
    ("CuneiformIntermediate", (-0.004, 0.068, 0.048), (0.010, 0.013, 0.0155)),
    ("CuneiformLateral", (0.011, 0.064, 0.042), (0.010, 0.013, 0.0145)),
]
METATARSALS = [
    # name, base, head, r_base, r_shaft, r_head
    ("Metatarsal1", (-0.032, 0.075, 0.052), (-0.034, 0.132, 0.026), 0.0115, 0.0095, 0.0115),
    ("Metatarsal2", (-0.007, 0.076, 0.050), (-0.008, 0.137, 0.023), 0.0080, 0.0065, 0.0082),
    ("Metatarsal3", (0.008, 0.072, 0.045), (0.010, 0.133, 0.022), 0.0077, 0.0062, 0.0078),
    ("Metatarsal4", (0.022, 0.064, 0.040), (0.026, 0.124, 0.021), 0.0072, 0.0058, 0.0074),
    ("Metatarsal5", (0.035, 0.055, 0.036), (0.043, 0.113, 0.020), 0.0082, 0.0062, 0.0072),
]
TOE_PHALANGES = [
    ("Hallux", [
        ("Proximal", (-0.034, 0.134, 0.025), (-0.037, 0.160, 0.021), 0.0108, 0.0092, 0.0092, False),
        ("Distal", (-0.037, 0.160, 0.021), (-0.038, 0.181, 0.017), 0.0092, 0.0078, 0.0076, True),
    ]),
    ("Second", [
        ("Proximal", (-0.008, 0.139, 0.022), (-0.009, 0.158, 0.019), 0.0076, 0.0064, 0.0064, False),
        ("Middle", (-0.009, 0.158, 0.019), (-0.010, 0.171, 0.017), 0.0064, 0.0054, 0.0055, False),
        ("Distal", (-0.010, 0.171, 0.017), (-0.011, 0.183, 0.015), 0.0055, 0.0048, 0.0050, True),
    ]),
    ("Third", [
        ("Proximal", (0.010, 0.135, 0.021), (0.011, 0.152, 0.018), 0.0074, 0.0062, 0.0062, False),
        ("Middle", (0.011, 0.152, 0.018), (0.012, 0.165, 0.016), 0.0062, 0.0052, 0.0053, False),
        ("Distal", (0.012, 0.165, 0.016), (0.013, 0.176, 0.014), 0.0053, 0.0046, 0.0048, True),
    ]),
    ("Fourth", [
        ("Proximal", (0.026, 0.126, 0.020), (0.028, 0.143, 0.017), 0.0070, 0.0058, 0.0058, False),
        ("Middle", (0.028, 0.143, 0.017), (0.029, 0.155, 0.015), 0.0058, 0.0048, 0.0050, False),
        ("Distal", (0.029, 0.155, 0.015), (0.030, 0.165, 0.013), 0.0050, 0.0044, 0.0046, True),
    ]),
    ("Fifth", [
        ("Proximal", (0.042, 0.115, 0.019), (0.045, 0.131, 0.016), 0.0065, 0.0053, 0.0055, False),
        ("Middle", (0.045, 0.131, 0.016), (0.047, 0.143, 0.014), 0.0055, 0.0045, 0.0046, False),
        ("Distal", (0.047, 0.143, 0.014), (0.048, 0.153, 0.012), 0.0046, 0.0040, 0.0043, True),
    ]),
]

# Teeth: (label, x, y, z_occlusal, crown_height, root_height,
#         half-width, half-depth, kind)
# upper teeth point down from maxilla; lower teeth point up from mandible.
UPPER_TEETH = [
    ("CentralIncisor", 0.0045, 0.0935, 1.530, 0.0105, 0.013, 0.0042, 0.0026, "incisor"),
    ("LateralIncisor", 0.0122, 0.0913, 1.530, 0.0095, 0.012, 0.0034, 0.0024, "incisor"),
    ("Canine", 0.0188, 0.0873, 1.530, 0.0115, 0.015, 0.0040, 0.0036, "canine"),
    ("Premolar1", 0.0245, 0.0823, 1.530, 0.0095, 0.013, 0.0046, 0.0044, "premolar"),
    ("Premolar2", 0.0288, 0.0773, 1.530, 0.0095, 0.013, 0.0045, 0.0044, "premolar"),
    ("Molar1", 0.0328, 0.0703, 1.530, 0.0095, 0.013, 0.0058, 0.0055, "molar"),
    ("Molar2", 0.0356, 0.0625, 1.530, 0.0090, 0.012, 0.0054, 0.0052, "molar"),
    ("Molar3", 0.0368, 0.0547, 1.530, 0.0080, 0.011, 0.0048, 0.0048, "molar"),
]
LOWER_TEETH = [
    ("CentralIncisor", 0.0038, 0.0864, 1.530, 0.0100, 0.011, 0.0036, 0.0023, "incisor"),
    ("LateralIncisor", 0.0105, 0.0842, 1.530, 0.0092, 0.011, 0.0032, 0.0023, "incisor"),
    ("Canine", 0.0168, 0.0810, 1.530, 0.0108, 0.013, 0.0038, 0.0035, "canine"),
    ("Premolar1", 0.0225, 0.0762, 1.530, 0.0092, 0.012, 0.0044, 0.0042, "premolar"),
    ("Premolar2", 0.0268, 0.0714, 1.530, 0.0092, 0.012, 0.0043, 0.0042, "premolar"),
    ("Molar1", 0.0308, 0.0650, 1.530, 0.0094, 0.012, 0.0056, 0.0053, "molar"),
    ("Molar2", 0.0334, 0.0576, 1.530, 0.0090, 0.011, 0.0052, 0.0050, "molar"),
    ("Molar3", 0.0344, 0.0502, 1.530, 0.0080, 0.010, 0.0046, 0.0046, "molar"),
]

# Rendering colours (Principled base colour, linear)
COL_BONE = (0.700, 0.605, 0.455)
COL_CARTILAGE = (0.520, 0.620, 0.660)
COL_ENAMEL = (0.860, 0.840, 0.770)
COL_DISC = (0.500, 0.470, 0.420)
COL_CLAY = (0.590, 0.610, 0.630)
