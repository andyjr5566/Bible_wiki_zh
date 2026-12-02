"""Render schematic map scenes for the 拈鬮分地 mockup (SVG -> PNG via headless Chrome -> JPEG).

All tribal shapes and many positions here are hand-drawn SCHEMATICS for a design mockup,
not a reconstruction.

usage: python -I scenes.py <mockout_dir>
"""
import json, math, subprocess, sys, tempfile, uuid
from pathlib import Path
from PIL import Image

OUT = Path(sys.argv[1])
META = json.loads((OUT / "base.json").read_text(encoding="utf-8"))
N, OX, OY, BW, BH = META["N"], META["origin_x"], META["origin_y"], META["width"], META["height"]
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
FONT = "'Microsoft JhengHei','Noto Sans TC',sans-serif"


def px(lat, lon):
    s = math.sin(math.radians(lat))
    x = (lon + 180) / 360 * N - OX
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * N - OY
    return x, y


def pts(poly):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in (px(a, b) for a, b in poly))


C = {  # tribe colours (muted)
    "流便": "#a8714f", "迦得": "#94833f", "瑪拿西": "#5f8a5a", "猶大": "#b0584a", "西緬": "#c3874f",
    "便雅憫": "#76609f", "但": "#3f8799", "以法蓮": "#7a9a3c", "以薩迦": "#a9842c", "西布倫": "#2f7782",
    "亞設": "#4a6aa0", "拿弗他利": "#8c568a",
}
NEUTRAL = "#8d97ad"

T = {  # schematic polygons (lat, lon)
    "流便": [(31.46, 35.58), (31.77, 35.55), (31.86, 35.62), (31.86, 35.82), (31.70, 35.97), (31.45, 35.96)],
    "迦得": [(31.86, 35.62), (32.10, 35.56), (32.64, 35.58), (32.64, 35.72), (32.30, 35.88), (32.00, 35.97), (31.86, 35.82)],
    "瑪拿西東": [(32.64, 35.58), (32.90, 35.66), (33.22, 35.76), (33.22, 36.28), (32.62, 36.36), (32.40, 36.10), (32.30, 35.88), (32.64, 35.72)],
    "猶大": [(31.77, 35.53), (31.80, 35.40), (31.77, 35.23), (31.79, 35.10), (31.80, 34.98), (31.87, 34.80), (31.93, 34.70),
            (31.75, 34.62), (31.50, 34.42), (31.30, 34.24), (30.88, 34.24), (30.88, 35.40), (31.05, 35.38), (31.50, 35.45)],
    "便雅憫": [(31.90, 35.53), (31.93, 35.22), (31.88, 35.12), (31.80, 35.10), (31.77, 35.23), (31.80, 35.40), (31.77, 35.53)],
    "以法蓮": [(31.90, 35.53), (32.10, 35.52), (32.15, 35.40), (32.15, 35.22), (32.16, 35.00), (32.12, 34.80), (31.98, 34.74),
             (31.86, 34.90), (31.88, 35.12), (31.93, 35.22)],
    "瑪拿西西": [(32.10, 35.52), (32.50, 35.55), (32.55, 35.30), (32.60, 35.10), (32.70, 34.95), (32.12, 34.80), (32.16, 35.00),
              (32.15, 35.22), (32.15, 35.40)],
    "以薩迦": [(32.50, 35.55), (32.72, 35.57), (32.72, 35.36), (32.61, 35.26), (32.55, 35.30)],
    "西布倫": [(32.61, 35.26), (32.72, 35.36), (32.82, 35.40), (32.86, 35.25), (32.76, 35.10), (32.68, 35.10)],
    "亞設": [(32.70, 34.95), (32.92, 35.05), (33.30, 35.20), (33.60, 35.40), (33.55, 35.50), (33.10, 35.35), (32.86, 35.25),
           (32.76, 35.10), (32.68, 35.10)],
    "拿弗他利": [(32.72, 35.57), (33.30, 35.63), (33.40, 35.52), (33.10, 35.35), (32.86, 35.25), (32.82, 35.40), (32.72, 35.36)],
}
TRIBE_OF = {"瑪拿西東": "瑪拿西", "瑪拿西西": "瑪拿西"}
LABEL = {"流便": (31.66, 35.78), "迦得": (32.15, 35.72), "瑪拿西東": (32.90, 36.02), "猶大": (31.42, 34.92),
         "便雅憫": (31.84, 35.33), "以法蓮": (32.02, 35.10), "瑪拿西西": (32.36, 35.18), "以薩迦": (32.63, 35.45),
         "西布倫": (32.76, 35.24), "亞設": (33.12, 35.22), "拿弗他利": (33.05, 35.50), "但": (31.82, 34.86),
         "西緬": (31.30, 34.72)}
DISPLAY = {"瑪拿西東": "瑪拿西", "瑪拿西西": "瑪拿西"}
CLUSTERS = {  # city-list-only tribes (schematic points)
    "但": [(31.778, 34.98), (31.78, 35.00), (31.84, 35.02), (31.778, 34.85), (31.79, 34.92), (31.88, 34.83), (32.04, 34.80)],
    "西緬": [(31.245, 34.84), (31.25, 34.98), (31.39, 34.73), (31.28, 34.50), (31.20, 34.93), (31.33, 34.62)],
}
SEVEN = ["便雅憫", "西緬", "西布倫", "以薩迦", "亞設", "拿弗他利", "但"]
UNCONQ = {
    "非利士人的全境": [(31.25, 34.22), (31.93, 34.69), (31.86, 34.88), (31.55, 34.76), (31.25, 34.52)],
    "基述人的全地": [(30.88, 34.24), (31.24, 34.22), (31.24, 34.52), (30.88, 34.58)],
    "西頓人之地": [(33.05, 35.10), (33.88, 35.47), (33.88, 35.62), (33.12, 35.27)],
    "全利巴嫩": [(33.40, 35.64), (33.88, 35.74), (33.88, 36.32), (33.46, 35.96)],
}
UNCONQ_LABEL = {"非利士人的全境": (31.55, 34.40), "基述人的全地": (31.05, 34.38), "西頓人之地": (33.58, 35.25),
                "全利巴嫩": (33.70, 36.05)}
PLACES = {
    "示羅": (32.055, 35.289), "吉甲": (31.85, 35.50), "耶利哥": (31.871, 35.444), "耶路撒冷": (31.777, 35.234),
    "希伯崙": (31.524, 35.110), "基色": (31.859, 34.919), "示劍": (32.213, 35.282), "亭拿西拉": (32.012, 35.110),
    "別是巴": (31.245, 34.840), "基低斯": (33.110, 35.530), "比悉": (31.70, 35.88), "拉末": (32.42, 36.02),
    "哥蘭": (32.80, 35.94), "米吉多": (32.585, 35.185), "伯善": (32.504, 35.503), "他納": (32.521, 35.223),
    "多珥": (32.617, 34.917), "以伯蓮": (32.443, 35.288), "隱多珥": (32.63, 35.39), "利善": (33.249, 35.652),
    "迦薩": (31.50, 34.45), "亞實突": (31.755, 34.66), "迦特": (31.70, 34.85), "伯特利": (31.93, 35.22),
    "基述": (32.85, 35.75), "瑪迦": (33.15, 35.70), "約帕": (32.05, 34.75),
}
LEVITE = {  # clan: [(name, lat, lon) or (name, None, None)]
    "亞倫": [("希伯崙", 31.524, 35.110), ("立拿", 31.57, 34.88), ("雅提珥", 31.35, 35.05), ("以實提莫", 31.39, 35.06),
           ("何崙", None, None), ("底璧", 31.475, 34.967), ("亞因", None, None), ("淤他", 31.46, 35.09),
           ("伯示麥", 31.75, 34.98), ("基遍", 31.847, 35.185), ("迦巴", 31.86, 35.26), ("亞拿突", 31.81, 35.26),
           ("亞勒們", 31.82, 35.29)],
    "哥轄": [("示劍", 32.213, 35.282), ("基色", 31.859, 34.919), ("基伯先", None, None), ("伯和崙", 31.88, 35.12),
           ("伊利提基", 31.84, 34.80), ("基比頓", 31.88, 34.83), ("亞雅崙", 31.84, 35.02), ("迦特臨門", 32.08, 34.82),
           ("他納", 32.521, 35.223), ("迦特臨門", None, None)],
    "革順": [("哥蘭", 32.80, 35.94), ("比施提拉", 32.80, 36.01), ("基善", None, None), ("大比拉", 32.69, 35.37),
           ("耶末", None, None), ("隱干寧", 32.46, 35.30), ("米沙勒", None, None), ("押頓", 33.05, 35.15),
           ("黑甲", None, None), ("利合", None, None), ("基低斯", 33.110, 35.530), ("哈末多珥", 32.78, 35.55),
           ("加珥坦", None, None)],
    "米拉利": [("約念", 32.665, 35.11), ("加珥他", None, None), ("丁拿", None, None), ("拿哈拉", None, None),
            ("比悉", 31.70, 35.88), ("雅雜", 31.60, 35.80), ("基底莫", 31.55, 35.83), ("米法押", 31.50, 35.95),
            ("拉末", 32.42, 36.02), ("瑪哈念", 32.18, 35.65), ("希實本", 31.80, 35.81), ("雅謝", 31.95, 35.75)],
}
REFUGE = {"希伯崙", "示劍", "基低斯", "比悉", "拉末", "哥蘭"}
CLAN_COLOR = {"亞倫": "#b0412b", "哥轄": "#1f6a8a", "革順": "#6a4c9c", "米拉利": "#3d7a37"}
RIVERS = {
    "約但河": [(32.70, 35.57), (32.55, 35.565), (32.35, 35.56), (32.15, 35.54), (31.98, 35.52), (31.78, 35.55)],
    "上約但": [(33.10, 35.61), (32.90, 35.60)],
    "亞嫩河": [(31.46, 35.57), (31.47, 35.70), (31.45, 35.85), (31.40, 36.00)],
    "雅博河": [(32.10, 35.55), (32.18, 35.65), (32.20, 35.80), (32.17, 35.95), (32.08, 36.08)],
    "加拿河": [(32.10, 34.79), (32.13, 34.90), (32.16, 35.00), (32.17, 35.12), (32.15, 35.22)],
}

INK = "#2e2b27"


K = 1.75  # 放大標記與字：圖在網頁上約縮成 0.7 倍，原本太小看不清楚


def halo_text(x, y, text, size=12, weight=600, fill=INK, anchor="middle"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size * K:.1f}" font-weight="{weight}" text-anchor="{anchor}" '
            f'fill="{fill}" stroke="#fbf8f0" stroke-width="{4.2 * K:.1f}" paint-order="stroke" stroke-linejoin="round">{text}</text>')


def place(name, r=3.2, label=True, size=11, dx=6, dy=4, fill=INK, ring=False):
    x, y = px(*PLACES[name])
    s = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r * K:.1f}" fill="{fill}" stroke="#fbf8f0" stroke-width="{1.6 * K:.1f}"/>'
    if ring:
        s += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{(r + 6) * K:.1f}" fill="none" stroke="#c0392b" stroke-width="{2.2 * K:.1f}"/>'
    if label:
        s += halo_text(x + dx * K, y + dy * K, name, size, 700, INK, "start")
    return s


def tribe_poly(key, fill, op=0.34, stroke=None, dash=None, sw=1.4):
    stroke = stroke or fill
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<polygon mask="url(#land)" points="{pts(T[key])}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-opacity="0.9" '
            f'stroke-width="{sw * 1.3:.1f}"{d} stroke-linejoin="round"/>')


def cluster(key, fill, op=0.55, dots=True):
    s = ""
    for lat, lon in CLUSTERS[key]:
        x, y = px(lat, lon)
        s += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="26" fill="url(#halo-{key})" opacity="{op}"/>'
    if dots:
        for lat, lon in CLUSTERS[key]:
            x, y = px(lat, lon)
            s += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{3.4 * K:.1f}" fill="{fill}" stroke="#fbf8f0" stroke-width="{1.3 * K:.1f}"/>'
    return s


def halo_defs(colors):
    return "".join(
        f'<radialGradient id="halo-{k}"><stop offset="0" stop-color="{v}" stop-opacity="0.9"/>'
        f'<stop offset="1" stop-color="{v}" stop-opacity="0"/></radialGradient>' for k, v in colors.items())


def tlabel(key, text=None, size=15, fill=INK, badge=None):
    x, y = px(*LABEL[key])
    s = halo_text(x, y, text or DISPLAY.get(key, key), size, 700, fill)
    if badge:
        w, h = 56 * K, 19 * K
        s += (f'<rect x="{x - w / 2:.1f}" y="{y + 6:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{h / 2:.1f}" fill="{INK}"/>'
              f'<text x="{x:.1f}" y="{y + 6 + h * 0.72:.1f}" font-size="{11.5 * K:.1f}" font-weight="700" text-anchor="middle" fill="#fbf8f0">{badge}</text>')
    return s


def rivers():
    s = ""
    for k, line in RIVERS.items():
        w = 2.6 if k in ("約但河", "上約但") else 1.9
        s += f'<polyline points="{pts(line)}" fill="none" stroke="#6f93a6" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
    return s


def hatch(op=1.0, labels=True):
    s = ""
    for k, poly in UNCONQ.items():
        s += f'<polygon mask="url(#land)" points="{pts(poly)}" fill="url(#hatch)" stroke="#7a3f2e" stroke-width="1.8" stroke-dasharray="6 4" opacity="{op}"/>'
        if labels:
            x, y = px(*UNCONQ_LABEL[k])
            s += halo_text(x, y, k, 12, 700, "#6b3324")
    return s


def person(x, y, scale=1.0):
    k = scale * K
    return (f'<g transform="translate({x:.1f},{y:.1f}) scale({k:.2f})">'
            f'<circle cx="0" cy="-7" r="3.1" fill="{INK}" stroke="#fbf8f0" stroke-width="1.1"/>'
            f'<path d="M-3.8,4 L-2.7,-3.4 Q0,-5.3 2.7,-3.4 L3.8,4 Z" fill="{INK}" stroke="#fbf8f0" stroke-width="1.1"/></g>')


def tent(name="示羅", size=1.0):
    x, y = px(*PLACES[name])
    k = size * K
    return (f'<g transform="translate({x:.1f},{y:.1f}) scale({k:.2f})"><path d="M-9,5 L0,-8 L9,5 Z" fill="#fbf8f0" stroke="{INK}" stroke-width="1.8"/>'
            f'<path d="M0,-8 L0,5" stroke="{INK}" stroke-width="1.1"/></g>' + halo_text(x + 12 * k, y + 4 * K, name, 13, 700, INK, "start"))


def _shape(shape, color, size):
    if shape == "circle":
        return f'<circle cx="0" cy="0" r="{size}" fill="{color}" stroke="#fbf8f0" stroke-width="1.4"/>'
    if shape == "square":
        return f'<rect x="{-size}" y="{-size}" width="{2 * size}" height="{2 * size}" fill="{color}" stroke="#fbf8f0" stroke-width="1.4"/>'
    if shape == "triangle":
        return f'<path d="M0,{-size * 1.2:.1f} L{size * 1.1:.1f},{size * 0.9:.1f} L{-size * 1.1:.1f},{size * 0.9:.1f} Z" fill="{color}" stroke="#fbf8f0" stroke-width="1.4"/>'
    return f'<path d="M0,{-size * 1.25:.1f} L{size * 1.25:.1f},0 L0,{size * 1.25:.1f} L{-size * 1.25:.1f},0 Z" fill="{color}" stroke="#fbf8f0" stroke-width="1.4"/>'


def marker(shape, x, y, color, size=5.5, ring=False):
    s = f'<g transform="translate({x:.1f},{y:.1f}) scale({K})">' + _shape(shape, color, size)
    if ring:
        s += f'<circle cx="0" cy="0" r="{size + 4.5}" fill="none" stroke="{color}" stroke-width="1.8"/>'
    return s + "</g>"


def event(kind, name, label=True, selected=False, dx=8, dy=4):
    x, y = px(*PLACES[name])
    if kind == "同住":
        g = ('<circle cx="0" cy="0" r="6.5" fill="#fbf8f0" stroke="#7a3f2e" stroke-width="2"/>'
             '<path d="M-6.5,0 A6.5,6.5 0 0 0 6.5,0 Z" fill="#7a3f2e"/>')
    elif kind == "服苦":
        g = '<rect x="-6" y="-6" width="12" height="12" fill="#7a3f2e" stroke="#fbf8f0" stroke-width="1.4"/>'
    elif kind == "存留":
        g = '<path d="M0,-7.5 L7,5.5 L-7,5.5 Z" fill="#fbf8f0" stroke="#7a3f2e" stroke-width="2"/>'
    else:  # 攻取
        g = '<path d="M-3,7 L-3,-8 L7,-4.5 L-3,-1" fill="#7a3f2e" stroke="#7a3f2e" stroke-width="1.6" stroke-linejoin="round"/>'
    if selected:
        g = '<circle cx="0" cy="0" r="15" fill="#c0392b" fill-opacity="0.14" stroke="#c0392b" stroke-width="2.6"/>' + g
    s = f'<g transform="translate({x:.1f},{y:.1f}) scale({K})">{g}</g>'
    if label:
        s += halo_text(x + dx * K, y + dy * K, name, 12.5 if selected else 11.5, 700, INK, "start")
    return s


def svg(content, crop=None, w_css=640):
    x0, y0, cw, ch = crop or (0, 0, BW, BH)
    h_css = round(w_css * ch / cw)
    defs = (f'<defs><pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            f'<line x1="0" y1="0" x2="0" y2="7" stroke="#7a3f2e" stroke-width="2" stroke-opacity="0.55"/></pattern>'
            f'{halo_defs({**C, **{"N-" + k: NEUTRAL for k in C}})}'
            f'<mask id="land" maskUnits="userSpaceOnUse" x="0" y="0" width="{BW}" height="{BH}">'
            f'<image href="land.png" x="0" y="0" width="{BW}" height="{BH}"/></mask></defs>')
    body = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w_css}" height="{h_css}" '
            f'viewBox="{x0} {y0} {cw} {ch}" font-family="{FONT}">{defs}'
            f'<image href="base.png" x="0" y="0" width="{BW}" height="{BH}"/>{content}</svg>')
    return body, w_css, h_css


def render(name, content, crop=None, w_css=640, scale=1.5, quality=86):
    body, w, h = svg(content, crop, w_css)
    f = OUT / f"{name}.svg"
    f.write_text(body, encoding="utf-8")
    png = OUT / f"{name}.png"
    prof = Path(tempfile.gettempdir()) / f"jld-shoot-mock-{uuid.uuid4().hex[:8]}"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={prof}",
                    f"--window-size={w},{h}", f"--force-device-scale-factor={scale}", f"--screenshot={png}",
                    f.as_uri()], check=True, capture_output=True, timeout=120)
    Image.open(png).convert("RGB").save(OUT / f"{name}.jpg", quality=quality, optimize=True)
    print(name, w, h)


# ---------- scenes ----------
def faded_assigned(op=0.30, labels=True):
    s = ""
    for k in ("流便", "迦得", "瑪拿西東", "猶大", "以法蓮", "瑪拿西西"):
        s += tribe_poly(k, C[TRIBE_OF.get(k, k)], op)
    if labels:
        for k in ("流便", "迦得", "瑪拿西東", "猶大", "以法蓮", "瑪拿西西"):
            s += tlabel(k, size=13)
    return s


def seven_neutral(skip=()):
    s = ""
    for k in SEVEN:
        if k in skip:
            continue
        if k in CLUSTERS:
            s += cluster(k, NEUTRAL, 0.75).replace(f"url(#halo-{k})", f"url(#halo-N-{k})")
        else:
            s += tribe_poly(k, NEUTRAL, 0.42, "#fbf8f0", None, 1.8)
    return s


def seven_colored(keys, labels=None):
    s = ""
    for k in keys:
        if k in CLUSTERS:
            s += cluster(k, C[k], 0.8)
        else:
            s += tribe_poly(k, C[k], 0.45, C[k], None, 1.8)
    for k in keys:
        s += tlabel(k, size=14, badge=(labels or {}).get(k))
    return s


def main():
    common = rivers()
    # S01 書13:1-7
    s = common + hatch() + place("吉甲") + place("耶利哥", label=False)
    s += halo_text(*[v + d for v, d in zip(px(33.86, 35.86), (0, 0))], "往北到哈馬口（圖外）", 11, 600, "#7a3f2e")
    render("s01-unconquered", s)
    # S07 書18:4-9 勘地（無路線）
    s = common + faded_assigned(0.26) + tent()
    for k in SEVEN:
        if k not in CLUSTERS:
            s += f'<polygon mask="url(#land)" points="{pts(T[k])}" fill="{NEUTRAL}" fill-opacity="0.22" stroke="none"/>'
    s += cluster("但", NEUTRAL, 0.5, dots=False).replace("url(#halo-但)", "url(#halo-N-但)")
    spots = [(31.86, 35.32), (31.84, 35.18), (31.80, 35.02), (31.82, 34.90), (31.83, 35.42), (31.79, 34.97),
             (32.62, 35.40), (32.66, 35.47), (32.70, 35.22), (32.78, 35.30), (32.84, 35.18), (32.98, 35.15),
             (33.15, 35.25), (33.35, 35.33), (32.95, 35.42), (33.10, 35.45), (33.25, 35.52), (32.58, 35.30),
             (31.88, 35.40), (32.66, 35.33), (32.74, 35.12)]
    for lat, lon in spots:
        s += person(*px(lat, lon), 1.0)
    render("s07-survey", s)
    # S08 冊子七分（同色、無名）
    s = common + faded_assigned(0.26) + seven_neutral() + tent()
    render("s08-book", s)
    # S10 第一鬮
    s = common + faded_assigned(0.22, labels=False) + seven_neutral(skip=("便雅憫",)) + seven_colored(["便雅憫"], {"便雅憫": "第一鬮"}) + tent()
    render("s10-lot1", s)
    # S17 七鬮的結果
    order = {k: f"第{n}鬮" for k, n in zip(SEVEN, "一二三四五六七")}
    s = common + faded_assigned(0.18, labels=False) + seven_colored(SEVEN, order) + tent() + place("亭拿西拉", label=False)
    render("s17-results", s)
    # B1 土地怎麼分：全部支派＋線型
    s = common
    for k in T:
        s += tribe_poly(k, C[TRIBE_OF.get(k, k)], 0.30, dash="5 4", sw=1.2)
    for k in CLUSTERS:
        s += cluster(k, C[k], 0.7)
    # selected segment: 加拿河 (以法蓮/瑪拿西共界) — solid & highlighted
    s += f'<polyline points="{pts(RIVERS["加拿河"])}" fill="none" stroke="#fbf8f0" stroke-width="9" stroke-linecap="round"/>'
    s += f'<polyline points="{pts(RIVERS["加拿河"])}" fill="none" stroke="#c0392b" stroke-width="4.5" stroke-linecap="round"/>'
    x, y = px(32.17, 35.05)
    s += halo_text(x, y - 10, "加拿河", 12, 700, "#c0392b")
    # a gap example (亞設／拿弗他利 段 中間斷開)
    for k in T:
        s += tlabel(k, size=13)
    for k in CLUSTERS:
        s += tlabel(k, size=13)
    s += tent() + place("吉甲")
    render("b1-split", s)
    # B2 人怎麼住：利未四十八城
    s = common
    for k in T:
        s += tribe_poly(k, C[TRIBE_OF.get(k, k)], 0.12, dash="4 4", sw=1.0)
    for k in T:
        s += tlabel(k, size=12, fill="#8a8276")
    shapes = {"亞倫": "circle", "哥轄": "square", "革順": "triangle", "米拉利": "diamond"}
    for clan, cities in LEVITE.items():
        for nm, lat, lon in cities:
            if lat is None:
                continue
            x, y = px(lat, lon)
            s += marker(shapes[clan], x, y, CLAN_COLOR[clan], 4.6, nm in REFUGE)
    for nm in ("希伯崙", "示劍", "基色", "基低斯", "哥蘭", "拉末", "比悉"):
        x, y = px(*PLACES[nm])
        s += halo_text(x + 11 * K, y + 4 * K, nm, 11.5, 700, INK, "start")
    render("b2-levites", s)
    # B3 實際取得多少
    s = common
    for k in T:
        s += tribe_poly(k, C[TRIBE_OF.get(k, k)], 0.05, dash="3 5", sw=1.0)
    s += hatch(0.95, labels=True)
    for nm in ("耶路撒冷",):
        s += event("同住", nm)
    s += event("同住", "基述") + event("同住", "瑪迦")
    for nm in ("伯善", "以伯蓮", "多珥", "隱多珥", "他納", "米吉多"):
        s += event("服苦", nm, label=nm in ("米吉多", "伯善", "多珥"))
    for nm in ("迦薩", "迦特", "亞實突"):
        s += event("存留", nm, label=nm == "迦特")
    s += event("攻取", "利善")
    s += event("服苦", "基色", selected=True, dx=14, dy=5)
    render("b3-taken", s)
    # P1 手機：基色（中部裁切）
    x0, y0 = px(32.30, 34.62)
    x1, y1 = px(31.62, 35.58)
    s = common
    for k in T:
        s += tribe_poly(k, C[TRIBE_OF.get(k, k)], 0.06, dash="3 5", sw=1.0)
    s += hatch(0.9, labels=False) + event("同住", "耶路撒冷") + event("服苦", "基色", selected=True, dx=14, dy=5)
    s += place("示羅") + place("亞實突", label=True) + place("伯特利")
    render("p1-gezer", s, crop=(x0, y0, x1 - x0, y1 - y0), w_css=390, scale=2)


main()
