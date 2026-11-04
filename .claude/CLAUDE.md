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

## Hermes Scripture — Claude-specific bridge

Hermes Scripture 的跨 Agent 共用規則只維護在根目錄 `AGENTS.md`；根目錄 `CLAUDE.md` 以 `@AGENTS.md` 載入它。本檔只保留 Claude Code 專屬的 vexp 細節，不再複製 source architecture、STEP lifecycle 或當前書卷進度，避免形成第二份真相。

Claude 處理 Scripture 任務時：

- 新章 production → `agent_start_prompt.md`。
- 已完成章節勘誤／補充 → `agent_maintenance_prompt.md`。
- 架構、來源與設計判斷 → `scheme.md`。
- M3／M6 的當次 payload schema、欄位、輸入範圍與格式 → 當次 `util/run_chapter_manual.py prompts`。
- STEP／Commentary 的角色、evidence boundary、validation、multi-agent collaboration 與 conflict handling → `AGENTS.md`。

不要在本檔維護歷史 Phase 清單或書卷 migration 狀態；目前狀態一律查當前 project status、manifest 與 receipts。

M3 STEP projection 依目前正式實作與 `AGENTS.md`：只使用 candidate-matched evidence；candidate 無法定位或 evidence=全章時 fail-small，不得 fallback 成整節／整章 STEP raw，必要時改用精確 STEP query。

若本檔、`AGENTS.md`、SOP 或當次 prompts 出現真正衝突，依 `AGENTS.md` 的「規則權威範圍」判定；無法消解時標記 `unresolved`，不得自行猜測。
