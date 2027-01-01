"""Parametric apartment. Run from repo root. X east, Y up, +Z toward entry, in metres."""

from collections import defaultdict
from pathlib import Path
import sys, ctypes, math, random, json
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from prop_bake import Props

out = Path(sys.argv[1])
rng = random.Random(710)
X, Y, Z = np.eye(3)
geometry = defaultdict(lambda: defaultdict(list))
bodies = defaultdict(list)
facets = []
part = "Floor"
repeat = dict(
    oak=1.47,
    plaster=3.25,
    boards=1.8,
    tile=2.15,
    carpet=0.92,
    vinyl=2.6,
    enamel=1.6,
    concrete=3.0,
    iron=0.65,
    paper=2.55,
)
# Hex is the nominal diffuse colour before the illumination pass.
plaster = "plaster bdae92"
ceiling = "plaster bbb4a0"
wood = "oak 694b36"
edge = "oak 473221"
cream = "enamel d2c9af"
rubber = "enamel 231e1b"
brass = "iron b19260"
metal = "enamel 8f8b7b"
white = "enamel f1ead1"
green = "tile 8a9b88"
h = 2.58


def face(o, u, v, paint, shadow=True):
    mat, tint = paint.split()
    f = [o, u, v, tint, None, shadow]
    if mat not in ("facade", "glow", "frost"):
        facets.append(f)
    geometry[part][mat].append(f)


def block(p, size, paint, solid=False, shadow=True):
    p, s = np.array(p), np.array(size)
    if solid:
        bodies[part].append([*p, *s])
    for i in range(3):
        a, b, c = np.roll(np.eye(3) * s, -i, axis=0)
        # Keep the wood grain along the longer side of mouldings.
        # The finer oak grain on the doors runs along the V texture axis.
        along_v = part in ("Casings", "Lintels", "BedroomDoor", "BathDoor")
        if (paint.startswith("oak") or paint.startswith("iron")) and (b.dot(b) < c.dot(c)) != along_v:
            b, c = c, -b
        for sign in (-1, 1):
            face(p + (a * sign - b * sign - c) * 0.5, b * sign, c, paint, shadow)


def bar(axis, start, end, z, lo, hi, depth, paint, solid=False, shadow=True):
    pos = [(start + end) * 0.5, (lo + hi) * 0.5, z]
    dims = [end - start, hi - lo, depth]
    if axis:
        pos.reverse()
        dims.reverse()
    block(pos, dims, paint, solid, shadow)


def tube(p, axis, length, r, paint, steps=12, shadow=False):
    # Open ends go inside other geometry.
    a = np.eye(3)[axis]
    b = np.eye(3)[(axis + 1) % 3]
    c = np.eye(3)[(axis + 2) % 3]
    for i in range(steps):

        def point(j):
            t = j * math.tau / steps
            return np.array(p) - a * length * 0.5 + (b * math.cos(t) + c * math.sin(t)) * r

        face(point(i), point(i + 1) - point(i), a * length, paint, shadow)


def floor(x1, x2, z1, z2, paint):
    face(np.array([x1, 0, z2]), X * (x2 - x1), -Z * (z2 - z1), paint)


floor(-0.08, 4.74, -0.08, 4.24, "carpet 817f64")
floor(4.74, 8.28, -0.08, 4.24, "carpet 91776a")
floor(-0.08, 3.19, 4.24, 7.28, "vinyl ab8e67")
floor(3.19, 4.74, 4.24, 7.28, "boards 826247")
floor(4.74, 8.28, 4.24, 7.28, green)
bodies[part].append([4.1, -0.1, 3.6, 8.4, 0.2, 7.4])
part = "Ceiling"
face(np.array([-0.08, h, -0.08]), X * 8.36, Z * 7.36, ceiling)


# Every partition is solid. Separate lintels let the cutaway show circulation.
def wall(axis, a, b, z, paint=plaster):
    global part
    part = "Walls"
    bar(axis, a, b, z, 0, h, 0.14, paint, True)
    part = "Trim"
    for sign in (-1, 1):
        for lo, hi, d, mat in [
            (0, 0.105, 0.022, edge),
            (0.024, 0.095, 0.030, wood),
            (0.096, 0.116, 0.018, wood),
            (h - 0.068, h, 0.045, cream),
            (h - 0.087, h - 0.068, 0.024, plaster),
        ]:
            bar(axis, a, b, z + sign * (0.069 + d * 0.5), lo, hi, d, mat)


def lintel(axis, a, b, z, low=2.09):
    global part
    part = "Lintels"
    bar(axis, a, b, z, low, h, 0.14, plaster, True)
    for sign in (-1, 1):
        bar(axis, a, b, z + sign * 0.0915, h - 0.068, h, 0.045, cream)
        bar(axis, a, b, z + sign * 0.081, h - 0.087, h - 0.068, 0.024, plaster)


def frame(axis, a, b, z, head=2.09, entrance=False):
    global part
    lintel(axis, a, b, z, head)
    # Lining and stops run continuously into the head, leaving a shadow gap
    # around the closed slab. The planted casings cover the ends of the skirting.
    sides = (-1,) if entrance else (-1, 1)
    for e, inward in ((a, 1), (b, -1)):
        part = "Casings"
        centre = e + inward * 0.011
        bar(axis, centre - 0.012, centre + 0.012, z, 0, head - 0.023, 0.154, wood, True)
        if entrance:
            bar(axis, e - 0.019, e + 0.019, z + 0.054, 0, head - 0.022, 0.036, edge)
        elif axis and z == 4.74:
            bar(axis, e - 0.034, e + 0.034, z - 0.017, 0.012, head - 0.022, 0.026, wood)
    part = "Lintels"
    bar(axis, a, b, z, head - 0.023, head, 0.154, wood)
    if axis and z == 4.74:
        bar(axis, a + 0.034, b - 0.034, z - 0.017, head - 0.034, head - 0.023, 0.026, wood)
    for s in sides:
        # Keep the trim proud of the bathroom's tile wainscot.
        tile = axis and z == 4.74 and a > 5 and s > 0
        depth = 0.121 if tile else 0.097
        outer = "oak 78563a"
        for e, inward in ((a, 1), (b, -1)):

            def run(lo, hi, back, front, y0, y1, finish):
                x1, x2 = sorted((e - inward * lo, e - inward * hi))
                bar(axis, x1, x2, z + s * (back + front) / 2, y0, y1, front - back, finish)

            part = "Casings"
            run(-0.017, 0.069, 0.068, depth, 0.145, head - 0.015, wood)
            run(-0.016, -0.004, depth, depth + 0.008, 0.145, head - 0.015, outer)
            run(0.044, 0.069, depth, depth + 0.009, 0.145, head - 0.015, edge)
            run(0.048, 0.064, depth + 0.009, depth + 0.016, 0.145, head - 0.015, outer)
            run(-0.019, 0.074, 0.068, depth + 0.017, 0, 0.139, wood)
            run(-0.019, 0.074, 0.068, depth + 0.019, 0.139, 0.148, outer)
        part = "Lintels"
        for lo, hi, back, front, finish in [
            (-0.015, 0.063, 0.068, depth, wood),
            (-0.015, -0.003, depth, depth + 0.008, outer),
            (0.040, 0.063, depth, depth + 0.008, edge),
            (0.045, 0.060, depth + 0.008, depth + 0.016, outer),
        ]:
            bar(
                axis,
                a - 0.069,
                b + 0.069,
                z + s * (back + front) / 2,
                head + lo,
                head + hi,
                front - back,
                finish,
            )
    part = "Casings"
    bar(axis, a + 0.022, b - 0.022, z, 0.001, 0.009, 0.15, edge)
    bar(axis, a + 0.022, b - 0.022, z, 0.009, 0.012, 0.128, wood)
    for dz in (-0.057, 0.057):
        bar(axis, a + 0.022, b - 0.022, z + dz, 0.012, 0.014, 0.009, brass)


# The kitchen and hall form a circuit. The bedroom's north wall is uninterrupted.
wall(1, -0.14, 7.34, -0.07)
wall(0, 0, 1.02, -0.07)
wall(0, 3.66, 8.2, -0.07)
wall(1, -0.14, 0.89, 8.27)
wall(1, 3.21, 7.34, 8.27)
wall(0, 0, 3.40, 7.27)
wall(0, 4.46, 8.2, 7.27)
wall(1, 0, 3.04, 4.74, "paper b6a386")
wall(1, 4.08, 4.17, 4.74)
wall(0, 0, 0.58, 4.24)
wall(0, 1.62, 3.26, 4.24)
wall(0, 4.67, 8.2, 4.24)
wall(1, 4.31, 5.16, 3.19)
wall(1, 6.20, 7.2, 3.19)
wall(1, 4.31, 5.16, 4.74)
wall(1, 6.20, 7.2, 4.74)
frame(0, 0.58, 1.62, 4.24)
frame(1, 5.16, 6.2, 3.19)
frame(1, 5.16, 6.2, 4.74)
frame(1, 3.04, 4.08, 4.74)
frame(0, 3.40, 4.46, 7.27, entrance=True)
# Bath dado, aged enamel border, sealed floor and vent.
part = "Bathroom"
for axis, a, b, z, side in [
    (0, 4.81, 8.2, 4.31, 1),
    (0, 4.81, 8.2, 7.2, -1),
    (1, 4.31, 7.2, 8.2, -1),
    (1, 4.31, 5.11, 4.81, 1),
    (1, 6.25, 7.2, 4.81, 1),
]:
    bar(axis, a, b, z + side * 0.018, 0.0, 1.68, 0.037, "tile a6b4a1")
    bar(axis, a, b, z + side * 0.02, 1.68, 1.74, 0.04, "enamel 415a52")
    bar(axis, a, b, z + side * 0.022, 1.74, 1.765, 0.045, cream)
    bar(axis, a, b, z + side * 0.023, 0, 0.09, 0.046, "enamel 485650")
block((7.25, 2.16, 4.335), (0.48, 0.29, 0.057), metal)
block((7.25, 2.16, 4.367), (0.42, 0.24, 0.013), rubber)
for i in range(10):
    block((7.25, 2.055 + 0.023 * i, 4.38), (0.4, 0.009, 0.023), cream, shadow=False)
for x in (7.91, 8.05):
    tube((x, h / 2, 7.074), 1, h, 0.038, "iron 817762")
    for y in (0.18, 1.18, 2.3):
        tube((x, y, 7.074), 1, 0.055, 0.049, metal)
        block((x, y, 7.147), (0.06, 0.046, 0.1), metal)
# Inset drain with a slotted grate, shutoff and exposed ceramic pipe collars.
block((7.53, 0.003, 5.25), (0.175, 0.006, 0.175), metal, shadow=False)
for i in range(8):
    block((7.53, 0.0064, 5.188 + i * 0.017), (0.128, 0.001, 0.009), rubber, shadow=False)
for x in (7.91, 8.05):
    tube((x, 0.057, 7.074), 1, 0.112, 0.065, metal)
    tube((x, 1.07, 6.99), 2, 0.164, 0.025, brass)
    block((x, 1.07, 6.9), (0.094, 0.023, 0.022), "iron 8b4941")

# Alternating wall finishes in wet areas, old socket plates, switches.
part = "Kitchen"
for axis, a, b, z, side in [(1, 4.33, 7.19, 0, 1), (0, 0, 3.12, 7.2, -1)]:
    bar(axis, a, b, z + side * 0.01, 0.13, 1.47, 0.021, "tile c4b898")
    bar(axis, a, b, z + side * 0.014, 1.47, 1.512, 0.03, wood)
part = "Electrics"
for x, y, z, side in [
    (0.56, 0.31, 0.0, 1),
    (6.9, 0.31, 0, 1),
    (3.02, 0.31, 4.17, -1),
    (2.55, 1.14, 7.177, -1),
    (0.46, 1.14, 7.177, -1),
    (4.59, 1.24, 7.2, -1),
    (5.13, 1.23, 4.17, -1),
    (0.33, 1.23, 4.17, -1),
    (4.16, 0.34, 0, 1),
]:
    block((x, y, z + 0.009 * side), (0.137, 0.088, 0.02), cream)
    for dx in (-0.032, 0.032):
        if y > 1.2:
            block((x + dx, y, z + 0.023 * side), (0.033, 0.046, 0.015), white, shadow=False)
        else:
            for offset in (-0.009, 0.009):
                block(
                    (x + dx + offset, y, z + 0.021 * side),
                    (0.005, 0.016, 0.003),
                    rubber,
                    shadow=False,
                )

part = "Entry"
# Early push-to-talk intercom and surface-mounted conduit beside the entry.
block((4.635, 1.42, 6.72), (0.076, 0.30, 0.158), edge)
block((4.59, 1.42, 6.72), (0.051, 0.288, 0.149), "enamel b4a488")
for i in range(7):
    block((4.563, 1.451 + i * 0.012, 6.72), (0.006, 0.006, 0.098), rubber, shadow=False)
for i in range(3):
    block((4.554, 1.315, 6.677 + i * 0.043), (0.025, 0.038, 0.031), cream, shadow=False)
block((4.559, 1.377, 6.75), (0.015, 0.011, 0.018), "enamel 66362a")
tube((4.65, 2.07, 6.725), 1, 1.015, 0.009, cream)
# Structural backing. The fielded joinery and closed hardware are Blender meshes.
block((3.93, 1.039, 7.286), (1.002, 2.046, 0.050), "oak 523525")
bodies[part].append([3.93, 1.039, 7.271, 1.002, 2.046, 0.080])
# Keep the small perimeter reveal opaque, even at grazing angles.
block((3.93, 1.045, 7.325), (1.061, 2.09, 0.019), rubber)
# Two inward-swinging doors, modelled at their open rest angles.
for name, hinge_x, z0 in [("BedroomDoor", 4.836, 4.032), ("BathDoor", 4.86, 5.208)]:
    part = name
    bar(0, hinge_x, hinge_x + 0.988, z0, 0.021, 2.063, 0.045, "oak 70533e", True, False)
    for s in (-1, 1):
        for x in (hinge_x + 0.107, hinge_x + 0.854):
            block((x, 1.04, z0 + s * 0.025), (0.022, 1.81, 0.009), wood, shadow=False)
        for y in (0.14, 0.804, 1.938):
            block((hinge_x + 0.4805, y, z0 + s * 0.025), (0.747, 0.022, 0.009), wood, shadow=False)


# Both sets of opaque panes share an etched surface.
def window(axis, a, b, z, sill, head):
    global part
    lintel(axis, a, b, z, head)
    part = "Glazing"
    if sill:
        bar(axis, a, b, z, 0, sill, 0.14, plaster, True)
        bar(axis, a - 0.064, b + 0.064, z - 0.058, sill - 0.025, sill + 0.022, 0.325, wood)
        bar(axis, a - 0.042, b + 0.042, z - 0.089, sill - 0.093, sill - 0.02, 0.11, edge)
        bar(axis, a, b, z - 0.087, 0, 0.115, 0.04, wood)
    bodies[part].append(
        [z, (head + sill) / 2, (a + b) / 2, 0.08, head - sill, b - a]
        if axis
        else [(a + b) / 2, (head + sill) / 2, z, b - a, head - sill, 0.08]
    )
    mid = (a + b) * 0.5
    for y in (sill + 0.036, head - 0.036):
        bar(axis, a, b, z, y - 0.036, y + 0.036, 0.14, metal)
    for x in (a + 0.03, b - 0.03):
        bar(axis, x - 0.032, x + 0.032, z, sill, head, 0.13, "enamel 686357")
    for left, right, offset in ((a + 0.056, mid - 0.019, 0.024), (mid + 0.019, b - 0.056, -0.024)):
        if not axis and left > mid:
            part = "Slider"
            bar(
                axis,
                mid - 0.032,
                mid + 0.032,
                z - 0.017,
                sill + 0.071,
                head - 0.071,
                0.077,
                "enamel 686357",
            )
        if axis and left > mid:
            bar(axis, mid - 0.032, mid + 0.032, z, sill, head, 0.13, "enamel 686357")
        for x in (left + 0.015, right - 0.015):
            bar(axis, x - 0.015, x + 0.015, z + offset, sill + 0.065, head - 0.065, 0.045, cream)
            bar(axis, x - 0.023, x + 0.023, z + offset, sill + 0.06, head - 0.06, 0.018, rubber)
        for y in (sill + 0.09, head - 0.09):
            bar(axis, left, right, z + offset, y - 0.021, y + 0.021, 0.039, cream)
        if axis:
            face(
                np.array([z + offset, sill + 0.109, left + 0.03]),
                Z * (right - left - 0.06),
                Y * (head - sill - 0.218),
                "frost ffffff",
            )
        else:
            face(
                np.array([left + 0.03, sill + 0.109, z + offset]),
                X * (right - left - 0.06),
                Y * (head - sill - 0.218),
                "frost ffffff",
            )
    if axis:
        bar(1, a, b, z - 0.055, 1.885, 1.928, 0.052, metal)
        bar(1, mid - 0.02, mid + 0.02, z - 0.082, 1.26, 1.44, 0.047, brass)
    else:
        # Both sides of the slider have a protruding grip.
        for side in (-1, 1):
            for y in (0.91, 1.17):
                block((mid + 0.047, y, z + side * 0.081), (0.038, 0.033, 0.103), metal)
            block((mid + 0.047, 1.04, z + side * 0.13), (0.032, 0.293, 0.031), rubber)
    part = "Lintels"
    bar(
        axis,
        a - 0.14,
        b + 0.14,
        z + (0.137 if not axis else -0.137),
        head + 0.041,
        head + 0.088,
        0.082,
        edge,
    )


window(0, 1.02, 3.66, -0.07, 0, 2.32)
window(1, 0.89, 3.21, 8.27, 0.835, 2.26)

caps = set()
part = "Ceiling"


def disc(x, y, z, r, mat):
    for i in range(32):
        # Triangle fan via radial strips. The narrow strips meet under the shade.
        t0, t1 = math.tau * i / 32, math.tau * (i + 1) / 32
        o = np.array([x + r * math.cos(t0), y, z + r * math.sin(t0)])
        u = np.array([x + r * math.cos(t1), y, z + r * math.sin(t1)]) - o
        v = np.array([x, y, z]) - o - u * 0.5
        face(o, u, v, mat, False)
        caps.add(id(geometry[part][mat.split()[0]][-1]))


for x, z, c in [
    (1.53, 5.76, "ffe1b6"),
    (6.47, 5.72, "d7ece1"),
    (3.91, 6.25, "ffd79f"),
    (2.23, 2.45, None),
    (6.52, 2.24, None),
]:
    tube((x, 2.548, z), 1, 0.064, 0.191, metal, 32, True)
    tube((x, 2.524, z), 1, 0.028, 0.207, edge, 32, True)
    disc(x, 2.512, z, 0.207, edge)
    shade = ("glow " + c) if c else cream
    tube((x, 2.482, z), 1, 0.06, 0.184, shade, 32)
    tube((x, 2.453, z), 1, 0.011, 0.186, metal, 32)
    disc(x, 2.449, z, 0.182, shade)
    tube((x, 2.435, z), 1, 0.034, 0.016, brass, 12)
    block((x, 2.416, z), (0.022, 0.009, 0.022), metal, shadow=False)

# Balcony geometry lives exclusively in the outside scene.
part = "Balcony"
bar(0, -0.03, 4.71, -0.9, -0.169, 0, 1.54, "concrete 908e83", True)
for x in (0.02, 4.66):
    bar(1, -1.67, -0.14, x, 0, 1.05, 0.095, "concrete 817967", True)
    bar(1, -1.67, -0.14, x, 1.05, 1.105, 0.138, "iron 584638")
for y in (0.125, 0.91, 1.04):
    bar(0, 0.02, 4.66, -1.61, y, y + 0.051, 0.064, "iron 5e4b38")
for i in range(33):
    x = 0.06 + i * 0.142
    bar(0, x - 0.012, x + 0.012, -1.61, 0.15, 1.064, 0.026, "iron 635548")
bodies[part].append([2.34, 0.73, -1.61, 4.6, 1.46, 0.12])
part = "BalconyReturn"
# Closed interior proxy on the far side of the slider, used outside only.
for a, b in ((-0.13, 1.02), (3.66, 4.76)):
    bar(0, a, b, -0.07, 0, 2.85, 0.14, "concrete a39983", True)
bar(0, 1.02, 3.66, -0.07, 2.32, 2.85, 0.14, "concrete 9f9583")
# Solid continuation of the building beyond the balcony, on either side.
for a, b in [(-16, -0.11), (4.74, 32)]:
    bar(0, a, b, -0.057, -16, 16, 0.12, "facade 8b8375")
for top, bottom in [(17, 2.6), (-0.14, -16)]:
    bar(0, -0.14, 4.80, -0.07, bottom, top, 0.14, "facade 8b8375")
bar(0, -0.13, 4.77, -0.91, 2.65, 2.78, 1.83, "concrete 847e73")
bodies[part].append([2.34, 1.25, -0.07, 2.64, 2.5, 0.14])
for delta in (0, 2.58):
    bar(0, 1.021 + delta, 1.081 + delta, -0.07, 0, 2.32, 0.14, metal)
for y in (0.0, 2.25):
    bar(0, 1.02, 3.66, -0.07, y, y + 0.07, 0.14, metal)
face(np.array([1.05, 0, -0.055]), X * 1.29, Y * 2.32, "frost ffffff")
for x in (0.33, 4.43):
    tube((x, 1.4, -0.27), 1, 2.8, 0.051, "iron 726049")
    for y in (0.14, 1.95):
        tube((x, y, -0.27), 1, 0.10, 0.064, metal)


# Distant architecture. Only the visible front faces are generated.
def apartments(axis, offset, start, end, stories, basecolor):
    def panel(a, b, bottom, top, extrude, color):
        if axis:
            o = np.array([offset + (-extrude if offset > 0 else extrude), bottom, a])
            u = Z
        else:
            o = np.array([a, bottom, offset + extrude])
            u = X
        face(o, u * (b - a), Y * (top - bottom), "facade " + color)

    panel(start, end, -23, stories * 3.1, 0, basecolor)
    panel(start - 0.06, end + 0.06, stories * 3.1, stories * 3.1 + 0.21, 0.15, "544f4a")
    for side in (start, end):
        if axis:
            face(
                np.array([offset, -23.0, side]),
                X * float(7 if offset > 0 else -7),
                Y * (23 + stories * 3.1),
                "facade 6f6a60",
            )
        else:
            face(np.array([side, -23.0, offset]), -Z * 12, Y * (23 + stories * 3.1), "facade 6c6a60")
    for i in range(-5, stories):
        y = i * 3.1
        panel(start, end, y, y + 0.14, 0.025, "67635e")
        panel(start, end, y + 0.14, y + 0.23, 0.04, "afa599")
        for j in range(start + 1, end - 2, 3):
            panel(j - 0.23, j + 2.04, y + 0.54, y + 2.68, 0.04, "716c62")
            panel(j - 0.13, j + 1.94, y + 0.66, y + 2.65, 0.053, "b5ab94")
            tone = rng.choice(
                ["a0957c", "4a4a48", "373936", "5e615b", "313533", "484844", "585859", "756a58"]
            )
            panel(j - 0.08, j + 1.87, y + 0.72, y + 2.56, 0.07, "514d48")
            panel(j, j + 1.78, y + 0.82, y + 2.48, 0.13, tone)
            if rng.random() < 0.72:
                panel(
                    j,
                    j + rng.uniform(0.3, 1.21),
                    y + 0.83,
                    y + 2.47,
                    0.14,
                    rng.choice(["6f6657", "c0b59d", "766f66", "988e7c"]),
                )
            if rng.random() < 0.22:
                for t in range(7):
                    panel(j, j + 1.78, y + 1.88 - 0.107 * t, y + 1.954 - 0.107 * t, 0.15, "89877e")
            if (j - start) % 9 == 4:
                panel(j - 0.28, j + 2.01, y + 0.02, y + 0.63, 0.077, "595756")
                panel(j - 0.35, j + 2.08, y + 0.23, y + 0.38, 1.11, "595551")
                panel(j - 0.35, j + 2.08, y + 0.37, y + 0.43, 1.13, "b0aa9c")
                panel(j - 0.35, j + 2.08, y + 1.34, y + 1.40, 1.13, "454746")
                for k in range(13):
                    x = j - 0.323 + k * 0.194
                    panel(x, x + 0.042, y + 0.42, y + 1.34, 1.14, "4f4d46")
            for dx in (-0.03, 0.76, 1.76):
                panel(j + dx, j + dx + 0.052, y + 0.8, y + 2.51, 0.16, "978c79")
            panel(j - 0.027, j + 1.81, y + 1.96, y + 2.01, 0.17, "988f80")
            panel(j - 0.17, j + 1.97, y + 0.67, y + 0.77, 0.22, "b8b2a1")
    for j in range(start + 3, end, 9):
        panel(j - 0.16, j + 0.024, -20, 3.1 * stories, 0.2, "777068")
        panel(j - 0.11, j + 0.001, -20, 3.1 * stories, 0.21, "92897d")


part = "NorthCourt"
apartments(0, -21, -19, -4, 3, "968b7a")
apartments(0, -24, -4, 11, 2, "898571")
apartments(0, -19, 11, 29, 4, "928779")
part = "Courtyard"
apartments(1, 24, -25, 18, 3, "968171")
# Close the pedestrian court below the street and at its west side.
part = "BalconySides"
apartments(1, -12, -24, 3, 4, "787571")
face(np.array([-60, -14, 50]), X * 120, -Z * 120, "facade 797864")


# Pack separate charts, including sub-texel trim faces. Two pixels of edge dilation.
def pack(size, density):
    charts = []
    for f in facets:
        w, h = [max(1, math.ceil(np.linalg.norm(side) * density)) for side in f[1:3]]
        charts.append((w, h, f))
    x = y = row = 0
    for w, h, f in sorted(charts, key=lambda c: -c[1]):
        if x + w + 4 > size:
            x = 0
            y += row
            row = 0
        if y + h + 4 > size:
            return False
        f[4] = (x + 2, y + 2, w, h)
        x += w + 4
        row = max(row, h + 4)
    return True


def illuminate(size):
    for density in range(64, 12, -2):
        if pack(size, density):
            break
    else:
        raise RuntimeError("Light atlas full")
    print(len(facets), "charts,", density, "texels/m", flush=True)
    data = np.array([[*o, *u, *v, *chart, cast] for o, u, v, _, chart, cast in facets], np.float32)
    light = np.zeros((size, size, 3), np.float32)
    sampler = ctypes.CDLL(str(out / "bake.so")).bake
    props = Props(out)
    ptr, integer = ctypes.c_void_p, ctypes.c_int
    sampler.argtypes = [ptr, integer, ptr, integer, ptr, integer, ptr, integer, ptr]
    sampler.restype = None
    sampler(
        data.ctypes.data,
        len(facets),
        light.ctypes.data,
        size,
        props.shadow.ctypes.data,
        len(props.shadow),
        props.samples.ctypes.data,
        len(props.samples),
        props.light.ctypes.data,
    )
    props.save(out)
    noise = np.random.default_rng(507)
    for o, u, v, tint, (x, y, w, height), shadow in facets:
        h = height
        tile = light[y : y + h, x : x + w]
        if max(w, h) > 6:
            tile = gaussian_filter(tile, (1.0, 1.0, 0))
        # Dye variation, water ingress and edge dirt baked with the illumination.
        if min(w, h) > 26:
            b, a = np.mgrid[0:h, 0:w]
            px, py, pz = (
                o[:, None, None]
                + u[:, None, None] * ((a + 0.5) / w)
                + v[:, None, None] * ((b + 0.5) / h)
            )

            def band(sigma):
                d = gaussian_filter(noise.normal(size=(h, w)), sigma)
                return d / (d.std() + 1e-6)

            mottled = 0.49 * band(10) + 0.33 * band(3) + 0.26 * band(0.6)
            scale = 1.0 + 0.046 * mottled
            if tint in ("817f64", "91776a"):
                scale += 0.126 * band(20) + 0.035 * band(2)
                # Muted track marks and aged edges in the carpet pile.
                edge = np.minimum(
                    np.abs(pz - 4.24), np.minimum(abs(px - 4.74), np.minimum(abs(px), abs(px - 8.2)))
                )
                scale -= 0.16 * np.exp(-edge * 6)
            if tint in ("a6b4a1", "8a9b88", "bdae92", "b6a386", "bbb4a0", "c4b898"):
                wet = np.exp(-abs(8.03 - px) * 1.8 - abs(7.07 - pz) * 1.55)
                wet += 0.63 * np.exp(-abs(6.85 - px) * 1.4 - abs(4.35 - pz) * 5)
                wet += 0.53 * np.exp(-abs(0.04 - px) * 8 - abs(0.02 - pz) * 2)
                wet *= 0.4 + 0.66 * np.exp(-abs(py - 2.47) * 4) + 0.8 * np.exp(-abs(py) * 3)
                scale -= np.clip(wet * 1.07 + (0.15 + wet * 0.3) * mottled - 0.24, 0, 0.68)
            if tint == "bdae92" and abs(u[1]) + abs(v[1]) > 1.9:
                # A lighter rectangle and nail holes where a frame used to hang.
                if np.all(abs(px) < 0.01):
                    patch = (abs(pz - 1.86) < 0.49) & (abs(py - 1.56) < 0.344)
                    scale += patch * 0.145
                    scale -= (np.hypot(pz - 1.86, py - 1.88) < 0.02) * 0.56
                scale -= 0.13 * np.exp(-abs(py - 0.14) * 7)
            tile = tile * np.clip(scale, 0.14, 1.37)[:, :, None]
        light[y - 2 : y + h + 2, x - 2 : x + w + 2] = np.pad(tile, ((2, 2), (2, 2), (0, 0)), mode="edge")
    Image.fromarray(np.clip(np.sqrt(light) * 106, 0, 255).astype("uint8")).save("art/irradiance.png")


def export(size):
    batches = {}
    for name, surfaces in geometry.items():
        meshes = {}
        for material, faces in surfaces.items():
            vertices = []
            for quad in faces:
                o, u, v, tint, chart, cast = quad
                x, y, w, h = chart or (0, 0, 1, 1)
                normal = np.cross(u, v)
                normal /= np.linalg.norm(normal)
                tangent = u / np.linalg.norm(u)
                su, sv = [np.linalg.norm(t) / repeat.get(material, 1) for t in (u, v)]
                for a, b in [(0, 0), (1, 0), (1, 1), (0, 1)]:
                    point = o + u * (0.5 if b and id(quad) in caps else a) + v * b
                    vertices.extend(
                        [
                            *point,
                            *normal,
                            *tangent,
                            a * su,
                            b * sv,
                            (x + a * w) / size,
                            (y + b * h) / size,
                            *bytes.fromhex(tint),
                        ]
                    )
            meshes[material] = np.round(np.array(vertices), 6).tolist()
        batches[name] = [meshes, bodies[name]]
    (out / "shell.json").write_text(json.dumps(batches, separators=(",", ":")))


if "--shell-only" in sys.argv:
    assert pack(2048, 48)
else:
    illuminate(2048)
export(2048)
