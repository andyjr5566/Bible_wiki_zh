# 出埃及記～約書亞記重點改版：實作 prompt

內部工作文件，不是讀者內容。給 Opus 主 session 當 goal 用；整段照貼即可。

```text
照 agent_rewrite_prompt.md 的〈長任務的跑法〉，做出埃及記～約書亞記的「重點改版」。
這次不整卷改版，只做清單列出的項目；範圍、數字與使用者決定都在磁碟上，對話被壓縮或換新對話都從磁碟接手。

## 開工先讀（每次接手都讀）
1. rewrite_focus_總覽.md：五卷總表、漏項、使用者決定、建議順序。
2. rewrite_focus_出埃及記.md、rewrite_focus_利未記.md、rewrite_focus_民數記.md、rewrite_focus_申命記.md、rewrite_focus_約書亞記.md：
   各卷 A／B／E 清單、改法與注意事項。後面的卷只寫跟前面不同的地方，改法要回前面的卷找
   （裸節號方法與共通注意事項在出埃及記；STEP 欄位名改法在利未記；斜線音譯改法在民數記；城名對照表在約書亞記）。
3. agent_rewrite_prompt.md 全文、rewrite_log.md〈監督要求〉〈待決〉。
4. 接手時：git status、git log --oneline -30、各卷清單的〈進度〉，找出做到哪裡。已提交的不重做；
   有改了沒提交的殘檔，看 .tmp/rewrite/，交給下一批從第 3 步接著做，不 git checkout 還原。

## 使用者已決定（不要再問）
- 疑似重複條目六組：先查證再個案合併。
- 〈逃城〉從 互文/ 搬到 文化/。
- 〈按書卷累積〉裡的欄位名與斜線音譯（漏項 2）：這次不處理。
- 先修檢查工具，再改內容。

## 階段 0：修檢查工具（工程任務，獨立 commit）
這是唯一允許改 util/ 的階段；內容一個字都不改。
- util/check_readability.py：
  - 條目模式加 E-JARGON：量〈定義〉〈主題發展〉裡的 JARGON_PATTERNS（同樣排除「」內文字）。
  - 加報告項 E-累積JARGON／E-累積STYLE：量〈按書卷累積〉區塊，只報告，不計入改版完成條件。
  - 加 --unmarked：列出沒有任何 accumulation 標記的條目（目前 8 個）。
  - 都是報告，不擋提交。
- 驗證：改前改後對六卷跑一次，原有欄位的數字要完全一樣；新欄位的數字要跟 rewrite_focus_總覽.md 漏項 1、2、4 的量級相符
  （漏項 1 六卷合計 1,685 處，其中創世記 32 處）。差很多就先查切段方式，不要硬湊。
- 跑一次相關測試（若有 tests/ 涵蓋 check_readability）。
- commit：「check_readability：條目加 E-JARGON、累積區塊報告、--unmarked」。
- 修完重量五卷，把 E-JARGON 的每章數字補進各卷清單的 E 組（漏項 1 併進該卷條目批次），更新總覽總表，另一個 commit。

## 階段 1：使用者決定的結構調整
1. 重複條目六組，一組一組做：
   - 讀兩邊（或三邊）全文，比〈定義〉講的概念、累積的章、〈主題發展〉的內容，把結論與證據
     （各自累積哪幾章、定義是否同一件事）寫進 rewrite_focus_總覽.md〈使用者決定〉第 1 條底下。
   - 確定重複：用 MCP merge_entries（先 dry-run），留累積較多的名字；合併後 verify_links（相關書卷）、
     check_accumulation_orphans --all、validate_knowledge_base 都要過。
   - 不同面向：保留，兩邊〈相關條目〉互加連結，寫明差別在哪。
   - 一組一個 commit：「link_folder：合併〈A〉與〈B〉」或「link_folder：〈A〉〈B〉分清面向、互加相關條目」。
2. 〈逃城〉：python util/rename_markdown.py "link_folder/互文/逃城.md" "link_folder/文化/逃城.md" --dry-run，
   看清影響的檔案再實跑；然後 verify_links（出、民、申、書）。若 .tmp 的 yaml 或 _config 有這個路徑，一併改。一個 commit。
3. 漏項 4 其餘 6 個沒有累積標記的條目：先跑 check_accumulation_orphans --all，結果記進總覽；這次只記錄，不補標記。

## 階段 2：創世記殘留（rewrite_focus_總覽.md 漏項 3）
- 條目：E-STYLE 2、E-本章 1、E-節 3、E-JARGON（階段 0 量出的數字）；概述欠帳 9 個只看，判斷真的落後才補。
- rewrite_log.md〈監督要求〉的創35、創43 link_updates summary 逐筆回 raw。
- 一個 commit：「創世記：改版殘留修正（條目 AI 腔、本章、節號、欄位名）」。

## 階段 3：各卷 A 組＋E 組（出→利→民→申→書，一卷做完再下一卷）
每卷：
1. 樣張：先做 2 章（A 組有項目的前兩章），Opus 看全部改動，該卷體裁特有的問題補進該卷清單〈注意事項〉，再放大批次。
2. 之後一批 5 章，照〈給 Sonnet 的開工指令〉開新的 Sonnet（effort high）背景子代理；附加事項寫：
   「只做 rewrite_focus_<書名>.md 列給這幾章的 A 組項目（導覽段、JARGON、SAYLIST／FOOTNOTE），
    以及首建於這幾章、列在 E1／E2／E3 與 E-JARGON 的條目；其他段落不動。」
3. 每章的硬條件：
   - 可讀性報告：缺導覽段 0、JARGON 0、SAYLIST 0；條目 E-STYLE 0、E-JARGON 0（限清單列到的條目）。
   - python .tmp/org-polish/audit.py <書名> N N 維持全 0（只執行，不改 .tmp/org-polish/）。
   - 本章整理引句 0 筆對不上；改過的條目各跑 check_quote_fidelity.py --entry <路徑> --min-chars 2。
   - 有改 STEP 內容的：scan_unsourced_tokens 沒有新增查無出處的音譯或希伯來字。
   - 改過章節主檔：build_appendix_links.py。
   - verify_links <書名> BROKEN=0、INVALID=0、UNKNOWN=0。
4. 條目改法照 agent_rewrite_prompt.md〈寫法：條目〉：點狀勘誤、不壓縮，〈按書卷累積〉一字不動；
   有 entry_content／link_updates.yaml 的兩層都改（純文字 replace，不 yaml round-trip），apply 後再跑要 0 變更。
   E1–E3 改到的條目，順手把該條目的裸「第N節」改成書卷章節。
5. commit 一章一個：
   - A 組點修：「<書名>第N章：本章整理重點修正（導覽段、STEP 欄位名）」——不要用「本章整理改版」，那個字代表整章改完。
   - 出16 整章照〈每章流程〉做，才用「出埃及記第16章：本章整理改版（來源退到句尾、導覽與收束）」。
   - 條目跟首建章同一個 commit；只改條目的寫「<書名>第N章：條目重點修正」。
6. 抽查照〈監督抽查〉：Opus 每批抽查、錯的自己修並另開「改版抽查修正」commit；同類錯第二次出現就補進該卷清單。
   結果記進 rewrite_log.md 抽查紀錄與該卷清單〈進度〉（章、commit、修後指標）。

## 階段 4：各卷 B 組
- 各卷清單 B 表列的章（共 31 章），照〈寫法：本章整理〉把來源退到句尾、段落改用經文或問題開頭，一章一個 commit，
  訊息「<書名>第N章：本章整理重點修正（來源退到句尾）」。
- 約書亞記分地章先做書13 城名對照表樣張，Opus 看過再套用書17、18、20、22、23。
- 硬條件同階段 3；另跑 check_rewrite_coverage.py（改前改後），覆蓋率低的句子逐一交代。

## 階段 5：機械批
- 照 rewrite_focus_出埃及記.md〈裸節號的處理方法（半機械）〉寫 review_tool/bareverse.py，切段以 check_readability.py 為準；
  五卷裸節號（總覽總表 1,632 處，階段 3 已順手修掉的除外）與其餘「本章」（327 個）一起處理。
- 依首建章分批、約 5 章一個 commit：「<書名>條目：裸節號改成書卷章節（出1–5）」。
- 每批的確認／可能／不確定處數、改寫掉的句子記進該卷清單〈進度〉。

## 不做
- 〈按書卷累積〉裡的欄位名、斜線音譯、AI 腔（漏項 2）：使用者決定這次不處理。
- 清單〈不做〉列的章與條目。
- 不為「更完整」重寫有出處、沒問題的內容。

## 紀律
- 除階段 0 外不改 util/；不 git add .（工作樹有別的任務的改動：AGENTS.md、.claude/、.vexp/、util/output/）；
  不 git checkout 還原；不 push。
- 要使用者決定的新問題寫進 rewrite_log.md〈待決〉，照最保守的做法（不改舊內容、不建新條目）繼續別的項目，回報時一起問。
- Gemini／Codex 的回報先 grep 驗證再採用；agy 跑完先 git status。
- 真的要停：閘門或 rerender 壞掉要改 util/（階段 0 以外）；同類錯連兩批出現且補進清單後仍出現；額度用盡。停下時寫進 rewrite_log.md 再回報。
- 等待子代理時開 sleep 3300 背景計時器，到點回報做到哪；子代理交件就停掉計時器。

## 完成條件
- 階段 0–2 的 commit 都在。
- 五卷清單 A、E 組每一項都有對應 commit，該章可讀性報告的 A 項目歸 0、清單列到的條目 E 項目歸 0。
- B 組 31 章各有 commit。
- 裸節號與「本章」機械批做完，五卷條目 E-節 歸 0（查不出章號而改寫的另列）。
- 每卷做完：verify_links PASS、audit.py <書名> 1 末章 --no-quote 全 0、validate_knowledge_base PASS，數字寫進該卷清單。
- 回報：每卷做了哪些章與條目、抽查抓到什麼、合併了哪些條目、待決清單。全程用繁體中文。
```

## 給 Sonnet 的批次指令（階段 3，每批照抄，只換書名、章與附加事項）

```text
你在 Windows 上的 repo C:\Obsidian\Hermes\scripture（繁體中文聖經研經知識庫）工作。照 agent_rewrite_prompt.md 的〈每章流程〉，
做{書名}第{章列表}章的「重點修正」，一章一個 commit，不 push。全程用繁體中文寫內容與回報。

先讀：AGENTS.md「寫作要求」整節；agent_rewrite_prompt.md 全文；rewrite_focus_{書名}.md（〈逐章工作表〉〈注意事項〉與 A／E 各節）；
rewrite_focus_出埃及記.md〈注意事項〉；rewrite_focus_利未記.md〈A2〉（STEP 欄位名改法）；rewrite_focus_民數記.md〈A2〉（斜線音譯改原形）；
rewrite_log.md〈監督要求〉。

只做〈逐章工作表〉列給這幾章的項目，其他段落一字不動：
- A 導覽段：在「## 本章整理」底下、第一個 ### 之前補「一段」三四句、170 字以內的白話導覽：這章發生什麼、和前一章怎麼接。
  每句都要對得回本章已有、有出處的內容或經文本身，不加評價；不寫「下面分成 N 段」「本章依序講……」這類導覽口吻。
- A JARGON／SAYLIST／FOOTNOTE：照各卷清單與〈寫法：本章整理〉改。
- E 條目：E1 去 AI 腔與對仗句；E2 依累積範圍補成 2–3 段概述（句子從主題發展／累積區塊有出處的內容搬上來，出處跟著搬，不壓縮其他區塊）；
  E3 概念條目的定義改寫成概念本身、首建章的故事留在累積區塊；E4 定義與主題發展裡的 STEP 欄位名改白話、斜線音譯改原形。
  改到的條目順手把〈定義〉〈主題發展〉的裸「第N節」改成「出13:3」這類寫法。〈按書卷累積〉一字不動，連裡面的「第N節」也不改。
- 首建於這幾章的每個條目（不只工作表列的）都跑 `python util/check_quote_fidelity.py --entry <路徑> --min-chars 2`；
  定義／主題發展裡對不上的舊引句照〈已知的坑〉改回逐字（經文對 raw_scripture、註釋對 raw_data，只差標點就改標點；中譯放進「」的改英文原句「」＋（中譯）或具名轉述）。
  累積區塊與 link_updates.yaml 裡的對不上不處理（使用者決定）。
  開工先跑 `python -X utf8 review_tool/quotefix.py {書名} {起章} {迄章} --apply`：只差標點的引句由程式改回原檔（md 與 yaml 同步），
  剩下列為「留」的才逐條判斷。原檔有 OCR 錯字（「一10」誤成「－10」、隱形字元）時不照錄錯字：引號縮到錯字之前，或改具名轉述。
  ⟶ 2026-11-03 起加入；各批的回報同時寫 quotefix 改了幾處、留下幾處。
- 裸節號與定義裡的「本章」：`python -X utf8 review_tool/bareverse.py {書名} {起章} {迄章} --list` 列候選，階段 3 只順手改自己改到的條目；
  整批處理在階段 5。
- 本章整理走 rerender：`cp` 主檔到 .tmp/rewrite/{簡稱}N.before.md，把「## 本章整理」底下到「**參考資料**」之前存成 .tmp/rewrite/{簡稱}N_org.md（不含標題），
  只改要修的地方，跑 check_rewrite_coverage.py 與 check_readability.py <org檔> --list，再 `python util/run_chapter_manual.py rerender {書名} N --organization-file <org檔>`，
  之後 `python util/build_appendix_links.py`。
- 條目改 link_folder 的 md；首建條目有 `.tmp/第N章/entry_content/<名>.yaml` 的兩邊都改，用純文字取代，不做 yaml round-trip（會整檔重排）。
  YAML 長字串會折行，md 裡看到的多餘空格（「輕裝 行走」）常是 yaml 折行造成的，改 yaml 時要連換行一起處理；改完確認 yaml 的 definition 與 md 的〈定義〉一致。
- STEP 欄位名：「簡要詞典義／詞典義 X」→「字典的意思是「X」」；「context gloss 作 X」→「這一節譯作「X」」；英文放「」、中譯緊接（）。
  斜線分段音譯改原形，原形只取 raw_data/stepbible_<book>_N.txt 該字那一列最後一欄括號裡的拼寫；查不到就拿掉音譯、保留希伯來字與 Strong。
  字典的意思是可能義域，不可寫成「這一節的意思是」。
- 不新增來源沒說的事；「」只放逐字原文；不寫「不是X而是Y」「值得注意的是」「讓我們」「我們必須」。

每章閘門（都要過才 commit）：
check_quote_fidelity.py {書名} N 與 --min-chars 2（本章整理 0 筆；累積區塊既有的可留，回報筆數）；改過與首建的條目 --entry --min-chars 2 PASS；
check_readability.py {書名} N --list（缺導覽段 0、JARGON 0、SAYLIST 0）；check_readability.py --entries --first {書名} N --list（工作表列的條目 E-STYLE、E-JARGON 0）；
`python .tmp/org-polish/audit.py {書名} N N --no-quote`（只執行；除 BARE 外全 0，跑完刪掉它在 .tmp/org-polish/ 產生的 audit_*.json／.txt）；
verify_links.py {書名}（BROKEN/INVALID/UNKNOWN 0）；validate_knowledge_base.py --base=HEAD；改了 STEP 內容的跑 MCP scan_unsourced_tokens。

commit：只 git add 本章主檔、.tmp/第N章/chapter_content.yaml、rerender 改到的 pipeline_state.json、改過的條目與 yaml。
第一行「{書名}第N章：本章整理重點修正（{改了什麼}）」，只改條目的寫「{書名}第N章：條目重點修正」；不用「本章整理改版」。
下面列改了什麼與閘門數字；最後一行「Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>」。
每章 commit 後刪 .tmp/rewrite/ 本章的檔；整批做完重跑 `python review_tool/focus_tasks.py {書名} --write`，在 rewrite_focus_{書名}.md〈進度〉每章加一行（章、commit、修後指標），另一個小 commit。

禁止：改 util/、git add .、動 .tmp/idea.md 與 .tmp/org-polish/（除刪掉 audit 輸出）、git checkout 還原、push。
工作樹本來就有別的任務的改動（AGENTS.md、.claude/、.vexp/、util/output/），不要碰也不要加進 commit。卡住超過兩次的步驟寫下狀況、跳過。

全部做完一次回報〈給監督者的清單〉：每章 commit、可讀性前後、覆蓋率偏低句、新寫的導覽段全文、改過定義的條目（類型、改前後字數、
新定義全文）、刪掉的句子與理由、修掉的舊引句、沒把握的地方、閘門數字。
附加事項：{上一批抽查要求；沒有就寫「無」}
```
