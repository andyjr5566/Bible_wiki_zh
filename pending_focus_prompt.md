# 待決統整：實作 prompt

這是內部工作文件，不是給讀者看的內容。給 Opus 主 session 當 goal 用，整段照貼即可。
出埃及記～約書亞記重點改版（2026-11-04 完成）留下的待決，使用者在 2026-11-04 一次決定完；決定記在下面〈使用者已決定〉。

```text
做 rewrite_log.md〈待決〉統整後的收尾工作：先做階段 A（事實與掛名查核），再做STEP 詞形、詞形代碼與語幹名、舊引句、九個章摘式原文條目、〈疏割〉拆分、
創47 同步，以及可讀性檢查升級。範圍、數字與決定都在磁碟上，對話被壓縮或換新對話都從磁碟接手。

## 開工先讀（每次接手都讀）
1. 本檔全文。
2. AGENTS.md「寫作要求」整節、agent_maintenance_prompt.md 全文、agent_rewrite_prompt.md〈寫法：條目〉〈已知的坑〉。
3. rewrite_log.md〈待決〉〈之後的機械處理〉。
4. 接手時：git status、git log --oneline -30、本檔〈進度〉，找出做到哪裡。已提交的不重做；
   改了沒提交的殘檔放在 .tmp/pending/，從那裡接著做，不 git checkout 還原。

## 使用者已決定（不要再問）
1. 非原形的 STEP 詞形（全庫約 2,700 處，例 Po.ked、ba.Nim、ta.'a.Vo.du）：
   - 一般句子：改成該章 STEP 原檔最後一欄的原形，寫法照新章規則（字典的意思是「X」（中譯）；這一節譯作「X」）。
   - 句子講的正是這一節用了哪個詞形（例：同一個字連用兩次的雙同字、特別的語幹或人稱）：保留詞形，
     而且要讓讀者看懂「為什麼特別把這個字拿出來講、從裡面可以學到什麼」——先講 STEP 能確認的字形事實
     （這一節是原形 X 的哪一種寫法），再寫哪一家註釋從這個寫法讀出什麼（具名、出處在句尾）。
     來源沒有講這個寫法的意義，就不保留詞形，改回原形，不自己補意義。
   - 使用者要求以後新章與勘誤也照這個精神寫（見階段 0 第 5 項）。
2. 詞形代碼（約 146 處，例 HNpf、HTd/Ncmsa）改白話；動詞語幹名（約 341 處，例 Hiphil、Hithpael）保留，
   每個條目或每章第一次出現時，接一句白話說明。說明只取 STEP 原檔 Morphology 欄的英文
   （例：Hiphil (Causative/declarative, Active)→「使役或宣告式」），不自己補文法知識。
3. 九個章摘式原文條目（何3、王下7、賽66、路1、路7、路8、路9、路14、路17，例〈路1（Loukas 1）〉）：
   照〈撒上1〉（cbc4a122f）的做法，逐條看內容，有出處的併進既有條目，其餘刪除，清掉相關連結。
4. 條目裡字不對的舊引句（只差標點的已修完；剩下的是字不同、原檔找不到，出埃及記約 339 處）：全庫都修。
5. 可讀性檢查升級：新章不合格就擋（error），已完成章節的勘誤只提醒（warning）。
6. 不做：
   - 「GT《書名》」的 GT 前綴：使用者說以後新章再說；這次不批改舊條目。
   - 標題寫成「A 還是 B」的條目：使用者認為這種標題能吸引讀者注意，不改名。
   - 條目區塊順序：現在已經是「定義 → 按書卷累積 → 主題發展」，不用改。rewrite_log 那條是錯的，已刪。
   - 書21〈米拉利子孫〉的「么」、書22〈示羅〉的 Khirbet Seilun：照註釋原檔照錄，不改。

## 階段 0：工具（工程任務，獨立 commit）
這是唯一允許改 util/ 的階段；內容一個字都不改。
1. review_tool/stepform.py（非正式工具放 review_tool/）：
   - 掃章節主檔「本章整理」、條目〈定義〉〈主題發展〉〈按書卷累積〉，找出「」外、帶點的拉丁音譯（Po.ked 這一型）。
   - 每一處對該章 STEP 原檔（raw_data/stepbible_<book>_<ch>.txt；條目的定義與主題發展用累積各章）分類：
     原形（最後一欄的 lemma 音譯）／本節詞形（Transliteration 欄，附 lemma 與 Morphology 白話）／查無。
   - 輸出：路徑、區塊、行號、前後 40 字、分類、建議原形、同句是否已有說明詞形意義的字眼
     （連用、重複、強調、語幹名、「這個寫法」等，只是線索）。--json 輸出可直接當套用清單。
   - --apply 決定.json：照 bareverse.py 的方式（有 col 就核對位置；同步改 .tmp/第N章/ 的 yaml，純文字 replace，
     前後文不唯一就列出交人工）。〈按書卷累積〉改完用 review_tool/acc_sync.py --apply 同步回 yaml。
   - 先全庫量一次，把真正的處數記進〈進度〉（2,700 是先前估的）。
2. review_tool/morphcode.py：同樣的輸出格式，找詞形代碼（H／G 開頭的 STEP morphology 代碼）與語幹名
   （Qal、Niphal、Piel、Pual、Hiphil、Hophal、Hithpael……），附 STEP 原檔 Morphology 欄的英文展開；先全庫量一次。
3. 舊引句清單：python -X utf8 review_tool/quotefix.py <書名>（不加 --apply）逐卷跑全庫，把「留」的那幾行收進
   .tmp/pending/quotes_<書名>.txt；記各卷處數。原檔找不到的，多半是改寫過、掛錯來源，
   或引的是別章、別卷的註釋，所以清單要附「在別的 raw_data 找得到嗎」（全庫 raw_data＋raw_scripture 再搜一次）。
4. 可讀性檢查升級：util/run_chapter_manual.py check（與對應 MCP check_manual_payloads）接 check_readability 的章節判準：
   新章 production 為 error，已完成章節的勘誤為 warning，判準與門檻跟現在的報告一致，不另訂。
   改前對已改版的六卷（創～書）跑一次：已改版章節不應出現新 error；有的話先查判準，不要硬湊。
   加測試（util/tests/），commit：「check：可讀性判準接進 check（新章 error、勘誤 warning）」。
5. 新章與勘誤的寫法（使用者要求以後也照這個精神）：
   - agent_start_prompt.md、agent_maintenance_prompt.md 的 STEP 寫法一節，加上〈使用者已決定〉第 1、2 條的寫法。
   - M3／M6 落地 prompt（util/run_chapter_manual.py prompts 產生的寫作規格）加同樣的規則與一個正例。
   - step_writing 的 check：帶點音譯不是該章原形、同句又沒有詞形說明的線索字眼，新章 warning（只提醒，不擋；
     因為要判斷是不是在講詞形，程式判不準）。
   - commit：「新章與勘誤：STEP 詞形要講出意義、語幹名附白話」。

## 階段 A：事實與掛名查核（最優先，排在階段 1 之前）
起因（2026-11-05）：出15 寫「聖經第一首歌」，但創4:23-24 已有拉麥之歌（329fd90d6）；順著查到〈羔羊之歌〉掛了 BH 沒說過的話、
把 KC 出14 的話搬到出15。現有閘門只比對「」裡的逐字引句，「X 說……」「……（BH）」這種轉述完全沒有回原檔核對，
所以這類錯誤從來沒被量過。這一段的目的：先量出真正的錯誤率，再建一道擋得住的閘門，最後依讀者看得到的順序修。

A1. 量錯誤率（先做，一個 commit 記結果，不改內容）
- review_tool/claims.py：全庫抽出三種句子，各附檔案、行號、整句、該句掛的來源、該章 manifest 的 raw 檔：
  (a) 絕對說法：聖經第一／頭一／首次／最早／唯一／從未／所有……（「聖經第一／唯一」已知 179 處，.tmp/pending/first_claims.json）；
  (b) 轉述掛名：「」外、句中或句尾掛了 CT／GT／KC／BH／書名／作者的句子；
  (c) 沒掛來源的詮釋句：〈定義〉〈主題發展〉與本章整理裡，不是經文事實、也沒掛來源的句子（預表、應用、評價字眼當線索）。
- 分層隨機抽 200 句（五經、歷史書、新約各書卷都要有；章節主檔與條目各半），逐句判：
  對（來源確實這樣說／經文確實這樣寫）／掛錯來源／來源沒說／說法被加強或改變／跟經文矛盾。
- 判法的鐵則：判「對」必須貼出 raw 原句（逐字，附檔名與行號），由程式 grep 驗證原句真的在那個檔裡；
  貼不出、程式驗不到就算錯。審查者（Codex／Sonnet）也照這條，不能只回結論（reviewer 曾編造整條引句）。
- 結果寫進本檔〈進度〉：各類錯誤率、各書卷、章節與條目分開。這個數字決定 A3 要做多大。

A2. 建閘門（工程，可改 util/）
- util/check_claims.py：對 (b) 類句子，用該章 raw（中文來源做字串與詞彙比對；英文來源用 embedding 找最近的段落）
  找出支持段落，再交模型判「支持／不支持」，模型必須回傳逐字原句，程式驗證；驗不到的列為 FAIL。
- 接進 run_chapter_manual.py check：新章 production error，已完成章節勘誤 warning（同可讀性檢查）。
- (a) 類另外做經文反例檢查：「唯一」「第一次」說的人名、地名、詞，在 raw_scripture 裡搜更早或其他的出現處，有就列出。
- M3／M6 prompt 加規則：來源的「第一／唯一」說法要具名，並對經文查有沒有反例；有反例就把經文事實寫出來（照出15 的改法）。

A3. 依結果修（讀者先看到的先修）
- 順序：條目〈定義〉 → 本章整理導覽段與各小節第一段 → 〈主題發展〉 → 其餘。
- (a) 類 179 處全部逐條查完，不抽樣。
- (b)(c) 類：A1 的錯誤率在 2% 以下，就只修閘門報出的；高於 2%，就依上面的順序全庫逐句查。
- 改法：掛錯就改對來源；來源沒說就刪或改成經文本身寫的事；被加強的改回原意；跟經文矛盾的照出15 寫法補經文事實。
- 一章（或首建於同一章的條目）一個 commit：「<書名>第N章：事實與掛名勘誤」。

## 階段 1：結構調整（一項一個 commit）
1. 九個章摘式原文條目：一個一個做。讀全文，逐段看出處（回該章 raw_data），有出處的段落併進對應的既有條目
   （search_wiki_entries 找；沒有對應條目就看該章本章整理是否已涵蓋，已涵蓋就不搬），其餘刪除；
   用 MCP merge_entries 或照 cbc4a122f 的做法清連結。每個做完 verify_links（該書卷）、check_accumulation_orphans --all。
   commit：「link_folder：刪除章摘式條目〈路1（Loukas 1）〉（有出處的內容併入〈X〉）」。
2. 〈疏割〉拆成兩個條目：創33 約旦河東的疏割，與出12–14、民33 埃及的疏割。
   照 AGENTS.md 同名不同實體的規則，各加最小穩定限定詞，登記 _config/link_homonyms.yaml；
   累積區塊依章分到兩邊，各章主檔的連結指到對的那一個，.tmp 的 verse_links／link_updates 一併改。
   verify_links（創、出、民）、validate_knowledge_base。commit：「link_folder：〈疏割〉拆成約旦河東與埃及兩個地點」。
3. 創47〈各歸各城或使民為奴〉：把 md 定義多出的 STEP 說明段寫回 .tmp/第47章/entry_content 的 yaml（純文字 replace）。
   順便全庫比一次條目 md 與 entry_content 的 definition／development，不一致的列出來記進〈進度〉，以 md 為準回填。
   commit：「創47 條目：md 定義同步回 entry_content」。

## 階段 2：STEP 詞形（全庫，一卷一批）
- 順序：創～書先做（STEP 寫法最新、剛改版過），再照書卷順序做其他已有 STEP 的書卷。
- 每卷：stepform.py 列清單 → 原形類直接套 → 本節詞形類逐句判斷（見〈使用者已決定〉第 1 條）→ 查無類回 STEP 原檔核對，
  核對不到的改成原形或拿掉音譯，不保留查無出處的寫法。
- 每卷先做 2 章當樣張，Opus 看全部改動再放大；保留詞形的句子另列給 Opus 每句看，是否真的講出了意義、意義有沒有出處。
- 每批硬條件：scan_unsourced_tokens 沒有新增；改過的章 check_quote_fidelity（章，--min-chars 2）0 筆新增；
  改過的條目 check_quote_fidelity --entry --min-chars 2；review_tool/acc_verify.py 0 flag；verify_links <書名> PASS。
- commit 約 5 章一個：「<書名>：STEP 詞形改原形、保留的詞形講出意義（第1–5章）」。

## 階段 3：詞形代碼與語幹名（全庫，可與階段 2 同一卷一起做，分開 commit）
- 代碼改白話，只取 STEP 原檔 Morphology 欄的展開，翻成讀者懂的中文（陰性複數名詞、加冠詞的名詞……）。
- 語幹名保留，每個條目或每章第一次出現時接一句白話（例：「Hiphil（使役或宣告式）」），之後不重複。
- 「」裡的引句不動。
- 硬條件同階段 2；commit：「<書名>：詞形代碼改白話、語幹名附說明」。

## 階段 4：舊引句（全庫）
- 照階段 0 第 3 項的清單，每處三選一：
  (a) 找得到原句：換成原句（字照原檔，標點照原檔）；在別章、別卷的來源才找得到的，出處跟著改對；
  (b) 字不同但意思對：拿掉「」，改成具名轉述（「X 說……」或出處在句尾）；
  (c) 全庫來源都查不到：刪掉那一句，前後句接得起來。
- 經文引句對 raw_scripture（和合本），註釋引句對 raw_data；英文來源照「英文原句」（中譯）或具名轉述。
- 依首建章分批，約 5 章一個 commit：「<書名>條目：舊引句改回原句或轉述（第1–5章）」。
- 每批記三類各幾處；改過的條目 check_quote_fidelity --entry --min-chars 2 要 0 筆對不上。

## 不做
- 〈使用者已決定〉第 6 條列的四項。
- 不為「更完整」重寫有出處、沒問題的內容；只改上面列的項目。

## 紀律
- 除階段 0 外不改 util/；不 git add .（工作樹有別的任務的改動：AGENTS.md、.claude/、.vexp/、.vscode/、util/output/）；
  不 git checkout 還原；不 push。
- 有 entry_content／link_updates.yaml 的兩層都改（純文字 replace，不 yaml round-trip）；apply 後再跑要 0 變更。
- 新的待決寫進 rewrite_log.md〈待決〉，照最保守的做法（不改舊內容、不建新條目）繼續別的項目，回報時一起問。
- Gemini／Codex 的回報先 grep 驗證再採用；agy 跑完先 git status。
- 子代理交件後 Opus 抽查，錯的自己修、另開「抽查修正」commit；結果記進 rewrite_log.md〈抽查紀錄〉與本檔〈進度〉。

## 完成條件
- 階段 A：錯誤率數字記在〈進度〉；check_claims 接進 check；「聖經第一／唯一」179 處查完；
  修完後再抽 200 句複量，錯誤率要低於 1%，否則繼續修。
- 階段 0 的工具與 check 升級都已 commit，測試通過；新章 prompt 與兩份 SOP 已更新。
- 九個章摘式條目處理完；〈疏割〉拆好；創47 同步。
- stepform.py 全庫：原形類、查無類 0；保留的本節詞形每句都有出處說明意義。
- morphcode.py 全庫：「」外的詞形代碼 0；語幹名第一次出現都有白話。
- 舊引句：quotefix.py 全庫「原檔找不到」0（刪掉或改轉述的另列處數）。
- 全庫 verify_links PASS、validate_knowledge_base（--base=HEAD）0 errors、check_accumulation_orphans --all 0；數字寫進〈進度〉。
- 回報：各階段做了什麼、各卷處數、抽查抓到什麼、刪除與合併了哪些條目、新的待決。全程用繁體中文。
```

## 進度

（尚未開工）
