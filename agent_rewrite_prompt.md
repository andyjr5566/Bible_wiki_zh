# Agent Rewrite Prompt — 已完成章節的寫作改版

已完成章節（目前創世記～約書亞記）的本章整理與條目，照 2026-10 定案的新寫法逐章改版。
這是**只改呈現、不篩內容**的勘誤：舊版寫對的照留，改的是來源的位置、段落順序、條目概述，
並順手修本章查到的舊錯。新章 production 仍照 `agent_start_prompt.md`。

寫作規則以 `AGENTS.md`「寫作要求」與 `util/run_chapter.py` 的 `PLAIN_LANGUAGE_RULES`、
`CHAPTER_TEACHING_RULES`、`ENTRY_TYPE_GUIDE` 為準；本檔只寫流程。樣板章節：書24、創14、利1；
樣板條目：人的方法與神的應許（主題）、撒拉（人物）、事奉與作奴僕同一字根（a.vad）（原文）。

## 分工

| 角色 | 誰 | 做什麼 |
|---|---|---|
| 初稿 | Antigravity `gemini-3.8-flash-high`（以 `agy models` 的 live 清單為準） | 照任務單改寫，只寫 `.tmp/rewrite/` 底下的輸出檔 |
| 核對與落地 | 本 session（Claude） | 機械檢查、回原檔核對高風險處、修正、寫入、閘門、提交 |

Flash 的試做結果：照原稿搬動時接近零錯；**新寫的句子**（導覽、收束、條目概述）約每 3 段出 1 處
掛錯名或擴寫來源。所以核對集中在新寫與移動過的地方，但那些地方要逐句回原檔。

## 每章流程（一章一個 commit，創→書依序）

開工前：`python util/check_source_read.py 書名 N` 必須 PASS（已完成章節都有回執）。

1. **準備**
   ```text
   mkdir -p .tmp/rewrite
   cp "【序號 書名】/第N章.md" .tmp/rewrite/書N.before.md
   git status --short > .tmp/rewrite/status_before.txt
   python util/check_readability.py 書名 N --list
   python util/check_readability.py --entries --first 書名 N --list
   ```
   讀一次舊版本章整理，記下本章特有的問題（層次混淆的「A 還是 B？」標題、
   查無出處的句子、STEP 欄位名……），寫進任務單的「本章特別要做的」。
   舊稿每千字代號接近 0 的章（例：創2，從未標過來源），改版等於重新找出處：逐段回 raw 補上出處，
   查不到出處的評論、說教句刪掉；交件時列出刪掉的句子，覆蓋率工具列出的偏低句多半就是這些。
2. **本章整理初稿**：照下方〈任務單範本：本章整理〉寫 `.tmp/rewrite/task_書N.md`，然後
   ```text
   agy -p "請讀 .tmp/rewrite/task_書N.md，照裡面的指示完成任務。只能寫 .tmp/rewrite/書N_org.md 這一個檔。" --model gemini-3.8-flash-high --mode accept-edits --output-format text > .tmp/rewrite/flash_書N.log 2>&1
   ```
   放背景跑，不要輪詢。不要加 `--dangerously-skip-permissions`（會被權限擋）。
3. **機械檢查**
   ```text
   git status --short | diff .tmp/rewrite/status_before.txt -     # Flash 不准動別的檔；有就用 Edit 精確還原
   python util/check_rewrite_coverage.py .tmp/rewrite/書N.before.md .tmp/rewrite/書N_org.md
   ```
   覆蓋率低的句子、少掉的數字、增減的「」逐一處理：真的被刪就補回，合理合併就放行。
4. **人工核對（高風險處，逐句回 raw_data／raw_scripture）**
   - 新寫的導覽段與收束小節：每句都要對得回前文已有、來源支持的內容；刪掉形容詞與評價。
   - 來源標記移動或合併過的句子：句尾的（CT）（《書名》）是否仍準確覆蓋前面那句話。
   - 拿掉來源的句子：真的是經文本身寫明的事（grep `raw_scripture`）。
   - GT 底下改寫成書名的：書名要和 GT 原檔那段末尾的出處標記一致（`──《丁道爾聖經註釋》`、
     `── 丁良才《…》`）；原檔那段沒有標記的寫「GT」，不可補書名。
   - 任務單的指示字句有沒有被抄進正文（Flash 實例：「分別說明各自的結論：」）。
   - 把多家歸成一派的句子（「丁良才、李道生支持……；丁道爾、精讀本主張……」）：每一家都要回原段確認
     真的表了態，只是描述經文、沒有表態的那家不列進去（創1 實例：《啟導本》）。
   - 非 CJK 的怪字元：希伯來字裡混進別的文字（創3 實例：泰文字元），掃一次本章與改過的條目。
5. **寫入與渲染**
   ```text
   python util/run_chapter_manual.py rerender 書名 N --organization-file .tmp/rewrite/書N_org.md
   ```
   它只換 organization、重新產生主檔（含代號說明行），保留地圖與附錄。若回報「經文段、
   知識節點或導覽也會跟著改變」，先看差異（舊稿重複節點被合併、參考資料重排都屬無害），
   確認後加 `--allow-outside`。
6. **本章的條目**：`--entries --first 書名 N --list` 列出、被標出問題的條目才處理。
   - 定義（概述）要重寫的（E-本章、E-概述欠帳、概念條目寫成首建章故事）：照〈任務單範本：條目〉交 Flash，
     輸出到 `.tmp/rewrite/條目名.md`；檢查同第 3、4 步，另確認 `## 按書卷累積` 一字未動
     （`diff` 兩邊的該區段）。核可後覆蓋回 `link_folder/`。
   - 只有裸節號、AI 腔、「本章」這類點狀問題的，直接用 Edit 改，不必交 Flash。
   - 主題、神學、豫表這類概念條目：定義只寫概念本身（是什麼、範圍多大），一兩句點出它在聖經裡
     怎麼展開即可；各章的故事留在該章累積區塊，跨章的走向寫在 `## 主題發展`，主題發展已經寫過的
     不在定義裡重寫（創1–3 實例：安息、彌賽亞、基督之新婦的定義被擴寫成跨章走向，後來移回）。
     人物、地點條目的定義可以是生平或地理概述。
   - 沿用的舊句查不到出處（例：彌賽亞「三重職分、兩次降臨」），照第 7 步刪掉，不要只標記保留。
   - 累積區塊的文字要改時，依 `agent_maintenance_prompt.md` 情境 D、E：該章 `link_updates.yaml`
     有這個條目就改 yaml 再 `link_updates.py apply --dry-run` → 實跑 → 再跑 0 變更；沒有才直接改 md。
   - 每個改過的條目：`python util/check_quote_fidelity.py --entry <路徑> --min-chars 2`。
7. **本章的舊問題**（做到哪章修哪章）
   - `python util/check_quote_fidelity.py 書名 N --min-chars 2`：organization 必須 0 筆；
     `link_updates.yaml` 的累積引句對不上的，回原檔找原句改成逐字或去引號改轉述（情境 D 程序）。
   - `python util/check_accumulation_orphans.py 書名`：本章相關的孤兒照它的修法處理。
   - 查無出處的內容（例如創14 的「呂振中譯本」）：四套來源 grep 不到就刪，同一說法若擴散到條目一併處理。
   - MCP `scan_unsourced_tokens`（書名, N）：查無出處的希伯來字／音譯清掉；希伯來字要和 STEP 檔寫法一字不差（含重音記號）。
8. **閘門**
   ```text
   python util/check_quote_fidelity.py 書名 N
   python util/check_quote_fidelity.py 書名 N --min-chars 2
   python util/check_existing_links.py "【序號 書名】/第N章.md" --missing
   python util/verify_links.py 書名
   python util/validate_knowledge_base.py --base HEAD
   python util/check_readability.py 書名 N --list
   ```
   verify_links 要 BROKEN、INVALID、UNKNOWN 都是 0。閘門全綠只代表結構通過，第 4 步的人工核對不能省。
9. **提交與清理**：只 `git add` 本章主檔、`.tmp/第N章/chapter_content.yaml`（與 rerender 改到的
   `pipeline_state.json`）、改過的條目與 `link_updates.yaml`。訊息第一行
   `書名第N章：本章整理改版（來源退到句尾、導覽與收束）`，其下列可讀性數字前後、勘誤與依據。
   不 push。提交後刪掉 `.tmp/rewrite/` 裡本章的檔。

一卷做完：`python util/check_readability.py 書名`、`python util/check_accumulation_orphans.py 書名`、
`python util/verify_links.py 書名` 各跑一次，回報數字。

## 任務單範本：本章整理

把 `{…}` 換掉後存成 `.tmp/rewrite/task_書N.md`。

```markdown
# 任務：改寫〈{書名}〉第{N}章的「本章整理」呈現方式

你在 C:\Obsidian\Hermes\scripture（繁體中文聖經研經知識庫）。只改呈現方式，內容不增不減、掛名不變。

## 只准寫一個檔
把改寫後的完整「本章整理」markdown（第一段導覽到最後一個小節；不含「**參考資料**」以下）寫到
`.tmp/rewrite/{書}{N}_org.md`。不准修改任何其他檔案。

## 要讀的檔
1. 範例（先讀，照它的做法）：`06 約書亞記/第24章.md`、`01 創世記/第14章.md`、`03 利未記/第1章.md` 的「## 本章整理」。
2. 要改的：`.tmp/rewrite/{書}{N}.before.md` 的「## 本章整理」。
3. 核對來源：`raw_scripture/{書名}/第{N}章.txt`、`raw_data/ccbiblestudy_CT_{en}_{N}.txt`、
   `raw_data/ccbiblestudy_GT_{en}_{N}.txt`、`raw_data/kingcomments_{en}_{N}.txt`、
   `raw_data/biblehub_study_{en}_{N}.txt`、`raw_data/stepbible_{en}_{N}.txt`。

## 改法
1. 第一個 ### 之前加一段導覽（三四句）：這章發生什麼、核心問題、和前一章怎麼接。只用經文與原稿已有的內容。
2. 經文本身寫明的事直接附經節，不掛註釋來源（先在 raw_scripture 確認經文真的這樣寫）。
3. 詮釋與背景的來源移到句尾或段尾，同一段同一家只標一次。
4. GT 的寫法：GT 原檔那段末尾標了出處的，直接寫書名或作者——「GT《丁道爾聖經註釋》」改成「《丁道爾聖經註釋》」、
   「GT 丁良才」改成「丁良才」；第一次寫全名、之後用簡稱。原稿寫「GT」而原檔那段沒有標出處的，照寫「GT」。CT 照寫「CT」。
5. 各家看法相同就合寫一段；真有分歧才讓來源當主語，或用條列對照。
6. 每個小節先用一兩句白話交代這幾節發生什麼，再講細節；較深的考據放在主線之後，很長的可收進
   `> [!example]- 標題`（框內每行以 `> ` 開頭，段與段之間空一行 `>`）。
7. 最後加一個收束小節「### {標題}（全章）」：本章從哪裡走到哪裡、和前後章的關係。只整理前文已寫、來源支持的內容。
8. STEP 原文資料照寫，但改成白話：分段音譯（va/i.yikh.Rot）寫成詞的原形，「簡要詞典義」「context gloss」改成「字典的意思是……」。
9. 每段 2–4 句、約 150 字內。

## 本章特別要做的
{例如：「A 還是 B？」小節拆成實際解釋與某家的屬靈讀法；某句查無出處要刪……}

## 加嚴規則（過去違反過，逐條遵守）
- 一句都不准刪。原稿每一句的資訊（事實、理由、數字、年代、書名、人名、經文出處、但書）都要在新稿出現；
  只准搬動、合併、把句首來源改成句尾標註、刪掉不含資訊的贅字。
- 數字照抄原字，不換寫法、不換單位。
- 不准新增任何「」；原稿的「」一字不改、不調換順序。
- 原稿沒標來源的句子，不准替它補掛任何來源。
- 導覽與收束只能濃縮原稿已有的內容，不加形容詞或評價。
- 不要把這份任務單裡的指示字句寫進正文。
- 新稿字數不少於原稿的 95%。

## 絕對不能做
- 不新增來源沒說的事實、因果、評價；不替人物補心理、動機、對話。
- 不改掛名；合併時每個來源標記必須仍準確覆蓋它前面的那句話。
- 所有 `[[...]]` 連結原樣保留，不新增；表格、mermaid 圖原樣保留。
- 不寫「不是X而是Y」「不只是X更是Y」「值得注意的是」「這提醒我們」「讓我們」；不寫流程話。
- 不把預表、靈意讀法和歷史解釋放進同一個「A 還是 B？」裡競爭；預表讀法照寫並標明是誰的讀法。

## 完成後
最後回覆列出：(1) 拿掉來源的句子與你核對的經節原文；(2) 導覽段與收束小節全文；(3) GT 改成書名的每一處與原檔出處標記。
```

## 任務單範本：條目

```markdown
# 任務：改寫條目「{條目名}」的「## 定義」{與「## 主題發展」的點狀修正}

你在 C:\Obsidian\Hermes\scripture。把改好的整份條目（frontmatter 到檔尾，其他區塊原樣照抄）寫到
`.tmp/rewrite/{條目名}.md`。不准修改任何其他檔案，包括條目本身。

## 要讀的檔
1. 範例：`link_folder/主題/人的方法與神的應許.md`、`link_folder/人物/撒拉.md`、`link_folder/原文/事奉與作奴僕同一字根（a.vad）.md`。
2. 要改的：`link_folder/{類型}/{條目名}.md`。
3. 核對來源：它「按書卷累積」各章的 raw_scripture 與 raw_data（CT、GT、KC、BH、STEP）。

## 分工
- ## 定義：概述。{類型寫法：人物先說他是誰、出現在哪些事件、重要選擇與轉變；地點先說在哪裡、為何重要；
  主題／神學寫概念本身，往後各章都適用，不寫成某一章的故事；原文寫字根本身的意思與翻譯上的差異}。
  依目前累積範圍寫，2–3 段。經文引註寫「書卷簡稱＋章:節」。註釋說法在句尾標出處；GT 依原檔出處標記直接寫書名。
- ## 按書卷累積：一個字都不准動。
- ## 主題發展：只做點狀修正（裸「第N節」改帶書卷章號、拿掉 AI 腔、「本章」改具體章名），不刪內容。
- ## 相關條目／## 來源依據：照抄。

## 規則
- 「」只放逐字原文；現有「」一字不改；新增「」必須從 raw 檔逐字複製（含標點）。
- 希伯來字母只能用 STEP 檔裡一字不差的寫法（含重音記號），沒把握就不寫。
- 不新增來源沒有的事實、評價、形容詞；不替人物補心理動機；不擴寫 KC／BH 的英文原意。

## 完成後
列出定義新稿每一句與你核對的經文或 raw 原句；主題發展每一處「原句 → 新句」。
```

## 已知的坑

- Flash 會動到不准動的區塊（撒拉、a.vad 都改了累積區），每次 `diff` 該區段。
- Flash 會把原稿沒標來源的句子掛到某家名下、把短引句的掛名對錯段落；只要看到「新出現的來源標記」就回原檔查。
- 引句對不上多半是字形與夾註：經文「閤家」不是「闔家」；和合本經文中間的【原文作…】小註要算在原句裡。
- 掛名護欄（`run_chapter._attributed_quotes`）已認得句尾出處與只寫書名；`rerender` 渲染後會自動跑
  兩道掛名護欄，結果以 ⚠️ 列出，逐筆回原檔核對。
- 舊章的 `candidate_similarity.md` 是舊格式時 `check`／`run` 會擋；改本章整理一律用 `rerender`，不要為此重跑上游。
- 不要用 `git checkout` 還原看不懂的改動（vault 常有並行未提交的產物）。

## 完成定義與之後

- 每章：commit 已建立；本章整理引句 0 筆對不上；verify_links PASS；可讀性報告沒有缺導覽段與 JARGON。
- 整批做完後：把導覽段、STEP 欄位名（M6）與定義「本章」、裸節號（M3）從報告升級成 `check` 的錯誤，
  並把核可的樣張段落放進 M6／M3 prompt 當範文。
