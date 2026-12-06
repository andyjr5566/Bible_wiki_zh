# Agent Start Prompt — 新章製作清單

寫作方式必須是要讓一般大眾看得懂；所有輸出用繁體中文。白話結論先行、版面整齊（段落要短）、來源放在支持的位置（經文寫明的事直接附經節，出處標在句尾；各家相反時才讓來源當主語；GT 底下標了出處的註釋直接寫書名；掛名的說法先引原句再總結，不可只寫結論掛一串來源名；同見解引一兩家原句、再寫還有哪幾家也這樣解釋，不要一家一句「X 說」排成清單，也不要每句一個括號；作者自己的鋪陳、比喻與評價不寫）、避免 AI 腔——具體標準寫在 `prompts` 落地 prompt 的【讀者與文風】，寫之前先讀。

這份是每章照做的操作清單。規則背後的原因、實例與排錯細節在 `agent_start_reference.md`
（清單裡標 §A–§I 的地方），出錯或拿不定時再查。共通規則（來源、STEP 邊界、寫作要求、
review 預算）以 `AGENTS.md` 為準，這裡不重抄；架構與設計判斷見 `scheme.md`。M3／M6 的寫作格式
以本章 `run_chapter_manual.py prompts` 落地的 prompt 為最終規格。

## 核心規則

1. M3／M6 一律人工手寫 payload，不用任何模型 API 自動生成。
2. 四套 Commentary 各自全文閱讀一次。STEP 全 raw 由 machine validation 驗證，寫作時讀
   projection，需要時用 MCP 精確 query；不猜、不 dump 全 raw、不查網路 STEP。
3. M3、M6、B 類寫完各過一道 reviewer gate（步驟 3），gate 沒過不往下。
4. `.tmp/第x章/` 的 yaml 是 source of truth，不手改渲染出來的 markdown。
5. 閘門全綠只代表結構合法；步驟 6 的內容勘誤每章都要做。
6. 每章維護 `.tmp/第x章/progress.md`（見下節），每完成一步就更新。被 compact 後以它為準。

## 進度檔與 compact

長時間連續作業會被 auto compact，讀過的來源只剩摘要。進度記在磁碟上，不靠記憶：

- 開工第一步就建 `progress.md`，每完成一個步驟（含 reviewer 每一輪）立刻更新：
  ```markdown
  # 利未記 第16章 進度
  狀態：進行中
  目前步驟：3 M3 reviewer attempt 1 已回 changes_required
  下一步：依 findings 修 entry_content/贖罪日.yaml 後再 submit m3

  ## 已完成步驟
  - 1 來源準備、read_log、check_source_read PASS
  - 2 link_candidates.yaml（18 個候選）

  ## 判斷紀錄
  - 「阿撒瀉勒」併入既有條目，不另建
  - reviewer finding #3 引句 grep 不到 raw_data，不採納
  ```
- 判斷紀錄只記會影響後續步驟的決定與理由（合併／不建／不採納 finding 等），不抄內容。
- commit 前把「狀態」改為 `已完成`，隨本章一起 commit。
- 被 compact 後，`.claude/hooks/post_compact_reentry.py` 會自動提示重新進場（只在本 session
  寫過 progress.md 且狀態不是「已完成」時觸發；只讀過本檔、或在做網站等其他工作都不觸發）：先讀本檔與
  progress.md，再把本章四套 commentary 與經文全文重讀，才能繼續寫內容。重讀是恢復記憶，
  不改 `read_log.md`。
- 一章完成並 commit 後，優先開新 session 做下一章，不帶著壓縮過的上下文硬接。

## MCP（可用時）

工具表與用法見 `util/mcp/README.md`。要點：

- M3／M6 經 MCP 也只走人工路：`prepare_manual_payload_prompts` → 手寫 → `check_manual_payloads`
  → `render_manual_chapter`。
- B 類只走 `preview_chapter_link_updates` → token → `apply_chapter_link_updates` → 再 preview
  必須 0 變更。
- `check_chapter_files` 會呼叫 git，在 MCP 下可能卡到 180 秒逾時，照步驟 8 在 shell 執行。
  `link_updates.py evidence`／`debt` 與網站 build 沒有 MCP 對應。
- `run_gates` 只包部分閘門（`timeout_seconds=600..900`，client timeout 600000–900000 ms），
  不取代步驟 7–8。
- `scan_unsourced_tokens` 比對的是全庫 raw_data：報出＝強力刪除線索，沒報出不代表出自本章。

## 每章流程

1. **準備來源**（`【序號 書名】/.tmp/第x章/`）
   - 經文：`raw_scripture/{標準書名}/第{章}.txt`，缺檔即停，回報使用者。
   - 四套註釋：用既有記錄或目錄頁確認 URL（禁止硬猜）；已存在的 raw_data 直接沿用，不加
     `--overwrite`。
     `python util/crawl_bible_text.py "{URL}" --output_path raw_data --output_filename "{source}_{book_slug}_{chapter}"`
   - STEP：`python util/extract_stepbible.py "【書名】 X" --data_path .stepbible_data --output_path raw_data --download`
   - manifest 不可手寫：`python util/build_source_manifest.py 【書名】 X`，缺檔依提示補 crawl／extract。
   - 全文讀四套 Commentary，在 `read_log.md` 各留三段逐字引句（至少一段出自後 1/3），再跑
     `python util/check_source_read.py 【書名】 X`；commentary 回執與 STEP machine receipt 都 PASS
     才動內容。（§A）

2. **建 link_candidates.yaml**（唯一由你判斷「哪些詞值得成為知識節點」的步驟）
   - 格式依 `_config/schemas/link_candidates.schema.json`；只放經文或有效 raw text 明確觸發的候選。
   - 一個候選對一個條目，`name` 不可含斜線；多個詞用 `surfaces`。（§B1）
   - `type` 只能是 `link_folder/` 下的資料夾：主題、事件、互文、人物、原文、地點、文化、歷史、
     神學、背景、解經爭議。祭祀制度歸 `主題`、術語歸 `原文`，器物歸 `主題`／`文化`。（§B1）
   - 經文用詞對不上候選名時宣告 `surfaces`；同詞多義用 `{phrase, verses}` 限定節次。（§B2）
   - 原文類候選的括號音譯、希伯來字母必須在本章來源出現過（先 `grep -i` raw_data），沒有就用
     裸中文名。（§B3）
   - STEP 可觸發原文候選，但只收有研究或跨章累積價值的；Strong 編號不是 wiki ID。
   - 存在性掃描：整章候選名一次丟給 `search_wiki_entries(queries=[...])`，把 `unmatched` 寫進
     `candidate_existence.md`。有 match 的確認是不是同概念，是就改用既有條目名。（§B4）
   - 近鄰報告：`python util/semantic_lookup.py --candidates 【書名】 X`。先讀開頭的「摘要：
     需要判斷的項目」，只細看列出的候選：✅ 確認同概念就改用既有條目名，⚠ 人工判斷，🆕 照建；
     候選互查 ⚠ 考慮合併。（§B5）

3. **手寫 M3／M6，逐段過 reviewer gate**
   ```text
   python util/build_link_index.py
   python util/run_chapter_manual.py prompts 【書名】 X
   ```
   - 讀 M3 prompt 與 STEP projection，手寫 `entry_content/<name>.yaml`（每個條目一個檔）。
   - STEP 原文資料的寫法（M3、M6 都一樣）照 `agent_maintenance_prompt.md`〈STEP 原文資料寫給讀者看的寫法〉：
     音譯寫原形（STEP 原檔該列最後一欄括號裡的拼寫），不寫斜線分段詞形；要講字首字尾時寫「原形＋白話說明」；
     不寫「簡要詞典義／簡要義域／context gloss」這類欄位名，改成「字典的意思是「X」」「這一節譯作「X」」。
     STEP 證據每個字都附「原形」欄可直接用；`check` 會擋照抄的斜線詞形與欄位名，並列出建議原形。
     不帶斜線的詞形（Po.ked、ba.Nim）也寫原形；只有句子講的正是這一節的詞形、而且有註釋講出這個寫法的意義時才保留詞形
     （先寫 STEP 的字形事實，再具名寫註釋讀出什麼）。詞形代碼（HNpf）改白話；語幹名（Hiphil）第一次出現接一句 STEP Morphology 欄的白話。
     `check` 對新章提醒（warning）不是原形、同句又沒有詞形說明線索的帶點音譯。
     本章整理的原文資料一律收進 `> [!original]- 「詞」` 卡片，正文只寫中文意思（`check` 對新章擋正文裡的希伯來字與 Strong 編號）；
     條目照舊可以寫在正文括號裡。
   - M3 gate 通過後重跑 `prompts` 取得正式 M6 prompt，手寫 `chapter_content.yaml`，過 M6 gate。
     本章整理照 prompt 的主題單元寫法（`AGENTS.md`〈寫作要求〉；範本 `01 創世記/第1章.md`）：每個 `####`
     先引經文提出問題，再引各家原話、接一句白話講述，並排比較用表格（一個看法一列、原話放格子、表格下不重述），
     最後一句回答小標；裁決掛來源原話；英文中譯拿掉英文也讀得通；原文、背景、靈意收進三種卡片。
   - 接著 `python util/run_chapter_manual.py check 【書名】 X`，再 `run`。`run` 缺 payload 會直接
     報錯，不會自動產生內容。
   - 轉述掛名查核：`check` 要每一句「」外掛了來源的句子都有查核回執。先跑
     `python util/check_claims.py 【書名】 X judge`（交模型逐句判「支持／不支持」，支持的原句由程式回掛名來源的
     本章 raw 驗證；`--runner manual` 改成照 `claims_packet.md` 手填 `claims_receipt.json`）。不支持的句子改成
     來源真正說的話、改掛對的來源，或刪掉。`check` 另列「聖經第一次／唯一」的經文反例候選，逐條對經文判斷。
   - 本章整理的 wiki-link 只能連本章可連清單（A／B 既有條目＋本章實建 C 條目），清單外的概念用
     純文字。M3 的 alias 撞名由 `check` 報出，自己從 payload 移除。（§C）
   - **Reviewer gate**（M3、M6、B 類各一道）：
     1. `python util/agent_review.py submit 【書名】 X m3`（M6 用 `m6`，B 類用 `link_updates`）。
        submit 會先跑前置檢查（引句回查含 `--min-chars 2`；B 類另跑 `link_updates.py apply --dry-run`），
        沒過就不會寫 checkpoint——先修再送，不要等 PASS 後才被步驟 5b 抓到而多耗一次審查。
     2. 請另一個 agent 唯讀審查：`python util/review_call.py 【書名】 X m3 [--reviewer antigravity]`。
        它只給書卷、章、stage、目前 sha，請 reviewer 依 `agent_evidence_audit_prompt.md` 審查；
        自動帶 Codex 的 MCP 核准旗標（少了會因 STEP 查詢被拒而 BLOCKED），每個 stage 各用自己的 thread、
        同一 stage 的 Attempt 2 才延續（存在 `.tmp/第x章/reviewer_thread.yaml`），Antigravity 依 `agy models` 取最新一代 High，
        並在審查前後比對 repo 指紋。審查進行中不要改檔。
     3. 依 reviewer 的 footer 代記：
        `python util/agent_review.py verdict 【書名】 X m3 <pass|changes_required|blocked> --sha <REVIEW_SHA256> --reviewer <codex|antigravity> --findings-count N`
     4. 有 findings 就修 `.tmp` 的 yaml 再 submit。採納前先對 raw_data `grep -F` 核對它引的原文，
        查不到的不採納。
     5. `python util/agent_review.py gate 【書名】 X m3` 通過才往下。
     - 每個 stage 最多兩次審查；第二次仍要改時，修完再 submit 會自動記 FORCED PASS，不開第三次。
     - 已過關的 stage 只因上游修改而 hash 變動（例如 M6 過後又改了 M3）時，submit 會標成差異複核：
       請 reviewer 只確認上游修改有沒有波及本 stage，這次不耗額度。
     - Codex 與 Antigravity 都不能用時，改記
       `python util/agent_review.py skip 【書名】 X m3 --reason "無可用 reviewer"`，gate 會以
       SKIPPED 放行。commit 訊息要註明，日後用 `python util/agent_review.py summary` 找出來補審。
     - 寫作者不審自己的稿、不自己記 PASS；不得為了過關改 `util/agent_review.py` 或任何 gate 腳本
       （每輪審查後 `git status util/`）。

4. **B 類累積**（既有條目補本章資料）
   ```text
   python util/link_updates.py prepare 【書名】 X
   ```
   - 先讀 `review_evidence.md`；判斷不是單純 keep，或要引逐字內容時，才開條目原檔。
   - `summary`／`relation` 只記本章明確事實與本章關聯。
   - `overview_review` 的 `definition`、`development` 各選 `keep` 或 `update`。keep 是正常結果；
     只有明確的新定義或跨章發展才 update，不為了顯得有做事而硬湊。
   - preview 提出 challenge 而仍選 keep 時才填 `basis`；`already_covered` 要附 `covered_by`
     逐字節錄；條目欠帳而本章只一句帶過時填 `standing_debt`。（§D）
   - `development=update` 要在 `synthesis_scope` 列本章與至少另一章，並先改條目的
     `## 主題發展`（條目原本沒有這節時，加在 `## 按書卷累積` 之後、`## 相關條目` 之前）；不可把本章 summary／relation 換句話說貼進定義或主題發展。
   - 過 `link_updates` gate 後才 apply，重跑 apply 必須 0 變更：
     ```text
     python util/link_updates.py apply 【書名】 X --dry-run
     python util/link_updates.py apply 【書名】 X
     ```

5. **人工決策點**：處理 `manual_review` 項目與 `link_plan.yaml` 的 D 類（同名、分類衝突）。D 類
   不得自動建立或連結；判斷後修 candidates 或人工建檔再續跑。C／D 候選附有 `semantic_hint` 時，
   確認是不是該改走 B 類累積。

5b. **短引句裁決**
   ```text
   python util/check_quote_fidelity.py 【書名】 X
   python util/check_quote_fidelity.py 【書名】 X --min-chars 2
   ```
   第二行必跑，每一條未命中都要裁決並寫進 `quote_adjudication.md`（缺這份會被
   `check_chapter_files` 擋）。字串沒命中不等於內容錯，不要為了讓比對通過而改寫內容。（§E）
   ```markdown
   # 第X章 短引句裁決（--min-chars 2）

   本輪共 N 處未命中，逐條裁決：
   - [CT] 「⋯⋯」→ 逐字命中（工具因標點差異誤報）
   - [KC] 「⋯⋯」→ 已改為具名轉述，去「」
   - [經文] 「⋯⋯」→ 已補全截斷、與 raw_scripture 一致
   - [BH] 「⋯⋯」→ 英文原句移入「」、中譯移到（）
   - [—] 「⋯⋯」→ 是標重點詞、不是引用，已改成『』
   ```

6. **內容勘誤（commit 前必做）**：把新寫的本章整理、新建條目、B 類累積逐條對回 manifest 正式來源，
   優先查四類：來源誤植、全稱詞／方向性誤讀、rawdata 沒出現過的經文交叉引註、查無出處的格言式
   總結句。（實例與 grep 查法 §F）
   - 解經爭議類條目只陳述四套註釋實際記載的立場，不可自編解經史。
   - 跑 `python util/check_readability.py 【書名】 X --list` 與
     `python util/check_readability.py --entries <本章新建條目路徑> --list`：來源提及（含書名作者）、
     「X說」密度、SAYLIST（一段 ≥3 處「X 說」的清單段落）與 FOOTNOTE（一段 ≥4 個帶來源括號的註腳堆）、代號開頭段落、缺導覽段、STEP 欄位名、
     NAMEONLY（掛名卻沒有原話；收束句所掛的來源在同一單元已有原話就不算）、CROWD、STACK、
     TABLEECHO（表格下面逐家重述）、QUOTECHAIN（連續幾段全是引文）、TRANSITION（「第N節接著寫」轉場句）、
     ORIG（正文裡的希伯來字與 Strong 編號），定義裡的「本章」與裸節號。這是報告不是閘門，但列出的項目要看過，該改的改；
     SAYLIST、NAMEONLY、TABLEECHO、TRANSITION、ORIG 通常要改到 0。
     數字只是找段落的警報，最後要從頭讀一遍：讀者是跟著經文和問題走，還是在比對註釋書，
     或反過來變成每句一個括號的註腳堆（寫法與實例見 `agent_rewrite_prompt.md`〈先讀〉）。
   - **讀者關**（`run` 渲染之後）：`python util/reader_review.py 【書名】 X`。Codex 唯讀、只看渲染後的本章整理，
     逐個 `####` 回報讀不懂、像查字典、表格重述、作者口吻的地方。照它的意見改 `chapter_content.yaml` → `check` → `run`，
     再 `python util/reader_review.py 【書名】 X --resume` 複審，到它判定「可以交給作者看」為止
     （三輪仍不過就把剩下的問題列進回報，交使用者決定）。它說的事實或掛名問題要回 raw 核對才算數。
   - 合併多家時核對：說幾家「都」如何，每一家原文都真的表了態；只有一家說的細節沒有放進聯名括號；
     沒有加原文沒有的「看法不同」「另一層」「說得更直接」。
   - 條目 definition 裡註釋的說法要有出處；沒有來源的歸納不寫進 definition（實例：羅得「生活卻是失敗的」）。
   - knowledge_nodes 一項只放一個條目名，不要用頓號把兩個條目名黏成一項。
   - 發現錯誤就改 `.tmp` 的 yaml，再 `check` → `run`；B 類改 `link_updates.yaml` 後重跑 apply；
     改了 `link_candidates.yaml` 要重跑 `prompts`。
   - 本章累積到的既有條目若帶著舊錯，一併修正，勘誤依據寫在 relation 或 commit 訊息。

7. **收尾驗證**
   ```text
   python util/build_appendix_links.py
   python util/check_existing_links.py 【序號 書名】/第x章.md --missing
   python util/build_link_index.py
   python util/build_embedding_index.py
   python util/validate_knowledge_base.py
   python util/link_quality_check.py 【書名】
   python util/verify_links.py 【書名】
   python util/audit_knowledge_base.py --check-due
   ```
   - `build_embedding_index.py` 一定要在 `build_link_index.py` 之後跑，不可略過。
   - 閘門吃書卷名，不是路徑（`check_existing_links.py` 例外，要章節 md 路徑）。看 PASS／FAIL 與
     exit code，不要用 grep 計數判斷通過。
   - 有改 `appendix/website/**` 時另見 §G。

8. **檔案完整性驗證**
   ```text
   python util/check_chapter_files.py 【書名】 X
   ```
   - 缺檔時照它印的指令回到那一步，依序做完再重跑，直到全數 PASS。（§H）
   - 它列為「本章待 git add」的 `link_folder/**.md` 要一併 staging，staging 後用 `git status` 對照。

9. **全局 review 與 commit**
   - commit 前請 Antigravity 做一次唯讀全局 review：重大遺漏、內容失衡、M3／M6 或跨章條目不一致；
     wording 偏好不改。有實質問題就修 yaml、重跑受影響的驗證。
     `python util/review_call.py 【書名】 X --global-review --reviewer antigravity`
   - Antigravity 不能用（額度用完等）時，改由 Codex 開獨立 thread 做同一份全局 review
     （`--reviewer codex`），commit 訊息註明；兩者都不能用才跳過，註明「全局 review：略過（無 reviewer）」。
   - 全部 PASS 後 commit + push，一章一個 commit。回報只列結論數字與需要人工決定的項目，不貼完整報告。

## 行為邊界

- 一切內容對得回經文或有效 raw text；來源未提的不寫，不憑神學常識外推。
- 來源 attribution 必須忠實，翻譯與轉述保留原意；格式本身不作內容真假的判準。
- 不假裝無效來源有效；不為湊條目亂搜薄弱資料。
- 改名一律 `python util/rename_markdown.py <src> <dst> [--dry-run]`（會同步全庫 WikiLink）。
- 已完成且驗證通過的章節不重做；維護見 `agent_maintenance_prompt.md`。新建條目的規則見 §I。
