#!/usr/bin/env bash
# pack_*.md 交 Claude Haiku（effort xhigh，只開 Read／Grep／Glob，不能寫檔）逐包判；已有 out_NNN.json 的跳過。
# 用法：bash review_tool/run_haiku_packs.sh <包目錄> [同時幾個，預設 6] [rev]
# 盲考（2026-11-09）50 句已知 8 錯抓到 7、誤判 0；Gemini 3.8 Flash 0/8，不再用它判。
dir="$1"; par="${2:-6}"; order="${3:-}"
CLAUDE="${CLAUDE_EXE:-/c/Users/andyj_adknr2z/.vscode/extensions/anthropic.claude-code-2.1.322-win32-arm64/resources/native-binary/claude.exe}"
export CLAUDE
run_one() {
  local md="$1"; local n; n=$(basename "$md" .md | sed 's/pack_//')
  local d; d=$(dirname "$md"); local out="$d/out_$n.json"
  [ -s "$out" ] && grep -q '"id"' "$out" && return 0
  "$CLAUDE" -p "請讀取檔案 $md，完全照檔案裡的規格工作。可用 Read／Grep 讀 raw_data／raw_scripture 的來源檔；不可讀 .tmp/pending 底下其他任何檔（那裡有別人的判定，不可參考）。判錯之前先 grep 整份被引的來源檔找關鍵字，佐證可能不在候選那一行。判「對」必須附從該檔該行逐字複製的引句（10–60 字），不可編造。最後只輸出檔案要求的 JSON 陣列，不要其他文字。" \
    --model haiku --effort xhigh --allowedTools "Read,Grep,Glob" \
    --disallowedTools "Write,Edit,Bash,PowerShell,NotebookEdit,Agent,WebFetch,WebSearch" \
    --setting-sources "" --strict-mcp-config --no-session-persistence --output-format json \
    > "$d/log_$n.haiku.json" 2> "$d/err_$n.haiku.txt"
  python -X utf8 -c "
import json,sys
d=json.load(open(sys.argv[1],encoding='utf-8'))
open(sys.argv[2],'w',encoding='utf-8').write(d.get('result') or '')
" "$d/log_$n.haiku.json" "$out.tmp" 2>>"$d/err_$n.haiku.txt"
  if grep -q '"id"' "$out.tmp" 2>/dev/null; then mv "$out.tmp" "$out"; else mv "$out.tmp" "$d/fail_$n.haiku.txt" 2>/dev/null; fi
}
export -f run_one
if [ "$order" = rev ]; then lsflag=-r; else lsflag=; fi
ls $lsflag "$dir"/pack_*.md | xargs -P "$par" -I{} bash -c 'run_one "$@"' _ {}
echo "done $(ls "$dir"/out_*.json 2>/dev/null | wc -l) / $(ls "$dir"/pack_*.md | wc -l)"
