#!/usr/bin/env python3
"""出廠驗收：兩位模擬讀者盲讀本章整理，沒過不上站（writing_rules.md〈五、驗收怎麼跑〉）。

    python util/reader_review.py 創世記 1                      # 驗收一章（Codex、Gemini 兩位讀者）
    python util/reader_review.py 創世記 1 --file 稿.md          # 驗收渲染前的稿（雜湊以該檔內容算）
    python util/reader_review.py 創世記 1 --readers codex       # 只跑一位（結果不會是 pass 以外的捷徑：缺的讀者視為沒驗）
    python util/reader_review.py 創世記 1 --no-key              # 跳過理解測驗，只看阻擋（不寫 qualification.json）
    python util/reader_review.py 創世記 1 --dry-run             # 只產生讀者看到的文字與 prompt
    python util/reader_review.py --calibrate                    # 跑校準考題（兩位讀者，命中率合併計算）
    python util/reader_review.py 創世記 1 --adjudicate 裁定.yaml # Opus 逐項裁定上一次驗收的阻擋

流程：
1. reader_view：網站預設看得到的文字（卡片拿掉、英文原句換成「中譯」（仍是引句）、wiki 連結只留顯示文字）。
2. 標準答案：<書卷資料夾>/.tmp/第N章/reader_answers.yaml（每個 #### 小標一句話：讀者讀完該記得的核心）。
3. 兩位讀者各開新的 thread，只看上面的文字：每個小標一句話作答、列卡住／阻擋／建議、最後 BLOCKING: N。
4. 判讀：另開新的 Codex 呼叫，比對讀者答案有沒有抓到標準答案的核心，每個小標 MATCH／MISMATCH。
5. 兩位讀者阻擋都是 0、MISMATCH 都是 0、沒有缺答案才直接 pass，寫 <書卷資料夾>/.tmp/第N章/qualification.json
   （阻擋不是 0 時：MISMATCH 都是 0，且 Opus 用 --adjudicate 逐項裁定全部「不擋」也算 pass；使用者 2026-12-07）
   （綁定本章整理全文的 SHA-256；改過就要重驗，不接舊 thread）。

輸出檔都放 .tmp/reader_review/。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from util import console  # noqa: E402
from util.book_paths import book_directory, canonical_book_name  # noqa: E402
from util.chapter_frontmatter import organization_hash, strip_frontmatter  # noqa: E402
from util.check_readability import NAME_ANY_RE, organization_of  # noqa: E402
from util.review_call import (  # noqa: E402
    QUOTA_RE, ReviewCallError, _run_process, agy_command, find_codex, git_snapshot,
    list_agy_models, parse_agy_output, pick_agy_model, snapshot_changes,
)

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / ".tmp" / "reader_review"
CALIBRATION_FILE = ROOT / "review_tool" / "reader_calibration" / "cases.yaml"
CODEX_MODEL = "gpt-6.2-sol"
CODEX_EFFORT = "medium"
ALL_READERS = ("codex", "gemini")
AGY_INLINE_LIMIT = 24000
# Windows 上 Codex 的 node_repl 與瀏覽器外掛會鎖住沙箱 setup 要改的檔案；驗收用不到，一律關掉
DISABLE_FLAGS = [
    "-c", "mcp_servers.node_repl.enabled=false",
    "-c", 'plugins."browser@openai-bundled".enabled=false',
    "-c", 'plugins."chrome@openai-bundled".enabled=false',
    "-c", 'plugins."computer-use@openai-bundled".enabled=false',
    "-c", 'plugins."unified-computer-use@openai-bundled".enabled=false',
]

CJK_RE = re.compile(r"[㐀-䶿一-鿿]")
HEADING_RE = re.compile(r"^####\s+(.+?)\s*$", re.M)
WIKILINK_RE = re.compile(r"\[\[([^\]]*)\]\]")
OPEN_PARENS, CLOSE_PARENS = "（(", "）)"


# ----------------------------------------------------------------------------
# 1. 讀者看到的文字
# ----------------------------------------------------------------------------

def strip_callouts(org: str) -> str:
    """以 `>` 開頭的行（callout 區塊）整塊刪掉。"""
    kept = [line for line in org.splitlines() if not line.lstrip().startswith(">")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def _is_english_quote(inner: str) -> bool:
    return not CJK_RE.search(inner) and any(ch.isalpha() for ch in inner)


def _matching_paren(line: str, start: int) -> int:
    """line[start] 是左括號；回傳配對的右括號位置，找不到回 -1（巢狀括號要配對）。"""
    depth = 0
    for i in range(start, len(line)):
        ch = line[i]
        if ch in OPEN_PARENS:
            depth += 1
        elif ch in CLOSE_PARENS:
            depth -= 1
            if depth == 0:
                return i
    return -1


_NAME_PREFIX_RE = re.compile(r"^\s*([^：:（）()「」]{1,40}?)\s*[：:]\s*(.*)$", re.S)


def _as_quote(translation: str) -> str:
    """中譯照網站的顯示方式放回引號裡（它仍是那一家的話）；裡面的「」改成『』。"""
    return "「" + translation.replace("「", "『").replace("」", "』") + "」"


def _convert_english_line(line: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(line):
        if line[i] != "「":
            out.append(line[i])
            i += 1
            continue
        end = line.find("」", i + 1)
        if end == -1:
            out.append(line[i:])
            break
        inner = line[i + 1:end]
        if not _is_english_quote(inner):
            out.append(line[i:end + 1])
            i = end + 1
            continue
        # 英文原句：後面緊接「（名稱：中譯）」換成「「中譯」（名稱）」、緊接「（中譯）」換成「「中譯」」，
        # 跟網站一樣把中譯當成那一家的引句顯示；後面沒有中譯就只刪英文原句
        nxt = end + 1
        if nxt < len(line) and line[nxt] in OPEN_PARENS:
            close = _matching_paren(line, nxt)
            if close != -1:
                body = line[nxt + 1:close].strip()
                match = _NAME_PREFIX_RE.match(body)
                name, translation = "", body
                if match and NAME_ANY_RE.search(match.group(1)):
                    name, translation = match.group(1).strip(), match.group(2).strip()
                if CJK_RE.search(translation) and not NAME_ANY_RE.fullmatch(translation):
                    tail = ""
                    while translation and translation[-1] in "。！？；，、.!?;,":
                        tail = translation[-1] + tail
                        translation = translation[:-1]
                    out.append(_as_quote(translation) + (f"（{name}）" if name else "") + tail)
                    i = close + 1
                    continue
        i = end + 1
    return "".join(out)


def english_to_translation(text: str) -> str:
    return "\n".join(_convert_english_line(line) for line in text.split("\n"))


def strip_wikilinks(text: str) -> str:
    def repl(match: re.Match) -> str:
        inner = match.group(1).replace("\\|", "|")
        target, sep, alias = inner.partition("|")
        return (alias if sep else target).strip()
    return WIKILINK_RE.sub(repl, text)


def reader_view(org: str) -> str:
    """模擬網站預設看到的樣子：卡片拿掉、英文原句只留中譯、wiki 連結只留顯示文字。"""
    return strip_wikilinks(english_to_translation(strip_callouts(org))).strip()


# ----------------------------------------------------------------------------
# 2. 標準答案
# ----------------------------------------------------------------------------

def headings_of(org: str) -> list[str]:
    return [m.group(1).strip() for m in HEADING_RE.finditer(org)]


def load_key(path: Path) -> list[dict]:
    import yaml
    if not path.is_file():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []


def _norm(text: str) -> str:
    return re.sub(r"[\s#*_`：:？?！!，,。.、「」『』（）()\-—]", "", text)


def key_for(headings: list[str], key: list[dict]) -> tuple[dict[str, str], list[str]]:
    """回傳 (小標→標準答案, 缺少標準答案的小標)。"""
    by_norm = {_norm(str(item.get("heading", ""))): str(item.get("answer", "")).strip()
               for item in key if item.get("heading")}
    answers, missing = {}, []
    for heading in headings:
        answer = by_norm.get(_norm(heading), "")
        if answer:
            answers[heading] = answer
        else:
            missing.append(heading)
    return answers, missing


# ----------------------------------------------------------------------------
# 3. 讀者 prompt 與回覆解析
# ----------------------------------------------------------------------------

PERSONA = (
    "你是一般讀者：教會會友，讀過聖經但不是神學專家；看不懂希伯來文，也幾乎看不懂英文；"
    "用手機在網站上讀這篇文章；"
)
INLINE_RULE = "不要執行指令、不要讀檔案，只根據下面的文字作答。"
FILE_RULE = "不要執行指令；只讀下面指定的這一個檔案，不要讀其他檔案，只根據這個檔案的文字作答。"

READER_FORMAT = (
    "全部用繁體中文，逐個單元檢查，回覆照下面三段的格式，程式會解析：\n\n"
    "第一段：文章裡每個 `####` 小標，各寫三行：第一行是小標文字；第二行以「答：」開頭，"
    "只根據你看得到的文字，用一句話回答這個小標在問的問題，答不出就寫「答：答不出」；"
    "第三行以「卡住：」開頭，列出這個單元裡讀一遍還不懂、要回頭重讀的句子（寫原句與原因）："
    "讀完整個單元還是不懂的、讀到後面才發現先前讀錯的、讀不通的中譯，都算；"
    "難懂的引文如果緊接著的白話一讀就講清楚，不算卡住（覺得太重可以寫進第二段的建議）；"
    "句子看得懂、只是想多知道為什麼或背後的道理，也不算卡住（可以寫進建議）。"
    "可以有多句，每句之間用「；」分開；這個單元沒有就寫「卡住：無」。\n"
    "小標依序是：\n{headings}\n\n"
    "第二段：跨單元的問題清單，每個問題一行，行首寫 `[阻擋]` 或 `[建議]`，後面附原句與原因。"
    "這一段放前後矛盾、跳題、重述、作者自己下的裁決或評價、會讓讀者讀錯意思的地方；"
    "其餘算建議。沒有就不寫。\n\n"
    "最後一行：`BLOCKING: <所有「卡住」的句數加上第二段 [阻擋] 的行數>`\n"
)


def reader_prompt(view: str, headings: list[str], title: str, view_file: str | None = None) -> str:
    rule = FILE_RULE if view_file else INLINE_RULE
    head = PERSONA + rule + "\n\n" + READER_FORMAT.format(
        headings="\n".join(f"- {h}" for h in headings) or "（這篇沒有 #### 小標，第一段寫「無」）")
    if view_file:
        return head + f"\n要讀的文章「{title}」在這個檔案：{view_file}\n"
    return head + f"\n===== 文章「{title}」開始 =====\n{view}\n===== 文章結束 =====\n"


_OPEN_QUOTES, _CLOSE_QUOTES = "「『“（(", "」』”）)"


def split_outside_quotes(text: str, seps: str = "；;") -> list[str]:
    """用「；」分開卡住的句子；引號或括號裡的「；」是原句的一部分，不切
    （創1 第一次驗收：「……衍生物；而因沒有任何仲介者……」被切成兩句，阻擋多算兩個）。"""
    parts, buf, depth = [], [], 0
    for ch in text:
        if ch in _OPEN_QUOTES:
            depth += 1
        elif ch in _CLOSE_QUOTES and depth:
            depth -= 1
        if ch in seps and depth == 0:
            parts.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


def parse_reader_reply(text: str, headings: list[str]) -> dict:
    """回傳 {answers: {小標: 答案}, problems: [(級別, 內容)], blocking: int, declared: int|None}。"""
    answers: dict[str, str] = {}
    stuck: dict[str, str] = {}
    current = None
    heading_norm = [(h, _norm(h)) for h in headings]
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^[-*>\s]*(?:\*\*)?答(?:\*\*)?\s*[：:]\s*(.*)$", line)
        if m and current is not None and current not in answers:
            answers[current] = m.group(1).strip().strip("*").strip()
            continue
        sm = re.match(r"^[-*>\s]*(?:\*\*)?卡住(?:\*\*)?\s*[：:]\s*(.*)$", line)
        if sm and current is not None and current not in stuck:
            stuck[current] = sm.group(1).strip().strip("*").strip()
            continue
        if line.startswith("[阻擋]") or line.startswith("[建議]"):
            continue
        n = _norm(line)
        if n:
            for h, hn in heading_norm:
                if hn and hn in n and len(n) <= len(hn) + 12:
                    current = h
                    break
    problems = [("阻擋" if ln.strip().startswith("[阻擋]") else "建議", ln.strip()[4:].strip())
                for ln in text.splitlines()
                if ln.strip().startswith("[阻擋]") or ln.strip().startswith("[建議]")]
    stuck_items = {h: split_outside_quotes(v)
                   for h, v in stuck.items() if _norm(v) not in ("無", "没有", "沒有", "")}
    stuck_count = sum(len(v) for v in stuck_items.values())
    counted = stuck_count + sum(1 for kind, _ in problems if kind == "阻擋")
    declared_all = re.findall(r"BLOCKING\s*[:：]\s*(\d+)", text)
    declared = int(declared_all[-1]) if declared_all else None
    # 兩個數字不一致時取大的，不讓讀者少報而過關
    blocking = max(counted, declared if declared is not None else 0)
    return {"answers": answers, "stuck": stuck_items, "problems": problems, "blocking": blocking, "declared": declared}


# ----------------------------------------------------------------------------
# 5. 判讀
# ----------------------------------------------------------------------------

JUDGE_PROMPT = (
    "你是判讀員。下面是一篇文章每個小標的「標準答案」（讀者讀完該記得的核心），"
    "以及一位讀者只看文章後用一句話寫的答案。逐個小標判斷讀者有沒有抓到標準答案的核心："
    "核心對了就是 MATCH，不要求字面相同，也不要求講到每個細節；"
    "標準答案列了幾個方面的，讀者答出主要的一兩個、沒有答錯，也算 MATCH。"
    "答到別的問題、說反了、標準答案說有兩種看法而讀者只答出一種、"
    "各家看法不同時把一家的看法寫成大家都這樣說或文章的定論，"
    "或讀者寫「答不出」「沒有回答」，才是 MISMATCH；"
    "只有一家回答的小標，讀者沒寫出是哪一家不算錯。"
    "不要執行指令、不要讀檔案，全部用繁體中文。\n\n"
    "輸出格式：每個小標一行，`<小標文字>｜MATCH` 或 `<小標文字>｜MISMATCH：原因`；"
    "最後一行 `MISMATCH: <數目>`。\n\n{items}\n"
)


def judge_prompt(key_answers: dict[str, str], reader_answers: dict[str, str]) -> str:
    items = []
    for i, (heading, expected) in enumerate(key_answers.items(), 1):
        got = reader_answers.get(heading) or "（沒有回答）"
        items.append(f"{i}. 小標：{heading}\n   標準答案：{expected}\n   讀者答案：{got}")
    return JUDGE_PROMPT.format(items="\n".join(items))


def parse_judge(text: str, headings: list[str]) -> dict:
    """回傳 {verdicts: {小標: 'MATCH'|'MISMATCH：原因'}, mismatch: int}；沒被判到的小標算 MISMATCH。"""
    verdicts: dict[str, str] = {}
    for line in text.splitlines():
        if "｜" not in line and "|" not in line:
            continue
        left, _, right = line.replace("|", "｜", 1).partition("｜")
        verdict = right.strip().strip("*").strip()
        if not re.match(r"^(MATCH|MISMATCH)", verdict):
            continue
        ln = _norm(re.sub(r"^\s*\d+[.、)]\s*(小標[：:])?", "", left))
        for h in headings:
            if _norm(h) == ln or (_norm(h) and _norm(h) in ln):
                verdicts.setdefault(h, verdict)
                break
    for h in headings:
        verdicts.setdefault(h, "MISMATCH：判讀沒有給這個小標結果")
    counted = sum(1 for v in verdicts.values() if v.startswith("MISMATCH"))
    declared_all = re.findall(r"MISMATCH\s*[:：]\s*(\d+)\s*$", text.strip(), re.M)
    declared = int(declared_all[-1]) if declared_all else None
    return {"verdicts": verdicts, "mismatch": max(counted, declared or 0), "declared": declared}


# ----------------------------------------------------------------------------
# 6. 驗收結果
# ----------------------------------------------------------------------------

def compute_pass(readers: dict, judge: dict, missing: list[str], expected_readers=ALL_READERS) -> bool:
    """readers: {名稱: {blocked, blocking}}；judge: {名稱: {mismatch}}。

    每位應有的讀者都要有結果；任何一位 blocked 不算 pass。
    """
    for name in expected_readers:
        info = readers.get(name)
        if not info or info.get("blocked") or info.get("blocking", 1) != 0:
            return False
        j = judge.get(name)
        if j is None or j.get("mismatch", 1) != 0:
            return False
    return not missing


# ----------------------------------------------------------------------------
# 呼叫模型（測試時替換這幾個函式）
# ----------------------------------------------------------------------------

def call_codex(prompt: str, out_file: Path, log_file: Path) -> tuple[bool, str, str]:
    """回傳 (成功, 回覆文字, 模型描述)。"""
    cmd = [find_codex(), "exec", "--sandbox", "read-only", "--skip-git-repo-check", "-C", str(ROOT),
           "-c", f'model="{CODEX_MODEL}"', "-c", f'model_reasoning_effort="{CODEX_EFFORT}"',
           *DISABLE_FLAGS, "-o", str(out_file), "-"]
    out_file.unlink(missing_ok=True)
    code = _run_process(cmd, prompt, ROOT, log_file)
    text = out_file.read_text(encoding="utf-8", errors="replace") if out_file.is_file() else ""
    return code == 0 and bool(text.strip()), text, f"{CODEX_MODEL}／{CODEX_EFFORT}"


def call_gemini(prompt: str, out_file: Path, log_file: Path) -> tuple[bool, str, str]:
    if not shutil.which("agy"):
        return False, "找不到 agy 指令（Antigravity CLI 未安裝或不在 PATH）", "agy"
    try:
        model = pick_agy_model(list_agy_models())
    except ReviewCallError as exc:
        return False, f"agy 不可用：{exc}", "agy"
    code = _run_process(agy_command(prompt, model, None), None, ROOT, log_file)
    raw = log_file.read_text(encoding="utf-8", errors="replace") if log_file.is_file() else ""
    text, _conv = parse_agy_output(raw)
    text = text if text.strip() else raw
    if code != 0 and QUOTA_RE.search(raw):
        return False, "agy 額度用完（quota／429）", model
    ok = code == 0 and bool(text.strip())
    if ok:
        out_file.write_text(text, encoding="utf-8")
    return ok, text, model


CALLERS = {"codex": call_codex, "gemini": call_gemini}


def _rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def run_reader(name: str, prompt: str, stem: str, tag: str = "") -> dict:
    out_file = OUT_DIR / f"{stem}{tag}_{name}.md"
    log_file = OUT_DIR / f"{stem}{tag}_{name}.log"
    ok, text, model = CALLERS[name](prompt, out_file, log_file)
    if not out_file.exists() and text:
        out_file.write_text(text, encoding="utf-8")
    return {"name": name, "ok": ok, "text": text, "model": model, "reply_file": _rel(out_file)}


# ----------------------------------------------------------------------------
# 載入
# ----------------------------------------------------------------------------

def load_organization(book: str, chapter: int, file: str | None) -> str:
    if file:
        text = Path(file).read_text(encoding="utf-8")
        org = organization_of(text)
        return (org if org is not None else strip_frontmatter(text)).strip()
    path = book_directory(ROOT, book) / f"第{chapter}章.md"
    org = organization_of(strip_frontmatter(path.read_text(encoding="utf-8")))
    if org is None:
        raise SystemExit(f"{path} 沒有「## 本章整理」")
    return org


GUARD_ALWAYS = ("util/", "review_tool/")


def _guard(before: dict | None, chapter_paths: tuple[str, ...] = ()) -> bool:
    """讀者／判讀執行期間 repo 有沒有被改動。回傳 True＝本章或驗收工具被改動，結果不可信、不算 pass。

    chapter_paths 給了的話（正式驗收），只有本章主檔、本章 .tmp 與 util/、review_tool/ 的變動才算數；
    其他檔案的變動多半是同時進行的別章工作（2026-12-07 創1 驗收時創2 正在改寫），只提醒。
    沒給（校準）就照舊：任何變動都警告。
    """
    if before is None:
        return False
    try:
        changed = [p for p in snapshot_changes(before, git_snapshot(ROOT))
                   if ".tmp/reader_review/" not in p.replace("\\", "/")]
    except ReviewCallError:
        return False
    if chapter_paths:
        relevant = [p for p in changed
                    if p.replace("\\", "/").startswith(GUARD_ALWAYS + tuple(chapter_paths))]
    else:
        relevant = changed
    others = [p for p in changed if p not in relevant]
    if relevant:
        print("!" * 60)
        print("警告：讀者執行期間本章或驗收工具被改動（讀者應為唯讀），驗收結果不可信、不算 pass，請檢查 git status：")
        for p in relevant:
            print("   " + p)
        print("!" * 60)
    if others:
        print("提醒：驗收期間其他檔案有變動（多半是同時進行的別的工作，與本章無關）：" + "、".join(others))
    return bool(relevant)


def _snapshot() -> dict | None:
    try:
        return git_snapshot(ROOT)
    except ReviewCallError:
        return None


def _make_reader_prompt(view: str, headings: list[str], title: str, stem: str, reader: str) -> str:
    prompt = reader_prompt(view, headings, title)
    if reader == "gemini" and len(prompt) > AGY_INLINE_LIMIT:
        view_path = OUT_DIR / f"{stem}_view.md"
        view_path.write_text(view + "\n", encoding="utf-8")
        return reader_prompt(view, headings, title, view_file=_rel(view_path))
    return prompt


# ----------------------------------------------------------------------------
# 驗收一章
# ----------------------------------------------------------------------------

def _pid_alive(pid: int) -> bool:
    import os
    try:
        os.kill(pid, 0)
    except (OSError, SystemError):
        return False
    return True


class ChapterLock:
    """同一章同時只能跑一個驗收（2026-12-07 創1 兩個驗收同時跑，互相鎖住讀者回覆檔，結果作廢）。"""

    def __init__(self, stem: str):
        self.path = OUT_DIR / f"{stem}.lock"

    def __enter__(self):
        import os
        if self.path.exists():
            try:
                pid = int(self.path.read_text(encoding="utf-8").strip() or 0)
            except ValueError:
                pid = 0
            if pid and _pid_alive(pid):
                raise SystemExit(f"這一章已有驗收在跑（pid {pid}），等它結束再跑：{_rel(self.path)}")
        self.path.write_text(str(os.getpid()), encoding="utf-8")
        return self

    def __exit__(self, *exc):
        self.path.unlink(missing_ok=True)
        return False


def qualify(book: str, chapter: int, args) -> int:
    stem = f"{book}{chapter}"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if getattr(args, "dry_run", False):
        return _qualify(book, chapter, args, stem)
    with ChapterLock(stem):
        return _qualify(book, chapter, args, stem)


def _qualify(book: str, chapter: int, args, stem: str) -> int:
    org = load_organization(book, chapter, args.file)
    view = reader_view(org)
    headings = headings_of(org)
    view_path = OUT_DIR / f"{stem}_view.md"
    view_path.write_text(view + "\n", encoding="utf-8")
    readers = [r.strip() for r in args.readers.split(",") if r.strip()]
    unknown = [r for r in readers if r not in CALLERS]
    if unknown:
        raise SystemExit(f"不認得的讀者：{unknown}（可用：{', '.join(CALLERS)}）")

    chapter_tmp = book_directory(ROOT, book) / ".tmp" / f"第{chapter}章"
    key_path = chapter_tmp / "reader_answers.yaml"
    key_answers, missing = ({}, [])
    if not args.no_key:
        key_answers, missing = key_for(headings, load_key(key_path))
        if missing:
            print(f"缺標準答案的小標（{_rel(key_path)}）：")
            for h in missing:
                print(f"   - {h}")

    prompts = {r: _make_reader_prompt(view, headings, f"{book}第{chapter}章 本章整理", stem, r) for r in readers}
    for r, p in prompts.items():
        (OUT_DIR / f"{stem}_{r}.prompt.md").write_text(p, encoding="utf-8")
    print(f"讀者看到的文字：{_rel(view_path)}（{len(view)} 字；{len(headings)} 個小標）")
    if args.dry_run:
        for r, p in prompts.items():
            print(f"prompt：{_rel(OUT_DIR / f'{stem}_{r}.prompt.md')}（{len(p)} 字，未呼叫模型）")
        return 0

    chapter_dir = book_directory(ROOT, book).relative_to(ROOT).as_posix()
    guard_paths = (f"{chapter_dir}/第{chapter}章.md", f"{chapter_dir}/.tmp/第{chapter}章/")
    before = _snapshot()
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(readers) or 1) as pool:
        futures = {r: pool.submit(run_reader, r, prompts[r], stem) for r in readers}
        results = {r: f.result() for r, f in futures.items()}
    tainted = _guard(before, guard_paths)

    reader_info, parsed, judge_info = {}, {}, {}
    for r, res in results.items():
        if not res["ok"]:
            reader_info[r] = {"blocked": True, "blocking": None, "reply_file": res["reply_file"],
                              "model": res["model"], "reason": res["text"].strip()[:200]}
            print(f"[{r}] 無法完成（blocked）：{res['text'].strip()[:200] or '沒有回覆'}")
            continue
        parsed[r] = parse_reader_reply(res["text"], headings)
        reader_info[r] = {"blocked": False, "blocking": parsed[r]["blocking"],
                          "reply_file": res["reply_file"], "model": res["model"],
                          "items": blocking_items(parsed[r])}

    if not args.no_key and key_answers:
        judge_jobs = {r: judge_prompt(key_answers, parsed[r]["answers"]) for r in parsed}
        before = _snapshot()
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(judge_jobs) or 1) as pool:
            futures = {r: pool.submit(run_reader, "codex", p, stem, f"_judge_{r}") for r, p in judge_jobs.items()}
            judged = {r: f.result() for r, f in futures.items()}
        tainted = _guard(before, guard_paths) or tainted
        for r, res in judged.items():
            if not res["ok"]:
                judge_info[r] = {"mismatch": None, "missing_headings": missing, "blocked": True}
                continue
            pj = parse_judge(res["text"], list(key_answers))
            judge_info[r] = {"mismatch": pj["mismatch"], "missing_headings": missing,
                             "reply_file": res["reply_file"],
                             "mismatched": {h: v for h, v in pj["verdicts"].items() if v.startswith("MISMATCH")}}

    print("\n== 驗收摘要 ==")
    for r in readers:
        info = reader_info[r]
        if info["blocked"]:
            print(f"[{r}] blocked")
            continue
        print(f"[{r}] BLOCKING {info['blocking']}（{info['model']}）回覆：{info['reply_file']}")
        for kind, text in parsed[r]["problems"]:
            if kind == "阻擋":
                print(f"     阻擋：{text[:150]}")
        for h, items in parsed[r]["stuck"].items():
            for item in items:
                print(f"     卡住（{h}）：{item[:150]}")
        if r in judge_info and judge_info[r].get("mismatch") is not None:
            print(f"     判讀 MISMATCH {judge_info[r]['mismatch']}")
            for h, v in judge_info[r].get("mismatched", {}).items():
                print(f"       - {h}：{v}")

    if args.no_key:
        blocking_ok = all(not i["blocked"] and i["blocking"] == 0 for i in reader_info.values())
        print("\n--no-key：只看阻擋，不寫 qualification.json。阻擋 " + ("全是 0" if blocking_ok else "有未清的項目"))
        return 0 if blocking_ok else 1

    normalized_judge = {r: ({"mismatch": j["mismatch"]} if j.get("mismatch") is not None else None)
                        for r, j in judge_info.items()}
    normalized_judge = {r: v for r, v in normalized_judge.items() if v is not None}
    passed = compute_pass(reader_info, normalized_judge, missing, expected_readers=ALL_READERS) and not tainted
    if tainted:
        print("驗收期間本章或驗收工具被改動，不算 pass；改完再重驗。")
    if missing:
        print(f"缺 {len(missing)} 個標準答案，驗收失敗。")
    if set(readers) != set(ALL_READERS):
        print("只跑了部分讀者，不算 pass。")
    result = {
        "org_sha256": organization_hash(org),
        "checked_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "readers": reader_info,
        "judge": judge_info,
        "tainted": tainted,
        "pass": passed,
    }
    chapter_tmp.mkdir(parents=True, exist_ok=True)
    qual_path = chapter_tmp / "qualification.json"
    qual_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{'PASS' if passed else 'FAIL'}：{_rel(qual_path)}")
    if passed:
        print("提醒：驗收通過後要重新渲染（run_chapter_manual.py rerender），主檔才會拿掉 draft。")
    return 0 if passed else 1


# ----------------------------------------------------------------------------
# 7. 校準
# ----------------------------------------------------------------------------

def calibration_view(org: str) -> str:
    """校準給讀者看的文字：英文照原樣、卡片拿掉、wiki 連結只留顯示文字（模擬當時讀者看到的頁面）。"""
    return strip_wikilinks(strip_callouts(org)).strip()


def load_cases(path: Path = CALIBRATION_FILE) -> list[dict]:
    import yaml
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    return data["cases"] if isinstance(data, dict) else data


def case_text(case: dict) -> str:
    import subprocess
    result = subprocess.run(["git", "-C", str(ROOT), "show", f"{case['git_ref']}:{case['path']}"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise SystemExit(f"git show 失敗（{case['name']}）：{result.stderr.strip()[:200]}")
    return result.stdout


def score_expect(expect: list[str], reply: str) -> list[tuple[str, bool]]:
    return [(pattern, bool(re.search(pattern, reply))) for pattern in expect]


def calibrate(args) -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    readers = [r.strip() for r in args.readers.split(",") if r.strip()]
    total = hit = 0
    for case in load_cases():
        org = organization_of(case_text(case))
        if org is None:
            print(f"[{case['name']}] 取不到本章整理，略過")
            continue
        headings = headings_of(org)
        view = calibration_view(org)
        stem = f"calibrate_{case['name']}"
        prompts = {r: _make_reader_prompt(view, headings, case["name"], stem, r) for r in readers}
        for r, p in prompts.items():
            (OUT_DIR / f"{stem}_{r}.prompt.md").write_text(p, encoding="utf-8")
        if args.dry_run:
            print(f"[{case['name']}] prompt 已寫入（{len(headings)} 個小標，未呼叫模型）")
            continue
        before = _snapshot()
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(readers) or 1) as pool:
            futures = {r: pool.submit(run_reader, r, prompts[r], stem) for r in readers}
            results = {r: f.result() for r, f in futures.items()}
        _guard(before)
        combined = ""
        for r, res in results.items():
            print(f"\n[{case['name']}｜{r}] 模型：{res['model']}；回覆：{res['reply_file']}"
                  + ("" if res["ok"] else "（失敗）"))
            if not res["ok"]:
                print("   " + res["text"].strip()[:200])
                continue
            combined += "\n" + res["text"]
            hits = [pattern for pattern, ok in score_expect(case["expect"], res["text"]) if ok]
            for pattern, ok in score_expect(case["expect"], res["text"]):
                print(f"   {'命中' if ok else '漏掉'}  {pattern}")
            print(f"   {r} 單獨：{len(hits)}/{len(case['expect'])}")
        scored = score_expect(case["expect"], combined)
        total += len(scored)
        hit += sum(ok for _, ok in scored)
        print(f"\n[{case['name']}] 兩位合併：" + "、".join(f"{'命中' if ok else '漏掉'}{pat}" for pat, ok in scored))
    if total:
        print(f"\n合併命中率：{hit}/{total}（{hit / total:.0%}）")
    return 0


def blocking_items(parsed: dict) -> list[str]:
    """一位讀者的所有阻擋項目（跨單元的 [阻擋] 與每句卡住），給 Opus 逐項裁定。"""
    items = [f"阻擋：{t}" for kind, t in parsed["problems"] if kind == "阻擋"]
    items += [f"卡住（{h}）：{x}" for h, xs in parsed["stuck"].items() for x in xs]
    return items


def adjudicate(book: str, chapter: int, adj_file: str, file: str | None = None) -> int:
    """合格標準（使用者 2026-12-07）：理解測驗兩位都 0 錯，讀者標的每一項由 Opus 回原文裁定。

    adj_file（yaml）：[{reader: codex, index: 1, verdict: 不擋, reason: ...}, ...]，index 從 1 起，
    對應 qualification.json 裡該讀者 items 的順序。每一項都要裁定；有任何一項是「真問題」就不合格
    （改文章後重驗）。裁定綁定同一份本章整理的雜湊。
    """
    import yaml
    org = load_organization(book, chapter, file)
    qual_path = book_directory(ROOT, book) / ".tmp" / f"第{chapter}章" / "qualification.json"
    data = json.loads(qual_path.read_text(encoding="utf-8"))
    if data.get("org_sha256") != organization_hash(org):
        raise SystemExit("qualification.json 不是這一版本章整理的驗收結果，先重驗")
    if data.get("tainted"):
        raise SystemExit("這次驗收期間本章或驗收工具被改動，結果不可信，先重驗")
    verdicts = yaml.safe_load(Path(adj_file).read_text(encoding="utf-8")) or []
    by_key = {(str(v.get("reader")), int(v.get("index"))): v for v in verdicts}
    problems, record = [], []
    for name in ALL_READERS:
        info = data.get("readers", {}).get(name) or {}
        if info.get("blocked") or "items" not in info:
            problems.append(f"{name}：沒有可裁定的驗收結果")
            continue
        if (data.get("judge", {}).get(name) or {}).get("mismatch") != 0:
            problems.append(f"{name}：理解測驗有答錯（必須 0）")
        for i, item in enumerate(info["items"], 1):
            v = by_key.get((name, i))
            if not v or not str(v.get("reason", "")).strip():
                problems.append(f"{name} 第 {i} 項沒有裁定或沒寫理由：{item[:60]}")
                continue
            verdict = str(v.get("verdict", "")).strip()
            if verdict not in ("不擋", "真問題"):
                problems.append(f"{name} 第 {i} 項的 verdict 只能是「不擋」或「真問題」")
                continue
            if verdict == "真問題":
                problems.append(f"{name} 第 {i} 項是真問題，改文章後重驗：{item[:60]}")
            record.append({"reader": name, "item": item, "verdict": verdict, "reason": str(v["reason"]).strip()})
    data["adjudication"] = {"by": "opus", "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                            "items": record}
    data["pass"] = not problems
    qual_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    for line in problems:
        print("  - " + line)
    print(f"\n{'PASS' if data['pass'] else 'FAIL'}（Opus 裁定）：{_rel(qual_path)}")
    return 0 if data["pass"] else 1


def main(argv: list[str] | None = None) -> int:
    console.utf8_stdio()
    parser = argparse.ArgumentParser(description="出廠驗收：兩位模擬讀者盲讀本章整理")
    parser.add_argument("book", nargs="?")
    parser.add_argument("chapter", nargs="?", type=int)
    parser.add_argument("--file", help="驗收這個檔（渲染前的稿）而不是章節主檔")
    parser.add_argument("--readers", default=None, help="逗號分隔：codex,gemini（預設兩位都跑；校準也預設兩位都跑）")
    parser.add_argument("--no-key", action="store_true", help="跳過理解測驗，只看阻擋（不寫 qualification.json）")
    parser.add_argument("--dry-run", action="store_true", help="只產生讀者看到的文字與 prompt，不呼叫模型")
    parser.add_argument("--calibrate", action="store_true", help="跑 review_tool/reader_calibration 的校準考題")
    parser.add_argument("--adjudicate", metavar="YAML", help="Opus 對上一次驗收的每個阻擋項目的裁定檔，寫進 qualification.json")
    args = parser.parse_args(argv)
    if args.calibrate:
        args.readers = args.readers or ",".join(ALL_READERS)
        return calibrate(args)
    if not args.book or args.chapter is None:
        parser.error("需要 書名 與 章號（或用 --calibrate）")
    if args.adjudicate:
        return adjudicate(canonical_book_name(args.book), args.chapter, args.adjudicate, args.file)
    args.readers = args.readers or ",".join(ALL_READERS)
    return qualify(canonical_book_name(args.book), args.chapter, args)


if __name__ == "__main__":
    sys.exit(main())
