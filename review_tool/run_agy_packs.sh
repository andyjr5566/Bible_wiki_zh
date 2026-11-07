#!/usr/bin/env bash
# Codex 額度用完時的替代：pack_*.md 交 Antigravity（Gemini 3.8 Flash High，plan 模式＋sandbox，只讀）逐包處理；已有 out_NNN.json 的跳過。
# 用法：bash review_tool/run_agy_packs.sh <包目錄> [同時幾個，預設 4] [rev]
# 跑完務必 git status：agy 唯讀模式曾寫過檔。
dir="$1"; par="${2:-4}"; order="${3:-}"
MODEL="${AGY_MODEL:-gemini-3.8-flash-high}"
run_one() {
  local md="$1"; local n; n=$(basename "$md" .md | sed 's/pack_//')
  local d; d=$(dirname "$md"); local out="$d/out_$n.json"
  [ -s "$out" ] && grep -q '"id"\|"path"' "$out" && return 0
  agy -p "請讀取檔案 $md，完全照檔案裡的規格工作（只讀不寫任何檔；可用 hermes-scripture MCP 讀來源，或直接讀 raw_data／raw_scripture 檔）。最後只輸出檔案要求的 JSON 陣列，不要其他文字。" \
    --model "$MODEL" --mode plan --sandbox > "$out.tmp" 2> "$d/log_$n.agy.txt"
  if grep -q '"id"\|"path"' "$out.tmp"; then mv "$out.tmp" "$out"; else mv "$out.tmp" "$d/fail_$n.agy.txt"; fi
}
export -f run_one; export MODEL
if [ "$order" = rev ]; then lsflag=-r; else lsflag=; fi
ls $lsflag "$dir"/pack_*.md | xargs -P "$par" -I{} bash -c 'run_one "$@"' _ {}
echo "done $(ls "$dir"/out_*.json 2>/dev/null | wc -l) / $(ls "$dir"/pack_*.md | wc -l)"
