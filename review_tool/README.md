# review_tool（非正式工具）

逐章改版（`agent_rewrite_prompt.md`）時，子代理自查與 Opus 抽查用的小工具。
不是 pipeline 或閘門的一部分，結果只當線索，結論要回 `raw_data`／`raw_scripture` 核對。
一律在 repo 根目錄執行：`python -X utf8 review_tool/<工具> ...`。

| 工具 | 用途 | 用法 |
|---|---|---|
| `shrink.py` | 條目改版前後，各區塊字數、引號、經節、來源提及數；最後一行是合計 | `shrink.py <改前rev> [<改後rev>]`（省略改後＝工作目錄；用相鄰 commit 量） |
| `lost.py` | 舊稿帶來源名、新稿找不到對應的句子（可能被壓縮掉的有出處內容），候選句再交 Gemini 分類 | `lost.py <改前rev> [<改後rev>]` |
| `qcheck.py` | 條目裡的「」引句回 raw_data（指定章）與 raw_scripture 比對，不計標點 | `qcheck.py <章> <條目.md>...`；書卷用 `RAW_BOOK=exodus` |
| `scrq.py` | 本章整理裡不在本章經文的「」引句（抓抄錯的經文） | `scrq.py <第N章.md> <章>`；書卷用 `SCR_BOOK=出埃及記` |
| `ed.py` | 字串替換，保留原檔換行（CRLF／LF） | `from ed import edit; edit(path, [(old, new)])` |
| `rw.py` | 依規格檔改條目的定義、主題發展、累積區塊 | `rw.py <條目.md> <spec.txt>`；會直接改 md，改完看 diff |
| `usage.py` | 從子代理對話紀錄加總 token 用量 | `usage.py <subagents/agent-*.jsonl>...` |
| `mdyaml.py` | 條目 md 的〈定義〉〈主題發展〉與首建章 entry_content yaml 是否一致；`--backfill` 以 md 為準寫回（純文字，驗證只有這兩欄變了） | `mdyaml.py [--backfill]` |
| `claims.py` | 事實與掛名查核：全庫抽三類句子（絕對說法、轉述掛名、沒掛來源的詮釋）、分層抽樣、驗證判定附的原句、算錯誤率 | `claims.py extract`／`sample --n 200 --seed 1105`／`verify <判定.jsonl>`／`rate <判定.jsonl>` |
| `claimpack.py` | 把句子打包給 Codex 逐句判：每句附掛名來源最接近的段落（中文字串比對、英文 embedding）、STEP 列、經文，絕對說法另附經文反例候選；`collect` 收回判定 | `claimpack.py build --block 定義 --book 創世記 --out <目錄>`；`collect <目錄>` |
| `run_codex_packs.sh` | 平行跑 Codex（唯讀，用 hermes-scripture MCP 讀來源）判 `pack_*.md`，已有輸出的跳過 | `bash run_codex_packs.sh <目錄> [平行數]` |
| `stepform.py` | 正文 STEP 音譯分三類：原形、本節詞形（附 Morphology 與同句線索）、查無；`--apply` 依決定檔改 md 並同步 .tmp yaml | `stepform.py <書名…> [--json\|--summary]`；`--apply <決定.json>` |
| `morphcode.py` | 「」外的詞形代碼（HVqp3ms）與語幹名首見有沒有白話說明；`--apply` 同 stepform | `morphcode.py <書名…> [--json\|--summary]`；`--apply <決定.json>` |
| `quotelist.py` | 首建於某卷的條目，對不上原檔的舊引句，附「全庫 raw 找不找得到」 | `quotelist.py <書名>` → `.tmp/pending/quotes_<書名>.txt` |
