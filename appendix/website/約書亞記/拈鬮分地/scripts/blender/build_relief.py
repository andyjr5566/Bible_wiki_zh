r"""《拈鬮分地》正式地形暈渲（亮／暗兩版 WebP）與 relief-v1.json 產生腳本。

在命令列以獨立背景 Blender 執行（絕不影響使用者開啟中的 Blender 視窗）：
    & "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python scripts/blender/build_relief.py

輸入：
  - collect/terrain-tiles/P2A/manifest.json 與 overview.tif（EPSG:3857 zoom 10，2623 × 4311，浮點公尺）
  - src/data/hydro.json（大海、基尼烈海、鹽海岸線，與底圖像素 1:1 對齊）

輸出：
  - public/relief/relief-light.webp（亮色主題暈渲，目標 < 1.2 MB）
  - public/relief/relief-dark.webp（深色主題暈渲，目標 < 1.2 MB）
  - public/relief/relief-v1.json（與 relief-v0.json 同格式之 Web Mercator 投影參數）
"""

import json
import math
import os
import sys
from pathlib import Path

import bpy
import mathutils
import numpy as np


SITE = Path(__file__).resolve().parents[2]
MANIFEST_PATH = SITE / "collect/terrain-tiles/P2A/manifest.json"
OVERVIEW_TIF = SITE / "collect/terrain-tiles/P2A/overview.tif"
HYDRO_PATH = SITE / "src/data/hydro.json"
OUT_DIR = SITE / "public/relief"

# 網格下採樣步距：3D 幾何採 1/2 格距（約 1312×2156 頂點）跑真實 Cycles 光影與環境遮蔽，
# 再疊加完整 2623×4311 float32 高程線性微凹凸與 2× 超採樣抗鋸齒水陸遮罩，確保海岸與峽谷（如加拿河、亞嫩谷）銳利零偏移。
MESH_STEP = int(os.environ.get("JLD_MESH_STEP", "2"))
SAMPLES = int(os.environ.get("JLD_SAMPLES", "24"))
WEBP_QUALITY = int(os.environ.get("JLD_WEBP_QUALITY", "86"))
EXAG = float(os.environ.get("JLD_EXAG", "4.2"))


def lon_to_px(lon, n_world, ox):
    return (lon + 180.0) / 360.0 * n_world - ox


def lat_to_py(lat, n_world, oy):
    rad = np.radians(lat)
    return (1.0 - np.arcsinh(np.tan(rad)) / math.pi) * (n_world / 2.0) - oy


def px_to_lon(x, n_world):
    return x / n_world * 360.0 - 180.0


def py_to_lat(y, n_world):
    return math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * y / n_world))))


def rasterize_polygon(ring_xy, width, height, ss=2):
    """純 NumPy 2× 超採樣掃描線多邊形光柵化（奇偶規則），回傳 [H, W] float32 0..1 抗鋸齒遮罩。"""
    sw, sh = width * ss, height * ss
    pts = np.asarray(ring_xy, dtype=np.float64) * ss
    if not np.allclose(pts[0], pts[-1]):
        pts = np.vstack([pts, pts[:1]])

    ys = np.arange(sh, dtype=np.float64) + 0.5
    cross = np.zeros((sh, sw + 1), dtype=np.int32)

    x1, y1 = pts[:-1, 0], pts[:-1, 1]
    x2, y2 = pts[1:, 0], pts[1:, 1]
    dy = y2 - y1
    valid = np.abs(dy) > 1e-12
    x1, y1, x2, y2, dy = x1[valid], y1[valid], x2[valid], y2[valid], dy[valid]

    ymin = np.minimum(y1, y2)
    ymax = np.maximum(y1, y2)

    # 分塊掃描避免記憶體爆衝
    for i in range(len(x1)):
        r0 = max(0, int(math.ceil(ymin[i] - 0.5)))
        r1 = min(sh - 1, int(math.floor(ymax[i] - 0.5)))
        if r0 > r1:
            continue
        yr = ys[r0 : r1 + 1]
        # 半開區間防止頂點重複計數
        lo_y, hi_y = (y1[i], y2[i]) if y1[i] < y2[i] else (y2[i], y1[i])
        mask_r = (yr >= lo_y) & (yr < hi_y)
        if not np.any(mask_r):
            continue
        r_idx = np.arange(r0, r1 + 1)[mask_r]
        xi = x1[i] + (ys[r_idx] - y1[i]) / dy[i] * (x2[i] - x1[i])
        c_idx = np.clip(np.ceil(xi - 0.5).astype(np.int32), 0, sw)
        np.add.at(cross, (r_idx, c_idx), 1)

    filled = (np.cumsum(cross, axis=1)[:, :-1] & 1).astype(np.float32)
    # 2×2 盒濾波降採樣成平滑抗鋸齒遮罩
    return filled.reshape(height, ss, width, ss).mean(axis=(1, 3))


def build_water_masks(hydro, width, height, n_world, ox, oy):
    """從 src/data/hydro.json 產生與底圖完全 1:1 對齊之大海與內陸湖（鹽海、基尼烈海）遮罩。"""
    feats = {f["id"]: f for f in hydro["features"]}

    # 1. 地中海（大海）：從西南角 (33.6, 31.119) 沿海岸線到北緣 (35.924, 34.8)，向西北角封閉
    med_coords = feats["mediterranean"]["geometry"]["coordinates"]
    med_ring_ll = list(med_coords) + [[med_coords[-1][0], 35.2], [33.2, 35.2], [33.2, med_coords[0][1]]]
    med_xy = [(lon_to_px(lon, n_world, ox), lat_to_py(lat, n_world, oy)) for lon, lat in med_ring_ll]
    sea_mask = rasterize_polygon(med_xy, width, height, ss=2)

    # 2. 鹽海與基尼烈海（各自已是封閉環）
    lake_mask = np.zeros((height, width), dtype=np.float32)
    for lid in ("galilee", "dead-sea"):
        coords = feats[lid]["geometry"]["coordinates"]
        lxy = [(lon_to_px(lon, n_world, ox), lat_to_py(lat, n_world, oy)) for lon, lat in coords]
        lake_mask = np.maximum(lake_mask, rasterize_polygon(lxy, width, height, ss=2))

    return sea_mask, lake_mask


def load_overview_elevation():
    """直接透過 Blender 載入 Sol 的 float32 GeoTIFF，回傳 top-down [H, W] float32（公尺）。"""
    img = bpy.data.images.load(str(OVERVIEW_TIF), check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size[0], img.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    elev = buf.reshape(h, w, 4)[::-1, :, 0].copy()  # 轉為 top-down（列 0 = 北）
    bpy.data.images.remove(img)
    return elev


def make_float_image(name, arr_topdown, channels=1):
    """將 top-down numpy 陣列寫入 Blender 記憶體 float 貼圖（Non-Color），供節點精準取樣。"""
    h, w = arr_topdown.shape[:2]
    img = bpy.data.images.new(name, width=w, height=h, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    rgba = np.ones((h, w, 4), dtype=np.float32)
    flipped = arr_topdown[::-1]  # Blender 貼圖為 bottom-up
    if channels == 1:
        rgba[:, :, 0] = flipped
        rgba[:, :, 1] = flipped
        rgba[:, :, 2] = flipped
    else:
        rgba[:, :, :channels] = flipped
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def hex_to_linear(h_str):
    h_str = h_str.lstrip("#")
    srgb = [int(h_str[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]


# ------------------------------------------------------------ 色階（對齊 設計稿.md §1.1 & §9）
PALETTES = {
    "light": {
        # 低飽和、溫潤紙本製圖色階（中調靠近 #d2cbb8，支派色洗、深藍河線、深褐斜紋皆清晰）
        "land": [
            (-420.0, "#e5dcc5"),  # 約但裂谷底（溫潤淺沙，避免過暗與死海混淆）
            (0.0,    "#ece5d2"),  # 沿海平原
            (300.0,  "#e3dac4"),  # 丘陵／示非拉
            (750.0,  "#d8ceb7"),  # 中央山地（猶大／撒瑪利亞）
            (1300.0, "#cdc2ac"),  # 高地／戈蘭／基列高處
            (2200.0, "#c2b8a5"),  # 黎巴嫩山脈／黑門山
            (2900.0, "#bab2a3"),  # 最高峰
        ],
        "sea": "#c6d6de",   # 大海平塗水色（與 #1d4e6b 海名對比 5.94:1）
        "lake": "#bdd0db",  # 鹽海／基尼烈海（略深半階，於裂谷中清晰易辨）
        "sun_energy": 1.48,
        "world_color": "#f6f4ed",
        "world_strength": 0.70,
        "bump_strength": 0.72,
    },
    "dark": {
        # 沉靜深炭石板色階（中調靠近 #3a3c37，暗色支派描邊對比 4.36–7.15:1）
        "land": [
            (-420.0, "#373934"),
            (0.0,    "#3e403a"),
            (350.0,  "#454740"),
            (800.0,  "#4d4e46"),
            (1400.0, "#55564d"),
            (2400.0, "#5e5e56"),
            (2900.0, "#66665e"),
        ],
        "sea": "#1f313d",   # 深色大海（與 #9bc7e0 水名對比 7.20:1）
        "lake": "#243a48",  # 深色鹽海／基尼烈海
        "sun_energy": 1.60,
        "world_color": "#dce2e8",
        "world_strength": 0.66,
        "bump_strength": 0.76,
    },
}


def build_terrain_mesh(sc, elev, sea_mask, lake_mask, metres_per_px):
    """建立 Web Mercator 像素空間 3D 地形網格（X ∈ [0, W], Y ∈ [0, H]），含精準 UV。"""
    h, w = elev.shape
    water_any = np.maximum(sea_mask, lake_mask) > 0.5
    # 水面壓平，避免海底斜坡造成海岸陰影溢出
    elev_mesh = np.where(lake_mask > 0.5, np.minimum(elev, -205.0), np.where(sea_mask > 0.5, 0.0, np.maximum(elev, -430.0)))

    # 取樣索引保證涵蓋精準邊界 0 與 w-1 / h-1
    cols = np.unique(np.append(np.arange(0, w, MESH_STEP), w - 1))
    rows = np.unique(np.append(np.arange(0, h, MESH_STEP), h - 1))
    rr, cc = np.meshgrid(rows, cols, indexing="ij")

    # 頂點座標對齊 [0, W] × [0, H]（列 0 在 Y=H 北邊，列 h-1 在 Y=0 南邊）
    xs = cc.astype(np.float32) * (w / (w - 1.0))
    ys = (h - 1.0 - rr.astype(np.float32)) * (h / (h - 1.0))
    zs = (elev_mesh[rr, cc] / metres_per_px * EXAG).astype(np.float32)
    # 壓平水面 Z，並把海面固定在 0，湖面保持真實低窪裂谷高度（-395m/-209m）讓周邊斷崖陰影更自然
    zs = np.where(sea_mask[rr, cc] > 0.5, 0.0, zs)

    nr, nc = rr.shape
    verts = np.stack([xs, ys, zs], axis=-1).reshape(-1, 3)

    idx = np.arange(nr * nc, dtype=np.int32).reshape(nr, nc)
    a = idx[:-1, :-1].ravel()
    b = idx[1:, :-1].ravel()
    c = idx[1:, 1:].ravel()
    d = idx[:-1, 1:].ravel()
    quads = np.stack([a, b, c, d], axis=-1)

    me = bpy.data.meshes.new("jld_relief_mesh")
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(quads.size)
    me.loops.foreach_set("vertex_index", quads.ravel())
    me.polygons.add(len(quads))
    me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(quads), 4, dtype=np.int32))

    # UV 與世界座標完全線性對應：u = x / W, v = y / H（0.0 px 偏移）
    uv_layer = me.uv_layers.new(name="UVMap")
    loop_verts = quads.ravel()
    u = verts[loop_verts, 0] / float(w)
    v = verts[loop_verts, 1] / float(h)
    uv_layer.data.foreach_set("uv", np.stack([u, v], axis=-1).ravel())

    me.update(calc_edges=True)
    me.validate(verbose=False)
    if hasattr(me, "shade_smooth"):
        me.shade_smooth()

    ob = bpy.data.objects.new("jld_relief", me)
    sc.collection.objects.link(ob)
    print(f"Built mesh: {nr}x{nc} ({len(verts)} verts, {len(quads)} quads)")
    return ob


def make_material(kind, elev_img, mask_img):
    """建立 Cycles 材質：陸地採高程色階＋微凹凸＋真實 NW 光影；海與湖以抗鋸齒遮罩平塗精準設計水色。"""
    p = PALETTES[kind]
    mat = bpy.data.materials.new(f"jld_relief_{kind}")
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    tex_coord = nodes.new("ShaderNodeTexCoord")

    # 1. 高程貼圖（已正規化到 0..1 對應 -450..2900m，線性取樣保留峽谷銳度）
    tex_elev = nodes.new("ShaderNodeTexImage")
    tex_elev.image = elev_img
    tex_elev.interpolation = "Linear"
    tex_elev.extension = "EXTEND"
    links.new(tex_coord.outputs["UV"], tex_elev.inputs["Vector"])

    # 2. 水陸遮罩貼圖（R=大海 0..1, G=內陸湖 0..1, B=總水域 0..1）
    tex_mask = nodes.new("ShaderNodeTexImage")
    tex_mask.image = mask_img
    tex_mask.interpolation = "Linear"
    tex_mask.extension = "EXTEND"
    links.new(tex_coord.outputs["UV"], tex_mask.inputs["Vector"])

    sep = nodes.new("ShaderNodeSeparateColor")
    links.new(tex_mask.outputs["Color"], sep.inputs["Color"])

    # 3. 陸地高程色階
    cr = nodes.new("ShaderNodeValToRGB")
    els = cr.color_ramp.elements
    while len(els) > 1:
        els.remove(els[-1])
    lo, hi = -450.0, 2900.0
    for i, (m_val, hex_col) in enumerate(p["land"]):
        pos = max(0.0, min(1.0, (m_val - lo) / (hi - lo)))
        el = els[0] if i == 0 else els.new(pos)
        el.position = pos
        el.color = (*hex_to_linear(hex_col), 1.0)
    links.new(tex_elev.outputs["Color"], cr.inputs["Fac"])

    # 4. 完整解析度微凹凸（只在陸地有效，讓 129 m/px 的峽谷與山脊銳利分明）
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = p["bump_strength"]
    bump.inputs["Distance"].default_value = 7.5
    links.new(tex_elev.outputs["Color"], bump.inputs["Height"])

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 1.0
    spec = bsdf.inputs.get("Specular IOR Level") or bsdf.inputs.get("Specular")
    if spec:
        spec.default_value = 0.0
    links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # 5. 海與湖採無陰影精準平塗（透過 Emission 確保輸出色碼 100% 等於設計稿水色，無反光無暗角）
    water_mix_col = nodes.new("ShaderNodeMix")
    water_mix_col.data_type = "RGBA"
    water_mix_col.inputs[6].default_value = (*hex_to_linear(p["sea"]), 1.0)
    water_mix_col.inputs[7].default_value = (*hex_to_linear(p["lake"]), 1.0)
    links.new(sep.outputs["Green"], water_mix_col.inputs["Factor"])

    water_em = nodes.new("ShaderNodeEmission")
    water_em.inputs["Strength"].default_value = 1.0
    links.new(water_mix_col.outputs[2], water_em.inputs["Color"])

    # 6. 以抗鋸齒總水域遮罩混合陸地 BSDF 與平塗水域
    mix_shader = nodes.new("ShaderNodeMixShader")
    links.new(sep.outputs["Blue"], mix_shader.inputs["Fac"])
    links.new(bsdf.outputs["BSDF"], mix_shader.inputs[1])
    links.new(water_em.outputs["Emission"], mix_shader.inputs[2])
    links.new(mix_shader.outputs["Shader"], out.inputs["Surface"])

    return mat


def setup_scene(sc, w, h):
    bpy.ops.preferences.addon_enable(module="cycles")
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 2
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 0
    sc.cycles.transmission_bounces = 0
    sc.cycles.volume_bounces = 0
    sc.cycles.transparent_max_bounces = 2

    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "WEBP"
    sc.render.image_settings.quality = WEBP_QUALITY
    sc.render.image_settings.color_mode = "RGB"

    # 正交俯視鏡頭：鎖定 VERTICAL sensor_fit，ortho_scale = H，像素中心 0.0 px 偏移
    cam_data = bpy.data.cameras.new("jld_ortho_cam")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "VERTICAL"
    cam_data.ortho_scale = float(h)
    cam_data.clip_start = 1.0
    cam_data.clip_end = 5000.0
    cam_ob = bpy.data.objects.new("jld_ortho_cam", cam_data)
    sc.collection.objects.link(cam_ob)
    cam_ob.location = (w / 2.0, h / 2.0, 1200.0)
    cam_ob.rotation_euler = (0.0, 0.0, 0.0)
    sc.camera = cam_ob

    # 西北方 315° 製圖主太陽（仰角 36°，柔光角 9° 兼顧峽谷立體感與柔和陰影）
    sun_data = bpy.data.lights.new("jld_sun", "SUN")
    sun_data.angle = math.radians(9.0)
    sun_ob = bpy.data.objects.new("jld_sun", sun_data)
    sc.collection.objects.link(sun_ob)
    az, el = math.radians(315.0), math.radians(36.0)
    d = mathutils.Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    sun_ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()

    world = bpy.data.worlds.new("jld_world")
    sc.world = world
    return sun_data, world


def apply_lighting(kind, sun_data, world):
    p = PALETTES[kind]
    sun_data.energy = p["sun_energy"]
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*hex_to_linear(p["world_color"]), 1.0)
    bg.inputs["Strength"].default_value = p["world_strength"]


def main():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    ov = manifest["rasters"]["overview"]
    zoom = int(ov["zoom"])
    n_world = 256 * (2 ** zoom)
    ox, oy, x1, y1 = [int(v) for v in ov["pixelBounds"]]
    h, w = int(ov["shape"][0]), int(ov["shape"][1])
    assert (x1 - ox) == w and (y1 - oy) == h

    print(f"Loading overview.tif ({w}x{h}, zoom={zoom}, origin=({ox},{oy}))...")
    elev = load_overview_elevation()
    assert elev.shape == (h, w), f"Shape mismatch: {elev.shape} vs {(h, w)}"

    print("Rasterizing hydro.json shorelines (2x supersampled anti-aliasing)...")
    hydro = json.loads(HYDRO_PATH.read_text(encoding="utf-8"))
    sea_mask, lake_mask = build_water_masks(hydro, w, h, n_world, ox, oy)
    total_water = np.clip(np.maximum(sea_mask, lake_mask), 0.0, 1.0)

    # 清除預設場景物件（--factory-startup 專屬隔離場景）
    sc = bpy.context.scene
    for ob in list(sc.objects):
        bpy.data.objects.remove(ob, do_unlink=True)

    mid_lat = (ov["requestBbox"][1] + ov["requestBbox"][3]) / 2.0
    metres_per_px = 2.0 * math.pi * 6378137.0 * math.cos(math.radians(mid_lat)) / n_world
    print(f"Ground scale at {mid_lat:.2f}N: {metres_per_px:.2f} m/px")

    # 準備記憶體貼圖：高程正規化 (-450..2900m → 0..1) 與三通道水陸遮罩 (sea, lake, any)
    elev_land_clean = np.where(total_water > 0.5, 0.0, elev)
    elev_norm = np.clip((elev_land_clean + 450.0) / (2900.0 + 450.0), 0.0, 1.0).astype(np.float32)
    elev_img = make_float_image("jld_elev_norm", elev_norm, channels=1)
    mask_rgb = np.stack([sea_mask, lake_mask, total_water], axis=-1).astype(np.float32)
    mask_img = make_float_image("jld_water_mask", mask_rgb, channels=3)

    relief_ob = build_terrain_mesh(sc, elev, sea_mask, lake_mask, metres_per_px)
    sun_data, world = setup_scene(sc, w, h)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for kind in ("light", "dark"):
        mat = make_material(kind, elev_img, mask_img)
        relief_ob.data.materials.clear()
        relief_ob.data.materials.append(mat)
        apply_lighting(kind, sun_data, world)

        out_path = OUT_DIR / f"relief-{kind}.webp"
        sc.render.filepath = str(out_path)
        print(f"Rendering {out_path.name} ({w}x{h}, {SAMPLES} samples, WebP q={WEBP_QUALITY})...")
        bpy.ops.render.render(write_still=True)
        sz = out_path.stat().st_size
        sizes[kind] = sz
        print(f"  -> {out_path.name}: {sz:,} bytes ({sz / 1024:.1f} KB)")

    # 寫出與 relief-v0.json 同格式之投影描述檔
    meta = {
        "crs": "EPSG:3857",
        "zoom": zoom,
        "N": n_world,
        "origin_x": ox,
        "origin_y": oy,
        "width": w,
        "height": h,
        "bbox": ov["requestBbox"],
        "image_bbox": [
            px_to_lon(ox, n_world),
            py_to_lat(y1, n_world),
            px_to_lon(x1, n_world),
            py_to_lat(oy, n_world),
        ],
        "files": {
            "light": "relief-light.webp",
            "dark": "relief-dark.webp",
        },
        "source": "AWS Terrain Tiles (Terrarium, zoom 10) + hydro.json shorelines (Natural Earth / ESA WorldCover / NASA Landsat 1972)",
    }
    meta_path = OUT_DIR / "relief-v1.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {meta_path}")


if __name__ == "__main__":
    main()
