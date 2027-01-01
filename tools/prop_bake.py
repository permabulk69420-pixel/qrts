"""Prepare world-space vertex lighting and compact Blender meshes into room batches."""

import json
import numpy as np


def tessellate(tris, door=False):
    # Long, sparsely sampled panels need additional light samples. Preserve UVs,
    # normals and winding by bisecting the longest edge with linear interpolation.
    chunks = []
    while len(tris):
        edge = tris[:, :, :3] - tris[:, [1, 2, 0], :3]
        d2 = (edge**2).sum(axis=2)
        k = d2.argmax(axis=1)
        area = np.linalg.norm(np.cross(edge[:, 0], edge[:, 1]), axis=1)
        limit = np.where(area < 0.001, 0.62, 0.135)
        if door:
            # Keep narrow letter-plate and lock shadows local to their fittings.
            x, y, _ = tris[:, :, :3].mean(axis=1).T
            front = tris[:, :, 5].mean(axis=1) < -0.65
            hardware = ((x < 3.63) & (y > 0.79) & (y < 1.51)) | (
                (abs(x - 3.93) < 0.24) & (abs(y - 0.92) < 0.13)
            )
            limit = np.where(front & hardware & (area > 0.00018), 0.043, limit)
        large = d2.max(axis=1) > limit**2
        chunks.append(tris[~large])
        a = tris[large]
        k = k[large, None]
        b = a[np.arange(len(a))[:, None], (k + np.arange(3)) % 3]
        mid = (b[:, 0] + b[:, 1]) * 0.5
        t1, t2 = b.copy(), b.copy()
        t1[:, 1] = mid
        t2[:, 0] = mid
        tris = np.concatenate([t1, t2])
    return np.concatenate(chunks)


class Props:
    def __init__(self, path):
        batch = np.load(path / "furniture.npz")
        self.bounds = json.loads((path / "bounds.json").read_text())
        self.shadow = np.ascontiguousarray(
            np.concatenate(
                [
                    batch[name][:, :, :3]
                    for name in batch
                    if not name.endswith(("_lamp", "_prints", "_metal", "_detail"))
                ]
            ),
            np.float32,
        )
        self.parts = []
        samples = []
        for name, arr in batch.items():
            if not len(arr):
                continue
            flat = tessellate(arr, name == "Hall_oak")
            points, indices = np.unique(np.round(flat.reshape(-1, 11), 6), axis=0, return_inverse=True)
            norms = points[:, 3:6]
            norms /= np.maximum(np.linalg.norm(norms, axis=1, keepdims=True), 1e-8)
            samples.append(points[:, :6])
            self.parts.append((name, points, indices.reshape(-1, 3)[:, [0, 2, 1]]))
        self.samples = np.ascontiguousarray(np.concatenate(samples), np.float32)
        self.light = np.zeros((len(self.samples), 3), dtype=np.float32)
        print(len(self.samples), "prop vertices", flush=True)

    def save(self, path):
        rooms = {}
        offset = 0
        with open(path / "props.bin", "wb") as f:
            for name, vertices, indices in self.parts:
                key, mat = name.split("_")
                c = np.sqrt(self.light[offset : offset + len(vertices)])
                offset += len(vertices)
                if mat == "lamp":
                    c[:] = 1
                tint = vertices[:, 8:11]
                # Keep highlights above unit brightness until fragment shading.
                colors = np.clip(np.column_stack((c * tint, c.mean(axis=1))) / 1.75, 0, 1)
                for chunk in (vertices[:, :3], vertices[:, 3:6], vertices[:, 6:8], colors):
                    np.ascontiguousarray(chunk, np.float32).tofile(f)
                np.ascontiguousarray(indices, np.int32).tofile(f)
                rooms.setdefault(key, []).append([mat, len(vertices), indices.size])
        (path / "props.json").write_text(json.dumps([rooms, self.bounds]))
