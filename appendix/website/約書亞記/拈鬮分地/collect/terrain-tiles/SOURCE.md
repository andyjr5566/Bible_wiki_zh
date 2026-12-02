# Mapzen Terrain Tiles（AWS Open Data）

- 取得日期：2026-12-01（臺北時間）。取 Terrarium 瓦片，zoom 9，`x=303–308`、`y=203–211`，共 54 張。網址格式為 `https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png`。[AWS 資料登錄](https://registry.opendata.aws/terrain-tiles/)
- 依瓦片回應標頭，這批瓦片使用 SRTM、GMTED2010、ETOPO1、EU-DEM。SRTM、GMTED2010 來自美國地質調查局（USGS），ETOPO1 來自美國商務部 NOAA 國家環境資訊中心（NCEI），EU-DEM 由歐盟資助，使用 Copernicus 資料與資訊。各來源依上游各自條款署名。[資料來源](https://github.com/tilezen/joerd/blob/master/docs/data-sources.md) · [署名與條款](https://github.com/tilezen/joerd/blob/master/docs/attribution.md)
- 暫用暈渲將瓦片轉為高程、拼接並裁切至北緯 29.8–34.8 度、東經 33.6–37.2 度，以西北光照暈渲、按高度上色，並用高程與位置近似水域。PNG 的 SHA-256 為 `21b8c581eb84e39f34affa585c4d8121da9bd164facd57dd9541f11c56698c1a`。

## 階段 2A 高程與水系

- 2026-12-01（臺北時間）取得同一 Terrarium 來源的 505 張瓦片。全圖框使用 zoom 10，共 198 張。另取 zoom 12 共 307 張，涵蓋約但河谷、加拿河谷、亞嫩谷、雅博河谷、欣嫩子谷和鹽海。原瓦片共 24,126,385 bytes。每張來源檔案的 SHA-256 記在[瓦片快照](../terrain-p2a-tiles.json)。
- `npm.cmd run elevation` 解碼高程，以 EPSG:3857 裁切成七份單波段、浮點公尺 GeoTIFF，使用相同的像素格網和 Deflate 壓縮。縮放級別代表網格解析度，原始量測精度取決於上游高程資料。全區一像素約 129 公尺地面距離，細區約 32 公尺。輸出於 `P2A/`，同目錄的 `manifest.json` 列每份裁切框、格網、瓦片與輸出檔 SHA-256。

| 高程檔 | 像素寬 × 高 | Zoom |
| --- | ---: | ---: |
| `overview.tif` | 2,623 × 4,311 | 10 |
| `jordan.tif` | 1,341 × 5,318 | 12 |
| `kanah.tif` | 1,661 × 724 | 12 |
| `arnon.tif` | 2,302 × 1,469 | 12 |
| `jabbok.tif` | 2,186 × 1,722 | 12 |
| `hinnom.tif` | 350 × 309 | 12 |
| `dead-sea.tif` | 1,166 × 3,344 | 12 |

- **鹽海岸線**取 zoom 12 高程的 **−395 公尺等高線**，在相鄰格點間線性內插，取包含北部深盆與南部淺盆的主要封閉輪廓。這個水位接近 1960 年代。南盆的現代鹽池水面高於該水位，遮住下方的盆底。先對齊 NASA 發布的 2011 年影像與具地理座標的 ESA WorldCover 水域，取同範圍的 1972 年影像補回當時可見的水域，再抽取等高線。只在南盆調整；現代水體若在歷史影像的水域範圍外，從受鹽池影響的區域排除。南盆因而是歷史影像輔助的近似岸線，1972 年已看得見早期鹽池，局部邊緣與堤道不能用作精確古代界點。兩期現代水體的校準交並比為 0.892。[水位與淺盆研究](https://www.vliz.be/imisdocs/publications/346320.pdf) · [湖盆與湖檻研究](https://doi.org/10.1007/s10933-023-00286-9)
- Landsat 影像由 Robert Simmon 為 NASA Earth Observatory 製作，來源為 USGS Landsat。NASA／USGS 公開影像，2026-12-01（臺北時間）下載。1972-09-15 影像 SHA-256 為 `0cbfec8c73d36366474e841376b985a84548c4b573b5139d0377faffa95e4bff`，2011-10-11 影像 SHA-256 為 `9ba09094cd69eeb5c4d1c6a10daddc1375b83cd16aceae1581bf5f0d9ce6985e`。[影像與署名](https://science.nasa.gov/earth/earth-observatory/the-dead-sea-77592/) · [1972 原檔](https://assets.science.nasa.gov/content/dam/science/esd/eo/images/imagerecords/77000/77592/deadsea_mss_1972259_lrg.jpg) · [2011 原檔](https://assets.science.nasa.gov/content/dam/science/esd/eo/images/imagerecords/77000/77592/deadsea_etm_2011284_lrg.jpg) · [NASA 媒體條款](https://www.nasa.gov/nasa-brand-center/images-and-media/)
- **基尼烈海岸線**取 ESA WorldCover 10 m 2021 v200 的永久水體類別（80），抽取主湖輪廓並用 Natural Earth 核對。現代水域含出口至 Degania 一帶。重製採分類結果，實際岸線隨觀測和湖水位變動。2026-12-01（臺北時間）下載的 N30E033 瓦片 SHA-256 為 `ebf8b8bde6240429c9246abc936f17a5219699f8315057410480f7ea89b59bae`。[瓦片](https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N30E033_Map.tif) · [出處和 CC BY 4.0 授權](https://esa-worldcover.org/en/data-access)
- © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. [資料 DOI](https://doi.org/10.5281/zenodo.7254221)
