"""Read evaluated Blender meshes and UVs. Keeps the .blend fully editable."""

import bpy
import bmesh
import numpy as np
from collections import defaultdict
import sys, json
from pathlib import Path

destination = Path(sys.argv[sys.argv.index("--") + 1])
surfaces = defaultdict(list)
physics = defaultdict(list)
deps = bpy.context.evaluated_depsgraph_get()


def read(items, field, count, dtype=np.float32):
    data = np.empty(len(items) * count, dtype=dtype)
    items.foreach_get(field, data)
    return data.reshape(-1, count)


for room in bpy.data.collections["Furniture"].children:
    for source in room.all_objects:
        if source.get("collider"):
            x, y, z = source.location
            w, d, h = source.scale
            physics[room.name].append([x, z, -y, w * 2, h * 2, d * 2])
            continue
        if source.type != "MESH" or source.hide_render:
            continue
        evaluated = source.evaluated_get(deps)
        m = evaluated.to_mesh()
        if m.materials[0].get("finish") == "brass":
            # These parts are backface-culled in the game. Reject holes,
            # inconsistent winding and inside-out solids before baking.
            solid = bmesh.new()
            solid.from_mesh(m)
            if (
                any(not e.is_manifold or not e.is_contiguous for e in solid.edges)
                or solid.calc_volume(signed=True) <= 0
            ):
                raise ValueError(f"Check closed hardware and outward normals on {source.name}")
            solid.free()
        m.calc_loop_triangles()
        matrix = np.asarray(evaluated.matrix_world, dtype=np.float32)[[0, 2, 1], :]
        matrix[2] *= -1
        pos = read(m.vertices, "co", 3) @ matrix[:, :3].T + matrix[:, 3]
        coords = pos[read(m.loops, "vertex_index", 1, np.int32).ravel()]
        normals = read(m.corner_normals, "vector", 3) @ np.linalg.inv(matrix[:, :3])
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-7)
        uv = read(m.uv_layers.active.data, "uv", 2)
        uv[:, 1] = 1 - uv[:, 1]
        triangles = read(m.loop_triangles, "loops", 3, np.int32)
        if np.linalg.det(matrix[:, :3]) < 0:
            triangles = triangles[:, [0, 2, 1]]
        indices = read(m.loop_triangles, "material_index", 1, np.int32).ravel()
        for index, mat in enumerate(m.materials):
            if source.name.startswith(
                (
                    "Recessed grip",
                    "Tin lid",
                    "Pin",
                    "Label",
                    "Spine rule",
                    "Button",
                    "Key",
                    "Dial",
                    "VHS label",
                )
            ):
                key_override = "detail"
            else:
                key_override = None
            tint = np.array(mat.diffuse_color[:3], np.float32) ** (1 / 2.2)
            colors = np.broadcast_to(tint, (len(coords), 3))
            pts = np.hstack((coords, normals, uv, colors))
            surfaces[room.name + "_" + (key_override or mat["finish"])].append(
                pts[triangles[indices == index]]
            )
        evaluated.to_mesh_clear()

merged = {k: np.concatenate(group, axis=0) for k, group in surfaces.items()}
np.savez(destination / "furniture.npz", **merged)
(destination / "bounds.json").write_text(json.dumps(physics))
print(sum(len(v) for v in merged.values()), "triangles,", len(merged), "batches")
