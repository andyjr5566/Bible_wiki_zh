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
