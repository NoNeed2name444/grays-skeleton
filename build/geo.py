"""Geometry helpers for the Gray's Skeleton build.

Headless Blender only: nothing here uses bpy.ops, every solid is built through
bmesh. Units are metres. Z up, +Y anterior, +X the subject's right.
"""

import math

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

TAU = math.pi * 2.0


# --------------------------------------------------------------------------
# scene
# --------------------------------------------------------------------------

def clean_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for blocks in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras,
                   bpy.data.lights, bpy.data.images):
        for block in list(blocks):
            try:
                blocks.remove(block)
            except RuntimeError:
                pass


def collection(name, parent=None):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(coll)
    return coll


def material(name, colour, roughness=0.5, sheen=0.0):
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (colour[0], colour[1], colour[2], 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = sheen
    mat.diffuse_color = (colour[0], colour[1], colour[2], 1.0)
    return mat


# --------------------------------------------------------------------------
# object helpers
# --------------------------------------------------------------------------

def solidify(ob, thickness, offset=0.0):
    """Give a shell real thickness, applied immediately."""
    mod = ob.modifiers.new("Solidify", 'SOLIDIFY')
    mod.thickness = thickness
    mod.offset = offset
    mod.use_even_offset = True
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    new_mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(depsgraph))
    old = ob.data
    ob.modifiers.clear()
    ob.data = new_mesh
    if old.users == 0:
        bpy.data.meshes.remove(old)
    if not new_mesh.materials and old is not None:
        pass
    for poly in new_mesh.polygons:
        poly.use_smooth = True


class Part:
    """One bone: a bmesh that collects any number of solids, saved as one object."""

    def __init__(self, name, coll, mat):
        self.name = name
        self.bm = bmesh.new()
        self.coll = coll
        self.mat = mat

    def done(self, thickness=None):
        ob = finish(self.bm, self.name, self.coll, self.mat)
        self.bm = None
        # weld first: a shell built from independent quads must be continuous
        # before it is given thickness, or every quad becomes its own slab
        merge_near(ob, 1e-5)
        if thickness:
            solidify(ob, thickness)
            merge_near(ob, 1e-5)
        return ob

    # -- solids ------------------------------------------------------------
    def sweep(self, pts, rads, sides=12, cap_a=True, cap_b=True,
              up=(0.0, 0.0, 1.0)):
        add_sweep(self.bm, pts, rads, sides, cap_a, cap_b, up)
        return self

    def ellipsoid(self, center, radii, segs=16, rings=10, rot=None):
        add_ellipsoid(self.bm, center, radii, segs, rings, rot)
        return self

    def box(self, center, size, rot=None, taper=None):
        add_box(self.bm, center, size, rot, taper)
        return self

    def plate(self, outline, thickness, matrix):
        add_plate(self.bm, outline, thickness, matrix)
        return self

    def quads(self, quads):
        add_quads(self.bm, quads)
        return self

    def quad_grid(self, quads):
        add_quad_grid(self.bm, quads)
        return self


def merge_near(ob, distance):
    """Weld coincident verts and make normals consistent, without bpy.ops."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=distance)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def finish(bm, name, coll, mat, smooth=True):
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    if mat is not None:
        mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    coll.objects.link(ob)
    return ob


# --------------------------------------------------------------------------
# maths helpers
# --------------------------------------------------------------------------

def rr(n, rx, ry):
    return [(rx, ry)] * n


def lerp(a, b, t):
    return a + (b - a) * t


def frame(origin, xdir, ydir):
    """4x4 with local X along xdir, local Y along ydir, local Z along their normal."""
    x = Vector(xdir).normalized()
    y = Vector(ydir)
    y = (y - x * y.dot(x))
    if y.length < 1e-9:
        y = x.orthogonal()
    y.normalize()
    z = x.cross(y).normalized()
    return Matrix(((x.x, y.x, z.x, origin[0]),
                   (x.y, y.y, z.y, origin[1]),
                   (x.z, y.z, z.z, origin[2]),
                   (0.0, 0.0, 0.0, 1.0)))


def rot_x(deg):
    return Matrix.Rotation(math.radians(deg), 4, 'X')


def rot_y(deg):
    return Matrix.Rotation(math.radians(deg), 4, 'Y')


def rot_z(deg):
    return Matrix.Rotation(math.radians(deg), 4, 'Z')


def trans(x, y, z):
    return Matrix.Translation(Vector((x, y, z)))


# --------------------------------------------------------------------------
# primitives
# --------------------------------------------------------------------------

def add_sweep(bm, pts, rads, sides=12, cap_a=True, cap_b=True,
              up=(0.0, 0.0, 1.0)):
    """Sweep an ellipse along a path using parallel-transported frames."""
    P = [Vector(p) for p in pts]
    n = len(P)
    if n < 2:
        return
    if len(rads) != n:
        rads = [rads[0] if rads else (0.01, 0.01)] * n

    tangents = []
    for i in range(n):
        if i == 0:
            t = P[1] - P[0]
        elif i == n - 1:
            t = P[-1] - P[-2]
        else:
            t = P[i + 1] - P[i - 1]
        if t.length < 1e-9:
            t = Vector((0.0, 0.0, 1.0))
        tangents.append(t.normalized())

    upv = Vector(up)
    ref = upv if abs(tangents[0].dot(upv)) < 0.95 else Vector((0.0, 1.0, 0.0))
    if abs(tangents[0].dot(ref)) > 0.95:
        ref = Vector((1.0, 0.0, 0.0))
    normal = (ref - tangents[0] * ref.dot(tangents[0])).normalized()

    frames = []
    for i in range(n):
        if i > 0:
            a, b = tangents[i - 1], tangents[i]
            axis = a.cross(b)
            if axis.length > 1e-9:
                normal = Quaternion(axis.normalized(), a.angle(b)) @ normal
            normal = normal - tangents[i] * normal.dot(tangents[i])
            if normal.length < 1e-9:
                normal = tangents[i].orthogonal()
            normal.normalize()
        binormal = tangents[i].cross(normal).normalized()
        frames.append((normal.copy(), binormal))

    rings = []
    for i in range(n):
        u, v = frames[i]
        rx, ry = rads[i]
        ring = []
        for k in range(sides):
            a = TAU * k / sides
            ring.append(bm.verts.new(P[i] + u * (math.cos(a) * rx)
                                     + v * (math.sin(a) * ry)))
        rings.append(ring)

    for i in range(n - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            try:
                bm.faces.new((rings[i][k], rings[i][k2],
                              rings[i + 1][k2], rings[i + 1][k]))
            except ValueError:
                pass

    for do_cap, ring, tip in ((cap_a, rings[0], -tangents[0]),
                              (cap_b, rings[-1], tangents[-1])):
        if not do_cap:
            continue
        centre_co = sum((v.co for v in ring), Vector()) / len(ring)
        centre = bm.verts.new(centre_co)
        for k in range(sides):
            k2 = (k + 1) % sides
            try:
                if tip.dot(ring[k].co - centre_co) >= 0:
                    bm.faces.new((ring[k], ring[k2], centre))
                else:
                    bm.faces.new((ring[k2], ring[k], centre))
            except ValueError:
                pass


def add_ellipsoid(bm, center, radii, segs=16, rings=10, rot=None):
    try:
        res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings,
                                        radius=1.0)
    except TypeError:
        res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings,
                                        diameter=1.0)
    verts = res["verts"]
    mat = Matrix.Diagonal(Vector((radii[0], radii[1], radii[2], 1.0)))
    if rot is not None:
        mat = rot.to_4x4() @ mat
    mat = Matrix.Translation(Vector(center)) @ mat
    bmesh.ops.transform(bm, matrix=mat, verts=verts)
    return verts


def add_box(bm, center, size, rot=None, taper=None):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    if taper is not None:
        # shrink the -Z end, taper = (top_scale, bottom_scale) as (x, y) factors
        for v in verts:
            if v.co.z < 0:
                v.co.x *= taper[0]
                v.co.y *= taper[1]
    mat = Matrix.Diagonal(Vector((size[0], size[1], size[2], 1.0)))
    if rot is not None:
        mat = rot.to_4x4() @ mat
    mat = Matrix.Translation(Vector(center)) @ mat
    bmesh.ops.transform(bm, matrix=mat, verts=verts)
    return verts


def add_plate(bm, outline, thickness, matrix):
    """Extrude a convex 2D outline into a bevelled plate.

    outline points are (u, v) in the plate's local XY; thickness runs along
    local Z; matrix places it in the world.
    """
    half = thickness * 0.5
    inset = 0.88
    levels = ((half, 1.0), (0.0, 1.0), (-half, inset))
    rings = []
    for z, scale in levels:
        ring = []
        for u, v in outline:
            co = Vector((u * scale, v * scale, z))
            ring.append(bm.verts.new(matrix @ co))
        rings.append(ring)
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(len(a)):
            k2 = (k + 1) % len(a)
            try:
                bm.faces.new((a[k], a[k2], b[k2], b[k]))
            except ValueError:
                pass
    for ring, flip in ((rings[0], False), (rings[-1], True)):
        try:
            bm.faces.new(tuple(reversed(ring)) if flip else tuple(ring))
        except ValueError:
            pass


def add_quads(bm, quads):
    for quad in quads:
        verts = [bm.verts.new(Vector(p)) for p in quad]
        try:
            bm.faces.new(verts)
        except ValueError:
            pass


def add_quad_grid(bm, quads, tol=1e-5):
    """Add quads sharing their corner vertices, so a shell is one surface."""
    pool = {}

    def key(co):
        return (round(co[0] / tol), round(co[1] / tol), round(co[2] / tol))

    for quad in quads:
        verts = []
        for p in quad:
            k = key(p)
            v = pool.get(k)
            if v is None:
                v = bm.verts.new(Vector(p))
                pool[k] = v
            verts.append(v)
        if len(set(verts)) < 3:
            continue
        try:
            bm.faces.new(verts)
        except ValueError:
            pass


# --------------------------------------------------------------------------
# shell patches (cranial vault)
# --------------------------------------------------------------------------

def shell_quads(center, radii, res_u=64, res_v=36):
    """Yield ((dir), [4 world corners]) for every quad of an ellipsoid shell."""
    center = Vector(center)
    out = []
    for j in range(res_v):
        v0 = math.pi * j / res_v
        v1 = math.pi * (j + 1) / res_v
        for i in range(res_u):
            u0 = TAU * i / res_u
            u1 = TAU * (i + 1) / res_u
            corners = []
            for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
                d = Vector((math.sin(v) * math.cos(u),
                            math.sin(v) * math.sin(u),
                            math.cos(v)))
                corners.append((d, center + Vector((d.x * radii[0],
                                                    d.y * radii[1],
                                                    d.z * radii[2]))))
            mean = sum((c[0] for c in corners), Vector()) / 4.0
            if mean.length < 1e-9:
                continue
            out.append((mean.normalized(), [c[1] for c in corners]))
    return out


def assign_patches(quads, patch_dirs, gap_deg):
    """Give every quad to its nearest patch unless it sits on a suture."""
    gap = math.radians(gap_deg)
    result = {name: [] for name in patch_dirs}
    for direction, corners in quads:
        scored = []
        for name, centres in patch_dirs.items():
            best = min(math.acos(max(-1.0, min(1.0, direction.dot(Vector(c).normalized()))))
                       for c in centres)
            scored.append((best, name))
        scored.sort()
        if len(scored) > 1 and scored[1][0] - scored[0][0] < gap:
            continue
        result[scored[0][1]].append(corners)
    return result
