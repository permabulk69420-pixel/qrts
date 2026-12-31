"""Create an editable scale reference from the same quads used by tools/pack.gd.
Run with Blender in background mode, passing shell.json and the output .blend after --.
"""

import bpy
import json
import sys
from pathlib import Path
from mathutils import Euler

source, destination = sys.argv[sys.argv.index("--") + 1 :]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
art = Path(__file__).resolve().parents[1] / "art"
batches = json.loads(Path(source).read_text())
groups = {}
materials = {}


def collection(name):
    group = bpy.data.collections.new(name)
    groups[name] = group
    scene.collection.children.link(group)


for label in (
    "Shell",
    "Doors and windows",
    "Ceiling and lintels",
    "Balcony",
    "Neighbouring buildings",
    "Furniture",
):
    collection(label)


def material(key, rgb):
    name = key.title() + " " + bytes(rgb).hex()
    if name in materials:
        return materials[name]
    mat = bpy.data.materials.new(name)
    tint = tuple((v / 255) ** 2.2 for v in rgb) + (1.0,)
    mat.diffuse_color = tint
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = tint
    if key == "frost":
        mat.diffuse_color = (0.52, 0.56, 0.53, 1.0)
        bsdf.inputs["Base Color"].default_value = mat.diffuse_color
        bsdf.inputs["Roughness"].default_value = 0.78
    elif key == "glass":
        bsdf.inputs["Alpha"].default_value = 0.15
        mat.diffuse_color = (0.38, 0.45, 0.44, 0.18)
        mat.surface_render_method = "DITHERED"
    elif key == "glow":
        bsdf.inputs["Emission Color"].default_value = tint
        bsdf.inputs["Emission Strength"].default_value = 2.0
    elif key != "facade":
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(art / (key + ".jpg")), check_existing=True)
        tex.location = (-920, 300)
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.location = (-450, 320)
        mix.inputs[0].default_value = 1
        mix.inputs[2].default_value = tuple(v * 2.23 for v in tint[:3]) + (1.0,)
        link(tex.outputs["Color"], mix.inputs[1])
        link(mix.outputs[0], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.43 if key in ("tile", "iron") else 0.79
    materials[name] = mat
    return mat


for name, (surfaces, _) in batches.items():
    if name in ("BalconyReturn", "BalconySides"):
        continue
    verts, faces, indices, uv, lm, slots = [], [], [], [], [], []
    for key, values in surfaces.items():
        for k in range(0, len(values), 64):
            mat = material(key, tuple(map(int, values[k + 13 : k + 16])))
            if mat not in slots:
                slots.append(mat)
            start = len(verts)
            for i in range(k, k + 64, 16):
                x, y, z = values[i : i + 3]
                if i == k + 48 and verts[-1] == (x, -z, y):
                    break
                verts.append((x, -z, y))
                uv.append((values[i + 9], 1 - values[i + 10]))
                lm.append((values[i + 11], 1 - values[i + 12]))
            faces.append(tuple(range(start, len(verts))))
            indices.append(slots.index(mat))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for mat in slots:
        mesh.materials.append(mat)
    for poly, index in zip(mesh.polygons, indices):
        poly.material_index = index
    for label, coords in [("UVMap", uv), ("Baked light", lm)]:
        layer = mesh.uv_layers.new(name=label)
        for item, pt in zip(layer.data, coords):
            item.uv = pt
    mesh.uv_layers.active_index = 0
    mesh.uv_layers[0].active_render = True
    if name in ("Ceiling", "Lintels"):
        where = "Ceiling and lintels"
    elif name in ("Slider", "BedroomDoor", "BathDoor", "Glazing", "Entry"):
        where = "Doors and windows"
    elif name == "Balcony":
        where = "Balcony"
    elif name in ("Courtyard", "NorthCourt"):
        where = "Neighbouring buildings"
    else:
        where = "Shell"
    obj = bpy.data.objects.new(name, mesh)
    groups[where].objects.link(obj)

# Cutaway on open. Restore these two collections to see the full model.
for group in ("Ceiling and lintels", "Neighbouring buildings"):
    bpy.context.view_layer.layer_collection.children[group].hide_viewport = True
bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[
    "Furniture"
]
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            view = area.spaces.active
            view.region_3d.view_location = (4.10, -2.9, 1.0)
            view.region_3d.view_distance = 13.5
            view.region_3d.view_rotation = Euler((0.41, 0.0, -0.23)).to_quaternion()
            view.region_3d.view_perspective = "ORTHO"
            view.shading.color_type = "MATERIAL"
            view.shading.show_cavity = True
            view.shading.cavity_type = "BOTH"
            view.overlay.show_floor = False
            view.overlay.show_axis_x = False
            view.overlay.show_axis_y = False
            view.clip_start = 0.01
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(Path(destination).absolute()), compress=True)
