# Scripture Pipeline — Agent Instructions

這個 repo 的正式規則只維護在下列檔案；這裡不重抄，避免各份文件說法分岔。

- `AGENTS.md`：共通規則（來源、STEP 邊界、寫作要求、review 預算、驗證）。
- `agent_start_prompt.md`：新章製作清單；原因、實例與排錯細節在 `agent_start_reference.md`。
- `agent_maintenance_prompt.md`：已完成章節的勘誤與補充。
- `scheme.md`：架構與設計判斷。
- M3／M6 的寫作格式：本章 `python util/run_chapter_manual.py prompts` 落地的 prompt。

## vexp <!-- vexp v3.3.8 -->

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