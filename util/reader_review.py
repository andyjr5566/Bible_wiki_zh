#!/usr/bin/env python3
"""讀者關：請 Codex 以一般讀者的身分讀本章整理成品，逐個主題單元回報讀不懂、像查字典的地方。

寫文章要過兩關（AGENTS.md〈寫作要求〉、〈Validation／完工定義〉）：
- 來源關：掛名、引句、覆蓋率，由作者與監督者回 raw 核對（check_quote_fidelity 等閘門＋人工）。
- 讀者關（本工具）：只給讀者看得到的成品，不給 raw 來源、不讓它跑指令；Codex 唯讀。
  讀者關回報的是可讀性；它說的事實或掛名問題，仍要回 raw 核對才算數。

    python util/reader_review.py 創世記 1              # 第一輪（讀渲染後的章節主檔）
    python util/reader_review.py 創世記 1 --resume     # 改過之後接同一個 thread 複審
    python util/reader_review.py 創世記 1 --file .tmp/rewrite/創1_org.md   # 讀渲染前的稿
    python util/reader_review.py 創世記 1 --dry-run    # 只產生 prompt 檔，不呼叫 Codex

輸出在 .tmp/reader_review/：<書名><章>_r<輪>.md（回覆）、.prompt.md、.log；thread 記在 <書名><章>.json。
模型預設 gpt-6.2-sol、effort medium（讀文章判斷可讀性，不需要最大的模型）；可用 --model／--effort 改。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from util import console  # noqa: E402
from util.book_paths import book_directory, canonical_book_name  # noqa: E402
from util.check_readability import organization_of  # noqa: E402
from util.review_call import (  # noqa: E402
    CODEX_READONLY_CONFIG, SESSION_ID_RE, _run_process, find_codex,
)

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / ".tmp" / "reader_review"
DEFAULT_MODEL = "gpt-6.2-sol"
DEFAULT_EFFORT = "medium"
# Windows 上 Codex 的 node_repl 與瀏覽器外掛會鎖住沙箱 setup 要改的檔案；讀者關用不到，一律關掉
DISABLE_FLAGS = [
    "-c", "mcp_servers.node_repl.enabled=false",
    "-c", 'plugins."browser@openai-bundled".enabled=false',
    "-c", 'plugins."chrome@openai-bundled".enabled=false',
    "-c", 'plugins."computer-use@openai-bundled".enabled=false',
    "-c", 'plugins."unified-computer-use@openai-bundled".enabled=false',
]

_READING_NOTE = (
    "讀法：英文原句「English」後面括號裡的（來源：中譯），網站只顯示中譯、英文收成按鈕，"
    "請當作只看得到括號裡的中譯；`> [!original]-`、`> [!background]-`、`> [!application]-` "
    "是預設收起的卡片，可以略過不讀。"
)

FIRST_PROMPT = (
    "你是一位一般讀者（不是神學專家、不懂希伯來文），在網站上讀一篇聖經研讀文章「{title}」。"
    "你看不到任何註釋原始資料，只看到下面這篇成品。不要執行任何指令、不要讀任何檔案，"
    "只根據下面的文字作答。全部用繁體中文回答。\n\n"
    + _READING_NOTE + "\n\n"
    "這篇文章的寫作規格：每個 `####` 小節是一個主題單元，依序是「引出（經文、問題）→ 資料（各家原話）"
    "→ 講述（白話說明原話的意思）→ 表格（並排比較時）→ 延伸 → 收束（最後一句回答小標）」；"
    "小標的答案要在預設看得到的正文；表格一個看法或理由一列，表格下面不重述表格；"
    "白話講述不比原話多說一步；不可有作者自己的評價、比喻、昇華句或導覽口吻（「第N節接著寫……」）；"
    "全章前後一致。\n\n"
    "請逐個 `####` 單元回答（每單元幾行即可）：\n"
    "1. 有沒有引出、白話講述、收束？缺哪一個；小標的答案在不在預設看得到的正文。\n"
    "2. 有沒有哪一句要讀兩三次才懂？列出原句，說明卡在哪裡。\n"
    "3. 中譯拿掉英文單獨讀通不通？列出讀不通的。\n"
    "4. 哪裡讀起來像在查字典，而不是讀文章（資料堆疊、同一個意思重複、表格重述）？\n"
    "5. 有沒有作者自己的評價、比喻、昇華句、導覽口吻，或替來源下比原話更整齊的結論？\n\n"
    "最後給整體：(a) 整篇最大的三個問題；(b) 哪些段落可以縮、哪些長度是讀者需要的（具體指出段落）；"
    "(c) 判定：「可以交給作者看」或「還需要再改」，後者列出最需要改的三處。\n\n"
    "===== 文章開始 =====\n{org}\n===== 文章結束 =====\n"
)

FOLLOWUP_PROMPT = (
    "這是同一篇文章改過的新版（依你上一輪的意見修改）。規則同前：不要執行指令、不要讀檔；"
    "英文引句只看括號裡的中譯；三種收合卡片可以略過。全部用繁體中文，簡短作答。\n\n"
    "1. 你上一輪點出的問題，逐項：已解決／部分解決／沒解決。\n"
    "2. 有沒有因為刪減而讓讀者少了需要的東西（答案、背景、銜接）？具體指出。\n"
    "3. 這一版新出現的問題（難讀句、讀不通的中譯、導覽口吻、作者評價、替來源下的結論、前後矛盾）。\n"
    "4. 判定：「可以交給作者看」或「還需要再改」，後者列出最需要改的三處。\n\n"
    "===== 文章開始 =====\n{org}\n===== 文章結束 =====\n"
)


def load_organization(book: str, chapter: int, file: str | None) -> str:
    if file:
        text = Path(file).read_text(encoding="utf-8")
        org = organization_of(text)
        return (org if org is not None else text).strip()
    path = book_directory(ROOT, book) / f"第{chapter}章.md"
    org = organization_of(path.read_text(encoding="utf-8"))
    if org is None:
        raise SystemExit(f"{path} 沒有「## 本章整理」")
    return org


def build_command(codex_bin: str, model: str, effort: str, out_file: Path,
                  session: str | None) -> list[str]:
    tuning = ["-c", f'model="{model}"', "-c", f'model_reasoning_effort="{effort}"']
    if session:
        cmd = [codex_bin, "exec", "resume", session, "--skip-git-repo-check",
               "-c", CODEX_READONLY_CONFIG]
    else:
        cmd = [codex_bin, "exec", "--sandbox", "read-only", "--skip-git-repo-check", "-C", str(ROOT)]
    return cmd + tuning + DISABLE_FLAGS + ["-o", str(out_file), "-"]


def main(argv: list[str] | None = None) -> int:
    console.utf8_stdio()
    parser = argparse.ArgumentParser(description="讀者關：Codex 以一般讀者身分讀本章整理成品")
    parser.add_argument("book")
    parser.add_argument("chapter", type=int)
    parser.add_argument("--file", help="讀這個檔（渲染前的稿）而不是章節主檔")
    parser.add_argument("--resume", action="store_true", help="接上一輪的 thread 複審改過的版本")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--effort", default=DEFAULT_EFFORT)
    parser.add_argument("--dry-run", action="store_true", help="只寫 prompt 檔，不呼叫 Codex")
    args = parser.parse_args(argv)

    book = canonical_book_name(args.book)
    stem = f"{book}{args.chapter}"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    state_path = OUT_DIR / f"{stem}.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}

    session = None
    if args.resume:
        session = state.get("session")
        if not session:
            raise SystemExit(f"沒有上一輪的 thread（{state_path}）；先跑一次不加 --resume 的第一輪")
    round_no = state.get("round", 0) + 1 if args.resume else 1

    org = load_organization(book, args.chapter, args.file)
    template = FOLLOWUP_PROMPT if args.resume else FIRST_PROMPT
    prompt = template.format(title=f"{book}第{args.chapter}章 本章整理", org=org)
    prompt_path = OUT_DIR / f"{stem}_r{round_no}.prompt.md"
    out_path = OUT_DIR / f"{stem}_r{round_no}.md"
    log_path = OUT_DIR / f"{stem}_r{round_no}.log"
    prompt_path.write_text(prompt, encoding="utf-8")
    if args.dry_run:
        print(f"prompt：{prompt_path.relative_to(ROOT).as_posix()}（{len(prompt)} 字，未呼叫 Codex）")
        return 0

    cmd = build_command(find_codex(), args.model, args.effort, out_path, session)
    print(f"▶ 讀者關第 {round_no} 輪：{args.model}／{args.effort}{'（接續 thread）' if session else ''}")
    code = _run_process(cmd, prompt, ROOT, log_path)
    log = log_path.read_text(encoding="utf-8", errors="replace")
    if code != 0 or not out_path.exists():
        print(f"❌ Codex 結束碼 {code}；log：{log_path.relative_to(ROOT).as_posix()}")
        print("\n".join(log.splitlines()[-15:]))
        return 1
    match = SESSION_ID_RE.search(log)
    state = {"session": match.group(1) if match else session, "round": round_no,
             "model": args.model, "effort": args.effort}
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ 回覆：{out_path.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
