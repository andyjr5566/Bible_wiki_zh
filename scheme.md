# Scripture Knowledge Base Scheme

本檔是 `scripture/` 的設計原則與決策記錄，供人與 agent 理解「為什麼這樣設計」。
操作入口見 `agent_start_prompt.md`。
正式 production chapter workflow 由 `util/run_chapter_manual.py` 主導；
`util/run_chapter.py` 是底層 orchestrator，M3/M6 的外部 model/API 路徑已停用。
資料結構契約見 `_config/schemas/*.json`。

核心一句話：**模型不碰結構，程式不碰內容。** 所有 markdown 由 render 程式從 payload 生成；格式合規是結構性保證，不靠模型自律。

---

## 1. 架構總覽

正式 production flow：

```text
來源準備
→ Commentary Agent 全文閱讀 + read_log
→ STEP full raw machine validation
→ Agent 建立 link_candidates.yaml
→ semantic_lookup.py → candidate_similarity.md（語義近鄰＋Rerank 報告）
→ freshness hard gate 驗證
→ resolve / link_plan
→ run_chapter_manual.py prompts
→ Agent 手寫 M3 entry_content/*.yaml
→ 重跑 prompts 更新 M6 prompt
→ Agent 手寫 M6 chapter_content.yaml
→ check
→ M5 verse_links（程式）
→ render
→ validate
→ B 類 link_updates
→ final gates
```

```text
資料層（人工與程式填寫）.tmp/第x章/*.yaml —— 每種有 JSON Schema
  link_candidates.yaml   Agent 判斷候選去留與 evidence/surfaces
  link_plan.yaml         resolver 程式產生 A–E
  entry_content/*.yaml   Agent 依實際 M3 prompt 手寫
  verse_links.yaml       程式產生
  chapter_content.yaml   Agent 依實際 M6 prompt 手寫
  link_updates.yaml      Agent 填 summary/relation，程式安全套用
呈現層（程式）render_entry.py / render_chapter.py
  payload → markdown；frontmatter、H2 順序、accumulation 標記、alias 格式全由程式排版
```

M3 manual production 預設使用 large batch，避免重複輸入共同 prompt context；只有明確指定 `--batch-size` 時才分批。
M3 / M6 的舊外部 model/API 自動生成路徑已停用；正式 production 一律使用 `run_chapter_manual.py` + Agent 手寫 payload。模型端點設定若仍供 embedding 等其他工具使用，與 M3/M6 chapter production 無關。

**決策記錄：模板不設 `_templates/` 資料夾。** 條目與章節的 markdown 結構直接寫在 render 程式內（有 round-trip 測試保證 `render(parse(x)) == x`）；設獨立模板檔會造成兩份真相。模型永遠看不到模板——這才是原則的重點。

---

## 2. 目錄結構

```text
scripture/
├── scheme.md / agent_start_prompt.md
├── raw_scripture/{標準書名}/第{章}.txt     # 本地經文，每行一節，不得改寫
├── raw_data/                               # 註釋 crawl 與 STEP extract 的正式來源文字
├── .stepbible_data/                        # STEP 官方資料集可重建快取（gitignored）
├── _config/                                # bible_books、schemas、homonyms、endpoints、maintenance
├── util/                                   # 全部工具；輸出在 util/output/
├── appendix/fhl_maps/                      # FHL 地圖資料；筆記由 build_fhl_maps.py 生成
├── 【正典序號 書名】/                       # 例 01 創世記/、02 出埃及記/
│   ├── 第x章.md                            # 每章唯一主檔（render_chapter 產物）
│   └── .tmp/第x章/                         # 該章全部中介 payload
└── link_folder/{人物|地點|主題|背景|歷史|原文|文化|神學|互文|解經爭議|事件|...}/
```

- 書卷資料夾負責順讀；`link_folder/` 全域共用，負責跨章累積知識。
- 一條目一主分類；其他性質放 `secondary_types`，不得多資料夾重複建檔。新增分類必須適合跨章累積。
- 章節檔只有 `第x章.md`；不建 `經文/`、`註解/` 等平行資料夾，不為未來章節預建空檔。

---

## 3. 內容決策規則（模型／agent 的判斷邊界）

### 3.1 資料驅動 link 判準

建 link 前兩問：**此詞是否由本章經文或有效 raw text 明確觸發？是否有足夠資料支撐一個條目？** 任一為否就不建。

- 可建：經文明確出現的人物／地點／事件；來源明確解釋的概念、原文、象徵、互文、神學。
- 不建：AI 覺得重要但來源未提；只靠神學常識聯想；只能寫 2–3 行 stub；普通名詞而來源未賦義；為了讓庫看起來豐富。
- 普通詞不 link；來源賦予特殊意義時 link 完整概念短語（`[[屬靈淫亂]]` 而非 `[[淫亂]]`）。
- 新條目內出現的新詞不自動長出第二層條目，仍須各自通過上述判準。
- 不設每章條目數上限，也不因人物看似普通而先驗排除——只由已收集資料決定。
- STEP 可直接觸發原文候選，但候選仍須有研究價值、跨章累積價值或足以成篇的實質內容；
  不為每個功能詞、詞形或 Strong 編號批量建頁，Strong 編號是資料欄位，不是 wiki ID。

### 3.2 命名與 alias 語義

- `link target = 條目檔名`、`alias = 經文原詞`：`[[條目完整名稱|經文原詞]]`。
- 原文類條目名用「中文（音譯）」如 `皂莢木（atzei shittim）`；互文類用「簡短標題（經文）」如 `天上真聖所（來9：23-24）`——讀者要能從名稱知道在講什麼。冒號一律全形 `：`（半形 `:` 是 Windows 檔名非法字元，程式會自動正規化）。
- **同名不同實體必須分檔且全部加最小穩定限定詞**（`示劍（城）`／`示劍（哈抹之子）`），不得讓任一個獨占裸名；登記於 `_config/link_homonyms.yaml`，resolver 遇裸名列入 D 類。限定詞用長期可辨識的關係／職分／類型，不用流水號。
- 同一實體多性質＝一檔＋`secondary_types`，不是同名詞。歧義裸名不得放進 YAML `aliases`。
- 跨章引用寫完整路徑 `[[28 何西阿書/第1章|何西阿書 第1章]]`，不寫 `[[第1章]]`。

### 3.3 A–E 類語義（link_plan）

| 類 | 意義 | 動作 |
|---|---|---|
| A | 既有條目已含本書卷本章累積 | 直接用（verse_links 連 existing_title） |
| B | 既有條目，本章尚未累積 | `link_updates.py` 安全累積（人填 summary/relation） |
| C | 不存在且資料足夠 | Agent 依 M3 prompt 手寫 entry_content payload，再由程式驗證與 render |
| D | 同名／分類衝突、資料不足 | 人工判斷，不得自動建立或連結 |
| E | 不應建 link | 純文字 |

resolver 比對序：完全同名 → aliases → 音譯基名（裸名「皂莢木」命中「皂莢木（atzei shittim）」）→ 同名映射；歧義一律進 D。命中後核對分類相容（type 或 secondary_types），不相容進 D。此序純字面，抓不到「措辭不同、意思相同」的近似重複——該缺口由 §3.5 語義近鄰索引以附註補上（不改分類，僅供人工判斷）。

### 3.4 條目內容原則

- 定義要完整說明原文、字義與本章用法，不吝嗇篇幅；一切陳述可對回來源。
- 來源依據每項格式「標籤: 位置說明（URL）」，URL 取自本章 source_manifest 的 OK 來源（程式驗證）。
- STEP 支持詞形、lemma、Strong、morphology、context gloss 與 lexicon 義域等語言事實；
  lexicon 是可能義域而非本節自動語境義，morphology 也不自行證明神學結論。語言事實與
  commentary 解讀要分開寫；統計 CT／GT／KC／BH 的共識或分歧時，STEP 不得算一票。
- 相關條目只能指向已存在或同批建立的條目完整名稱；渲染前由程式閉合——裸經文引用（創3:24）改寫為對應互文條目全名，無對應者移除並回報。
- 正式條目的 `定義`／`主題發展` 是保護區：每章任務只累積，不重寫（除非使用者要求）。
- 候選條目（status: candidate）每卷完成後清理：多次引用者升級、重複者合併、長期無支撐者處置。

### 3.5 語義近鄰索引與二階段語意裁判（近似重複的防線）

**要解決的問題**：字面比對（§3.3 resolver 比對序）只認得同名／alias／音譯基名，看不出「措辭不同、意思相同」。

**機制**（兩道防線，先報告後附註）：`build_embedding_index.py` 把每個條目的「標題＋分類＋別名＋定義＋主題發展＋相關條目＋累積摘要」嵌成向量存 `util/output/embedding_index.{npz,meta.json}`（增量更新，只重嵌變動條目）。
（1）候選定稿前：`semantic_lookup.py --candidates 書名 章` 採**二階段檢索＋裁判架構**：
  - **字面規則篩選**：確切同名／正規化同名無歧義條目（exact/alias）直接通過，不打 Rerank API（節省請求與延遲）。
  - **第一階段 Retrieval**：針對模糊、衝突與新建候選，將「名稱＋分類＋evidence＋surfaces」合成富查詢，從全庫索引檢索 Top K（預設 5~8 名）。
  - **第二階段 Reranker（選用，預設關閉）**：由 `_config/model_endpoints.yaml` 的 `tasks.rerank.enabled` 決定。啟用時結合「待建立詞＋出現位置＋候選類型＋本章上下文＋經文用詞」Query 與候選條目摘要 Document 重排；可接 OpenAI 相容的 rerank 端點或 `type: jev` 端點。現有 `nvidia/llama-nemotron-rerank-vl-1b-v2:free` 在本語料上分不出「有／沒有對應條目」（`_config/reranker_calibration.yaml`），所以關閉；判定由第一階段的 embedding 規則決定。換模型須先校準、分得開才啟用。
  - **報告輸出**：寫入 `.tmp/第x章/candidate_similarity.md`，開頭先列需要判斷的候選摘要；字面直接對上既有條目的候選只留一行判定，其餘每項包含字面解析、Top K 表格（Similarity，啟用重排時另有 Rerank 分數與 `rerank_margin`）與結構化判定（`✅ 建議使用既有條目` / `⚠ 需 Agent / 人工判斷` / `🆕 建議建立新條目`）。Agent 據此決定改名（歸 A/B 累積）或照建——這是主要防線，發生在建條目之前。
（2）resolve 時：程式自動對 C／D 候選查近鄰寫進 `link_plan.yaml` 的 `semantic_hint`，當第二道安全網。

**邊界（與整體原則一致：機械不可證者只提示、不裁決；可機械證明者嚴格守門）**：

- **判定分數 advisory vs 報告存在與 Freshness hard gate**：相似度與 Rerank 判定的分數與建議為輔助人工／Agent 決策之 *advisory report*，不自動變更分類、不自動合併實體；但 `candidate_similarity.md` 報告本身「是否存在、各項上游依賴 provenance（候選檔 SHA、embedding 指紋與條目庫即時同步、link_index SHA、homonyms SHA、rerank 政策版本、校準檔 SHA）是否一致 fresh」，則為機械可證的 *hard gate*——`candidate_similarity` freshness/readiness 由 `run_chapter_manual.py prompts/check/run` 與 `check_chapter_files.py --preflight` 共用 hard gate；MCP 正式流程透過 manual wrapper 繼承同一 gate。
- **Precision 優先於 Recall**：不將 Rerank score 單純視為自動合併機率；同時審視 Top1 分數、Top2 分數、Margin 與分類相容性，模糊案例一律標 ⚠ 交由人工或 Agent 審核，避免將不同實體誤合併。
- **降級不中斷**：Rerank 服務不可用或失敗時自動降級為純 Embedding 相似度報告（狀態標為 `partial` 或 `degraded`，preflight 附帶 ⚠ 警示放行；重排關閉時標 `disabled`，同樣放行）；resolve 的 `semantic_hint` 在索引缺失、模型不符、端點不通時靜默略過，主流程照跑。
- **同步是機械可證，故硬擋**：「索引有沒有跟上條目庫」與「相似度像不像」不同——前者可用雜湊比對證明。`build_embedding_index.py --check` 與 `check_chapter_files.py` 在收尾驗證索引同步（不打網路），過期即 FAIL 並給補救指令；漏跑的下場是下一章的近鄰報告查不到本章新條目，靜默且延後爆發，所以必須擋。
- **與 embedding 模型綁定**：向量跨模型不可比，混用後相似度看似合理實為垃圾。meta 記錄模型名與維度，載入端比對現行設定，不符即拒用並要求 `--rebuild`（此為機械可證，故可硬擋）。
- **⚠ 規則經跨卷實測校準（含全新章節模擬）**：現用 `nvidia/nemotron-3-embed-1b`，query／passage 為非對稱向量空間（同句兩空間 cos≈0.6，絕對分數整體偏低）。候選報告的 ⚠ 標「**top-1、非同實體**（resolver `base_name` 對不上）、**分類相容**（`type_compatible`，含 secondary_types）、**≥0.60**」的近鄰（`semantic_lookup.REPORT_FLAG_FLOOR`）。校準過程（跨 5 卷 151 候選）：絕對門檻不可行——條例密集章的兄弟條目彼此 0.6–0.75，0.55 會標 93%；真改名／重複對（含勘誤刪掉的舊名、`剪除（kareth）→從民中剪除（karet）` 這種字面構不著的）全以 top-1 出現且 ≥0.68；再用遮罩模擬「本章條目尚不存在」的全新章節（真實使用情境），僅 top-1 規則標 42%（FP 主力＝事件候選→其主角人物／地點的跨分類鄰居），加分類相容條件降到 17% 且不損失真對。**候選互查**（同報告第二節）另補全新章節的盲區：兩個同概念候選在索引裡都查不到，只有彼此比對能抓（申13 的兩對章內重複 0.84–0.90 即實例）；query-query 空間實測真重複 ≥0.84、相關但不同 ≤0.78，取 `INTRA_FLAG_FLOOR=0.80`。resolver 附註用裸名查詢，另行校準 `SEMANTIC_HINT_THRESHOLD=0.40`（裸名噪音上限≈0.24、真近似 0.42–0.57）。換 embedding 模型後以上全部失效須重新校準。索引一律用 `input_type=passage`、查詢用 `query`，不可混。

---

## 4. 資料流契約

```text
raw_scripture + 正式 raw_data
→ link_candidates.yaml（Agent 判斷）
→ semantic_lookup.py → candidate_similarity.md（語義近鄰＋Rerank 報告）
→ freshness hard gate 驗證
→ build_link_index.py → resolve → link_plan.yaml（程式分類 A–E）
→ run_chapter_manual.py prompts
→ entry_content/*.yaml（Agent 手寫 M3）
→ verse_links.yaml（程式掃描）
→ chapter_content.yaml（Agent 手寫 M6）
→ render_entry / render_chapter（程式渲染全部 markdown）
→ link_updates.py（B 類，人填內容、程式冪等寫入標記區）
→ 驗證鏈 → commit
```

- `link_plan` 只決定「用哪個條目、放哪、什麼類別」；寫內容一律回到 raw text 與經文，不得依 plan 編內容。
- 本章整理（organization）是「### 小節（vX-Y）」分段的整合性散文：以經文與問題為主軸，出處標在句尾或段尾（經文本身寫明的事直接附經節；各家相反時才讓來源當主語），份量門檻隨章節長度由程式驗證；章節「參考資料」由程式從 source_manifest 注入 OK 來源 URL，模型不手寫。
- 經文本文只取自 `raw_scripture`，render_chapter 逐字對齊；wiki-link 由程式掃描已知詞彙套用（子字串保證、長詞優先、目標閉合），模型不再手寫經文區。已知詞彙＝候選名＋條目全名＋括號前裸名＋條目 aliases（A/B 取全庫索引、C 取本章 payload）＋候選宣告的 `surfaces`——經文用條目全名與 aliases 都對不上的簡稱時（桌子→陳設餅桌子），在 link_candidates 為該候選宣告 surfaces；同詞在本章多義用 `{phrase, verses}` 限定節次（出26「幔子」v1-13 幕幔、v31-33 內幔）。同一詞推導出多個條目＝歧義，整詞不連並記 manual_review（宣告的 surfaces 優先於推導，可用來裁決）。
- 正式 raw source 全文保留且可追溯，但 source truth 與 prompt context 分層。正式 manual production 中：每章四套 commentary 由 Agent 依 sources.md 各自全文閱讀一次；M3/M6 prompt 不重複內嵌 commentary 全文；STEP full raw 由 machine validation 驗證；M3/M6 只注入 deterministic task-aware STEP projection。
- 累積標記 `<!-- accumulation:{書}:{章}:start/end -->` 由程式生成與定位；同書卷一個 `### 標題`、章次依序排列，重跑冪等。

### 4.1 本章整理的呈現（筆記庫與網站的契約，2026-11-23）

讀者回饋（2026-11-20，出8）：經文、註釋、整理者的話、原文混在同一段。使用者決定**不加寫作規則**，由程式處理，
所有章節共用、網站不做每章專用的設計（網站設計記錄在網站 repo `dev-notes/reading-layers/`）：

| 讀者的問題 | 筆記庫（程式，render 時自動做） | 網站（通用元件） |
|---|---|---|
| 哪句是聖經 | `util/present_organization.py`：「」引句比對和合本（標點、新舊版異體字不算），唯一對到就在後面補節數 `（3節）`／`（詩33:9）`；對不到或不只一處就不補 | 「」緊接經節括號 → 褐色字＋可點的經節標籤 |
| 哪句是哪本註釋 | 同一支程式把 CT／GT／KC／BH 換成黃迦勒、拾穗、KingComments、BibleHub（名單 `_config/source_names.yaml`；標題、「」引句、[[連結]]不動） | 名稱加點狀底線，點了看說明卡 |
| 原文打斷閱讀 | 寫作時就收進 `> [!original]-` 卡片（2026-11-29 起；`check` 對新章擋正文裡的希伯來字與 Strong 編號） | 舊章句中的希伯來／希臘字與 Strong 編號收成「原文」小按鈕 |
| 英文穿插太多、文章顯得很長 | 不處理（寫作格式照舊「英文原句」（名稱：中譯）） | 只顯示中譯，英文收成按鈕（使用者 2026-12-07 定案） |

- 本章整理用三種可摺疊卡片（2026-11-29 起規定，範本 `01 創世記/第1章.md`）：`> [!original]-`（原文資料）、
  `> [!background]-`（大段背景）、`> [!application]-`（靈意、應用），網站用不同顏色呈現、預設收起。
- 2026-12-07 讀者回饋（創1：「像翻字典逐字解釋」）後，另定寫作規則：本章整理每個 `####` 是一個主題單元
  （引出→原話→白話講述→表格→收束），規則在 `writing_rules.md`；寫完過出廠驗收（閘門、來源關、兩位模擬讀者盲讀 `util/reader_review.py`），新章沒通過標 `draft: true` 不上站。
- 閘門 `util/check_layers.py` 只看內容問題：SCRQ（引句後的節數對不上那幾節經文，新章擋）、EVAL（替來源下評語）、
  SRCNAME（沒登記的註釋書名）。`rerender` 渲染後會列出剩餘項目。
- 程式改的是主檔的「本章整理」，`.tmp` 的 yaml 照舊（寫作者寫代號即可）；下次 render 從 yaml 再算出同樣的結果。
  掛名護欄（`run_chapter.py` 的 `_attributed_quotes`）同時認代號與名稱。

---

## 5. 程式強制界線

以下規則已由程式結構性保證，agent 無需（也不得）手工替代：

- **結構**：frontmatter、H2 順序、模板、alias 格式、標記區——render 程式產物必然合規；結構驗證出錯＝程式 bug，修程式而非叫模型重寫。
- **安全**：覆寫保護（含其他章累積的既有條目拒絕覆寫）、檔名安全字元、`rename_markdown.py` 同步全庫連結、`link_updates` 只動標記區。
- **正確性**：verse_links 的 phrase 必為經文子字串且 target 閉合；related_entries 渲染前閉合（無對應條目者移除並回報）；條目 sources 與章節參考資料的 URL 以 source_manifest 為唯一事實來源；本章整理份量門檻依章節長度驗證；book/chapter 以程式認定為準；驗證左移（payload 層擋錯＋錯誤回饋重試）。
- 舊成品格式遷移用 `normalize_format.py --scope all --dry-run` → 套用 → 再 dry-run 必須 0 變更。

---

## 6. 驗證與 commit gate

```text
check_existing_links.py 【序號 書名】/第x章.md --missing   # 章節連結完整
build_link_index.py                                        # 索引可重現（CI 用 --check）
build_embedding_index.py --check                           # 語義索引與條目庫同步（雜湊比對，不打網路）
validate_knowledge_base.py                                 # ERRORS=0（新增檔違規為 blocking）
link_quality_check.py 【書名】                              # CRITICAL=0
verify_links.py 【書名】                                    # BROKEN=0, INVALID=0, UNKNOWN=0（PENDING_SCRIPTURE_REFS 可存在）
audit_knowledge_base.py --check-due                        # PASS
python -m unittest discover -s util/tests                  # 工具測試（CI 必跑）
```

全部成立才 commit + push；CI 為最終守門。回報只列結論數字（errors/critical/broken 計數）與需人工決策的項目，不貼完整報告。

---

## 7. 來源規約

- 正式來源分兩層：四套 commentary（ccbiblestudy CT／GT、KingComments KC、BibleHub Study BH）
  與 STEP Bible 原文證據層。STEP 不是第五套 commentary，也不參與 commentary 共識票數。
- Commentary 一律先用 `crawl_bible_text.py` 轉成 `raw_data/*.txt`；STEP 一律用
  `extract_stepbible.py "書名 章" --data_path .stepbible_data --output_path raw_data --download`
  擷取成 canonical `raw_data/stepbible_{english_book}_{chapter}.txt`。兩路都先落地再讀本地檔；
  禁止硬猜 URL，已存在不覆寫（MCP 正式覆寫需明確 `overwrite=true`）。
- `build_source_manifest.py` 純依磁碟現況產生四套註釋＋STEP 列，不下載資料。所有狀態 OK 的正式來源都完整進 provenance／validation，但 gate 依 kind 分流：四套 commentary 走 Agent 全文閱讀＋三段逐字引句（含後 1/3）的 `read_log.md`；STEP 走 formal parser 的 book/chapter、verse coverage、word/Strong/morphology/original script、SHA-256 machine receipt。Manual M3/M6 只重用 commentary 閱讀結果與 STEP projection；STEP 缺檔用 extractor 補，註釋缺檔用 crawler 補。
- STEP 原始資料來自 [STEP Bible](https://www.stepbible.org/) 的
  [STEPBible-Data](https://github.com/STEPBible/STEPBible-Data)，依 CC BY 4.0 使用；
  `raw_data/stepbible_*.txt` 是衍生擷取檔，必須保留 STEP Bible 與 CC BY 4.0 歸屬。
- URL 模式：
  `https://www.ccbiblestudy.org/{Old|New}%20Testament/{卷代碼}/{卷號}{CT|GT}{章2位}.htm`
  `https://www.kingcomments.com/en/bible-studies/{KC_slug}/{章}`
  `https://biblehub.com/study/{book_slug}/{章}.htm`
- ccbiblestudy CT/GT:
	https://www.ccbiblestudy.org/{Old|New}%20Testament/{卷代碼}/{卷號}{CT|GT}{章2位}.htm
	例：27Daniel/27CT03.htm, 27Daniel/27GT03.htm, 28Hosea/28CT01.htm, 28Hosea/28GT01.htm, 01Gen/01CT01.htm, 40Matt/40CT01.htm
- KingComments:
	https://www.kingcomments.com/en/bible-studies/{KC_slug}/{章}
	例：Dan/3, Hos/1, Gen/1, 1Sam/1, Song/1
- BibleHub Study:
	https://biblehub.com/study/{book_slug}/{章}.htm
	例：daniel/3.htm, hosea/1.htm, 1_samuel/1.htm
- 有效性：404、目錄頁、導覽列、亂碼、與本章無關、過短無料＝無效；只記錄於 manifest，不得作依據。
- 大章節（>60 節或來源單檔 >120KB／合計 >250KB）：程式自動等比截斷來源餵入（`util/source_excerpts.py`）；不再有人工三階段分段流程。

---

## 8. 維護

- 每累計 10 章：`audit_knowledge_base.py --all --checkpoint 10`；每卷完成：`--book 【書名】`。報告只是人工決策線索，不自動刪併升級。間隔記錄在 `_config/maintenance_policy.yaml`，`--check-due` 阻止漏檢。
- FHL 地圖：`build_fhl_maps.py` 生成與同步（`--check` 驗證）；章內 `fhl-map-links` 標記區由程式管理，render_chapter 原樣保留（passthrough），人工補充放 `fhl-map-manual` 標記後。
- 每卷完成後清理 `_待分類/` 與候選條目。
