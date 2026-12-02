# Natural Earth

2026-12-01（臺北時間）取得 v5.1.2 的 1:10,000,000 實體地理圖層。Natural Earth 向量資料為公有領域。署名可用「Made with Natural Earth.」[版本](https://github.com/nvkelso/natural-earth-vector/tree/v5.1.2) · [使用條款](https://www.naturalearthdata.com/about/terms-of-use/)

| 下載檔 | SHA-256 |
| --- | --- |
| [ne_10m_coastline.geojson](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_coastline.geojson) | `6f75ae0e0de157b14946e2255eb1f5486d9a13819032e26d4610852d296788f6` |
| [ne_10m_lakes.geojson](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_lakes.geojson) | `2d036f53dedec578001c5c30c2959ee7d4eebc1306900fa4367c49929ec8f2d9` |
| [ne_10m_rivers_lake_centerlines.geojson](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_rivers_lake_centerlines.geojson) | `bb854a900ecbd3b408df46d5e16e3e0f974ba55993f9d8b5c26e855273c0905a` |

海岸線、湖泊和河流裁切至北緯 29.8–34.8 度、東經 33.6–37.2 度，再以 Mapshaper 的 Douglas–Peucker 方法、180 公尺容差簡化。輸出以經緯度表示，保留湖與河的 `name` 欄位。
