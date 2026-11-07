#!/usr/bin/env bash
# claimpack 的包交 Codex（gpt-6-luna xhigh、唯讀；shell 在沙箱裡壞掉，改用 hermes-scripture MCP 讀來源）逐句判；已有 out_NNN.json 的跳過。
# 用法：bash review_tool/run_codex_packs.sh <包目錄> [同時幾個，預設 4] [rev]
#   rev：從最後一包往前跑（另開一條從頭跑的，兩邊在中間會合，不重複）
dir="$1"; par="${2:-4}"; order="${3:-}"
CX=$(ls /c/Users/andyj_adknr2z/AppData/Local/hermes/node/node_modules/@openai/codex/node_modules/@openai/codex-win32-arm64/vendor/*/bin/codex.exe | head -1)
run_one() {
  local md="$1"; local n; n=$(basename "$md" .md | sed 's/pack_//')
  local out="$(dirname "$md")/out_$n.json"
  [ -s "$out" ] && grep -q '"id"' "$out" && return 0
  "$CX" exec -m gpt-6-luna -c model_reasoning_effort=xhigh --sandbox read-only --skip-git-repo-check \
    -c 'mcp_servers.hermes-scripture.default_tools_approval_mode="approve"' -c 'mcp_servers.node_repl.enabled=false' -c 'plugins."browser@openai-bundled".enabled=false' \
    -c 'plugins."chrome@openai-bundled".enabled=false' -c 'plugins."computer-use@openai-bundled".enabled=false' \
    -c 'plugins."unified-computer-use@openai-bundled".enabled=false' \
    --output-last-message "$out" - < "$md" > "$(dirname "$md")/log_$n.txt" 2>&1
}
export -f run_one; export CX
if [ "$order" = rev ]; then lsflag=-r; else lsflag=; fi
ls $lsflag "$dir"/pack_*.md | xargs -P "$par" -I{} bash -c 'run_one "$@"' _ {}
echo "done $(ls "$dir"/out_*.json | wc -l) / $(ls "$dir"/pack_*.md | wc -l)"
