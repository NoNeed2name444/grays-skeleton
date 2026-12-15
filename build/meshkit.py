"""Small pure-Python mesh toolkit used by the Gray's Skeleton build.

Every generator returns (verts, faces) so a bone can be assembled from
several closed shells (shaft, epiphyses, processes) into one named object.
All coordinates are metres in the model frame: Z up, +Y anterior,
+X the subject's right.
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix

TAU = math.pi * 2.0


# ----------------------------------------------------------------------------
# scene helpers
# ----------------------------------------------------------------------------

def clean_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_collection(name, parent=None):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(coll)
    return coll


def make_material(name, colour, roughness=0.45, metallic=0.0, specular=0.35):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
            bsdf.inputs["Roughness"].default_value = roughness
            bsdf.inputs["Metallic"].default_value = metallic
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = specular
    return mat


# ----------------------------------------------------------------------------
# transforms
# ----------------------------------------------------------------------------

def rot_x(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return Matrix(((1, 0, 0), (0, c, -s), (0, s, c)))


def rot_y(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return Matrix(((c, 0, s), (0, 1, 0), (-s, 0, c)))


def rot_z(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return Matrix(((c, -s, 0), (s, c, 0), (0, 0, 1)))


def _as_matrix(rot):
    if rot is None:
        return None
    if isinstance(rot, Matrix):
        return rot.to_3x3()
    return (rot_x(rot[0]) @ rot_y(rot[1]) @ rot_z(rot[2]))


def apply_rot(p, rot, pivot=(0, 0, 0)):
    R = _as_matrix(rot)
    if R is None:
        return p
    q = Vector(p) - Vector(pivot)
    return Vector(pivot) + R @ q


def mirror_x(verts):
    return [(-v[0], v[1], v[2]) for v in verts]


# ----------------------------------------------------------------------------
# primitives
# ----------------------------------------------------------------------------

def superellipsoid(center, radii, e=1.0, rot=None, segs=24, rings=14):
    """Closed superellipsoid; e=1 is an ellipsoid, e~0.45 a rounded box."""
    cx, cy, cz = center
    rx, ry, rz = radii
    R = _as_matrix(rot)
    verts = []
    # rings from south to north, poles excluded (kept as single vertices)
    for j in range(1, rings):
        v = -math.pi / 2 + math.pi * j / rings
        cv, sv = math.cos(v), math.sin(v)
        rad = abs(cv) ** e
        if cv < 0:
            rad = rad  # radial extent is symmetric
        z = rz * (1 if sv >= 0 else -1) * abs(sv) ** e
        for i in range(segs):
            u = TAU * i / segs
            cu, su = math.cos(u), math.sin(u)
            x = rx * rad * (1 if cu >= 0 else -1) * abs(cu) ** e
            y = ry * rad * (1 if su >= 0 else -1) * abs(su) ** e
            p = Vector((x, y, z))
            if R is not None:
                p = R @ p
            verts.append((cx + p.x, cy + p.y, cz + p.z))
    south = len(verts)
    p = Vector((0, 0, -rz))
    if R is not None:
        p = R @ p
    verts.append((cx + p.x, cy + p.y, cz + p.z))
    north = len(verts)
    p = Vector((0, 0, rz))
    if R is not None:
        p = R @ p
    verts.append((cx + p.x, cy + p.y, cz + p.z))

    faces = []
    nr = rings - 1
    for i in range(segs):
        i2 = (i + 1) % segs
        faces.append((south, i2, i))
        faces.append((north, (nr - 1) * segs + i, (nr - 1) * segs + i2))
    for j in range(nr - 1):
        a0 = j * segs
        b0 = (j + 1) * segs
        for i in range(segs):
            i2 = (i + 1) % segs
            faces.append((a0 + i, a0 + i2, b0 + i2, b0 + i))
    return verts, faces


def ellipsoid(center, radii, rot=None, segs=20, rings=12):
    return superellipsoid(center, radii, e=1.0, rot=rot, segs=segs, rings=rings)


def ring_points(center, rx, ry, n=16, U=(1, 0, 0), V=(0, 1, 0), e=1.0, phase=0.0):
    c = Vector(center)
    u = Vector(U)
    v = Vector(V)
    out = []
    for k in range(n):
        a = TAU * k / n + phase
        ca, sa = math.cos(a), math.sin(a)
        if e != 1.0:
            ca = (1 if ca >= 0 else -1) * abs(ca) ** e
            sa = (1 if sa >= 0 else -1) * abs(sa) ** e
        out.append(c + rx * ca * u + ry * sa * v)
    return out


def loft_rings(rings, cap_start=True, cap_end=True):
    """Connect equal-length rings into a closed shell."""
    n = len(rings[0])
    verts = []
    for r in rings:
        for p in r:
            verts.append((p[0], p[1], p[2]))
    faces = []
    nr = len(rings)
    for j in range(nr - 1):
        a0 = j * n
        b0 = (j + 1) * n
        for i in range(n):
            i2 = (i + 1) % n
            faces.append((a0 + i, a0 + i2, b0 + i2, b0 + i))
    if cap_start:
        c = sum((Vector(p) for p in rings[0]), Vector()) / n
        ci = len(verts)
        verts.append((c.x, c.y, c.z))
        for i in range(n):
            faces.append((ci, (i + 1) % n, i))
    if cap_end:
        c = sum((Vector(p) for p in rings[-1]), Vector()) / n
        ci = len(verts)
        verts.append((c.x, c.y, c.z))
        base = (nr - 1) * n
        for i in range(n):
            faces.append((ci, base + i, base + (i + 1) % n))
    return verts, faces


def vertical_loft(centerline, rx_list, ry_list, n=16, e=1.0, phase=0.0):
    """Loft rings in horizontal (XY) planes along a mostly vertical path."""
    rings = []
    for i, (x, y, z) in enumerate(centerline):
        rings.append(ring_points((x, y, z), rx_list[i], ry_list[i], n=n, e=e, phase=phase))
    return loft_rings(rings)


def catmull_rom(points, per_seg=6, closed=False):
    """Smooth interpolating curve through control points."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return pts
    if closed:
        ext = [pts[-1]] + pts + [pts[0], pts[1]]
        segs = len(pts)
    else:
        ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
        segs = len(pts) - 1
    out = []
    for s in range(segs):
        p0, p1, p2, p3 = ext[s], ext[s + 1], ext[s + 2], ext[s + 3]
        for k in range(per_seg):
            t = k / per_seg
            t2 = t * t
            t3 = t2 * t
            q = 0.5 * ((2 * p1) + (-p0 + p2) * t +
                       (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                       (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            out.append(q)
    if not closed:
        out.append(pts[-1])
    return out


def _lerp_list(vals, count):
    if len(vals) == count:
        return list(vals)
    out = []
    m = len(vals) - 1
    for i in range(count):
        t = i / (count - 1) * m
        k = min(int(t), m - 1)
        f = t - k
        out.append(vals[k] * (1 - f) + vals[k + 1] * f)
    return out


def _resample_list(vals, f):
    """Interpolate a list of scalars at fractions f in [0,1]."""
    if len(vals) == 1:
        return [vals[0]] * len(f)
    m = len(vals) - 1
    out = []
    for t in f:
        t = min(max(t, 0.0), 1.0) * m
        k = min(int(t), m - 1)
        a = t - k
        out.append(vals[k] * (1 - a) + vals[k + 1] * a)
    return out


def sweep(path, rw, rt, up_hint=(0, 0, 1), n=12, e=1.0, per_seg=None, cap=True):
    """Elliptical sweep along a 3D path. rw is the radius along the horizontal
    side axis and rt the radius along the up axis (see module notes)."""
    if per_seg:
        path = catmull_rom(path, per_seg=per_seg)
    pts = [Vector(p) for p in path]
    m = len(pts)
    up_hint = Vector(up_hint).normalized()
    f = [i / (m - 1) for i in range(m)]
    rws = _resample_list([float(x) for x in rw], f)
    rts = _resample_list([float(x) for x in rt], f)
    tangents = []
    for i in range(m):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == m - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        if t.length < 1e-9:
            t = Vector((0, 0, 1))
        tangents.append(t.normalized())
    rings = []
    for i, p in enumerate(pts):
        t = tangents[i]
        side = t.cross(up_hint)
        if side.length < 1e-5:
            ref = Vector((1, 0, 0))
            if abs(t.x) > 0.9:
                ref = Vector((0, 1, 0))
            side = t.cross(ref)
        side.normalize()
        up = side.cross(t).normalized()
        rings.append(ring_points(p, rws[i], rts[i], n=n, U=side, V=up, e=e))
    return loft_rings(rings, cap_start=cap, cap_end=cap)


def sweep_linear(path, rw_list, rt_list, up_hint=(0, 0, 1), n=12, e=1.0, cap=True):
    """Sweep without resampling where radii are given per control point."""
    return sweep(path, rw_list, rt_list, up_hint=up_hint, n=n, e=e, per_seg=None, cap=cap)


# ----------------------------------------------------------------------------
# plates and curved sheets
# ----------------------------------------------------------------------------

def _inset_polygon(poly, factor):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    return [(cx + (p[0] - cx) * factor, cy + (p[1] - cy) * factor) for p in poly]


def thick_plate(outline, place, thickness, inset=0.86, bevel=True):
    """Beveled thick plate from a 2D polygon.

    outline: [(u,v), ...] counter-clockwise or clockwise, simple polygon.
    place:   function (u, v, w) -> (x, y, z); w is the thickness axis (-t..+t).
    """
    poly = list(outline)
    tri = triangulate_polygon(poly)
    verts = []
    faces = []
    n = len(poly)
    half = thickness * 0.5
    if bevel:
        inner = _inset_polygon(poly, inset)
        # outer outline at w=0, inset rings at +half and -half
        for u, v in poly:
            verts.append(place(u, v, 0.0))
        for u, v in inner:
            verts.append(place(u, v, half))
        for u, v in inner:
            verts.append(place(u, v, -half))
        top_off = n
        bot_off = 2 * n
        for a, b, c in tri:
            faces.append((top_off + a, top_off + b, top_off + c))
            faces.append((bot_off + c, bot_off + b, bot_off + a))
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, top_off + j, top_off + i))
            faces.append((j, i, bot_off + i, bot_off + j))
    else:
        for u, v in poly:
            verts.append(place(u, v, half))
        for u, v in poly:
            verts.append(place(u, v, -half))
        bot_off = n
        for a, b, c in tri:
            faces.append((a, b, c))
            faces.append((bot_off + c, bot_off + b, bot_off + a))
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, bot_off + j, bot_off + i))
    return verts, faces


def triangulate_polygon(poly):
    """Ear clipping for a simple 2D polygon; returns index triples."""
    n = len(poly)
    if n < 3:
        return []

    def area2(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def point_in_tri(p, a, b, c):
        d1 = area2(a, b, p)
        d2 = area2(b, c, p)
        d3 = area2(c, a, p)
        neg = (d1 < -1e-12) or (d2 < -1e-12) or (d3 < -1e-12)
        pos = (d1 > 1e-12) or (d2 > 1e-12) or (d3 > 1e-12)
        return not (neg and pos)

    idx = list(range(n))
    # ensure CCW orientation
    total = 0.0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    if total < 0:
        idx.reverse()
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 5000:
        guard += 1
        found = False
        m = len(idx)
        for k in range(m):
            i0, i1, i2 = idx[(k - 1) % m], idx[k], idx[(k + 1) % m]
            a, b, c = poly[i0], poly[i1], poly[i2]
            if area2(a, b, c) <= 1e-12:
                continue
            contains = False
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                if point_in_tri(poly[j], a, b, c):
                    contains = True
                    break
            if contains:
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            found = True
            break
        if not found:
            # fall back to a fan around the centroid
            tris = []
            for k in range(1, len(idx) - 1):
                tris.append((idx[0], idx[k], idx[k + 1]))
            break
    if len(idx) == 3:
        tris.append((idx[0], idx[1], idx[2]))
    return tris


def sheet_shell(grid, thickness):
    """Thick shell from a [rows][cols] grid of 3D points. Offsets along the
    local surface normal; closes all four borders."""
    R = len(grid)
    C = len(grid[0])
    g = [[Vector(p) for p in row] for row in grid]

    def normal_at(r, c):
        r0 = max(0, r - 1)
        r1 = min(R - 1, r + 1)
        c0 = max(0, c - 1)
        c1 = min(C - 1, c + 1)
        du = g[r][c1] - g[r][c0]
        dv = g[r1][c] - g[r0][c]
        n = du.cross(dv)
        if n.length < 1e-10:
            return Vector((0, 1, 0))
        return n.normalized()

    side = 0.5 * thickness
    top = []
    bot = []
    for r in range(R):
        for c in range(C):
            n = normal_at(r, c)
            top.append(g[r][c] + n * side)
            bot.append(g[r][c] - n * side)
    verts = [tuple(p) for p in top] + [tuple(p) for p in bot]
    off = R * C
    faces = []

    def tid(r, c):
        return r * C + c

    def bid(r, c):
        return off + r * C + c

    for r in range(R - 1):
        for c in range(C - 1):
            faces.append((tid(r, c), tid(r, c + 1), tid(r + 1, c + 1), tid(r + 1, c)))
            faces.append((bid(r, c), bid(r + 1, c), bid(r + 1, c + 1), bid(r, c + 1)))
    # four walls
    for c in range(C - 1):
        faces.append((tid(0, c), tid(0, c + 1), bid(0, c + 1), bid(0, c)))
        faces.append((tid(R - 1, c), bid(R - 1, c), bid(R - 1, c + 1), tid(R - 1, c + 1)))
    for r in range(R - 1):
        faces.append((tid(r, 0), bid(r, 0), bid(r + 1, 0), tid(r + 1, 0)))
        faces.append((tid(r, C - 1), tid(r + 1, C - 1), bid(r + 1, C - 1), bid(r, C - 1)))
    return verts, faces


def tube_ring(center, axis, major_r, minor_r, segs=16, sides=8):
    """Torus-like ring around axis (used for the external acoustic meatus)."""
    c = Vector(center)
    a = Vector(axis).normalized()
    ref = Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))
    u = a.cross(ref).normalized()
    v = a.cross(u).normalized()
    rings = []
    for i in range(segs):
        ang = TAU * i / segs
        p = c + major_r * (math.cos(ang) * u + math.sin(ang) * v)
        radial = (p - c).normalized()
        ring = []
        for k in range(sides):
            b = TAU * k / sides
            q = p + minor_r * (math.cos(b) * radial + math.sin(b) * a)
            ring.append(q)
        rings.append(ring)
    # closed loop: connect last ring back to first
    n = sides
    verts = []
    for r in rings:
        for p in r:
            verts.append((p.x, p.y, p.z))
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        for k in range(sides):
            k2 = (k + 1) % sides
            faces.append((i * n + k, i * n + k2, j * n + k2, j * n + k))
    return verts, faces


# ----------------------------------------------------------------------------
# builder
# ----------------------------------------------------------------------------

class Builder:
    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []

    def add(self, prim, rot=None, pivot=(0, 0, 0), translate=(0, 0, 0), scale=None):
        verts, faces = prim
        off = len(self.verts)
        tx, ty, tz = translate
        for v in verts:
            p = Vector(v)
            if scale is not None:
                p = Vector((p.x * scale[0], p.y * scale[1], p.z * scale[2]))
            if rot is not None:
                p = apply_rot(p, rot, pivot)
            self.verts.append((p.x + tx, p.y + ty, p.z + tz))
        self.faces.extend(tuple(off + i for i in f) for f in faces)
        return self

    def add_mesh(self, verts, faces):
        off = len(self.verts)
        self.verts.extend(tuple(v) for v in verts)
        self.faces.extend(tuple(off + i for i in f) for f in faces)
        return self

    def make_object(self, coll, mat=None, smooth=True):
        if not self.verts or not self.faces:
            raise RuntimeError("empty builder: " + self.name)
        mesh = bpy.data.meshes.new(self.name + "_mesh")
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        coll.objects.link(obj)
        if mat is not None:
            mesh.materials.append(mat)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        for p in mesh.polygons:
            p.use_smooth = smooth
        return obj
