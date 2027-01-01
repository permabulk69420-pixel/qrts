"""Author the furniture in Blender. Inputs are metres in plan coordinates (X, height, Z)."""

import bpy, bmesh
from mathutils import Vector, Euler
from pathlib import Path
from math import sin, cos, pi, tau, copysign
import sys, random, math

output = Path(sys.argv[sys.argv.index("--") + 1]).absolute()
rng = random.Random(317)
root = bpy.data.collections["Furniture"]
art = Path(__file__).resolve().parents[1] / "art"
oak = "oak 795439"
lightwood = "oak ac8054"
dark = "oak 492e20"
trim = "oak 5d3a25"
black = "enamel 242322"
steel = "metal a49e8c"
brass = "metal b99155"
cream = "enamel dfcfab"
china = "china d7d6bd"
porcelain = "china eae2d0"
linen = "linen c6b89c"
brown = "tweed 866644"
rubber = "enamel 151517"
book_colors = [
    "oak 73533b",
    "enamel 884237",
    "linen 3e5b59",
    "linen b69358",
    "linen 593738",
    "linen 474033",
    "linen 3d424c",
]


def coord(x, y, z):
    return Vector((x, -z, y))


def space(key):
    global room
    room = bpy.data.collections.new(key)
    root.children.link(room)


def group(name):
    global collection
    collection = bpy.data.collections.new(name)
    room.children.link(collection)


def obstacle(x, z, w, d, height=1.0):
    obj = bpy.data.objects.new("Clearance", None)
    obj.empty_display_type = "CUBE"
    obj.empty_display_size = 1
    obj.location = coord(x, height / 2, z)
    obj.scale = (w / 2, d / 2, height / 2)
    obj.hide_viewport = True
    obj.hide_render = True
    obj["collider"] = True
    collection.objects.link(obj)


def finish(s):
    label = "Interior / " + s
    if label in bpy.data.materials:
        return bpy.data.materials[label]
    key, color = s.split()
    tint = tuple((v / 255) ** 2.2 for v in bytes.fromhex(color)) + (1.0,)
    mat = bpy.data.materials.new(label)
    mat["finish"] = key
    mat.diffuse_color = tint
    mat.use_nodes = True
    bs = mat.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = tint
    bs.inputs["Roughness"].default_value = dict(
        brass=0.29, metal=0.32, china=0.25, screen=0.19, oak=0.5
    ).get(key, 0.79)
    if key in ("brass", "metal"):
        bs.inputs["Metallic"].default_value = 0.64
    if key == "lamp":
        bs.inputs["Emission Color"].default_value = tint
        bs.inputs["Emission Strength"].default_value = 2.0
    else:
        src = key if key in ("tweed", "linen", "plaid", "oak", "prints", "iron") else "enamel"
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(art / (src + ".jpg")), check_existing=True)
        tex.location = (-900, 260)
        mix = mat.node_tree.nodes.new("ShaderNodeMixRGB")
        mix.location = (-460, 260)
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1
        mix.inputs[2].default_value = tuple(v * (1.0 if key == "prints" else 2.15) for v in tint[:3]) + (
            1.0,
        )
        mat.node_tree.links.new(tex.outputs["Color"], mix.inputs[1])
        mat.node_tree.links.new(mix.outputs[0], bs.inputs["Base Color"])
    return mat


def mesh(name, center, verts, faces, mat, bevel=0, smooth=False, uv=None, rot=(0, 0, 0), closed=False):
    m = bpy.data.meshes.new(name)
    m.from_pydata([coord(*p) for p in verts], [], faces)
    if closed:
        bm = bmesh.new()
        bm.from_mesh(m)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(m)
        bm.free()
    m.update()
    m.materials.append(finish(mat))
    obj = bpy.data.objects.new(name, m)
    collection.objects.link(obj)
    obj.location = coord(*center)
    obj.rotation_euler = Euler((rot[0], -rot[2], rot[1]))
    layer = m.uv_layers.new()
    scale = {"tweed": 0.52, "plaid": 0.65, "linen": 0.64, "oak": 1.5}.get(mat.split()[0], 1.0)
    for p in m.polygons:
        p.use_smooth = smooth
        n = p.normal
        axes = sorted(range(3), key=lambda i: abs(n[i]))[:2]
        if abs(n[2]) > 0.6:
            axes = (0, 1)
        elif abs(n[0]) > 0.6:
            axes = (1, 2)
        else:
            axes = (0, 2)
        for li in p.loop_indices:
            i = m.loops[li].vertex_index
            co = m.vertices[i].co
            if uv is not None:
                layer.data[li].uv = uv[i]
            else:
                layer.data[li].uv = (co[axes[0]] / scale + 0.5, co[axes[1]] / scale + 0.5)
    if bevel:
        mod = obj.modifiers.new("Edge radius", "BEVEL")
        mod.width = bevel
        mod.segments = 3 if bevel > 0.014 else 2
        mod.harden_normals = True
        mod.use_clamp_overlap = True
        mod = obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
        mod.keep_sharp = True
    return obj


def box(name, x, y, z, w, h, d, mat=oak, b=0.006, rot=(0, 0, 0)):
    pts = [(a * w * 0.5, c * h * 0.5, k * d * 0.5) for a in (-1, 1) for c in (-1, 1) for k in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh(name, (x, y, z), pts, faces, mat, min(b, min(w, h, d) * 0.42), rot=rot, closed=True)


def lathe(name, x, y, z, profile, mat, n=20, rot=(0, 0, 0), ratio=1, flute=0):
    pts = []
    fs = []
    uv = []
    for k, (dy, r) in enumerate(profile):
        for j in range(n):
            a = tau * j / n
            radius = r * (1 + flute * (-1) ** j)
            pts.append((radius * cos(a), dy, radius * sin(a) * ratio))
            uv.append((j / n, dy * 2))
            i = k * n + j
            nex = k * n + (j + 1) % n
            if k:
                fs.append((i - n, i, nex, nex - n))
    fs.extend([tuple(range(n)), tuple(reversed(range(len(pts) - n, len(pts))))])
    return mesh(name, (x, y, z), pts, fs, mat, smooth=True, rot=rot, uv=uv, closed=True)


def cyl(name, x, y, z, r, h, mat=steel, n=16, rot=(0, 0, 0)):
    return lathe(name, x, y, z, [(-h / 2, r), (-h * 0.44, r), (0.44 * h, r), (h / 2, r)], mat, n, rot)


def pipe(name, points, r, mat=steel, sides=8):
    pts = []
    fs = []
    P = [Vector(p) for p in points]
    axis = Vector((0, 0, 1))
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        if abs(axis.dot(t)) > 0.97:
            axis = Vector((1, 0, 0))
        axis = (axis - axis.dot(t) * t).normalized()
        perp = t.cross(axis)
        for j in range(sides):
            a = tau * j / sides
            pts.append(p - P[0] + (axis * cos(a) + perp * sin(a)) * r)
            u = i * sides + j
            v = i * sides + (j + 1) % sides
            if i:
                fs.append((u - sides, v - sides, v, u))
    fs.extend([tuple(reversed(range(sides))), tuple(range(len(pts) - sides, len(pts)))])
    return mesh(name, P[0], pts, fs, mat, smooth=True, closed=True)


def panel(name, c, right, down, index, rot=(0, 0, 0)):
    r = Vector(right) / 2
    v = Vector(down) / 2
    x = (index % 4) / 4
    y = 1 - (index // 4) / 4
    w = 1.0 if index == 12 else 0.25
    uv = [
        (x + 0.001, y - 0.001),
        (x + w - 0.001, y - 0.001),
        (x + w - 0.001, y - 0.249),
        (x + 0.001, y - 0.249),
    ]
    return mesh(name, c, [-r - v, r - v, r + v, -r + v], [(0, 3, 2, 1)], "prints ffffff", uv=uv, rot=rot)


def grid(name, c, w, d, fn, mat, rot=(0, 0, 0), scale=(1, 1)):
    pts = []
    uv = []
    fs = []
    for i in range(w + 1):
        for j in range(d + 1):
            u, v = i / w, j / d
            pts.append(fn(u, v))
            uv.append((u * scale[0], v * scale[1]))
            k = i * (d + 1) + j
            if i * j:
                fs.append((k - d - 2, k - d - 1, k, k - 1))
    return mesh(name, c, pts, fs, mat, smooth=True, uv=uv, rot=rot)


def power(a, b):
    return copysign(abs(a) ** b, a)


def pillow(name, x, y, z, w, h, d, mat, rot=(0, 0, 0), softness=0.42):
    def shape(u, v):
        a = u * tau
        t = (v - 0.5) * 3.137
        radial = 0 if v == 0 or v == 1 else power(cos(t), softness)
        cx = power(cos(a), softness) * radial
        cz = power(sin(a), softness) * radial
        cy = power(sin(t), softness)
        pinch = 0.045 * sin(27 * cx + 3 * cz) * sin(11 * cz + cy * 4) * abs(cz) ** 5
        return (w * 0.5 * cx, h * 0.5 * (cy + pinch), d * 0.5 * cz)

    return grid(name, (x, y, z), 36, 20, shape, mat, rot, (2.2, 0.85))


def mug(x, y, z, mat=china):
    lathe(
        "Coffee cup",
        x,
        y,
        z,
        [(0, 0.032), (0.006, 0.038), (0.087, 0.044), (0.091, 0.042), (0.09, 0.038), (0.013, 0.033)],
        mat,
        24,
    )
    cyl("Cold coffee", x, y + 0.068, z, 0.037, 0.003, "enamel 41291b", 24)
    pipe(
        "Cup handle",
        [
            (x + 0.042 + 0.030 * cos(t * 0.157 - 1.57), y + 0.05 + 0.03 * sin(t * 0.157 - 1.57), z)
            for t in range(21)
        ],
        0.006,
        mat,
    )


def book(x, y, z, angle=0, kind=4, w=0.18, d=0.25):
    box("Paperback", x, y + 0.012, z, w, 0.024, d, "linen c3b28d", 0.002, (0, angle, 0))
    box("Cover", x, y + 0.025, z, w + 0.006, 0.003, d + 0.003, dark, 0, (0, angle, 0))
    panel("Cover print", (x, y + 0.027, z), (w, 0, 0), (0, 0, d), kind, (0, angle, 0))


def lamp(x, y, z, scale=1):
    def turned(name, prof, mat, n=24, flute=0):
        lathe(name, x, y, z, [(a * scale, b * scale) for a, b in prof], mat, n, flute=flute)

    turned("Weighted foot", [(0, 0.1), (0.015, 0.11), (0.035, 0.1), (0.042, 0.064)], brass)
    turned(
        "Glazed lamp",
        [(0.036, 0.067), (0.06, 0.076), (0.18, 0.09), (0.23, 0.065), (0.26, 0.03), (0.33, 0.026)],
        "china 6e7456",
    )
    turned("Neck", [(0.31, 0.022), (0.43, 0.022)], brass)
    turned(
        "Pleated shade",
        [(0.32, 0.188), (0.33, 0.19), (0.568, 0.107), (0.572, 0.103)],
        "lamp ffe0a0",
        64,
        0.036,
    )
    for a, b in [(0.32, 0.192), (0.566, 0.109)]:
        turned("Shade braid", [(a, b), (a + 0.011, b)], "linen 936744", 40)


def drapes(start, end, height, bottom, depth, material, widths, east=False):
    # The right side is hung a little wider. Each panel is cut from one piece
    # with a short gathered header, turned edges and a weighted double hem.
    def place(a, y, d):
        return (d, y, a) if east else (a, y, d)

    rod_y = height + 0.036
    pipe(
        "Drapery pole", [place(a, rod_y, depth) for a in [start - 0.064, end + 0.064]], 0.0145, trim, 12
    )
    for i, (edge, width) in enumerate(zip([start, end], widths)):
        side = 1 - 2 * i
        front = -1 if east else 1
        phase = i * 3.6 + (1.3 if east else 0.7)
        a = edge + side * 0.009
        wall = 8.19 if east else 0.006
        pipe("Pole bracket", [place(a, rod_y, wall), place(a, rod_y, depth)], 0.011, brass, 8)
        pipe("Finial", [place(edge - side * o, rod_y, depth) for o in [0.06, 0.092]], 0.024, brass, 12)
        gathers = 5 + i

        def axis(u, v):
            # Fullness towards the floor. Long ripples drift out from the pins.
            drop = 1.0 - v
            spread = 1.0 + (0.23 + 0.05 * i) * drop**1.35
            hang = 0.019 * sin(drop * 3.55 + phase) * drop
            return edge + side * (0.045 + width * u * spread + hang + 0.01 * sin(17 * u + phase) * drop)

        def fold(u, v):
            drop = 1.0 - v
            angle = tau * gathers * u
            wave = angle + drop * (0.62 * sin(9.0 * u + phase) + 0.38 * sin(6 * v + phase + u * 14))
            wave += 0.24 * sin(4 * tau * u + phase) * sin(v * pi)
            offset = (
                (0.031 + drop * 0.012)
                * (0.85 + 0.19 * sin(phase + 10 * u + 2 * v))
                * (-cos(wave) + 0.16 * sin(2 * wave))
            )
            offset += drop * (0.018 * sin(10 * u + phase + v * 3) + 0.024 * sin(2 * pi * u + phase))
            d = depth + front * (0.026 + offset + 0.012 * drop)
            y = bottom + (height - bottom) * v
            y += 0.004 * (cos(angle) - 1) * v**8 + drop**3 * (
                0.009 * sin(wave) + 0.008 * sin(8 * u + phase)
            )
            return axis(u, v), y, d

        # Keep the lit normals facing into the room on either wall.
        def face(u, v):
            a, y, d = fold(u if i == 1 else 1 - u, v)
            return place(a, y, d)

        n = gathers * 12
        tex = (width * 3.1, (height - bottom) * 1.56)
        grid("Linen drop", (0, 0, 0), n, 28, face, material, scale=tex)
        for label, v0, v1 in [("Header", 0.961, 1.0), ("Double hem", 0.0, 0.026)]:
            grid(
                label,
                place(0, 0, front * 0.0028),
                n,
                2,
                lambda u, v: face(u, v0 + v * (v1 - v0)),
                "linen 94846c" if east else "linen ad9575",
                scale=(tex[0], tex[1] * (v1 - v0)),
            )
        for k in range(gathers + 1):
            center = axis(k / gathers, 1.0)
            pipe(
                "Antique ring",
                [
                    place(center, rod_y + 0.044 * cos(j * tau / 12), depth + 0.033 * sin(j * tau / 12))
                    for j in range(13)
                ],
                0.0038,
                brass,
                6,
            )


def bottle(x, y, z, mat, h=0.235, r=0.036):
    lathe(
        "Bottle",
        x,
        y,
        z,
        [
            (0, r * 0.9),
            (0.009, r),
            (h * 0.66, r),
            (h * 0.76, r * 0.84),
            (h * 0.8, r * 0.42),
            (h * 0.96, r * 0.4),
        ],
        mat,
    )
    cyl("Cap", x, y + h * 0.97, z, r * 0.45, h * 0.14, cream)
    cyl("Paper label", x, y + h * 0.38, z, r * 1.008, h * 0.34, "linen cfc29f")


space("Lounge")
group("Settee")
obstacle(0.54, 2.02, 0.95, 2.30, 0.87)
sofa = "tweed 947559"
seam = "tweed 664d36"
for x in (0.21, 0.87):
    for z in (1.03, 3.01):
        cyl("Bun foot", x, 0.065, z, 0.057, 0.13, trim)
box("Sofa plinth", 0.54, 0.213, 2.02, 0.91, 0.26, 2.29, sofa, 0.07)
box("Back shell", 0.205, 0.545, 2.02, 0.26, 0.77, 2.29, seam, 0.072)
for z in (0.966, 3.074):
    box("Arm", 0.544, 0.426, z, 0.932, 0.46, 0.214, sofa, 0.086)
    pillow("Arm pad", 0.55, 0.646, z, 0.92, 0.106, 0.226, sofa)
for z in (1.405, 2.02, 2.635):
    pillow("Seat cushion", 0.641, 0.398, z, 0.728, 0.207, 0.625, sofa, softness=0.245)
    pillow("Back cushion", 0.352, 0.73, z, 0.285, 0.626, 0.651, sofa, (0, 0, 0.165), 0.31)
    for dz in (-0.15, 0.15):
        cyl("Upholstery button", 0.48, 0.794, z + dz, 0.021, 0.027, seam, 12, (0, 0, pi / 2))
    for y in (0.35, 0.448):
        pipe(
            "Welt",
            [(0.984 + 0.017 * sin(i * pi / 10), y, z - 0.275 + i * 0.055) for i in range(11)],
            0.004,
            seam,
            5,
        )
pillow("Plaid cushion", 0.646, 0.681, 1.328, 0.25, 0.47, 0.479, "plaid cba574", (0.17, 0.45, 0.37))
pillow("Rust cushion", 0.619, 0.681, 2.808, 0.215, 0.52, 0.481, "linen 893e27", (-0.21, -0.43, 0.32))
group("Lamp and curtains")
box("Side table", 0.531, 0.528, 0.43, 0.555, 0.047, 0.515, oak, 0.014)
for x in (0.32, 0.75):
    for z in (0.25, 0.60):
        box("Leg", x, 0.255, z, 0.048, 0.51, 0.045, trim)
lamp(0.478, 0.554, 0.457, 1.18)
obstacle(0.52, 0.43, 0.51, 0.49, 0.56)
drapes(0.775, 3.924, 2.365, 0.020, 0.143, "linen b09c80", (0.427, 0.504))
group("Shore print")
box("Rebated frame", 0.052, 1.585, 1.93, 0.071, 0.754, 1.15, trim, 0.012)
box("Liner", 0.094, 1.585, 1.93, 0.016, 0.686, 1.086, brass, 0.003)
box("Mount", 0.107, 1.585, 1.93, 0.013, 0.659, 1.056, linen, 0.003)
panel("West shore", (0.115, 1.59, 1.93), (0, 0, -0.937), (0, -0.55, 0), 0)

group("Coffee table")
box("Wool rug", 1.955, 0.009, 2.07, 2.095, 0.017, 2.665, brown, 0.006)
panel("Medallion weave", (1.955, 0.018, 2.07), (0, 0, 2.655), (-2.09, 0, 0), 12)
for z in (0.72, 3.42):
    for j in range(103):
        box(
            "Cotton fringe",
            0.943 + 0.0198 * j,
            0.009,
            z,
            0.012,
            0.006,
            rng.uniform(0.063, 0.095),
            linen,
            0,
        )
obstacle(1.85, 2.105, 0.682, 1.18, 0.424)
for x in (1.581, 2.118):
    for z in (1.58, 2.62):
        lathe(
            "Turned table leg",
            x,
            0.02,
            z,
            [
                (0, 0.025),
                (0.017, 0.032),
                (0.05, 0.027),
                (0.14, 0.019),
                (0.215, 0.042),
                (0.237, 0.041),
                (0.285, 0.024),
                (0.32, 0.038),
                (0.369, 0.039),
            ],
            trim,
            12,
        )
box("Magazine shelf", 1.85, 0.16, 2.1, 0.59, 0.026, 1.105, oak)
box("Coffee table edge", 1.85, 0.372, 2.1, 0.687, 0.065, 1.195, trim, 0.016)
box("Walnut top", 1.85, 0.419, 2.1, 0.709, 0.04, 1.21, oak, 0.013)
book(1.835, 0.174, 1.95, 0.21, 11)
book(1.835, 0.202, 1.95, 0.057, 4)
box("Folded paper", 1.89, 0.443, 1.856, 0.315, 0.007, 0.415, linen, 0.001, (0, 0.29, 0))
panel("Evening edition", (1.89, 0.448, 1.856), (0.315, 0, 0), (0, 0, 0.415), 2, (0, 0.29, 0))
mug(1.711, 0.44, 2.263, "china 89907d")
cyl("Coaster", 1.711, 0.442, 2.263, 0.062, 0.004, trim, 24)
box("Remote", 1.964, 0.452, 2.37, 0.062, 0.024, 0.193, black, 0.008)
for i in range(5):
    for j in range(3):
        box(
            "Key",
            1.946 + j * 0.018,
            0.466,
            2.304 + 0.025 * i,
            0.011,
            0.004,
            0.014,
            cream if i else "enamel 913831",
            0.001,
        )
lathe(
    "Ashtray",
    1.68,
    0.441,
    2.539,
    [(0, 0.055), (0.03, 0.078), (0.032, 0.064), (0.01, 0.042)],
    "china 677166",
)
for i in range(3):
    cyl("Filter", 1.663 + i * 0.02, 0.457, 2.54, 0.005, 0.032, lightwood, 6, (1.56, rng.random(), 0))

group("Television and video")
obstacle(4.265, 1.74, 0.69, 1.67, 0.62)
for z in (1.052, 2.427):
    for x in (4.04, 4.486):
        box("Stand foot", x, 0.067, z, 0.064, 0.134, 0.086, trim)
for y in (0.146, 0.598):
    box("Stand top", 4.265, y, 1.74, 0.646, 0.049, 1.59, oak, 0.011)
box("Back", 4.547, 0.376, 1.74, 0.037, 0.43, 1.51, dark)
for z in (1.0, 1.371, 2.11, 2.48):
    box("Gable", 4.259, 0.375, z, 0.59, 0.412, 0.036, oak)
for z in (1.181, 2.30):
    box("Door", 3.941, 0.37, z, 0.041, 0.386, 0.342, lightwood, 0.005)
    box("Inset", 3.917, 0.374, z, 0.016, 0.324, 0.28, oak)
    cyl("Pull", 3.887, 0.411, z, 0.022, 0.054, brass, 14, (0, 0, pi / 2))
box("Centre shelf", 4.25, 0.353, 1.74, 0.59, 0.023, 0.71, oak)
box("VCR", 4.18, 0.427, 1.74, 0.39, 0.112, 0.55, "enamel 373631")
box("Tape slot", 3.979, 0.433, 1.775, 0.024, 0.048, 0.286, rubber)
for i in range(5):
    box("Button", 3.968, 0.412, 1.516 + i * 0.025, 0.02, 0.017, 0.019, steel, 0.003)
for i in range(5):
    box("VHS case", 4.131, 0.196 + 0.033 * i, 1.659, 0.205, 0.032, 0.29, book_colors[i], 0.003)
    box("VHS label", 4.026, 0.196 + 0.033 * i, 1.659, 0.006, 0.023, 0.19, linen, 0)
box("CRT lower trim", 4.277, 0.666, 1.741, 0.478, 0.083, 0.701, black, 0.021)
box("CRT back", 4.348, 0.967, 1.74, 0.482, 0.512, 0.698, black, 0.07)
box("Veneer cabinet", 4.18, 0.967, 1.74, 0.371, 0.594, 0.863, trim, 0.047)
box("Front fascia", 3.981, 0.968, 1.74, 0.102, 0.537, 0.814, "enamel 38342c", 0.037)
box("Tube gasket", 3.932, 0.966, 1.811, 0.062, 0.474, 0.620, rubber, 0.031)


def tube_face(u, v):
    a, b = 1 - u * 2, v * 2 - 1
    return (
        -0.054 * (1 - a * a * 0.66 - b * b * 0.66),
        b * 0.211 * (1 - a**6 * 0.062),
        a * 0.284 * (1 - b**6 * 0.048),
    )


grid("Curved phosphor", (3.891, 0.97, 1.812), 32, 22, tube_face, "screen 61706a")
for y in (1.127, 1.006):
    cyl("Channel dial", 3.903, y, 1.42, 0.05, 0.049, steel, 28, (0, 0, pi / 2))
    cyl("Dial face", 3.876, y, 1.42, 0.04, 0.012, black, 24, (0, 0, pi / 2))
    box("Indicator", 3.865, y + 0.012, 1.42, 0.007, 0.027, 0.003, cream, 0)
for i in range(12):
    box("Speaker slot", 3.925, 0.756 + i * 0.014, 1.42, 0.012, 0.008, 0.118, rubber, 0)
box("Standby", 3.918, 0.745, 1.515, 0.011, 0.008, 0.012, "lamp dd3619", 0)
for s in (-1, 1):
    pipe(
        "Antenna",
        [(4.18, 1.26, 1.74), (4.18, 1.31, 1.74), (4.275, 1.718 + s * 0.06, 1.74 + s * 0.359)],
        0.006,
        steel,
    )
    cyl("Tip", 4.275, 1.718 + s * 0.06, 1.74 + s * 0.359, 0.01, 0.032, black, 8)
pipe(
    "Power cable",
    [
        (4.47, 0.19, 1.42),
        (4.56, 0.04, 1.029),
        (4.61, 0.025, 0.38),
        (4.16, 0.017, 0.099),
        (4.16, 0.317, 0.026),
    ],
    0.006,
    black,
)

group("Telephone shelf")
obstacle(2.462, 3.974, 1.125, 0.323, 0.771)
for x in (1.954, 2.97):
    box("Gable", x, 0.383, 3.974, 0.054, 0.752, 0.321, trim)
for y in (0.089, 0.414, 0.753):
    box("Shelf", 2.462, y, 3.974, 1.11, 0.043, 0.336, oak)
box("Backboard", 2.462, 0.414, 4.115, 1.034, 0.617, 0.027, dark)
for k in range(2):
    x = 2.01
    for j in range(12 if k else 17):
        w = rng.uniform(0.024, 0.071)
        h = rng.uniform(0.182, 0.262)
        y = 0.112 + 0.324 * k
        box(
            "Hardback",
            x + w * 0.5,
            y + h * 0.5,
            3.981,
            w,
            h,
            0.204,
            book_colors[rng.randrange(len(book_colors))],
            0.003,
        )
        for offset in (0.032, 0.042, h - 0.027):
            box("Spine rule", x + w * 0.5, y + offset, 3.876, w * 0.84, 0.004, 0.004, brass, 0)
        x += w + 0.005
box("Landline", 2.279, 0.817, 3.965, 0.322, 0.09, 0.213, cream, 0.022)
for i in range(3):
    for j in range(4):
        box(
            "Push button", 2.231 + i * 0.048, 0.864, 3.895 + j * 0.029, 0.033, 0.009, 0.019, black, 0.003
        )
box("Receiver", 2.279, 0.908, 4.022, 0.302, 0.039, 0.049, cream, 0.016)
for x in (2.143, 2.416):
    box("Earpiece", x, 0.889, 4.022, 0.065, 0.075, 0.068, cream, 0.021)
pipe(
    "Coil",
    [
        (
            2.123 - 0.094 * sin(pi * t / 179) + 0.009 * sin(t * 0.722),
            0.881 - 0.091 * t / 179 + 0.01 * cos(t * 0.722),
            4.022 - 0.089 * t / 179,
        )
        for t in range(180)
    ],
    0.003,
    black,
    5,
)
book(2.751, 0.775, 3.951, 0.16, 11)
book(2.748, 0.803, 3.962, -0.13, 4)
group("Wall clock")
cyl("Bakelite rim", 4.614, 1.922, 2.535, 0.169, 0.066, dark, 48, (0, 0, pi / 2))
cyl("Clock face", 4.576, 1.922, 2.535, 0.15, 0.013, cream, 48, (0, 0, pi / 2))
for j in range(12):
    t = tau * j / 12
    box(
        "Hour",
        4.567,
        1.922 + 0.127 * cos(t),
        2.535 - 0.127 * sin(t),
        0.002,
        0.024,
        0.006,
        black,
        0,
        (-t, 0, 0),
    )
for t, length in [(1.719, 0.077), (1.78, 0.122), (5.244, 0.117)]:
    pipe(
        "Hand",
        [(4.56, 1.922, 2.535), (4.56, 1.922 + cos(t) * length, 2.535 - sin(t) * length)],
        0.003 if length > 0.1 else 0.005,
        black,
    )
cyl("Hub", 4.551, 1.922, 2.535, 0.011, 0.016, brass, 12, (0, 0, pi / 2))

space("Bedroom")
group("Bedstead")
obstacle(6.426, 1.199, 1.726, 2.158, 0.62)
for x in (5.65, 7.202):
    for z in (0.24, 2.17):
        box("Bed foot", x, 0.162, z, 0.091, 0.322, 0.096, dark)
box("Timber bed frame", 6.426, 0.318, 1.205, 1.746, 0.233, 2.165, oak, 0.027)
box("Headboard", 6.426, 0.63, 0.171, 1.75, 0.988, 0.097, oak, 0.029)
for x in (5.64, 7.212):
    box("Post", x, 0.59, 0.167, 0.103, 1.18, 0.138, trim, 0.018)
for i in range(9):
    box("Headboard slat", 5.79 + i * 0.159, 0.84, 0.228, 0.139, 0.481, 0.026, lightwood, 0.011)
box("Mattress", 6.426, 0.516, 1.24, 1.651, 0.249, 2.044, linen, 0.088)
for x, r in [(6.05, -0.12), (6.849, 0.067)]:
    pillow("Cotton pillow", x, 0.713, 0.596, 0.783, 0.221, 0.48, "linen dcd5bd", (0.146, r, 0.021))


def blanket(u, v):
    a, b = u * 2 - 1, v * 2 - 1
    fall = max(abs(a) - 0.814, 0)
    tail = max(b - 0.824, 0)
    crease = 0.006 * sin(34 * a + sin(6 * b) * 2 + 3 * b) + 0.005 * sin(57 * a + 4 * sin(5 * b) - 8 * b)
    crease += 0.004 * cos(59 * b + 5 * cos(a * 6)) + (0.009 + 0.007 * b) * sin(14 * a + 9 * b)
    folds = crease + 0.005 * sin(26 * b + 12 * a) + 0.015 * cos(a * 7 - b * 3)
    return (
        a - fall * 0.804 * copysign(1, a) + 0.008 * sin(b * 13),
        0.701 - math.hypot(1.58 * fall, 1.39 * tail) + folds,
        b * 0.864 - 0.55 * tail + 0.082 * sin(a * 4 + 0.7) * (1 - v) ** 4,
    )


grid("Unmade duvet", (6.426, 0, 1.581), 76, 64, blanket, "linen 999889", scale=(3, 2.9))


def runner(u, v):
    x, y, z = blanket(u, 0.68 + 0.256 * v + 0.034 * sin(u * 5))
    return x, y + 0.012 + 0.005 * sin(35 * u - 8 * v), z


grid("Check throw", (6.426, 0, 1.581), 64, 20, runner, "plaid 895d48", scale=(2.6, 0.67))


def foldover(u, v):
    x, y, z = blanket(u, 0.01 + 0.128 * v)
    return x, y + 0.009 + 0.012 * sin(pi * v), z


grid("Folded sheet", (6.426, 0, 1.581), 66, 12, foldover, "linen cdc7ac", scale=(2.8, 0.43))

group("Bedside")
for x in (5.188, 7.732):
    obstacle(x, 0.411, 0.542, 0.513, 0.59)
    box("Nightstand", x, 0.298, 0.425, 0.542, 0.526, 0.491, trim, 0.016)
    box("Top", x, 0.587, 0.425, 0.569, 0.055, 0.533, oak, 0.012)
    for y in (0.188, 0.425):
        box("Drawer", x, y, 0.687, 0.499, 0.204, 0.041, oak, 0.006)
        cyl("Drawer pull", x, y, 0.727, 0.024, 0.053, brass, 14, (pi / 2, 0, 0))
lamp(5.168, 0.615, 0.382)
book(7.746, 0.612, 0.504, -0.12, 4)
box("Clock radio", 7.706, 0.727, 0.398, 0.294, 0.132, 0.151, black, 0.02)
box("Display", 7.706, 0.718, 0.477, 0.259, 0.093, 0.018, rubber)
for i, ch in enumerate("0317"):
    x = 7.612 + i * 0.056 + (0.018 if i > 1 else 0)
    for seg in {"0": "abcedf", "3": "abcdg", "1": "bc", "7": "abc"}[ch]:
        dx, dy, hori = {
            "a": (0, 0.031, 1),
            "b": (0.016, 0.016, 0),
            "c": (0.016, -0.016, 0),
            "d": (0, -0.031, 1),
            "e": (-0.016, -0.016, 0),
            "f": (-0.016, 0.016, 0),
            "g": (0, 0, 1),
        }[seg]
        box(
            "LED",
            x + dx,
            0.721 + dy,
            0.488,
            0.027 if hori else 0.004,
            0.004 if hori else 0.025,
            0.003,
            "lamp fe4923",
            0,
        )
for y in (0.706, 0.736):
    box("LED", 7.705, y, 0.488, 0.005, 0.005, 0.004, "lamp fe4923", 0)
box("Print frame", 6.426, 1.708, 0.051, 0.824, 0.573, 0.06, trim, 0.01)
box("Mat", 6.426, 1.708, 0.089, 0.756, 0.506, 0.028, linen)
panel("Hills", (6.426, 1.71, 0.105), (0.661, 0, 0), (0, -0.41, 0), 1)
group("East window")
drapes(0.703, 3.399, 2.345, 0.662, 7.957, "tweed a79a7f", (0.37, 0.428), east=True)
for i in range(8):
    box("Slat", 8.106, 2.24 - i * 0.041, 2.05, 0.077, 0.006, 2.27, cream, 0.002, (0, 0, 0.396))
for z in (1.227, 2.847):
    pipe("Blind thread", [(8.081, 2.27, z), (8.081, 1.944, z)], 0.003, linen, 5)
pipe("Pull", [(8.062, 2.26, 1.19), (8.062, 1.46, 1.19)], 0.003, linen)
cyl("Pull toggle", 8.062, 1.44, 1.19, 0.013, 0.061, oak)
group("Wardrobe")
obstacle(7.211, 3.838, 1.782, 0.563, 2.075)
box("Wardrobe case", 7.211, 1.07, 3.839, 1.78, 2.004, 0.551, trim, 0.021)
for y in (0.093, 2.087):
    box("Moulding", 7.211, y, 3.826, 1.822, 0.103, 0.608, oak, 0.012)
for x in (6.786, 7.636):
    box("Panel", x, 1.09, 3.545, 0.83, 1.873, 0.049, oak, 0.009)
    box("Recess", x, 1.1, 3.512, 0.694, 1.727, 0.026, trim)
    box("Inlay", x, 1.1, 3.496, 0.633, 1.672, 0.021, oak, 0.007)
for x in (7.126, 7.296):
    pipe("Pull", [(x, 1.12, 3.49), (x, 1.12, 3.436), (x, 0.92, 3.436), (x, 0.92, 3.49)], 0.012, brass)
for i in range(2):
    x = 6.867 + i * 0.717
    box("Storage box", x, 2.265, 3.84, 0.586, 0.249, 0.377, "linen b29563", 0.011)
    box("Lid", x, 2.374, 3.84, 0.61, 0.055, 0.40, "linen 9d8156", 0.009)
    box("Label", x, 2.246, 3.648, 0.161, 0.078, 0.005, cream, 0.001)

space("Kitchen")
group("Joinery")
laminate = "enamel bdb590"
bench = "china baa57c"
obstacle(0.341, 5.755, 0.658, 2.78, 0.93)
obstacle(1.51, 6.864, 1.703, 0.653, 0.91)


def cabinet(x, z, width, y, h, west=False, handle=1):
    def panel_piece(label, offset, up, projection, w, ht, depth, finish):
        if west:
            box(label, x + projection, y + up, z + offset, depth, ht, w, finish, 0.004)
        else:
            box(label, x + offset, y + up, z - projection, w, ht, depth, finish, 0.004)

    panel_piece("Wood edging", 0, 0, 0, width, h, 0.038, lightwood)
    panel_piece("Melamine front", 0, 0, 0.022, width - 0.044, h - 0.043, 0.016, laminate)
    panel_piece(
        "Recessed grip",
        handle * (width * 0.5 - 0.068),
        h * 0.28 if y < 1 else -h * 0.28,
        0.052,
        0.023,
        0.133,
        0.043,
        trim,
    )


for z, w in [(4.798, 0.845), (6.245, 0.52)]:
    box("Base unit", 0.333, 0.483, z, 0.555, 0.786, w, trim)
    for k in (-1, 1):
        cabinet(0.623, z + k * w * 0.25, w * 0.5 - 0.009, 0.484, 0.759, True, -k)
    box("Worktop", 0.36, 0.903, z, 0.661, 0.056, w, bench, 0.009)
    box("Upper carcass", 0.197, 1.919, z, 0.338, 0.828, w, oak)
    for k in (-1, 1):
        cabinet(0.383, z + k * w * 0.25, w * 0.5 - 0.009, 1.916, 0.804, True, -k)
box("Toe kick", 0.303, 0.071, 5.749, 0.488, 0.135, 2.745, dark)
box("Toe kick", 1.42, 0.057, 6.94, 1.896, 0.114, 0.422, dark)
box("Base unit", 1.21, 0.47, 6.884, 2.298, 0.807, 0.526, trim)
for i in range(4):
    cabinet(0.872 + i * 0.426, 6.566, 0.412, 0.471, 0.766, False, 1 if i % 2 == 0 else -1)
box("Upper cabinet", 1.249, 1.91, 6.99, 2.237, 0.846, 0.353, trim)
for i in range(5):
    cabinet(0.379 + i * 0.442, 6.788, 0.432, 1.91, 0.822, False, 1 if i % 2 == 0 else -1)
# Four sections around a real recessed steel bowl.
for x, z, w, d in [
    (0.59, 6.829, 1.112, 0.646),
    (2.069, 6.829, 0.61, 0.646),
    (1.455, 6.572, 0.626, 0.125),
    (1.455, 7.093, 0.626, 0.121),
]:
    box("Counter", x, 0.902, z, w, 0.056, d, bench, 0.004)
box("Dark sink bottom", 1.455, 0.875, 6.834, 0.623, 0.01, 0.401, "metal 6e7167")
for x, z, w, d in [
    (1.14, 6.834, 0.035, 0.428),
    (1.77, 6.834, 0.035, 0.428),
    (1.455, 6.628, 0.64, 0.04),
    (1.455, 7.04, 0.64, 0.04),
]:
    box("Sink rim", x, 0.914, z, w, 0.052, d, steel, 0.008)
for i in range(7):
    box("Drainboard", 0.807 + i * 0.043, 0.938, 6.835, 0.022, 0.017, 0.33, steel, 0.008)
cyl("Drain", 1.455, 0.893, 6.891, 0.048, 0.009, black)


def tap(x, y, z):
    pipe(
        "Swan neck",
        [(x, y, z), (x, y + 0.17, z)]
        + [
            (x, y + 0.17 + 0.095 * sin(i * pi / 18), z - 0.095 + 0.095 * cos(i * pi / 18))
            for i in range(1, 19)
        ]
        + [(x, y + 0.125, z - 0.19)],
        0.012,
        steel,
        12,
    )
    for i in (-1, 1):
        cyl("Valve", x + i * 0.109, y + 0.026, z, 0.027, 0.058, steel)
        cyl("Grip", x + i * 0.109, y + 0.063, z, 0.033, 0.033, cream, 10)
        cyl(
            "Marker",
            x + i * 0.109,
            y + 0.082,
            z,
            0.015,
            0.004,
            "enamel 88432e" if i == 1 else "enamel 435766",
        )


tap(1.455, 0.928, 7.065)
for i in range(3):
    lathe(
        "Stacked plate",
        0.96,
        0.932 + i * 0.016,
        6.834,
        [(0, 0.072), (0.026, 0.119), (0.034, 0.119), (0.014, 0.067)],
        porcelain,
        28,
    )
bottle(1.949, 0.93, 7.034, "china 525d43", 0.264)
mug(2.108, 0.931, 6.787)
for i in range(3):
    x = 0.233 + 0.149 * i
    cyl("Tin", x, 1.031, 6.934, 0.067, 0.201, "enamel 8c6a42")
    cyl("Tin lid", x, 1.14, 6.934, 0.07, 0.021, cream)
    box("Tin label", x, 1.053, 6.87, 0.069, 0.062, 0.008, linen, 0.001)

group("Cooker")
box("Range", 0.35, 0.47, 5.61, 0.597, 0.876, 0.74, cream, 0.017)
box("Baking compartment", 0.665, 0.414, 5.61, 0.056, 0.54, 0.69, black, 0.023)
box("Enamel oven surround", 0.696, 0.397, 5.61, 0.025, 0.419, 0.623, cream, 0.031)
box("Oven glass", 0.712, 0.412, 5.61, 0.016, 0.326, 0.538, "screen 44433b", 0.006)
box("Handle", 0.771, 0.644, 5.61, 0.035, 0.034, 0.587, black, 0.012)
for z in (5.354, 5.863):
    box("Mounting", 0.737, 0.644, z, 0.081, 0.032, 0.026, steel)
for i in range(5):
    cyl("Oven knob", 0.691, 0.819, 5.326 + i * 0.139, 0.044, 0.085, black, 16, (0, 0, pi / 2))
    box("White line", 0.736, 0.837, 5.326 + i * 0.139, 0.004, 0.024, 0.004, cream, 0)
box("Hob", 0.355, 0.92, 5.61, 0.62, 0.026, 0.745, china)
box("Splash guard", 0.072, 1.022, 5.61, 0.048, 0.193, 0.739, cream)
for x in (0.211, 0.483):
    for z in (5.441, 5.778):
        for k in range(3):
            cyl(
                "Hotplate",
                x,
                0.941 + k * 0.006,
                z,
                0.121 - k * 0.027,
                0.009,
                black if k != 1 else "metal 43413c",
                24,
            )
box("Hood", 0.288, 1.71, 5.61, 0.534, 0.147, 0.76, cream, 0.019)
box("Extractor", 0.245, 2.039, 5.61, 0.391, 0.556, 0.693, laminate, 0.016)
box("Hood trim", 0.559, 1.736, 5.61, 0.012, 0.048, 0.753, black)
for i in range(4):
    box("Switch", 0.57, 1.734, 5.414 + 0.038 * i, 0.021, 0.018, 0.026, cream, 0.002)
lathe(
    "Whistle kettle",
    0.462,
    0.959,
    5.794,
    [(0, 0.071), (0.012, 0.099), (0.08, 0.103), (0.134, 0.079), (0.144, 0.067)],
    "china 88432a",
    28,
)
cyl("Lid", 0.462, 1.114, 5.794, 0.067, 0.02, steel)
pipe("Steam spout", [(0.46, 1.013, 5.717), (0.458, 1.059, 5.65), (0.451, 1.137, 5.635)], 0.023, steel)
pipe(
    "Handle",
    [(0.462, 1.061 + 0.184 * sin(i * pi / 18), 5.795 + 0.096 * cos(i * pi / 18)) for i in range(19)],
    0.014,
    black,
)

# A tea towel folded over the oven rail and a crock of wooden utensils.
grid(
    "Tea towel",
    (0.794, 0.342, 5.393),
    24,
    16,
    lambda u, v: (0.009 * sin(u * 19), 0.315 * v + 0.008 * cos(u * 8) * (1 - v), 0.229 * u),
    "linen c5b690",
)
for y in (0.38, 0.392):
    grid(
        "Selvedge",
        (0.797, y, 5.393),
        24,
        3,
        lambda u, v: (0.009 * sin(u * 19), 0.007 * v + 0.008 * cos(u * 8), 0.229 * u),
        "linen 72463b",
    )
lathe(
    "Crock",
    0.237,
    0.93,
    4.673,
    [(0, 0.071), (0.17, 0.076), (0.18, 0.077), (0.182, 0.063), (0.026, 0.057)],
    "china 647664",
)
for i in range(4):
    a = tau * i / 4
    x = 0.237 + 0.082 * cos(a)
    z = 4.673 + 0.082 * sin(a)
    pipe("Spoon", [(0.237, 1.0, 4.673), (x, 1.294, z)], 0.009, lightwood)
    pillow("Paddle", x, 1.318, z, 0.049, 0.081, 0.014, lightwood, (0, a, 0), 0.8)
group("Fridge")
obstacle(2.739, 6.783, 0.71, 0.73, 1.802)
box("Compressor", 2.739, 0.943, 6.828, 0.711, 1.757, 0.617, "enamel 928c71", 0.042)
for a, b in [(0.073, 1.321), (1.336, 1.809)]:
    box("Refrigerator", 2.739, (a + b) * 0.5, 6.468, 0.708, b - a, 0.133, "enamel c8c6a9", 0.023)
    box("Trim", 2.739, b - 0.055, 6.394, 0.673, 0.016, 0.022, steel, 0.002)
for y in (1.134, 1.524):
    pipe(
        "Door handle",
        [
            (2.493, y - 0.131, 6.398),
            (2.493, y - 0.12, 6.345),
            (2.493, y + 0.12, 6.345),
            (2.493, y + 0.129, 6.398),
        ],
        0.017,
        steel,
    )
for i in range(3):
    x = 2.688 + i * 0.1
    y = 1.488 - i * 0.158
    panel("Reminder", (x, y, 6.395), (-0.138, 0, 0), (0, -0.172, 0), 9, (0, 0, 0.095 * (-1) ** i))
    cyl("Magnet", x, y + 0.073, 6.389, 0.019, 0.021, book_colors[i], 16, (pi / 2, 0, 0))
box("Cereal", 2.662, 1.974, 6.774, 0.188, 0.317, 0.115, cream, 0.005)
panel("Box print", (2.662, 1.974, 6.714), (-0.186, 0, 0), (0, -0.314, 0), 4)
group("Breakfast nook")
obstacle(2.63, 4.737, 0.855, 0.721, 0.763)
box("Drop leaf", 2.63, 0.743, 4.737, 0.88, 0.055, 0.73, oak, 0.017)
box("Inlay", 2.63, 0.773, 4.737, 0.848, 0.011, 0.695, "enamel cbb385")
for x in (2.272, 2.987):
    for z in (4.461, 4.991):
        box("Leg", x, 0.361, z, 0.049, 0.721, 0.049, oak)
obstacle(1.976, 4.824, 0.375, 0.416, 0.79)
for x in (1.819, 2.126):
    for z in (4.653, 4.986):
        box("Chair leg", x, 0.214, z, 0.041, 0.431, 0.039, oak)
box("Seat", 1.974, 0.458, 4.821, 0.446, 0.065, 0.431, lightwood, 0.024)
for z in (4.655, 4.985):
    box("Upright", 1.763, 0.684, z, 0.036, 0.49, 0.036, oak, 0.009, (0, 0, 0.085))
for y in (0.744, 0.862):
    box("Backrest", 1.746, y, 4.819, 0.042, 0.079, 0.388, lightwood, 0.009)
mug(2.432, 0.78, 4.816)
book(2.672, 0.78, 4.619, -0.2, 11)
for i in range(2):
    x = 2.779 + i * 0.135
    box("Pantry goods", x, 0.88, 4.92, 0.104, 0.201, 0.113, cream)
    panel("Label", (x, 0.88, 4.978), (0.102, 0, 0), (0, -0.199, 0), 5 + i)
box("Calendar", 2.487, 1.58, 4.333, 0.332, 0.453, 0.026, trim)
panel("October", (2.487, 1.58, 4.348), (0.329, 0, 0), (0, -0.441, 0), 3)
for i in range(11):
    cyl("Wire loop", 2.356 + i * 0.026, 1.805, 4.348, 0.006, 0.032, steel, 6)

space("Washroom")
group("Bath")
obstacle(7.717, 5.34, 0.816, 1.883, 0.57)


# Rounded-square profiles form a continuous enamel rim and concave bath.
def basin(name, x, y, z, profiles, mat, p=0.65):
    pts = []
    fs = []
    N = 56
    for k, (height, w, d) in enumerate(profiles):
        for j in range(N):
            a = tau * j / N
            pts.append((w * power(cos(a), p), height, d * power(sin(a), p)))
            i = k * N + j
            nxt = k * N + (j + 1) % N
            if k:
                fs.append((i - N, i, nxt, nxt - N))
    fs.extend([tuple(range(N)), tuple(reversed(range(len(pts) - N, len(pts))))])
    mesh(name, (x, y, z), pts, fs, mat, smooth=True, closed=True)


basin(
    "Tub",
    7.722,
    0.027,
    5.356,
    [
        (0, 0.356, 0.877),
        (0.49, 0.399, 0.945),
        (0.54, 0.409, 0.948),
        (0.56, 0.403, 0.94),
        (0.56, 0.334, 0.824),
        (0.531, 0.309, 0.8),
        (0.181, 0.266, 0.663),
        (0.124, 0.21, 0.602),
    ],
    china,
    0.329,
)
box("Bath panel", 7.34, 0.275, 5.35, 0.044, 0.502, 1.677, "enamel bfb99f", 0.021)
cyl("Plug", 7.722, 0.156, 4.858, 0.04, 0.012, steel)
for x in (7.596, 7.852):
    cyl("Tap rose", x, 0.787, 4.40, 0.051, 0.119, steel, 18, (pi / 2, 0, 0))
    box("Handle", x, 0.787, 4.48, 0.091, 0.025, 0.089, cream)
pipe(
    "Riser",
    [(7.72, 0.66, 4.414), (7.72, 2.114, 4.414), (7.72, 2.142, 4.456), (7.72, 2.118, 4.689)],
    0.014,
    steel,
)
pipe("Spout", [(7.72, 0.698, 4.414), (7.72, 0.698, 4.635), (7.72, 0.655, 4.651)], 0.025, steel)
lathe(
    "Shower",
    7.72,
    2.075,
    4.732,
    [(-0.032, 0.083), (-0.012, 0.084), (0.03, 0.033), (0.07, 0.021)],
    steel,
    24,
    (-0.417, 0, 0),
)
pipe("Rod", [(7.324, 2.187, 4.343), (7.324, 2.187, 6.363), (8.162, 2.187, 6.363)], 0.014, steel)


def shower(u, v):
    u = 1 - u
    return (
        -0.069 * (1 - v)
        + (0.028 + 0.009 * sin(15 * u + 6 * v))
        * sin(u * tau * 9 + (1 - v) * (0.74 * sin(12 * u + 4 * v) + 0.53))
        + 0.015 * sin(v * 6)
        + 0.033 * v
        + 0.012 * sin(9 * u) * (1 - v),
        v * 1.997 + 0.012 * sin(u * 35) * (1 - v) - 0.008 * v**6 * sin(u * pi * 9) ** 2,
        u * (0.669 + 0.119 * (1 - v)),
    )


grid("Shower curtain", (7.292, 0.156, 5.467), 90, 18, shower, "linen 92a291", scale=(2, 3))
for i in range(10):
    z = 5.467 + i * 0.074
    pipe(
        "Curtain ring",
        [(7.323 + 0.028 * cos(k * tau / 14), 2.15 + 0.061 * sin(k * tau / 14), z) for k in range(15)],
        0.004,
        cream,
        6,
    )
for offset in (0.047, 0.065, 0.849):
    grid(
        "Stripe",
        (7.286, 0.156, 5.467),
        90,
        2,
        lambda u, v: shower(u, offset + v * 0.009),
        "linen 43564f",
    )
for x, h in [(7.94, 0.206), (7.813, 0.162)]:
    bottle(x, 0.591, 6.23, "china 887450" if h > 0.19 else china, h)

group("Toilet")
obstacle(6.659, 4.799, 0.476, 0.816, 0.852)
basin(
    "Pedestal",
    6.659,
    0.014,
    4.927,
    [
        (0, 0.165, 0.231),
        (0.023, 0.165, 0.224),
        (0.164, 0.116, 0.174),
        (0.293, 0.197, 0.268),
        (0.364, 0.204, 0.276),
        (0.385, 0.206, 0.272),
        (0.394, 0.15, 0.203),
        (0.156, 0.082, 0.12),
    ],
    porcelain,
    0.94,
)
basin(
    "Seat",
    6.659,
    0.411,
    4.927,
    [(0, 0.204, 0.281), (0.025, 0.202, 0.28), (0.037, 0.198, 0.273)],
    china,
    0.92,
)
box("Cistern", 6.659, 0.615, 4.511, 0.483, 0.461, 0.219, china, 0.043)
box("Lid", 6.659, 0.854, 4.511, 0.492, 0.056, 0.229, porcelain, 0.013)
box("Flush", 6.487, 0.777, 4.64, 0.104, 0.028, 0.047, steel, 0.012)
pipe("Tissue arm", [(6.021, 0.789, 4.36), (6.021, 0.789, 4.512), (6.222, 0.789, 4.512)], 0.013, steel)
cyl("Roll", 6.127, 0.789, 4.512, 0.067, 0.119, porcelain, 20, (0, 0, pi / 2))
box("Tissue", 6.127, 0.688, 4.581, 0.117, 0.206, 0.003, linen, 0)
group("Washstand")
obstacle(6.066, 6.835, 1.08, 0.573, 0.88)
box("Vanity", 6.066, 0.463, 6.877, 1.084, 0.699, 0.463, "enamel 9e9273", 0.018)
for x in (5.809, 6.323):
    box("Front", x, 0.464, 6.615, 0.507, 0.666, 0.044, cream)
    cyl("Knob", x + (0.193 if x < 6 else -0.193), 0.716, 6.566, 0.025, 0.054, brass, 16, (pi / 2, 0, 0))
box("Counter", 6.066, 0.827, 6.84, 1.157, 0.062, 0.584, china, 0.021)
basin(
    "Hand basin",
    6.066,
    0.844,
    6.79,
    [
        (0, 0.253, 0.151),
        (0.09, 0.348, 0.199),
        (0.107, 0.341, 0.19),
        (0.102, 0.306, 0.171),
        (0.02, 0.214, 0.098),
    ],
    porcelain,
)
tap(6.066, 0.86, 7.03)
box("Medicine cabinet", 6.066, 1.609, 7.086, 0.958, 0.957, 0.145, trim, 0.011)
box("Mirror trim", 6.066, 1.623, 7.002, 0.927, 0.903, 0.034, steel)
box("Foxed glass", 6.066, 1.623, 6.976, 0.893, 0.857, 0.022, "screen 87978f", 0.006)
box("Ledge", 6.066, 1.122, 6.998, 1.029, 0.035, 0.265, china)
for i in range(3):
    bottle(5.716 + i * 0.088, 1.144, 6.966, book_colors[i], 0.127 + i * 0.025, 0.032)
bottle(6.52, 0.86, 6.829, china, 0.171)
box("Bar of soap", 5.627, 0.877, 6.776, 0.113, 0.04, 0.075, "china e4c18a", 0.017)
box("Bath mat", 6.054, 0.012, 6.103, 0.91, 0.023, 0.522, "tweed 695a46", 0.01)
group("Linen rail")
pipe(
    "Towel bar",
    [(7.025, 1.364, 7.167), (7.025, 1.364, 7.027), (7.668, 1.364, 7.027), (7.668, 1.364, 7.167)],
    0.014,
    steel,
)
grid(
    "Towel",
    (7.101, 0.674, 7.002),
    32,
    18,
    lambda u, v: (u * 0.442, 0.72 * v + 0.013 * sin(u * 11) * (1 - v), 0.019 * sin(u * 19) + 0.021 * v),
    "linen b49774",
)

space("Hall")
group("Entry door • joinery")
# The structural slab sits at 7.261. Build up the face just like a mortised
# four-panel door. Separate rails and stiles let the grain follow each board.
face_z = 7.232
walnut = "oak 74442b"
bead = "oak 94603b"
burnished = "brass c99654"
aged = "brass 8c6030"
high = "brass ecc27d"
patina = "brass 503822"


def board(name, x, y, w, h, mat):
    obj = box(name, x, y, face_z + 0.015, w, h, 0.030, mat, 0.002)
    for uv in obj.data.uv_layers.active.data:
        a, b = uv.uv
        if w > h:
            a, b = b, a
        uv.uv = (a * 1.9 + x * 1.2, b * 0.94 + y * 0.67)


for side in [-1, 1]:
    board("Lock stile" if side < 0 else "Hinge stile", 3.93 + 0.425 * side, 1.04, 0.151, 2.044, walnut)
for y, h in [(0.112, 0.188), (0.941, 0.264), (1.989, 0.146)]:
    board("Cross rail", 3.93, y, 0.699, h, "oak 78472d")
for low, high_y in [(0.206, 0.809), (1.073, 1.916)]:
    board("Centre stile", 3.93, (low + high_y) / 2, 0.094, high_y - low, walnut)


def raised_panel(x0, x1, y0, y1):
    # Each loop is shared at the four mitres. The panel steps down into a
    # dark quirk, then slopes up to the central field below the rail face.
    outline = [
        (-0.003, 0.026),
        (-0.003, -0.001),
        (0.001, -0.005),
        (0.008, -0.005),
        (0.011, -0.002),
        (0.012, 0.002),
        (0.019, 0.006),
        (0.023, 0.012),
        (0.024, 0.019),
        (0.032, 0.019),
        (0.052, 0.007),
        (0.055, 0.006),
        (0.066, 0.006),
    ]
    points = []
    polygons = []
    uv = []
    for i, (inset, dz) in enumerate(outline):
        for k, (x, y) in enumerate(
            (
                (x0 + inset, y0 + inset),
                (x1 - inset, y0 + inset),
                (x1 - inset, y1 - inset),
                (x0 + inset, y1 - inset),
            )
        ):
            points.append((x, y, face_z + dz))
            uv.append((x * 1.62, y * 0.68))
            if i:
                a, b = 4 * i + k, 4 * i + (k + 1) % 4
                polygons.append((a - 4, b - 4, b, a))
    polygons.extend([(3, 2, 1, 0), tuple(range(len(points) - 4, len(points)))])
    obj = mesh("Fielded oak panel", (0, 0, 0), points, polygons, walnut, uv=uv, closed=True)
    for mat in [bead, dark, "oak 805037"]:
        obj.data.materials.append(finish(mat))
    for f in obj.data.polygons:
        ring = f.index // 4
        f.material_index = 1 if ring in (1, 2, 3, 5) else 2 if ring in (7, 8) else 3 if ring >= 9 else 0


for lo, hi in [(3.5805, 3.883), (3.977, 4.2795)]:
    for bottom, top in [(0.206, 0.809), (1.073, 1.916)]:
        raised_panel(lo, hi, bottom, top)


# All faces of the hardware are closed. The lathe's local Y axis points
# towards the viewer after rotation. Rounded ends replace open cylinder cuts.
def boss(name, x, y, z, r, d, mat, side=-1, n=24):
    return lathe(
        name,
        x,
        y,
        z,
        [
            (0, r * 0.93),
            (0.14 * d, r),
            (0.70 * d, r),
            (0.94 * d, 0.94 * r),
            (d, 0.82 * r),
            (d, 0.60 * r),
        ],
        mat,
        n,
        (side * pi / 2, 0, 0),
    )


def screw(x, y, z, side=-1, angle=0.4):
    boss("Slotted screw", x, y, z, 0.0039, 0.00135, high, side, 12)
    box("Screw slot", x, y, z + side * 0.00143, 0.0057, 0.00089, 0.00042, patina, 0, (0, 0, angle))


def lever(x, y, z, side, way):
    # A turned neck, convex elbow and gently downturned, oval return.
    boss("Backplate collar", x, y, z, 0.031, 0.005, aged, side)
    boss("Polished rose", x, y, z + side * 0.004, 0.026, 0.007, burnished, side)
    boss("Spindle seat", x, y, z + side * 0.010, 0.019, 0.004, patina, side)
    lathe(
        "Spindle",
        x,
        y,
        z + side * 0.012,
        [
            (0, 0.016),
            (0.004, 0.017),
            (0.006, 0.015),
            (0.015, 0.012),
            (0.034, 0.012),
            (0.036, 0.014),
            (0.052, 0.014),
            (0.056, 0.010),
        ],
        burnished,
        20,
        (side * pi / 2, 0, 0),
    )
    # Cross-sections progress outwards along the arm, closing with a rounded cap.
    rings = [
        (-0.014, 0.005, 0, 0),
        (-0.012, 0.010, 0, 0),
        (-0.007, 0.014, 0, 0),
        (0.0, 0.015, 0, 0),
        (0.013, 0.014, 0, 0),
        (0.027, 0.0105, 0.0005, 0),
        (0.045, 0.010, 0.002, 0),
        (0.075, 0.011, 0.004, 0),
        (0.111, 0.014, 0.001, 0.001),
        (0.128, 0.014, -0.002, 0.003),
        (0.137, 0.012, -0.005, 0.006),
        (0.143, 0.009, -0.007, 0.009),
        (0.146, 0.005, -0.008, 0.011),
        (0.147, 0.002, -0.008, 0.012),
    ]
    vs, fs = [], []
    n = 20
    for i, (dx, r, dy, inset) in enumerate(rings):
        for k in range(n):
            t = tau * k / n
            vs.append((dx * way, dy + r * cos(t), side * (0.060 - inset + r * 0.86 * sin(t))))
            if i:
                a, b = i * n + k, i * n + (k + 1) % n
                fs.append((a - n, b - n, b, a))
    fs.extend([tuple(reversed(range(n))), tuple(range(len(vs) - n, len(vs)))])
    mesh("Lever grip", (x, y, z), vs, fs, burnished, closed=True, smooth=True)
    for dx in (0.023, 0.027):
        lathe(
            "Knurled band",
            x + dx * way,
            y + 0.0005,
            z + side * 0.06,
            [(-0.0013, 0.0108), (0, 0.012), (0.0013, 0.0108)],
            aged,
            16,
            (0, 0, pi / 2),
            0.9,
        )


def hinges(x, z):
    for y in (0.241, 1.053, 1.855):
        for i in (-1, 0, 1):
            cyl("Hinge barrel", x, y + i * 0.036, z, 0.009, 0.035, burnished if i else aged, 12)
        for h in (-0.055, 0.055):
            cyl("Hinge pin", x, y + h, z, 0.0105, 0.004, burnished, 12)


group("Entry door • lockset")
x = 3.51
box("Escutcheon bed", x, 0.995, 7.230, 0.083, 0.205, 0.008, patina, 0.003)
box("Lever plate", x, 0.995, 7.226, 0.076, 0.198, 0.009, burnished, 0.004)
box("Escutcheon reveal", x, 0.995, 7.221, 0.062, 0.181, 0.003, aged, 0.001)
lever(x, 1.027, 7.220, -1, 1)
for dx in (-0.024, 0.024):
    for dy in (-0.081, 0.081):
        screw(x + dx, 0.995 + dy, 7.2195, angle=(dx + dy) * 14)
boss("Key cylinder", x, 0.953, 7.219, 0.016, 0.004, high)
boss("Keyway", x, 0.957, 7.215, 0.004, 0.001, rubber, n=16)
box("Key slot", x, 0.950, 7.214, 0.004, 0.012, 0.002, rubber, 0.0008)
boss("Deadbolt rim", x, 1.196, 7.232, 0.044, 0.007, aged)
boss("Deadbolt face", x, 1.196, 7.227, 0.040, 0.013, burnished)
boss("Turn recess", x, 1.196, 7.215, 0.019, 0.004, patina)
boss("Thumb spindle", x, 1.196, 7.213, 0.014, 0.013, burnished)
box("Thumb turn", x, 1.196, 7.194, 0.053, 0.016, 0.025, high, 0.007, (0, 0, -0.12))
for dx in [-0.029, 0.029]:
    screw(x + dx, 1.196, 7.214, angle=dx * 21)
hinges(4.434, 7.222)
group("Entry door • viewer and letter plate")
boss("Viewer flange", 3.93, 1.538, 7.232, 0.024, 0.004, aged)
boss("Viewer rim", 3.93, 1.538, 7.23, 0.020, 0.008, high)
boss("Recessed optic", 3.93, 1.538, 7.222, 0.0143, 0.002, rubber)
boss("Glass lens", 3.93, 1.538, 7.221, 0.009, 0.003, "screen 20302e")
box("Letter plate shadow", 3.93, 0.922, 7.230, 0.338, 0.109, 0.009, patina, 0.004)
box("Letter plate frame", 3.93, 0.922, 7.224, 0.333, 0.103, 0.012, burnished, 0.005)
box("Letter slot", 3.93, 0.922, 7.217, 0.287, 0.072, 0.005, rubber, 0.002)
box("Flap", 3.93, 0.922, 7.213, 0.276, 0.062, 0.009, aged, 0.004)
box("Flap face", 3.93, 0.923, 7.208, 0.266, 0.052, 0.005, burnished, 0.002)
cyl("Flap pivot", 3.93, 0.956, 7.206, 0.007, 0.289, high, 16, (0, 0, pi / 2))
for dx in [-0.153, 0.153]:
    screw(3.93 + dx, 0.922, 7.218, angle=0.9)

group("Entry door • chain guard")
box("Chain keeper", 3.413, 1.389, 7.154, 0.043, 0.094, 0.021, aged, 0.005)
for y in (1.355, 1.423):
    screw(3.413, y, 7.143)
box("Keeper lug", 3.413, 1.389, 7.131, 0.019, 0.018, 0.032, burnished, 0.005)
box("Chain plate", 3.56, 1.401, 7.226, 0.196, 0.054, 0.015, burnished, 0.006)
box("Slide groove", 3.557, 1.401, 7.218, 0.151, 0.009, 0.006, patina, 0.002)
boss("Slide opening", 3.626, 1.401, 7.218, 0.011, 0.004, patina)
for dx in (-0.085, 0.085):
    screw(3.56 + dx, 1.415, 7.218)
    screw(3.56 + dx, 1.387, 7.218)
boss("Chain stud", 3.492, 1.401, 7.218, 0.010, 0.025, aged)


# Short interlocked oval links hanging in a U between the keeper and stud.
def chain(t):
    return Vector(
        (
            3.413 + 0.079 * t,
            1.389 + 0.012 * t - 0.074 * 4 * t * (1 - t),
            7.115 + 0.077 * t - 0.027 * sin(pi * t),
        )
    )


points = [chain(i / 160) for i in range(161)]
path = [points[0]]
for a, b in zip(points, points[1:]):
    if (b - path[-1]).length > 0.012:
        path.append(b)
for i, p in enumerate(path):
    aim = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
    up = aim.cross(Vector((-0.7, 0, 0.7))).normalized()
    if i % 2:
        up = up.cross(aim)
    ring = [p + aim * 0.009 * cos(k * tau / 14) + up * 0.005 * sin(k * tau / 14) for k in range(15)]
    pipe("Brass link", ring, 0.00168, burnished, 6)

group("Key shelf and hooks")
# Keep every piece within the strip between the side wall and the door lining.
box("Key ledge", 3.321, 0.994, 6.677, 0.119, 0.027, 0.488, oak, 0.006)
box("Backboard", 3.275, 1.034, 6.677, 0.026, 0.124, 0.489, trim, 0.005)
for z in (6.481, 6.873):
    box("Bracket", 3.306, 0.954, z, 0.072, 0.061, 0.027, trim, 0.006)
for z, t in [(6.597, 0.5), (6.643, -0.23)]:
    box("Key", 3.332, 1.011, z, 0.062, 0.005, 0.013, brass, 0.002, (0, t, 0))
box("Hook rail", 3.285, 1.685, 6.72, 0.049, 0.098, 0.678, oak)
for i in range(4):
    z = 6.46 + i * 0.164
    pipe("Hook", [(3.302, 1.68, z), (3.365, 1.63, z), (3.378, 1.672, z)], 0.006, brass)

box("Welcome mat", 3.930, 0.009, 6.696, 0.77, 0.018, 0.553, "tweed 756141")
for i in range(9):
    box("Ridge", 3.930, 0.02, 6.465 + i * 0.054, 0.703, 0.006, 0.014, "tweed 443523", 0)


for room_name, leaf, sign, strike in [
    ("Bedroom", "BedroomDoor", 1, 3.063),
    ("Washroom", "BathDoor", -1, 6.177),
]:
    room = bpy.data.collections[room_name]
    group(room_name + " • hardware")
    # Use the measured leaf rather than an independent handle position.
    bounds = bpy.data.objects[leaf].bound_box
    centre = -sum(b[1] for b in bounds) / 8
    pivot = min(b[0] for b in bounds)
    handle_x = max(b[0] for b in bounds) - 0.066
    hinges(pivot, centre + sign * 0.025)
    for y in (0.241, 1.053, 1.855):
        box("Hinge leaf", pivot + 0.008, y, centre + sign * 0.023, 0.081, 0.092, 0.004, aged, 0.0015)
    box("Latch keep", 4.782, 1.051, strike + sign * 0.002, 0.071, 0.152, 0.005, aged, 0.002)
    box("Strike opening", 4.773, 1.051, strike + sign * 0.005, 0.023, 0.041, 0.002, rubber, 0.001)
    for h in (0.993, 1.109):
        screw(4.78, h, strike + sign * 0.0045, sign)
    for side in (-1, 1):
        box("Latch plate", handle_x, 1.018, centre + side * 0.027, 0.068, 0.181, 0.012, aged, 0.005)
        box("Latch face", handle_x, 1.018, centre + side * 0.033, 0.061, 0.175, 0.004, burnished, 0.002)
        lever(handle_x, 1.051, centre + side * 0.035, side, -1)
        boss("Lock barrel", handle_x, 0.984, centre + side * 0.035, 0.014, 0.003, aged, side)
        box("Key slot", handle_x, 0.984, centre + side * 0.038, 0.004, 0.015, 0.002, rubber, 0.001)
        for y in (0.942, 1.093):
            screw(handle_x, y, centre + side * 0.035, side)

# Keep the source file in metres and preserve the shell's removable ceiling.
bpy.context.view_layer.update()
bpy.ops.file.pack_all()
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
print("Furnishings:", len(root.all_objects), "objects in", len(root.children), "room collections")
