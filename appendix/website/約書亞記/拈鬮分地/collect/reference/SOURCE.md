# 階段 2A 地名與遺址參考資料

各檔於 2026-12-01（臺北時間）下載。原檔在 `data/`。用 `npm.cmd run reference:download` 重取，會依 [雜湊清單](manifest.json) 核對原檔。三份資料供位置考證使用。

| 資料 | 固定版本與下載網址 | 授權 | SHA-256 |
| --- | --- | --- | --- |
| STEPBible TIPNR | [提交 5de0a47f35f0fc13dfe1430d104e5db8a4285f9c 的檔案](https://raw.githubusercontent.com/STEPBible/STEPBible-Data/5de0a47f35f0fc13dfe1430d104e5db8a4285f9c/Proper%20Nouns/TIPNR%20-%20Translators%20Individualised%20Proper%20Names%20with%20all%20References%20-%20STEPBible.org%20CC%20BY.txt) | CC BY 4.0 | `d595b9163d32a400bb0ef96b27a6de58335a63da840b82531fe9f5e1d16a318c` |
| Pleiades | [4.1 封存版固定提交](https://codeload.github.com/isawnyu/pleiades.datasets/zip/b6a6790f71c45e4a4ef60fce296c506f28f458bf) | CC BY 3.0 | `3f75b0511eaf8b15515a8ae069b349fc74e768237ec7409cb9c96f6aa311762a` |
| Andrea Titolo、Alessio Palmisano，From Villages to Empires | [Zenodo 1.2 版原始封存檔](https://zenodo.org/api/records/17285091/files/UnitoAssyrianGovernance/villages-to-empire-dataset-1.2.zip/content) | CC BY 4.0 | `4f6a907a9550442628b7bc2980cbad8ef8ea350c92c5c2b7a14b4fde788dd54b` |

- TIPNR 由 Tyndale House, Cambridge 起初編製，現由 STEPBible.org 維護。可核對異名及經節。OpenBible 轉錄的座標與 OpenBible 同計一項證據。[STEPBible 資料庫與授權](https://github.com/STEPBible/STEPBible-Data/tree/5de0a47f35f0fc13dfe1430d104e5db8a4285f9c)
- Pleiades 為 The Contributors 所編。4.1 為 2025-05-28 的正式封存版。ZIP 共 290,984,719 bytes，內含各地名的 JSON 與 GIS 用 CSV。可直接從 `data/gis/places.csv`、`names.csv` 和 `location_points.csv` 訪查幾何與異名。[Pleiades 下載與授權](https://pleiades.stoa.org/downloads) · [4.1 版本說明](https://github.com/isawnyu/pleiades.datasets/releases/tag/v4.1)
- From Villages to Empires 論文摘要記載 5,542 處南黎凡特遺址。下載的 1.2 版 CSV 實際有 14,273 筆遺址時期紀錄、5,557 個相異 `SiteID`，ZIP 同時含 GeoPackage、欄位說明、授權與版本紀錄。調查涵蓋不同地區與年代，應按遺址、年代、定位品質和原調查記錄查核。[論文](https://doi.org/10.5334/joad.158) · [資料 DOI](https://doi.org/10.5281/zenodo.17285091)
