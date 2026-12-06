## vexp - Context-Aware AI Coding <!-- vexp v3.3.8 -->

### Context strategy: call run_pipeline ONCE at task start
If the task already names the files/symbols to touch, skip run_pipeline. Otherwise one
`run_pipeline({ "task": "..." })` returns ranked pivot files with line ranges and
blast radius. Do NOT open files one by one to find your way around - every extra
tool call costs a turn. Call it again ONLY when the task moves to a new area.
`get_skeleton` for files to understand, not edit. `verify_done` before calling a
multi-file task complete, then RUN the tests it names.

### Query shape (do this)
Anchor the task on real identifiers (ClassName, functionName) or file paths:
`run_pipeline({ "task": "fix JWT expiry in AuthService.validateToken" })`

vexp runs entirely on this machine, index in `.vexp/`;
`run_pipeline` transmits nothing to any external service.
On `status: "degraded"` or 0 pivots the index is still building - use your own tools.
For literal string sweeps use your native search - do NOT route text sweeps through vexp.
Repo SOURCE only: logs, dist/, node_modules/ and files outside the repo are NOT indexed.
<!-- /vexp -->

# Hermes Scripture — 共享 Agent 憲法

本檔是 Claude Code、Codex CLI、Antigravity CLI 共用的專案核心規則與流程索引。
上方 vexp 區塊管程式碼導航；本區塊以下管**這個聖經知識庫本身的內容紀律**。
完整 SOP 不複製進來——各節末尾指到權威文件。
## 規則權威範圍

- `AGENTS.md`：跨任務共同遵守的 evidence、source、licensing、validation 與 production invariants。
- `agent_start_prompt.md`：新章 production 的具體 workflow。
- `agent_maintenance_prompt.md`：已完成章節勘誤／補充的具體 workflow。
- `agent_rewrite_prompt.md`：已完成章節依新寫法逐章改版的具體 workflow。
- `scheme.md`：架構、來源與設計決策。
- 當次 `util/run_chapter_manual.py prompts`：只對該次 M3／M6 的 payload schema、欄位要求、輸入範圍與寫作格式具有最高權威。
- 若權威文件之間出現真正衝突，不自行選擇其中一方覆蓋其他規則；標記 `unresolved` 並交人工裁決。

## 專案定位

- `scripture/` 是繁體中文聖經研經知識庫：書卷資料夾負責逐章順讀（每章唯一主檔 `【序號 書名】/第x章.md`），`link_folder/` 全域共用、負責跨章累積的知識條目。
- Production 章節主檔與由 payload 管理的內容，原則上由 render 程式從
  `.tmp/第x章/*.yaml` 生成，不直接手改渲染結果。
- `link_folder/` 既有條目的維護方式依 `agent_maintenance_prompt.md`：
  可直接修正其允許直接維護的欄位；跨章 accumulation 則走
  preview → token → apply 流程。
- 不得繞過正式 workflow 直接修改由 renderer / accumulator 管理的結構。
- 資料層（人／agent 手寫，每種有 JSON Schema：`_config/schemas/*.json`）與呈現層（render 程式）分離。

## 來源架構

- 每章 production 使用**四套 commentary**（ccbiblestudy CT、ccbiblestudy GT、KingComments KC、BibleHub Study BH）＋**一份 STEP Bible 原文證據檔**。
- 準備：commentary 用 `util/crawl_bible_text.py` → `raw_data/*.txt`；STEP 用 `util/extract_stepbible.py "書名 章" --data_path .stepbible_data --output_path raw_data --download`；再用 `util/build_source_manifest.py` 重建 manifest。
- `build_source_manifest.py` 純依磁碟現況產生，不下載。**絕不手寫 `source_manifest.md`**（裸檔名會被靜默丟棄，是利／民／申整卷損毀的根因）。
- 禁止硬猜來源 URL；`raw_data` 已存在不覆寫（MCP 正式覆寫需明確 `overwrite=true`）。
- `raw_data/stepbible_*.txt` 衍生自 STEP Bible / STEPBible-Data，依 CC BY 4.0，必須保留歸屬；本庫自己的 Apache-2.0 不取代該上游授權。
- 一條目一主分類（其他性質放 `secondary_types`，不得多資料夾重複建檔）；同名不同實體必須分檔並各加最小穩定限定詞，登記 `_config/link_homonyms.yaml`。

## Commentary 與 STEP 的角色區分

- 四套 commentary 是**散文解讀層**：統計共識或分歧時，只計 CT／GT／KC／BH。
- STEP 是**原文證據層，不是第五套 commentary，永遠不算一票**。
- STEP 可支持：詞形、lemma、Strong、Extended Strong、morphology、context gloss、lexicon 義域。**lexicon 是可能義域，不是本節自動語境義；morphology 不自行證明神學結論。**
- **STEP absence 不是證據**：STEP 未在 projection 出現、或 brief lexicon 未列某義，不等於「STEP 否定該義」或「原文查無此義」，不得用來否定 commentary 的解經延伸。
- **正面分層寫法**：先寫 STEP 能確認的字形／lemma／Strong／morphology／本節譯義與簡要義域，再寫「部分註釋進一步理解為……」。除非 STEP 與 commentary 在 Hebrew／Strong／morphology／lexical identification 上有明確可驗證衝突，否則不要寫成「這個字並不證明」「原文沒有這個意思」「不能從中文譯名倒推」。
- Strong 編號是資料欄位，不是 wiki ID；不為功能詞、詞形或 Strong 批量建頁。

## M3／M6：一律人工 payload

- M3／M6 一律**人工手寫 payload**；外部模型／API 自動生成路徑已停用。
- 正式流程是 `util/run_chapter_manual.py`（`prompts` → 手寫 → `check` → `run`）。MCP 的 `run_chapter`、`render_manual_chapter`、`prepare_manual_payload_prompts` 等名稱固定走這條人工路，不得偷換成自動生成。
- **實際 M3／M6 寫作格式，以當次 `run_chapter_manual.py prompts` 落地的 prompt 為最終規格**，優先於本檔與 SOP 的任何摘要。
- `lint_chapter_content` 只是格式提示；結構閘門是 `check_manual_payloads` / `check`。

## Commentary 全文閱讀

- 每章四套 prose commentary **各自全文閱讀一次**（不是 prompt 摘要、不是 grep 關鍵字）。

- 在 `.tmp/第x章/read_log.md` 每套登記行數＋**三段逐字引句，至少一段出自該檔後三分之一**。

- `source_manifest.md` 與 `read_log.md` 是 read gate 本身需要先建立／更新的驗證產物；它們不受「PASS 前不得動 production 內容」限制。`source_manifest.md` 仍必須由 `build_source_manifest.py` 產生，不得手寫。

- `python util/check_source_read.py 書名 章` 必須同時回報 commentary receipt 與 STEP machine validation PASS。**未 PASS 前，不得修改 M3／M6 payload、link payload 或渲染後的 production markdown。**

- M3／M6 prompt 不重複內嵌 commentary 全文，這是避免重讀，不是允許摘要或降低閱讀要求。

## STEP machine validation／projection／query 邊界

- STEP full raw 由 formal parser 確定性驗證（book/chapter、verse coverage、word/Strong/morphology/原文字元、SHA-256 receipt 寫 `step_source_receipt.json`）；**不要求人工逐詞閱讀，不寫 434 列人工回執**。
- M3 只接收 candidate-matched STEP evidence（evidence／surfaces／verses 只是搜尋範圍，不是整節或整章輸入）；M6 只用 selected HIGH／MEDIUM evidence，不用 LOW 填預算。
- 單一 candidate 無法定位或 evidence=全章 → 只讓該 candidate fail-small，不影響同 batch 其他 candidate；**絕不 fallback 成整節或整章 STEP raw**。
- STEP 不足時用 MCP 精確查詢（`query_step_context` 查 verses／exact Strong／base Strong／word；`find_step_candidates` 探候選；`find_step_occurrences` bounded 查相鄰章）——**不猜測、不 dump full raw、不查網路 STEP**。
- `read_chapter_source` 不得讀取 structured STEP raw 全文。
- STEP 是否可用一律以**當章 manifest ＋ machine validation 結果**為準，不依賴過去某次 Phase A 書卷清單。

## 不得猜測來源或原文資料

- 一切內容必須可對回經文或有效 raw text；來源未提的不寫，不憑神學常識外推。

- **Commentary 引述、來源 attribution、音譯、希伯來／希臘字母與其他原文資料**：回查本章 manifest 宣告的有效 `raw_data/` 來源。

- **經文本文與經文交叉引註**：回查 `raw_scripture/` 的正式經文；不得把 commentary raw 當成經文本文的權威來源。

- 原文類條目名的括號音譯／希伯來字母**必須是本章來源實際出現過的拼寫**；查無出處的希伯來字母是 P4 error（擋 build），查無出處的新建拉丁音譯是 manual_review。

- **來源 attribution 必須忠實**：直接引文、翻譯與轉述都須對回正式來源；跨語言翻譯以語義忠實為準，不要求譯文與原文逐字同形；不得增加、刪除、強化、弱化或反轉來源主張。引用英文來源（KC、BH）時，英文原句放進「」、繁體中文翻譯緊接放在（）內；或具名轉述、不加引號。不可把中譯放進「」。

- 不假裝無效來源有效；不為湊條目而亂搜薄弱資料。

## 已完成章節 vs 新章

- **新章** → 照 `agent_start_prompt.md` 全套流程。

- **已完成且驗證通過的章節不重做**。維護＝**勘誤與補充，不是重跑流程**：舊版對的保留、錯的才改，不為改而改。維護紀律見 `agent_maintenance_prompt.md`。

- 已完成章節的 STEP-only 遷移用 `util/backfill_step_sources.py`（冪等）；`util/audit_original_language.py` 只出報告，**永不修改 production 內容**。

- 已完成章節不得因 STEP infrastructure migration 自動重新開啟 production lifecycle；migration 本身不代表要重跑 M3／M6／render／links／commentary reading／proofreading。

- 目前哪些章節已完成 migration，必須依當前 project status、manifest 與 receipts 判定，不依賴本檔中的歷史 Phase 清單。

## 寫作要求

- **所有輸出用繁體中文，寫給一般大眾看得懂，讀起來要像一篇文章，不是翻字典逐字解釋**（讀者 2026-12-07：「內容非常齊全，但要很仔細看每一句話，才會明白前後文」）：先講白話結論，段落要短，多家並陳拆分點，原文編號不寫進句子中間。
- **散文敘述是主幹（≥ 總字數一半）**，表格／mermaid／callout 只是補充，不可反客為主；材料若是流程／路線／對照／階層／時間軸的形狀就用對應圖表，但圖表不折抵散文份量。
- 拒絕 AI 腔：禁「不是X而是Y」對仗轉折、假掉書袋開場、導覽口吻、空泛昇華句尾、湊三律排比。
- **綜覽各家、來源放在支持的位置**：本庫綜覽四套註釋，某一家有值得讓讀者知道的說法，即使只有它提到也照寫，不需要多家都提到。引用要在主線上有作用：本章來源裡有、能回答讀者的問題或補上讀者缺的那一步的原話可以引，不要為了「更完整」再多引一家說同樣的話（使用者 2026-12-07）。呈現時來源不當每句話的主語——每段都以「CT 說／GT 說／KC 說」開頭，讀者就一路在比對註釋書，跟不上經文：
  - 經文本身寫明的事（誰在哪裡做了什麼、經文怎麼說）直接附經節，不掛註釋來源；要標來源的是詮釋、經文以外的背景資料與逐字引句。
  - 段落用經文、事件或讀者會問的問題開頭，出處寫在句尾或段尾（「……（《丁道爾》）」），同一段同一家只標一次。
  - 各家看法相同就合寫一段，不要一家一句；看法不同、打比方或接逐字引句時才讓來源當主語（「KC 卻認為……」），不同說法各自成段或用對照表。書名、作者也是來源：把代號換成書名、一家一句「X 說」排成清單不算改好；也不要走到另一端，每句尾都掛一個括號。不替各家關係加原文沒有的判斷（「看法不同」「另一層」），也不替來源下評語（「說得最尖」「補了一刀」「很誠實的保留」「一句話就點破」）。GT 彙集多本中文註釋：GT 原檔段落標了出處的，直接寫書名或作者（《丁道爾》、丁良才），不加「GT」，第一次寫全名、之後用簡稱；GT 原檔沒標出處的段落寫「GT」，不可替它補書名；CT 是單一一套註釋，照舊寫「CT」。
- **只寫經文、來源原話與忠實的總結，不加作者自己的話**（使用者 2026-11-23；本章整理、條目、附錄、網站文字，凡是寫文章都適用）：
  - 掛名的說法先讓讀者看到原話，再下總結：中文註釋逐字放進「」，英文來源英文原句放「」、中譯接在（）。不可只寫結論、掛一串來源名（「BibleHub、CT 與 GT 綜合整本聖經的用法，進一步理解為從無到有的創造」「部分學者認為這裡隱含三位一體（BH、丁良才）」）：讀者不知道各家實際說了什麼，也看不出掛名對不對。幾家說同一件事，引說得最完整的一兩家原句，再寫還有哪幾家也這樣解釋；看法不同就各引各的原句。並排比較用表格，寫法見下面〈表格〉。
  - **原話後面接白話講述，補上讀者還缺的那一步**（使用者 2026-12-07）：原話裡的舊用語、術語、濃縮句（丁良才「含有數位的意思」——「數位」是好幾位，今天的讀者會讀成 digital），第一次出現的陌生人名，以及原話引到的另一節經文說什麼、跟這裡有什麼關係。這是忠實的總結，不算作者自己的話，而且要寫；中文原話照舊一字不改，讀不懂的靠前後文的白話講清楚。白話是把原話講清楚，不是縮短再說一次，也**不比原話多說一步**：不替來源補例子、補比喻，不把「可能」寫成「就是」，不替幾家下比原話更整齊的共同結論。
  - **判斷要掛來源**：「哪一種解釋比較對」「單憑這個字不能確定」這類裁決，必須找到說這句話的那一家、引它的原話；找不到就不寫，不可用整理者的口吻下結論（創1〈空虛混沌〉：「子句的結構不支持……」是《雷氏研讀本》的話）。
  - **英文來源的中譯**：英文原句引完整的句子；中譯保留原意、不照字面翻，拿掉英文單獨讀也要通——網站只顯示中譯、英文收成按鈕。代名詞指誰、因果、時間範圍都說清楚（✗「暗示保護和養育的臨在」✓「讓人想到鳥在巢上護著、餵養雛鳥」）；中譯裡不留英文或拉丁詞；為了讀懂加的括號補註可以，但不可加原句沒有的主張。
  - 版面照〈版面整齊〉：表格以外，**一段不擠多家原話**（出處放句尾，見下一條）；不可把兩三家的原句接在同一段（使用者 2026-10-28、2026-11-23 兩次指出「全部塞成一段會看起來很混亂」）。但一個主題也不要變成一家一段排下去：並排比較用表格，其餘用白話講述把原話接成一篇文章。同見解只寫「X、Y 也這樣解釋」的，跟在引了原句的那一家同一段。
  - 介紹來源用中性的說法，不替來源的話定性或下註解（「說得更直白」「X 進一步：」「提醒這件事的分量」「給了一個生動的譯法」「說得最尖」「一句話就點破」）。也不要一路「X 說」「Y 說」排下去，讀者會疲乏（使用者 2026-11-26）。解法是**段首寫內容、名字退到句尾**：句子以經文或要講的事開頭，原話接在後面，出處放句尾括號（「這個字原文『通常指陶匠用泥製作器皿』（黃迦勒）」）；同一家接著講就直接接下一句，不再點名。只把「說」換成「認為／寫道／解釋」不算改好，段首仍是人名、一樣疲乏；只有看法不同、打比方，或**一整段是某一家自己的論證**（列出幾種說法、反駁、下結論）時，才在段首點名一次，後面用「他」接下去——名字放到段尾，讀者讀完整段才知道「這種解釋並不太對」「結論是」是誰的判斷（創1「『我們』是誰」實例）。
  - 作者自己的鋪陳、比喻與評價不寫，直接講事實（「這一照就有了意思」「如果說前三天是預備好舞台，那麼後三天就是……」「第26到31節是整章的最高潮」「這個節奏有兩個例外」）。比喻或評價是來源說的，才引原句、掛名寫出來。轉場句（「第3節接著寫……」「下表依……整理」）也是導覽口吻，不寫。
- **表格**（使用者 2026-12-07）：兩個以上的詞、幾家說法或幾條理由並排比較時用表格，**一個看法或理由一列**，各家原話直接放進格子；同一個理由只放說得最完整的一兩家，其他家在格子裡寫「……也這樣說」；反駁某個看法的另列一行、寫明是反駁，不排在被反駁那一列的「同上」底下。原話的白話說明可以接在格子裡。表格下面只寫一兩句：這組比較回答了什麼，**不再一家一段把表格念一遍**。表格裡的連結只用不帶別名的 `[[目標]]`（`[[目標|別名]]` 在表格裡會斷鏈）。
- **版面整齊**：一段只講一個重點（通常 2–4 句、約 150 字內），不把多家引述、字義與經文互證擠成同一個長段落。連結、原文詞、編號、經文互證都可以留在文中，整理的是版面，不是內容。引用經文或註釋時不要點到為止：只給出處的句子（如「KC 引用申4:19」）要再用一兩句交代那節經文或那家註釋實際說了什麼，內容只取自經文與來源原文。
- **分層、不編造、不簡化**：經文明說的事、歷史文化背景、註釋的神學或預表讀法、應用，分清楚是哪一層；預表與應用照寫並標明是誰的讀法，不和歷史解釋放進同一個「A 還是 B？」裡競爭。不替人物補心理、動機或對話（來源有推測就具名寫成推測）。敘事裡經文給了誰的處境就交代誰的處境，不把經文縮成單一道德教訓。
- **網站的分層呈現交給程式**（2026-11-23）：渲染時程式自動把 CT／GT／KC／BH 換成讀者看得懂的名稱（黃迦勒、拾穗、KingComments、BibleHub；名單在 `_config/source_names.yaml`），替和合本經文引句補上節數（`util/present_organization.py`）；網站再把經文原句上色、名稱做成說明卡、句中的希伯來字與 Strong 編號收成「原文」小按鈕，英文原句只顯示括號裡的中譯、英文收成按鈕（使用者 2026-12-07 定案）。寫作者照本節的規則寫即可，不必為網站多做什麼。**本章整理用三種可摺疊卡片，正文只留主線**（使用者 2026-11-29，範本 `01 創世記/第1章.md`）：原文資料（希伯來字、音譯、Strong 編號、STEP 說明）一律收進就近的 `> [!original]- 「詞」`，正文只寫中文意思；一大段古代近東背景、考古、其他文化的平行記載收進 `> [!background]- 標題`；靈意、話中之光、應用清單收進 `> [!application]- 標題`。卡片預設收起，小標的答案不可只放在卡片裡。條目照舊可以把原文寫在正文的括號裡。
- **兩種文章、兩種寫法**：本章整理像老師帶讀——第一個小節前有一段白話導覽，各小節先講經文發生什麼、再講背景與各家討論，最後收束本章從哪裡走到哪裡；小節（`###`）裡談到不同的主題時（例如先講造人、再講人與動物的分別），用 `####` 小標把它分開，小標寫這幾段在講什麼——經文的事或讀者會問的問題（「人和動物有什麼不同？」），不寫評語或比喻（使用者 2026-11-26）。**每個 `####` 是一個主題單元，讀起來像一篇小文章**（使用者 2026-12-07）：引出（先引經文，把問題或主題提出來）→ 資料（各家原話）→ 講述（白話把原話的意思接起來）→ 表格（有並排比較時）→ 延伸（相關經文、條目、另一層讀法，一兩句帶過）→ 收束（最後一句回答小標，或停在經文接下來的具體事件）；引出、資料、講述、收束是基本的，一兩段就說完的單元併進相鄰單元。小標的答案要在正文看得到；全章前後要一致，收束與轉述不可跟別的單元矛盾。條目像讀得懂的百科——`## 定義` 是概述，第一次點進來的人只讀這段就能認識它，依類型回答核心問題（人物：他是誰、做了什麼選擇；地點：在哪裡、為何重要；原文：基本意思與本節用法……）。條目會跨章累積：主題、神學這類概念條目的定義寫概念本身、往後各章都適用，不把首建那一章的故事寫成定義——某一章的故事與細節放在該章的累積區塊，跨章的走向放在 `## 主題發展`。細節以當次 `prompts` 落地的規格為準。
- **正文不得出現流程／版本註記**（「舊版漏掉」「本次維護補上」「應並陳」）——勘誤依據寫在 commit 訊息或 relation。要講分歧就直接讓各家並陳。
- 粗體節制；`==高亮==` 每段最多一處。和合本女性主詞用「他」不用「她」。
- **引號分工：「」只用來逐字引用，『』用來標出重點詞。**
  - 「」：經文或註釋的逐字原句（經文對 `raw_scripture`，註釋對 `raw_data`），引句閘門會逐字比對。不可拿「」標重點詞、專有名詞或概念。
  - 「」裡面又引到別的話（例如註釋原句裡引的經文），內層照中文慣例用『』，算引句的一部分，一併比對。
  - 單獨出現、不在「」裡的『』：作者要讀者注意的詞（例如這段講的是『割禮』和『產業』），不宣稱逐字引用，閘門不比對。一段最多標一兩個，比照粗體節制。
- **本專案所有會給讀者看的內容，一律是公開給一般大眾看的，沒有例外：章節主檔、`link_folder/` 條目、`appendix/` 所有頁面、`appendix/website/` 底下每一個網站（地圖、節期、家譜等）、導覽、小卡片、按鈕、提示、空白與錯誤畫面。讀者看得到的每一個字，都不得出現內部說明或開發者視角的話**：
  - 不寫檔名、欄位名、資料格式（`json`、`yaml`、`verses.json`、`genealogy.json`、`ntFamilies`、`ages.people`、「測試資料」「合成資料」等）。
  - 不寫資料來源的缺漏或限制當作畫面文字（「STEP 詞典沒有列…」「資料尚未加入」「這份資料沒有…」「有 xxx 資料時會在這裡顯示」「找不到對位」）。沒有資料就直接不顯示那一區，或只顯示有的部分；空白頁用一句讀者看得懂的短句（「目前沒有…」）。
  - 不寫處理流程與程式做法（「對位」「機器產物」「抽取」「已核對」「本次補上」），也不把工程術語（slug、dStrong、match、via）放進畫面。
  - 授權與出處要保留，但用讀者看得懂的寫法（「出處：STEP Bible（CC BY 4.0）」），不要附內部經節座標之類的按鈕。
  - 工程上需要記的限制與缺漏，寫在 commit 訊息、`抽查紀錄.md`、程式註解或回報給使用者的訊息裡，不寫在成品上。
- **`link_folder/` 條目的 `## 定義` 與 `## 主題發展` 裡，經文引註一律寫成「書卷簡稱＋章:節」（`申32:15`、`民35:33`、`出19:4`），不得只寫「第15節」。** 條目是跨書卷跨章的活文件，讀者從任何一章連過來都可能落在這兩個區塊，裸節號無法判斷是哪一卷哪一章。章節主檔 `第x章.md` 的「本章整理」與條目 `## 按書卷累積` 底下的逐章區塊有章號標題涵蓋，可以續用「第15節」。

## 不為「更完整」而重寫既有正確內容

- 正式條目的 `## 定義`／`## 主題發展` 預設視為保護區：
  不因本章新增資料就順手重寫。
- 但若來源複核確認 definition 有事實錯誤、來源錯配、過度推論，
  或 development 已明顯落後既有跨章累積範圍，則應依
  `agent_maintenance_prompt.md` 的規則做必要的點狀修正或重新綜整。
- 不得只為了「更完整」「更漂亮」「更嚴謹」而重寫來源支撐無誤的內容。
- 不 100% 相信舊版（全稱詞、對照類敘述最容易錯），但勘誤是**點狀修正**，不是整段重寫。

## MCP／Hermes Scripture 使用原則

- `Hermes-Scripture-MCP` 工具（`get_chapter_status`、`search_wiki_entries`／`read_wiki_entry`、`read_chapter_artifact`／`read_chapter_source`、STEP 查詢工具）減少找檔與誤連；**不取代候選判斷、來源複核與收尾閘門**。

- SOP 中**已有 MCP 對應的工作**優先走 MCP；累積類工作依 `preview` → token → `apply` → 再 `preview` 必須 0 變更。不要假設每個 `util/*.py` 都有 MCP 對應；`check_accumulation_orphans`、`check_development_staleness` 都已有 MCP 對應，但例如 `check_chapter_files`（180 秒逾時）與全庫 `run_gates` 目前仍需直接執行 script。

- 大型 corpus 呼叫 `run_gates`：`timeout_seconds=600..900`，MCP client tool-call timeout 設 `600000–900000` ms。

- 改名一律 `python util/rename_markdown.py <src> <dst> [--dry-run]`（同步全庫 WikiLink；預設 dry-run，正式執行須明確確認）。

## vexp 使用要求

- 程式碼／pipeline／resolver／schema 導航：照上方 vexp 區塊——`run_pipeline` 優先，vexp daemon 執行時 PreToolUse hook 會擋 Grep／Glob。

- **內容核對例外**：SOP 明確要求的定向 grep／Glob 不屬於「探索 codebase」。這包括對 `raw_data/`、`raw_scripture/`、`link_folder/` 與既有 production `.md` 做來源出處、type／路徑、污染字串、md-vs-yaml 一致性等核對。

- 這個例外只適用於**已知目標、已知驗證目的**的內容／產物核對；不得拿它繞過 vexp 去自由搜尋 Python／程式碼結構。若 built-in Grep／Glob 被 hook 擋，改用 SOP 指定的 script／MCP／精確 shell command 完成該項核對，不做廣泛 code search。

- 四套 commentary 的全文閱讀不能用 `get_skeleton`／pipeline 取代。

- 直接 `Read` 具名的 production 文件（本檔、三份 SOP、`.tmp` payload、章 md、`link_folder` 條目）不受限制。

## Validation／完工定義

- **新章 production／等同重做某章的大改**：完整收尾順序與參數以 `agent_start_prompt.md` 步驟 7–8 為準。共享憲法不重抄整套 ordered commands，避免與 SOP 漂移；其中包含 `build_appendix_links.py`，且 embedding index 必須執行實際增量更新，不能用 `--check` 取代更新步驟。

- **既有章節 maintenance**：完工定義以 `agent_maintenance_prompt.md` 為準。核心至少包含 `validate_knowledge_base` 與 `verify_links`，其餘 gate 依實際改動範圍追加；只有大改到等同重做該章時才升級為新章完整收尾。
- Gate 的參數不是一體適用：例如 `check_existing_links.py --missing` 需要章節 markdown 路徑；以書卷名為參數的 corpus／book-level 工具則傳標準書卷名。**不得把「閘門吃書卷名不是路徑」當成所有 gate 的通則。**

- `verify_links` 的正式通過條件是 BROKEN=0、INVALID=0、UNKNOWN=0；`PENDING_SCRIPTURE_REFS` 可依 `scheme.md` 的正式規則存在，不應被誤判成同類失敗。

- **適用於本次任務的 gates 全部 PASS 才可 commit。** CI 是最終機械守門。

- **閘門全綠 = 結構／機械驗證通過，不代表內容對 rawdata 忠實。** 新建條目、B 類累積、本章整理與事實性斷言仍必須逐條回查 manifest 正式來源／`raw_scripture`；語意勘誤是獨立人工步驟。

- **寫文章要過兩關**（使用者 2026-12-07；新章 M6、本章整理改版與大幅勘誤都適用）：**來源關**——掛名、引句、覆蓋率，作者自查後由監督者回 raw 核對；**讀者關**——`python util/reader_review.py 書名 N`，Codex 唯讀、只給讀者看得到的成品、不給 raw，逐個 `####` 單元回報讀不懂、像查字典、表格重述、作者口吻的地方；改過之後用 `--resume` 接同一個 thread 複審，到它判定「可以交給作者看」為止。讀者關說的事實或掛名問題，仍要回 raw 核對才算數。兩件事不可由同一輪審查兼做：只核來源的人會把讀者關擠掉（創1 試做的教訓）。

- 回報只列結論數字（errors／critical／broken 等）與需人工決策項，不貼完整報告。

## Workflow Router

| 情境 | 權威文件 |
| --- | --- |
| 新章 production | `agent_start_prompt.md`（每章清單；原因與排錯細節在 `agent_start_reference.md`） |
| Codex 主導新章協作 | `agent_codex_orchestrator_prompt.md`（角色／review/fallback；實際步驟仍以 `agent_start_prompt.md` 為準） |
| Codex 額度耗盡後 Antigravity 接手 | `agent_antigravity_orchestrator_prompt.md` |
| Evidence review | `agent_evidence_audit_prompt.md` |
| 已完成章節勘誤／補充 | `agent_maintenance_prompt.md` |
| 已完成章節的寫作改版（2026-12 主題單元寫法，逐章） | `agent_rewrite_prompt.md` |
| 架構、來源與設計判斷 | `scheme.md` |
| 實際 M3／M6 payload 規格 | 當次 `util/run_chapter_manual.py prompts` 輸出（最高優先，蓋過上述文件的摘要） |
| 資料結構契約 | `_config/schemas/*.json` |

## Multi-Agent Collaboration

`agent_start_prompt.md` 仍是新章 production **唯一正式流程**。Orchestrator prompt 只決定誰推流程、誰寫內容、誰 review；不得另造第二套 SOP。

預設：**Codex 總控／QA → Claude Opus 主筆 → Codex 落地前 audit → Claude 修 → Codex gate/render/apply/final gates**。Codex quota／service unavailable 時，**Antigravity 從同一磁碟 checkpoint 接手總控與 reviewer**，不重做、不重置 review 預算。

### Codex：Primary Orchestrator + Evidence Reviewer

- Codex 是新章預設 host，先讀 `agent_codex_orchestrator_prompt.md`。
- 負責 source/manifest/STEP machine validation、similarity/resolver/prompts、review receipt、check、run/render、B prepare/preview/apply、final gates、commit。
- Claude交稿後依 `agent_evidence_audit_prompt.md` 查核；audit 對 Claude-authored content read-only，findings 退 Claude 修。這個 read-only 是技術限制：Codex 走獨立 `--sandbox read-only` 呼叫，Antigravity 走 `~/.gemini/antigravity-cli/settings.json` 的 deny-write 設定；audit 不寫任何檔案，verdict 由有寫入權限的 process-owner session 代記。reviewer 不得修改 `util/agent_review.py` 或任何 gate 腳本讓自己過關；每輪 audit 後先 `git status util/` 再採信 verdict。**同一章的 m3、m6、link_updates 各用自己的 reviewer thread**；同一 stage 的 Attempt 2 才延續該 stage 的 thread（Codex `--resume`、Antigravity `--conversation`）。全局 review 另用 global thread。`util/review_call.py` 依 stage 記在 `reviewer_thread.yaml`。
- M3 必查已寫內容與 **missing entry candidate**；candidate 根因要退回 `link_candidates.yaml`，再重跑 deterministic steps。
- Codex 不做第一次語意作者；否則會自己寫、自己審。

### Claude：研經內容作者

- 完整讀四套 Commentary、完成 `read_log.md`、做 candidate 語意判斷、手寫 M3/M6/B 類內容，依 reviewer findings 修 source-of-truth payload。
- 固定 `model=opus`、`effort=max`；同一章優先沿用同一 `session_id`。
- 不得靜默 fallback Sonnet/Haiku；Opus 不可用就 `BLOCKED`，除非使用者另允許。
- Claude 不主導 run/render/apply/final gates/commit，也不得替 reviewer 宣告 PASS。例外：使用者直接叫 Claude 跑 `agent_start_prompt.md` 主流程時，Claude 兼任 process owner（submit、依 reviewer footer 代記 verdict、gate、run、apply、commit）；reviewer 仍必須是唯讀的 Codex 或 Antigravity。

### Antigravity：Codex quota fallback + 可選總編輯

- Codex 因 quota/rate-limit/service unavailable 無法繼續時，Antigravity 依 `agent_antigravity_orchestrator_prompt.md` 從當前 disk state 接手 **orchestrator + Evidence Reviewer**。
- Antigravity fallback 一律使用 `agy models` **live catalog** 當下最新一代 **High** tier Gemini；不寫死特定版本號，每次以查到的 catalog 為準，不得沿用快取或記憶中的舊 slug。
- Antigravity 的 High reasoning 由 model tier/slug 表達；若 live catalog 出現更新一代 High，立即改用更新者。
- 它接手後仍把 prose 任務交給 Claude Opus/max；自己只做流程與 QA。
- Codex 已用掉的 `review_attempts` 照算，**換 reviewer 不重置**。
- Codex 可用時，Antigravity 仍可在複雜章節／數章／整卷完成後做高層 editorial consistency review，但不重做逐句 evidence audit。

### Review budget / receipt（硬限制）

- 每章每個 stage（`m3`、`m6`、`link_updates`）最多 **2 次 substantive reviewer attempt**，由 `util/agent_review.py` 強制執行。
- Attempt 1/2：完整 audit，一次列齊 material findings；M3 一定含條目完整度。
- Claude 修後 Attempt 2/2：最後一次 reviewer 機會，只複核上一輪、修改處與直接波及範圍，並一次列齊所有剩餘 material findings。
- 不把 review quota 浪費在文風偏好、可有可無的「更完整」建議。
- Attempt 2 若仍 `CHANGES_REQUIRED`：Claude做**最後修正**；下一次 `submit` 若 hash 改變，程式直接對新 hash 記 `forced_pass: true` + `reviewer_status: pass`。**禁止第三次 reviewer call。**
- `BLOCKED` 不算 substantive attempt；因此 Codex quota block 後可由 Antigravity接同一 hash，不額外消耗機會。
- 兩次預算屬於 stage，不屬於 agent/session；換 Codex session、換 Antigravity、重開 IDE 都不能歸零。
- `forced_pass` 是流程上可跨 gate 的 PASS，但不是「reviewer 確認零問題」；final mechanical/semantic sanity gates 仍全部照 SOP 跑。
- v1 舊 receipt 的 `codex: pass` 仍可讀；新 receipt 使用 `reviewer_status` / `reviewer_agent` / `review_attempts` / `review_history`。
- 已 PASS 的 stage 只因上游 hash 變動（本身檔案沒改）而重新 submit 時，程式標為差異複核（`review_mode: delta`）：reviewer 只確認上游修改有沒有波及本 stage，不計入兩次額度。
- Codex 與 Antigravity 都不可用時，用 `agent_review.py skip ... --reason` 記 SKIPPED：gate 放行但標明未經 reviewer；commit 訊息要註明，`agent_review.py summary` 會列出待補審的 stage，reviewer 恢復後用一般 `verdict` 補審。

### Pre-landing gates

- **M3**：Claude寫 M3 → orchestrator `submit m3` → reviewer attempt（含 missing-entry）→ Claude修 → 最多第二次 reviewer → 必要時 Claude最後修 + forced pass → `gate m3` PASS；之後才生成正式最新 M6 prompt。
- **M6**：Claude寫 M6 → `submit m6` → reviewer 查 M6 + 已核准 M3 consistency → 同樣最多兩次 → `gate m6` PASS；未過不得 run/render。
- **B 類**：orchestrator prepare → Claude填 `link_updates.yaml` → `submit link_updates` → 最多兩次 reviewer → `gate link_updates` PASS → 才 apply。
- render/apply 後照 `agent_start_prompt.md` 做 post-landing sanity + steps 7–8 final gates；這不是第三輪 evidence audit。

### 預設內容工作流

```text
Codex 準備來源／machine gates
→ Claude(Opus,max) 全文 Commentary + read_log + candidates
→ Codex similarity / resolve / prompts
→ Claude M3
→ reviewer attempt 1 → Claude修
→ reviewer attempt 2（若需要）→ Claude最後修 → 必要時 FORCED PASS
→ M3 gate
→ 最新 M6 prompt → Claude M6 → 同樣最多兩次 review → M6 gate
→ check → run/render
→ B prepare → Claude B → 同樣最多兩次 review → B gate → preview/apply
→ post-landing sanity + final gates → commit

若 Codex 額度耗盡：
Codex current disk checkpoint → Antigravity(latest High) 接手 → 不重置 review_attempts → 繼續同一流程
```

- 同一章 Claude 優先維持一個 session；多章一章完整完成、一章一 commit。
- Agent 之間不靠多數決；來源事實回到可驗證 evidence。

### 跨層修改邊界

- Orchestrator 可以執行正式 pipeline／schema-aware scripts，但不得因此成為研經內容作者。
- Evidence audit 對 Claude-authored M3/M6/B read-only（技術限制：獨立 `--sandbox read-only` delegated call，非同一 workspace-write session）；內容修正由 Claude做。
- Claude 內容任務不得順手改 pipeline、schema、resolver 或 MCP server；工程缺陷另開工程任務。
- 程式工程任務不得順手改寫經文、`link_folder/` 正文、`raw_data/` 或 `.tmp/` production payload 的語意內容。
- 跨層契約修正要明確指出兩層並各自 validation。
- 經文本文只取自 `raw_scripture/`，不得由模型改寫。

## 多 Agent 意見不一致時

- **不採多數決。**
- 回到 `source_manifest` / `raw_data` / STEP evidence / 正式 project rules。
- 要求各方指出可驗證證據（raw 行號、STEP receipt、schema、gate output）。
- Antigravity 作為 editor 時可整理分歧，但不能以「第三票」取代證據。
- 無法確認就標 `unresolved`，不得猜測，交人工裁決。
