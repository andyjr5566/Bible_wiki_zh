#!/usr/bin/env bash
# pack_NNN.md 交 Claude Haiku（effort xhigh，只開 Read／Grep／Glob，不能寫檔）逐包判；已有 out_NNN.json 的跳過。
# 用法：bash review_tool/run_haiku_packs.sh <包目錄> [同時幾個，預設 6] [rev]
# 盲考（2026-11-09）50 句已知 8 錯抓到 7、誤判 0；Gemini 3.8 Flash 0/8，不再用它判。
#
# 用量調節：平常整包（約 25 句）一次判。每次呼叫都記下 5 小時用量（rate_limit_event 的 utilization），
# 寫在包目錄上一層的 HAIKU_UTIL。用量 ≥ SMALL_AT（預設 0.85）時，下一個包當場切成每份 SMALL_N（預設 5）句的
# 小包 pack_NNN_k.md 依序判，全部判完再合併成 out_NNN.json（小包移到 pieces/）；撞上限時損失只有一小份。
# 已經切開的包（有 pack_NNN_k.md）一律續判小包。
# 撞到上限（log 出現 "hit your"…"limit"）就寫 HAIKU_LIMIT，之後全部跳過；重置後刪掉它再跑即可續跑。
dir="$1"; par="${2:-6}"; order="${3:-}"
CLAUDE="${CLAUDE_EXE:-/c/Users/andyj_adknr2z/.vscode/extensions/anthropic.claude-code-2.1.322-win32-arm64/resources/native-binary/claude.exe}"
STOPF="$(dirname "$dir")/HAIKU_LIMIT"; UTILF="$(dirname "$dir")/HAIKU_UTIL"
SMALL_AT="${SMALL_AT:-0.85}"; SMALL_N="${SMALL_N:-5}"
# Haiku 在乾淨資料夾裡跑：裡面只有 raw_data、raw_scripture 兩個 junction，搜尋碰不到 .tmp/pending 的別家判定
WORK="${HAIKU_WORK:-$USERPROFILE/haiku_work}"
export CLAUDE STOPF UTILF SMALL_AT SMALL_N WORK

judge() {  # judge <pack.md> → out_<n>.json；回傳 0 成功、1 失敗或撞上限
  local md="$1"; local d; d=$(dirname "$md"); local b=${md##*/pack_}; local n=${b%.md}
  local out="$d/out_$n.json"
  [ -s "$out" ] && grep -q '"id"' "$out" && return 0
  [ -e "$STOPF" ] && return 1
  # 包先複製進乾淨資料夾：提示裡若出現 repo 的絕對路徑，Haiku 會自己推出 repo 根目錄去 Grep（2026-11-14 出 028／241／348／203／218 因此看到別家判定）
  local bk; bk=$(basename "$d"); local wk="$WORK/packs/${bk}_pack_$n.md"
  mkdir -p "$WORK/packs"; cp "$md" "$wk"
  local abs; abs="$(cd "$WORK/packs" && pwd -W)/${bk}_pack_$n.md"
  ( cd "$WORK" || exit 9; "$CLAUDE" -p "請讀取檔案 $abs，完全照檔案裡的規格工作。可用 Read／Grep 讀 raw_data／raw_scripture 的來源檔（就在目前資料夾底下，用相對路徑）；不可讀目前資料夾以外的任何檔，Grep／Glob 一定要指定 path（raw_data、raw_scripture 或其中某個檔），不指定 path 會什麼都找不到，不能據此判「來源沒說」。判錯之前先 grep 整份被引的來源檔找關鍵字，佐證可能不在候選那一行。判「對」必須附從該檔該行逐字複製的引句（10–60 字），不可編造。最後只輸出檔案要求的 JSON 陣列，不要其他文字。" \
    --model haiku --effort xhigh --allowedTools "Read,Grep,Glob" \
    --disallowedTools "Write,Edit,Bash,PowerShell,NotebookEdit,Agent,WebFetch,WebSearch" \
    --setting-sources "" --strict-mcp-config --no-session-persistence --output-format stream-json --verbose ) \
    > "$d/log_$n.haiku.jsonl" 2> "$d/err_$n.haiku.txt"
  rm -f "$wk"
  if grep -qi 'hit your.*limit' "$d/log_$n.haiku.jsonl" "$d/err_$n.haiku.txt" 2>/dev/null; then
    date > "$STOPF"; rm -f "$d/log_$n.haiku.jsonl" "$d/err_$n.haiku.txt"; return 1
  fi
  python -X utf8 -c "
import json,sys
res='';u=None
for l in open(sys.argv[1],encoding='utf-8'):
    try: e=json.loads(l)
    except Exception: continue
    if e.get('type')=='result': res=e.get('result') or ''
    if e.get('type')=='rate_limit_event':
        w=(e.get('rate_limit_info') or {}).get('unifiedWindows',{}).get('five_hour',{})
        if 'utilization' in w: u=w['utilization']
open(sys.argv[2],'w',encoding='utf-8').write(res)
if u is not None: open(sys.argv[3],'w').write(str(u))
" "$d/log_$n.haiku.jsonl" "$out.tmp" "$UTILF" 2>>"$d/err_$n.haiku.txt"
  if grep -q '"id"' "$out.tmp" 2>/dev/null; then mv "$out.tmp" "$out"; return 0; fi
  mv "$out.tmp" "$d/fail_$n.haiku.txt" 2>/dev/null; return 1
}

run_one() {
  local md="$1"; local d; d=$(dirname "$md"); local b=${md##*/pack_}; local n=${b%.md}
  [ -s "$d/out_$n.json" ] && return 0
  [ -e "$STOPF" ] && return 0
  local u; u=$(cat "$UTILF" 2>/dev/null || echo 0)
  if ! ls "$d"/pack_"$n"_*.md >/dev/null 2>&1; then
    python -X utf8 -c "import sys; sys.exit(0 if float(sys.argv[1])>=float(sys.argv[2]) else 1)" "$u" "$SMALL_AT" || { judge "$md"; return 0; }
    python -X utf8 -c "
import re,sys
md,N=sys.argv[1],int(sys.argv[2]); t=open(md,encoding='utf-8').read()
p=re.split(r'(?m)^(?=## [A-Z]\d{5,})',t); h,it=p[0],p[1:]
for k in range(0,len(it),N): open(md[:-3]+f'_{k//N+1}.md','w',encoding='utf-8').write(h+''.join(it[k:k+N]))
" "$md" "$SMALL_N"
  fi
  local p ok=1
  for p in $(ls "$d"/pack_"$n"_*.md | sort -t_ -k3 -n); do judge "$p" || { ok=0; [ -e "$STOPF" ] && break; }; done
  [ $ok = 1 ] || return 0
  python -X utf8 -c "
import json,re,sys,glob,os,shutil
d,n=sys.argv[1],sys.argv[2]; allr=[]
fs=sorted(glob.glob(f'{d}/out_{n}_*.json'),key=lambda f:int(re.search(r'_(\d+)\.json$',f).group(1)))
for f in fs:
    s=open(f,encoding='utf-8').read(); allr+=json.loads(s[s.index('['):s.rindex(']')+1])
open(f'{d}/out_{n}.json','w',encoding='utf-8').write(json.dumps(allr,ensure_ascii=False,indent=0))
os.makedirs(f'{d}/pieces',exist_ok=True)
for f in fs+glob.glob(f'{d}/pack_{n}_*.md')+glob.glob(f'{d}/log_{n}_*')+glob.glob(f'{d}/err_{n}_*'): shutil.move(f,f'{d}/pieces/')
" "$d" "$n"
}
export -f judge run_one
if [ "$order" = rev ]; then lsflag=-r; else lsflag=; fi
# 只列整包（pack_NNN.md）；先在本行程裡濾掉已判的，免得每包開一個 bash 只為了跳過
ls $lsflag "$dir"/pack_[0-9][0-9][0-9].md | while read -r md; do b=${md##*/pack_}; [ -s "$dir/out_${b%.md}.json" ] || echo "$md"; done | xargs -P "$par" -I{} bash -c 'run_one "$@"' _ {}
echo "done $(ls "$dir"/out_[0-9][0-9][0-9].json 2>/dev/null | wc -l) / $(ls "$dir"/pack_[0-9][0-9][0-9].md | wc -l)"
