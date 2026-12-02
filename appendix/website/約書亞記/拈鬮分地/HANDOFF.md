# HANDOFF（總監維護）

接手順序：`Claude.md` → `GOAL.md` → `進度.md` 最後一節 → 確認 `npm run build`（PowerShell）能過。

## 目前狀態（2026-12-01）

- 規劃完成：三輪討論（`討論/`）＋使用者問答裁決，寫成 `Claude.md`、`GOAL.md`。
- 示意稿：`示意稿/`（十個畫面，claude.ai 畫布 https://claude.ai/artifact/WeheczQJVnHrLmboWo15RH）。使用者回饋：文字要自然、標記要看得清楚（已放大重畫並寫進 GOAL 第 4、5 節）。
- 2026-12-01 使用者說「都行」，開始階段 1。第一批（A）三人平行：`tasks/P1-A-astra.md`、`tasks/P1-A-sol.md`、`tasks/P1-A-neon.md`；各自回報寫在 `進度/階段1_<名字>.md`。第二批（B）等 A 驗收後再派：Hydrogen 做可操作樣張、Sonnet 寫文字。
- 階段 1 全部驗收通過（見 `進度.md`），樣張已給使用者試用：https://claude.ai/artifact/AoajaRmJVjLNcC8dampS4v 。等使用者回饋再進階段 2。
- 使用者試用後要求（已寫進 Claude.md 第 2 節、GOAL 階段 2）：標經文提到的地名，尤其河流；領地形狀要照經文貼合真實地形，不可象徵性。2026-12-01 開始階段 2A：`tasks/P2-A-astra.md`（地名總表、全部疆界逐段、位置考證第一版）、`tasks/P2-A-sol.md`（真實水系與海岸、高程、資料下載）、`tasks/P2-A-neon.md`（地名與自然地物標示設計）。
- 2026-12-01 晚：階段 2 完成並發佈樣張版本 2（同一連結），等使用者試用回饋，再進階段 3（整理區、新手教學、暗色模式、直達連結、單檔大小）與階段 4（交叉驗收、掛載）。Sol 幾何的 Codex session：`01a231ea-f758-7121-a902-8a7963390cee`。
- 各執行者的 thread／session：Neon `96378963-b6fd-490b-89cb-63cfee4d4940`；Hydrogen `635c7945-f785-4178-86d1-9799d926d366`；Codex 每次新開。
- 2026-12-02：階段 3、4 完成（細節在 `進度.md`）。樣張版本 5。已掛載到書13–21、民32／34／35（士1、代上6 主檔建好後自動生效）。**尚未 commit**，等使用者指示。Sol（4D 之後）的 Codex session：`01a2338d-f2cd-7621-baee-5fd89d0e7a03`。
- 重跑 `appendix/website/build.py` 會把 `index.md`「從亞當到耶穌」那一行縮短、把書24 移位，跑完要照 HEAD 還原那兩行。`src/data/examples.json`、`geometry-v0.json` 仍被 `scripts/build-geometry-v1.mjs` 讀，不可刪。

## 呼叫方式（從 repo 根目錄 `C:\Obsidian\Hermes\scripture` 跑）

**Codex**（`--search` 放在 `exec` 前面才會開網路搜尋；規格從 stdin 給；`-o` 存最後答覆）：

```bash
codex exec -m gpt-6.2-astra -c model_reasoning_effort=high --sandbox workspace-write --skip-git-repo-check \
  -c 'mcp_servers.node_repl.enabled=false' -c 'plugins."browser@openai-bundled".enabled=false' \
  -c 'plugins."chrome@openai-bundled".enabled=false' -c 'plugins."computer-use@openai-bundled".enabled=false' \
  -c 'plugins."unified-computer-use@openai-bundled".enabled=false' \
  -c 'mcp_servers.hermes-scripture.default_tools_approval_mode="approve"' \
  -C "C:/Obsidian/Hermes/scripture/appendix/website/約書亞記/拈鬮分地" -o <答覆檔> - < <規格檔>
```

- 續用同一個 session：先 `cd` 到本站，`codex exec resume -c model="gpt-6.2-sol" -c 'sandbox_mode="workspace-write"' …（同上的 -c）--skip-git-repo-check -o <答覆檔> <session id> - < <規格檔>`（session id 在 log 開頭）。`resume` 不收 `--sandbox`、`-C`，沙箱要用 `-c sandbox_mode=…`。
- 照規格執行的工作用 `gpt-6-luna` 加 `-c model_reasoning_effort=xhigh`；工程用 `gpt-6.2-sol`。
- 唯讀審查用 `--sandbox read-only`。

**Gemini**（agy-runner；`--sandbox read-only` 擋不住寫檔，跑完一律 `git status`）：

```bash
node /c/Users/andyj_adknr2z/.claude/plugins/cache/xiaolai/cc-suite/2.0.0/scripts/agy-runner.mjs \
  --kind task --model gemini-4-hydrogen-high --sandbox workspace-write --timeout-ms 2400000 \
  [--resume <threadId>] [--add-dir <額外資料夾>] -- "<提示>"
```

- 設計用 `gemini-4-neon-high`，實作用 `gemini-4-hydrogen-high`；開工前先 `agy models` 確認名稱。
- 規劃討論用過的 Neon thread：`9dfe24a7-2cbe-42ea-bdeb-3c2eca31d7e9`；Codex Astra session：`01a230e4-6484-7a03-b88a-9a0af71e4626`。

## 每階段驗收固定動作

1. `git status`：只能有本站的變動。
2. `Select-String -Pattern '\?\?\?'` 掃 Codex 碰過的檔。
3. PowerShell `npm run build`；看閘門數字。
4. 截圖（桌機 1440×900、手機 390×844）親自看。
5. 「」引句、希伯來字、GT 子來源抽查回原檔。
