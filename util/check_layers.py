"""本章整理的呈現檢查（2026-11-23）：只查程式處理不了的內容問題。

網站的分層呈現（代號換名稱、經文引句補節數、原文收成按鈕）由程式處理，見
util/present_organization.py 與 scheme.md §4.1；寫作者不必為網站多守規則。這裡只查三件事：

  SCRQ     「」後面緊接經節括號，但「」裡的字在那幾節經文找不到——網站會把它當經文上色，
           所以節數標錯是真錯（新章擋下）。註釋的話要附經節佐證時寫（見…）。
  EVAL     替來源下評語（「說得最尖」「補了一刀」「很誠實的保留」……）；讀者回饋 2026-11-20：
           「客觀的比較，不要詮釋」。只提醒。
  SRCNAME  《書名》看起來是註釋書，卻沒登記在 _config/source_names.yaml——網站的說明卡會缺這一本。只提醒。

用法：
  python util/check_layers.py 創世記 1          # 讀章節主檔的本章整理
  python util/check_layers.py --file path.md 創世記 1
  python util/check_layers.py 創世記             # 整卷統計
  加 --strict：有 SCRQ 時回傳 1
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    from . import present_organization, source_names
    from .book_paths import book_directory
except ImportError:
    import present_organization
    import source_names
    from book_paths import book_directory

ROOT = Path(__file__).resolve().parent.parent

# 替來源下評語的字眼。只收全庫實測過、幾乎只用在評價註釋的寫法。
EVAL_RE = re.compile(
    r"說得(?:最|更|很|極)?(?:尖|狠|好|妙|直接|透|精彩|清楚|好記|實際)"
    r"|補(?:了)?一刀|補一筆|補一句關鍵|一針見血|一語道破|點破了?|問得(?:更)?狠"
    r"|很誠實|很有分量|很有意思|很務實|數得很細|轉得很|最好記|最精彩|列得最全|最具體的推測"
    # 使用者 2026-11-23：替來源的話定性（說得更直白、進一步：、提醒這件事的分量）也是評語，寫「X 說」就好
    r"|說得(?:更|最|很|極)[一-鿿]{1,2}|講得(?:更|最|很)|說得直白|直白"
    r"|進一步[：:]|提醒[^。，\n]{0,10}分量|另給(?:了)?一個"
    r"|給了(?:一個)?[^。，「」\n]{0,8}(?:評價|譯法|答案|保留|比喻)"
    r"|打了(?:一)?個[^。，\n]{0,4}比方|很(?:實際|樸素|生動)的|就有了意思|有意思的是"
)
# 經節括號：同章（1節、第3-5節、11-12節）或他卷簡稱（詩33:9、林後6:14）；可以是 [[連結|顯示文字]]
_REF = r"(?:第?\d+(?:[-–]\d+)?(?:[、,]\d+(?:[-–]\d+)?)*節|[一-鿿]{1,2}\d+:\d+(?:[-–]\d+)?(?:[、,]\d+)*)"
SCRQ_RE = re.compile(
    r"「((?:[^「」]|「[^」]*」)+)」（(?:\[\[[^\]|]+\|)?(" + _REF + r")(?:\]\])?(?:[；;][^）]*)?）"
)
COMMENTARY_HINT_RE = re.compile(r"註|注|研讀|精讀|串珠|啟導|丁道爾|雷氏|背景|解讀|研經|查經|手冊|總解|叢書|彙編|問答")
RULES = ("SCRQ", "EVAL", "SRCNAME")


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


def _verses(ref: str, book: str, chapter: int, root: Path) -> str | None:
    """經節括號 → 那幾節經文（正規化後）；查不到書卷或章檔回 None（不判）。"""
    ref = ref.lstrip("第")
    m = re.match(r"^([一-鿿]{1,2})(\d+):(.+)$", ref)
    if m:
        try:
            from verify_links import expand_book_abbrev
        except ImportError:
            from .verify_links import expand_book_abbrev
        abbr = m.group(1)
        full = {"拉": "以斯拉記", "斯": "以斯帖記"}.get(abbr) or expand_book_abbrev(abbr)
        book, chapter, spec = full, int(m.group(2)), m.group(3)
    else:
        spec = ref.rstrip("節")
    path = root / "raw_scripture" / book / f"第{chapter}章.txt"
    if not path.exists():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    picked = []
    for part in re.split(r"[、,]", spec):
        nums = [int(n) for n in re.findall(r"\d+", part)]
        if nums and nums[0] >= 1:
            picked.extend(lines[nums[0] - 1:nums[-1]])
    return present_organization.normalize("".join(picked)) if picked else ""


def _quote_in(quote: str, scripture: str) -> bool:
    frags = [present_organization.normalize(f) for f in re.split(r"[…⋯]+|\.\.\.", quote)]
    frags = [f for f in frags if f]
    return bool(frags) and all(f in scripture for f in frags)


def audit(org: str, book: str, chapter: int, root: Path = ROOT) -> Report:
    report = Report()
    in_fence = False
    lines = []
    for line in org.split("\n"):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            lines.append(line)
    text = "\n".join(lines)
    for m in SCRQ_RE.finditer(text):
        verses = _verses(m.group(2), book, chapter, root)
        if verses is not None and not _quote_in(m.group(1), verses):
            report.add("SCRQ", f"「{m.group(1)[:30]}」（{m.group(2)}）")
    # 評語只看作者自己的話：「」原句裡的字不算
    outside = re.sub(r"「[^」\n]*」", lambda q: "「" + "　" * (len(q.group(0)) - 2) + "」", text)
    for m in EVAL_RE.finditer(outside):
        report.add("EVAL", text[max(0, m.start() - 15):m.end() + 15].replace("\n", " "))
    spans = source_names.find_names(text)
    for m in re.finditer(r"《[^》\n]{1,30}》", text):
        covered = any(s <= m.start() and m.end() <= e for s, e, _ in spans)
        if COMMENTARY_HINT_RE.search(m.group(0)) and not covered:
            report.add("SRCNAME", m.group(0))
    return report


def issues_for_check(org: str, book: str, chapter: int, new_chapter: bool, root: Path = ROOT):
    """給 run_chapter_manual.py check 用 → (errors, warnings)。SCRQ 對新章是 error，其餘都是提醒。"""
    report = audit(org, book, chapter, root)
    errors, warns = [], []
    for f in report.findings:
        msg = f"呈現檢查 {f.rule}：{f.text}"
        (errors if (new_chapter and f.rule == "SCRQ") else warns).append(msg)
    return errors, warns


def _chapter_files(book: str, chapter: int | None, root: Path):
    folder = book_directory(root, book)
    if chapter is not None:
        return [folder / f"第{chapter}章.md"]
    return sorted(folder.glob("第*章.md"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="本章整理的呈現檢查（節數標錯、評語、沒登記的書名）")
    parser.add_argument("book")
    parser.add_argument("chapter", nargs="?", type=int)
    parser.add_argument("--file", help="要檢查的檔（不含 ## 本章整理 標題也可以）")
    parser.add_argument("--strict", action="store_true", help="有 SCRQ 時回傳 1")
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

    scrq = 0
    for path, report in reports:
        print(f"{path.parent.name}/{path.name}：" + "｜".join(f"{r} {report.count(r)}" for r in RULES))
        if len(reports) == 1:
            for f in report.findings:
                print(f"  [{f.rule}] {f.text}")
        scrq += report.count("SCRQ")
    if len(reports) > 1:
        totals = {r: sum(rep.count(r) for _, rep in reports) for r in RULES}
        print(f"合計 {len(reports)} 章：" + "｜".join(f"{r} {n}" for r, n in totals.items()))
    return 1 if (args.strict and scrq) else 0


if __name__ == "__main__":
    raise SystemExit(main())
