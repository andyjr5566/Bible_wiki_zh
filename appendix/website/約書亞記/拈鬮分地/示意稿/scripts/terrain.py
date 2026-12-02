"""Download Terrarium tiles (AWS Terrain Tiles) and build a muted shaded-relief base image.

usage: python -I terrain.py <tiles_dir> <out_dir>
Output: base.png (Web Mercator crop) + base.json (zoom, origin px, size).
"""
import io, json, math, sys, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image

Z = 9
WEST, EAST, SOUTH, NORTH = 34.05, 36.55, 30.85, 33.90
URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
N = 256 * 2 ** Z


def wx(lon):
    return (lon + 180) / 360 * N


def wy(lat):
    s = math.sin(math.radians(lat))
    return (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * N


def main(tiles_dir: Path, out_dir: Path):
    tiles_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    x0, x1 = int(wx(WEST) // 256), int(wx(EAST) // 256)
    y0, y1 = int(wy(NORTH) // 256), int(wy(SOUTH) // 256)
    mosaic = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), dtype=np.float32)
    for tx in range(x0, x1 + 1):
        for ty in range(y0, y1 + 1):
            f = tiles_dir / f"{Z}_{tx}_{ty}.png"
            if not f.exists():
                req = urllib.request.Request(URL.format(z=Z, x=tx, y=ty), headers={"User-Agent": "generic-client"})
                f.write_bytes(urllib.request.urlopen(req, timeout=60).read())
            a = np.asarray(Image.open(f).convert("RGB")).astype(np.float32)
            elev = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
            mosaic[(ty - y0) * 256:(ty - y0 + 1) * 256, (tx - x0) * 256:(tx - x0 + 1) * 256] = elev
    ox, oy = x0 * 256, y0 * 256
    cx0, cx1 = int(wx(WEST) - ox), int(math.ceil(wx(EAST) - ox))
    cy0, cy1 = int(wy(NORTH) - oy), int(math.ceil(wy(SOUTH) - oy))
    e = mosaic[cy0:cy1, cx0:cx1]
    h, w = e.shape
    # ground metres per pixel (varies with latitude; use centre)
    mpp = 2 * math.pi * 6378137 * math.cos(math.radians((NORTH + SOUTH) / 2)) / N
    gy, gx = np.gradient(e * 3.0, mpp)
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    az, alt = math.radians(315), math.radians(45)
    shade = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    shade = np.clip(shade, 0, 1)

    lon = np.array([(cx0 + ox + i + 0.5) / N * 360 - 180 for i in range(w)])[None, :].repeat(h, 0)
    lat_row = np.array([math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (cy0 + oy + j + 0.5) / N)))) for j in range(h)])
    lat = lat_row[:, None].repeat(w, 1)
    sea = (e < -5) & ((lon < 35.2) | (lat > 32.95))
    dead_sea = (e < -395) & (lon > 35.30) & (lon < 35.65) & (lat > 31.0) & (lat < 31.80)
    galilee = (e < -207) & (lon > 35.50) & (lon < 35.67) & (lat > 32.69) & (lat < 32.91)
    water = sea | dead_sea | galilee

    # muted land tint by elevation (low = warm sand, high = pale olive-grey)
    t = np.clip((e + 400) / 1600, 0, 1)[..., None]
    low = np.array([226, 216, 190], dtype=np.float32)
    high = np.array([196, 196, 172], dtype=np.float32)
    land = low * (1 - t) + high * t
    light = (0.62 + 0.45 * shade)[..., None]
    rgb = np.clip(land * light, 0, 255)
    water_rgb = np.array([200, 214, 220], dtype=np.float32)
    rgb[water] = water_rgb
    Image.fromarray(rgb.astype(np.uint8)).save(out_dir / "base.png")
    Image.fromarray(np.where(water, 0, 255).astype(np.uint8)).save(out_dir / "land.png")
    meta = {"zoom": Z, "N": N, "origin_x": cx0 + ox, "origin_y": cy0 + oy, "width": w, "height": h,
            "bbox": [WEST, SOUTH, EAST, NORTH], "source": "AWS Terrain Tiles (Terrarium)"}
    (out_dir / "base.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(json.dumps(meta))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
