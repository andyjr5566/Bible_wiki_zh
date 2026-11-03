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
  五卷裸節號（總覽總表 1,001 處，階段 3 已順手修掉的除外）與其餘「本章」（327 個）一起處理。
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
