"""本章整理的分層寫法檢查（2026-11-22 定案；網站的分層閱讀介面靠這些標記運作）。

寫法（完整說明見 AGENTS.md〈寫作要求〉與 scheme.md〈本章整理的分層標記〉）：
- 來源寫名稱、不寫代號：黃迦勒、拾穗、KingComments、BibleHub；名單在 _config/source_names.yaml。
- 經文原句：「」後面緊接經節括號——「起初，神創造天地」（1節）、「……」（詩33:9）。
- 分層卡片：> [!original]- 原文／> [!background]- 背景／> [!application]- 應用，預設收起。
- 希伯來／希臘字母與 Strong 編號只放在 [!original] 卡片裡。
- 不替各家加評價（「說得最尖」「補了一刀」「很誠實的保留」……）。

項目（新章 error、已渲染過的舊章 warning——舊章逐章改寫時要清到 0；SCRQ 尤其要清，網站會把它當經文上色）：
  CODE     正文出現 CT／GT／KC／BH 代號
  ORIG     [!original] 卡片以外有希伯來／希臘字母或 Strong 編號
  CALLOUT  分層卡片以外的 callout 類型（note、important、example……）
  EVAL     替來源加評價的字眼
  SCRQ     「」後面緊接經節括號，但「」裡的字在那幾節經文找不到
  SRCNAME  《書名》看起來是註釋書，卻沒登記在 source_names.yaml（只提醒）

用法：
  python util/check_layers.py 創世記 1          # 讀章節主檔的本章整理
  python util/check_layers.py --file path.md 創世記 1   # 讀改寫中的 organization 檔
  python util/check_layers.py 創世記             # 整卷統計
  加 --strict：有 error 級項目時回傳 1
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    from . import source_names
    from .book_paths import book_directory
except ImportError:
    import source_names
    from book_paths import book_directory

ROOT = Path(__file__).resolve().parent.parent
LAYER_TYPES = ("original", "background", "application")

ORIG_SCRIPT_RE = re.compile(r"[֐-׿Ͱ-Ͽἀ-῿]")
STRONG_RE = re.compile(r"(?<![A-Za-z0-9])[HG]\d{3,4}[A-Za-z]?(?![A-Za-z0-9])")
CALLOUT_HEAD_RE = re.compile(r"^>\s*\[!([\w-]+)\][+-]?\s*(.*)$")
FENCE_RE = re.compile(r"^```")
# 替來源加評價的字眼（讀者回饋 2026-11-20：「客觀的比較，不要詮釋」）。只收全庫實測過、
# 幾乎只用在評價註釋的寫法；「說得更直接」之類也算——那是整理者對註釋的評語，不是註釋的內容。
EVAL_RE = re.compile(
    r"說得(?:最|更|很|極)?(?:尖|狠|好|妙|直接|透|精彩|清楚|好記|實際)"
    r"|補(?:了)?一刀|補一筆|補一句關鍵|一針見血|一語道破|點破了?|問得(?:更)?狠"
    r"|很誠實|很有分量|很有意思|很務實|數得很細|轉得很|最好記|最精彩|列得最全|最具體的推測"
)
# 經節括號：同章（1節、第3-5節、11-12節）或他卷簡稱（詩33:9、林後6:14）；可以是 [[連結|顯示文字]]
_REF = r"(?:第?\d+(?:[-–]\d+)?(?:[、,]\d+(?:[-–]\d+)?)*節|[一-鿿]{1,2}\d+:\d+(?:[-–]\d+)?(?:[、,]\d+)*)"
SCRQ_RE = re.compile(
    r"「((?:[^「」]|「[^」]*」)+)」（(?:\[\[[^\]|]+\|)?(" + _REF + r")(?:\]\])?(?:[；;][^）]*)?）"
)
COMMENTARY_HINT_RE = re.compile(r"註|注|研讀|精讀|串珠|啟導|丁道爾|雷氏|背景|解讀|研經|查經|手冊|總解|叢書|彙編|問答")
WIKI_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
ERROR_RULES = ("CODE", "ORIG", "CALLOUT", "EVAL", "SCRQ")


@dataclass
class Finding:
    rule: str
    text: str


@dataclass
class Report:
    findings: list = field(default_factory=list)

    def add(self, rule, text):
        self.findings.append(Finding(rule, text.strip()[:80]))

    def count(self, rule):
        return sum(1 for f in self.findings if f.rule == rule)


def organization_of(markdown: str) -> str:
    """章節主檔 → 本章整理正文（不含參考資料）。傳入的若已是 organization 本身，原樣回傳。"""
    start = markdown.find("## 本章整理")
    body = markdown[start + len("## 本章整理"):] if start >= 0 else markdown
    end = body.find("**參考資料**")
    return body[:end] if end >= 0 else body


def _blocks(org: str):
    """→ [(kind, callout_type, text)]；kind 是 prose／callout／fence。"""
    out, lines, i = [], org.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if FENCE_RE.match(line.strip()):
            j = i + 1
            while j < len(lines) and not FENCE_RE.match(lines[j].strip()):
                j += 1
            out.append(("fence", None, "\n".join(lines[i:j + 1])))
            i = j + 1
            continue
        head = CALLOUT_HEAD_RE.match(line)
        if head:
            j = i + 1
            while j < len(lines) and lines[j].startswith(">"):
                j += 1
            body = "\n".join(re.sub(r"^>\s?", "", l) for l in lines[i:j])
            out.append(("callout", head.group(1).lower(), body))
            i = j
            continue
        out.append(("prose", None, line))
        i += 1
    return out


def _plain(text: str) -> str:
    """去掉 wiki 連結語法（保留顯示文字）與空白，供經文比對。"""
    text = WIKI_RE.sub(lambda m: m.group(2) or m.group(1), text)
    return re.sub(r"\s+", "", text)


def _scripture_lines(root: Path, book: str, chapter: int):
    path = root / "raw_scripture" / book / f"第{chapter}章.txt"
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8").splitlines()


def _verses(ref: str, book: str, chapter: int, root: Path) -> str | None:
    """經節括號 → 那幾節的經文（去空白）；查不到書卷或章檔回 None（不判）。"""
    ref = ref.lstrip("第")
    m = re.match(r"^([一-鿿]{1,2})(\d+):(.+)$", ref)
    if m:
        try:
            from verify_links import expand_book_abbrev
        except ImportError:
            from .verify_links import expand_book_abbrev
        book, chapter, spec = expand_book_abbrev(m.group(1)), int(m.group(2)), m.group(3)
    else:
        spec = ref.rstrip("節")
    lines = _scripture_lines(root, book, chapter)
    if lines is None:
        return None
    picked = []
    for part in re.split(r"[、,]", spec):
        nums = [int(n) for n in re.findall(r"\d+", part)]
        if not nums:
            continue
        lo, hi = nums[0], nums[-1]
        picked.extend(lines[lo - 1:hi] if lo >= 1 else [])
    return _plain("".join(picked)) if picked else ""


PUNCT_RE = re.compile(r"[\s。，、；：！？「」『』（）()—─—\-·．.,;:!?\"'“”‘’]")


# 和合本不同版次的異體字：註釋引的是舊版（罷、甚麼、裏），raw_scripture 是新版（吧、什麼、裡）
_CUV_VARIANTS = str.maketrans({"罷": "吧", "甚": "什", "裏": "裡", "麽": "麼", "祇": "只", "着": "著", "纔": "才"})


def _quote_in(quote: str, scripture: str) -> bool:
    """引句（可用……切段）每一段都在經文裡找得到。標點與和合本版次異體字不算。"""
    body = PUNCT_RE.sub("", scripture).translate(_CUV_VARIANTS)
    frags = [PUNCT_RE.sub("", f).translate(_CUV_VARIANTS) for f in re.split(r"[…⋯]+|\.\.\.", _plain(quote))]
    frags = [f for f in frags if f]
    return bool(frags) and all(f in body for f in frags)


def audit(org: str, book: str, chapter: int, root: Path = ROOT) -> Report:
    report = Report()
    for kind, ctype, text in _blocks(org):
        if kind == "fence":
            continue  # mermaid／程式碼不檢查：節點文字是圖表標籤，網站也不處理
        if kind == "callout" and ctype not in LAYER_TYPES:
            head = CALLOUT_HEAD_RE.match("> " + (text.splitlines()[0] if text else ""))
            report.add("CALLOUT", f"[!{ctype}] {head.group(2) if head else ''}")
        for m in source_names.CODE_RE.finditer(text):
            report.add("CODE", text[max(0, m.start() - 15):m.end() + 25])
        if not (kind == "callout" and ctype == "original"):
            hit = ORIG_SCRIPT_RE.search(text) or STRONG_RE.search(text)
            if hit:
                report.add("ORIG", text[max(0, hit.start() - 20):hit.end() + 20])
        for m in EVAL_RE.finditer(text):
            report.add("EVAL", text[max(0, m.start() - 15):m.end() + 15])
        for m in SCRQ_RE.finditer(text):
            verses = _verses(m.group(2), book, chapter, root)
            if verses is not None and not _quote_in(m.group(1), verses):
                report.add("SCRQ", f"「{m.group(1)[:30]}」（{m.group(2)}）")
        spans = source_names.find_names(text)
        for m in re.finditer(r"《[^》\n]{1,30}》", text):
            title = m.group(0)
            covered = any(s <= m.start() and m.end() <= e for s, e, _ in spans)
            if COMMENTARY_HINT_RE.search(title) and not covered:
                report.add("SRCNAME", title)
    return report


def errors_of(report: Report) -> list[Finding]:
    return [f for f in report.findings if f.rule in ERROR_RULES]


def issues_for_check(org: str, book: str, chapter: int, new_chapter: bool, root: Path = ROOT):
    """給 run_chapter_manual.py check 用 → (errors, warnings) 字串清單。

    新章：ERROR_RULES 全擋；已渲染過的舊章做勘誤時只提醒——舊章要逐章改寫成分層寫法
    （2026-11-22 全庫實測：CODE 8,684、ORIG 1,608、CALLOUT 411、SCRQ 44、EVAL 43），
    不能讓一次無關的勘誤被整章的改寫工作量擋住。
    """
    report = audit(org, book, chapter, root)
    errors, warns = [], []
    for f in report.findings:
        msg = f"分層寫法 {f.rule}：{f.text}"
        if new_chapter and f.rule in ERROR_RULES:
            errors.append(msg)
        else:
            warns.append(msg)
    return errors, warns


def _chapter_files(book: str, chapter: int | None, root: Path):
    folder = book_directory(root, book)
    if chapter is not None:
        return [folder / f"第{chapter}章.md"]
    return sorted(folder.glob("第*章.md"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="本章整理的分層寫法檢查")
    parser.add_argument("book")
    parser.add_argument("chapter", nargs="?", type=int)
    parser.add_argument("--file", help="改寫中的 organization 檔（不含 ## 本章整理 標題也可以）")
    parser.add_argument("--strict", action="store_true", help="有 error 級項目時回傳 1")
    args = parser.parse_args(argv)

    if args.file:
        if args.chapter is None:
            parser.error("--file 需要同時給章號")
        reports = [(Path(args.file), audit(organization_of(Path(args.file).read_text(encoding="utf-8")),
                                           args.book, args.chapter))]
    else:
        reports = []
        for path in _chapter_files(args.book, args.chapter, ROOT):
            if path.exists():
                n = int(re.sub(r"\D", "", path.stem))
                reports.append((path, audit(organization_of(path.read_text(encoding="utf-8")), args.book, n)))

    rules = ERROR_RULES + ("SRCNAME",)
    total_err = 0
    for path, report in reports:
        counts = "｜".join(f"{r} {report.count(r)}" for r in rules)
        print(f"{path.parent.name}/{path.name}：{counts}")
        if len(reports) == 1:
            for f in report.findings:
                print(f"  [{f.rule}] {f.text}")
        total_err += len(errors_of(report))
    if len(reports) > 1:
        print(f"合計 {len(reports)} 章，error 級 {total_err} 處")
    return 1 if (args.strict and total_err) else 0


if __name__ == "__main__":
    raise SystemExit(main())
