# 拈鬮分地

本站以約書亞記 13–21 章為主，介紹示羅勘地、拈鬮、支派疆界與城邑、未得之地，以及利未人的城。地圖版本為 **本站經文重建圖・第 1 版（2026）**。疆界隨經文與地點證據的完整程度呈現為實線、虛線或斷口。界段不足以圍出有效範圍時，城邑以光暈呈現。

## 建置與預覽

在 Windows PowerShell 使用 Node.js 22。建置使用隨本站附上的資料 JSON 和暈渲，clone 後可直接執行。

```powershell
npm.cmd ci
npm.cmd run dev
npm.cmd run build
npm.cmd run preview
```

開發網址為 `http://127.0.0.1:3013`，發布版預覽為 `http://127.0.0.1:4213`。建置先執行型別檢查及測試，再輸出 `dist/index.html`。把這個 HTML 單獨複製到其他地方，即可從檔案總管離線開啟。發布版上限為 1,500,000 bytes。知識庫及信望愛的外部連結需要網路。

## 頁面與直達網址

以下路徑可加在站點網址或 `file:` 網址後。預覽時可直接使用表中的連結。

| 頁面 | 內容 | 直達範例 |
| --- | --- | --- |
| 示羅勘地與七鬮 | 二十一人的勘地停駐點、分地次序 | [勘地第 2 幕](http://127.0.0.1:4213/#scene-02)、[第 3 鬮](http://127.0.0.1:4213/#lot-3) |
| 地圖工作台 | 土地怎麼分、人怎麼住、實際取得多少 | [分地](http://127.0.0.1:4213/#tab-split)、[城邑](http://127.0.0.1:4213/#tab-live)、[已得與未得之地](http://127.0.0.1:4213/#tab-taken) |
| 地圖卡片 | 支派、地點、界段及相關敘事 | [猶大](http://127.0.0.1:4213/#allot-judah)、[基色](http://127.0.0.1:4213/#place-gezer)、[加拿河一段](http://127.0.0.1:4213/#seg-kanah-03) |
| 名冊 | 地名與利未城 | [名冊首頁](http://127.0.0.1:4213/#archive)、[地名](http://127.0.0.1:4213/#archive-directory)、[利未城](http://127.0.0.1:4213/#archive-levite) |

## 資料與條目連結

經文由知識庫的 `raw_scripture/` 抽出。卡片原稿在 `content/`，引文經由經節或來源檔的行號核對。地點分筆、支派城邑和經文界段由 `spec/` 管理，定位的候選、採用理由和裁決分別見 `evidence/位置候選.json` 與[位置考證](位置考證.md)。圖層的資料格式見[幾何規格](spec/geometry-v1.md)，外部資料的版本、授權及改動見[素材來源](素材來源.md)。

```powershell
npm.cmd run verses
npm.cmd run content
npm.cmd run entries
```

`src/data/entries.json` 以地點、卡片或利未城授予紀錄的 ID 索引。每筆有 `type`、`name`、`path`、`url`，產生時逐筆核對 vault 內的 Markdown。預設指向[知識庫網站](https://andyjr5566.github.io/Bible_wiki_zh_website/)。前端既有的 `VITE_WIKI_BASE` 可於開發或建置前設定。接上索引時，去掉基底網址末尾的斜線，再接該筆 `path`，即可沿用這個設定。vault 外沿用已產生的經文和條目索引。

## 重建地圖

重建需 Python 3.11。先安裝 `python -m pip install PyYAML numpy Pillow`。只改城址裁決或經文界段時，可直接重跑幾何和核對圖。若缺上游原檔，再由第一組指令補齊。原檔保存在 `collect/`，來源檔和雜湊見[素材來源](素材來源.md)。

```powershell
npm.cmd run geodata -- --download
npm.cmd run reference:download
npm.cmd run elevation
npm.cmd run hydro
npm.cmd run hydro:check
```

`geodata` 輸出 OpenBible 候選與 Natural Earth 比對底圖。`elevation` 產生全區與河谷局部高程。`hydro` 產生河線、谷線和岸線，並取得缺少的 ESA WorldCover 瓦片與 Landsat 影像。正式暈渲使用 Blender，從全區高程與岸線產生明暗兩版。將本機 Blender 執行檔所在目錄加入 PATH 後，可用以下指令重建。

```powershell
blender --background --factory-startup --python scripts/blender/build_relief.py
```

城址採用依[位置考證](位置考證.md)的裁決。若要從提案重做第二版城邑裁決，先執行 `node scripts/apply-city-rulings.mjs`。改了底璧、西緬或加拿河的實例輸入時，先執行 `npm.cmd run examples`。`geometry-v0.json` 保留固定的勘地停駐點，必要時用 `npm.cmd run geometry` 由示意稿重建。

```powershell
node scripts/build-geometry-v1.mjs
python -B scripts/render-geometry-v1.py
npm.cmd run build
```

全精度幾何寫至 `src/data/geometry-v1.json`，七張核對圖寫至 `tools/out/P2B/`。發布建置會選取前端用到的資料，線段採 40 公尺容差簡化，顯示座標通常取小數第 4 位。裁切遮罩採無損打包，保留原精度。

## 閘門

- `npm.cmd run verify` 執行 TypeScript 型別檢查與 Vitest。測試涵蓋經文與卡片格式、分地次序、支派城邑與利未城、城址裁決、幾何與發布版資料。
- vault 內逐字核對引文及來源、比對卡片輸出並檢查條目檔案存在。vault 外略過需要讀取知識庫原檔的測試。任何環境都禁止條目索引含 `obsidian://`。
- 全精度及發布版幾何都檢查界段斷口、有效多邊形、地名和支派名位置、填色落水及跨越約但河。河界離原水系最多 300 公尺。
- `npm.cmd run hydro:check` 可另外驗證岸線環及河流入湖、出湖與匯流接點。建置會另檢查單檔大小。電腦上備有 Chrome 時，可執行 `node scripts/check-singlefile.mjs` 檢查桌面與手機尺寸下的離線地圖和直達卡片。
