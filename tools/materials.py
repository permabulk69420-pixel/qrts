"""Prepare tiling color and packed normal/roughness maps from Poly Haven CC0 scans."""

from pathlib import Path
import hashlib, json, sys, urllib.request
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

sources = {
    "plaster": "white_plaster_02",
    "carpet": "dirty_carpet",
    "vinyl": "old_linoleum_flooring_01",
    "tile": "square_tiles_03",
    "boards": "old_wood_floor",
    "oak": "fine_grained_wood",
    "concrete": "concrete_floor_worn_001",
    "enamel": "painted_plaster_wall",
    "paper": "decrepit_wallpaper",
    "iron": "rusty_metal_05",
    "linen": "rough_linen",
    "plaid": "wool_boucle",
    "tweed": "poly_wool_herringbone",
}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "StillHours/1.0 (Godot material import)"})
    with urllib.request.urlopen(req, timeout=45) as f:
        return f.read()


def texture(asset, channel):
    cache = Path(sys.argv[1])
    meta = cache / (asset + ".json")
    if not meta.exists():
        meta.write_bytes(fetch("https://api.polyhaven.com/files/" + asset))
    item = json.loads(meta.read_text())[channel]["1k"]["jpg"]
    image = cache / (asset + "_" + channel + ".jpg")
    if not image.exists():
        image.write_bytes(fetch(item["url"]))
    if hashlib.md5(image.read_bytes()).hexdigest() != item["md5"]:
        raise ValueError(image)
    return np.array(Image.open(image).convert("RGB"), dtype=np.float32)


def prepare(key, asset):
    rgb = texture(asset, "Diffuse")
    normal = texture(asset, "nor_gl")
    rough = texture(asset, "Rough")
    # Keep the texture variation while allowing a different dye per room.
    g = rgb.mean(axis=2)
    mean = g.mean()
    contrast = dict(
        linen=1.3,
        tweed=1.2,
        plaid=0.78,
        carpet=0.39,
        tile=1.22,
        boards=1.25,
        concrete=1.2,
        plaster=0.85,
        paper=0.63,
        iron=0.72,
        enamel=1.3,
        oak=1.05,
        vinyl=1.03,
    )[key]
    if key == "carpet":
        g = g - 0.76 * (gaussian_filter(g, 12, mode="wrap") - mean)
    gray = (1 + (g / mean - 1) * contrast) * 179
    saturation = dict(
        plaid=0.35, boards=0.44, vinyl=0.49, plaster=0.27, paper=0.3, iron=0.21, oak=0.21
    ).get(key, 0.05)
    color = gray[:, :, None] + (rgb - rgb.mean(axis=2, keepdims=True)) * saturation

    def save(data, suffix):
        im = Image.fromarray(data.clip(0, 255).astype(np.uint8))
        im.save("art/" + key + suffix + ".jpg", quality=94, subsampling=0, optimize=True)

    save(color, "")
    normal[:, :, 2] = rough[:, :, 0]
    save(normal, "_nr")


if __name__ == "__main__":
    Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
    for key, asset in sources.items():
        prepare(key, asset)
