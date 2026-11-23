"""本章整理的「呈現前處理」：渲染時由程式做、寫作者不必多守規則（2026-11-23 定案）。

讀者回饋（2026-11-20，出8）：分不出哪句是聖經、哪句是哪本註釋。使用者決定不靠新增寫作規則，
改由程式在渲染時處理兩件事：

1. 經文引句補節數：本章整理裡的「……」若是和合本原句（標點、新舊版異體字不算），在後面補上
   經節，例如「起初，神創造天地」（1節）、「他說有，就有，命立，就立」（詩33:9）。網站看到
   「」緊接經節括號就把它當經文上色。比對不到、或同一句在好幾處都有（例如「神看著是好的」），
   就不補——寧可少標，不標錯。
2. 代號換名稱：CT→黃迦勒、KC→KingComments、BH→BibleHub、GT《書》→《書》、其餘 GT→拾穗
   （名單在 _config/source_names.yaml）。「」引句、[[連結]]、標題、程式碼區塊裡的不動。

兩件事都冪等：已經有經節的引句不再補，已經換過的名稱不再換。render_chapter 每次渲染都會套用；
舊章用本檔的命令列一次套到章節主檔（只改「本章整理」那一段，.tmp 的 yaml 不動——下次渲染會從
yaml 再算出同樣的結果）。

用法：
  python util/present_organization.py 創世記 1            # 試跑：列出會改的地方，不寫檔
  python util/present_organization.py 創世記 1 --apply    # 寫回章節主檔
  python util/present_organization.py --file a.md 創世記 1 --out b.md   # 處理任意檔（例如舊版）
  python util/present_organization.py --all [--apply]     # 全部已完成章節
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

try:
    from . import source_names
    from .book_paths import book_directory, existing_book_directories
except ImportError:
    import source_names
    from book_paths import book_directory, existing_book_directories

ROOT = Path(__file__).resolve().parent.parent
MIN_QUOTE_CHARS = 6  # 去標點後少於這個字數的引句不補（「好」「賜福」「明天」到處都有）
MIN_OTHER_CHAPTER_CHARS = 8  # 到別章找時要更長：「這句話的意思」剛好只出現在太9:13，卻是註釋自己的話

# 和合本新舊版異體字：註釋引的是舊版（罷、甚麼、裏），raw_scripture 是新版（吧、什麼、裡）
_CUV_VARIANTS = str.maketrans({"罷": "吧", "甚": "什", "裏": "裡", "麽": "麼", "祇": "只", "着": "著", "纔": "才"})
_PUNCT_RE = re.compile(r"[\s。，、；：！？「」『』（）()—─\-·．.,;:!?\"'“”‘’＊*=＝]")
_WIKI_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
_QUOTE_RE = re.compile(r"「((?:[^「」\n]|「[^」\n]*」)+)」")
# 引句後面已經是經節括號（或作者寫了「見…」）就不再補
_REF_AFTER_RE = re.compile(
    r"^（(?:見|參)|^（(?:\[\[[^\]|]+\|)?(?:第?\d+(?:[-–]\d+)?(?:[、,]\d+(?:[-–]\d+)?)*節|[一-鿿]{1,2}\d+:\d+)"
)


# 引句後面隔幾個字才寫節數：「……」開始（第1節）
_NEAR_REF_RE = re.compile(r"^([^「」（）\n]{1,10})（第?(\d+(?:-\d+)?)節）")


def normalize(text: str) -> str:
    text = _WIKI_RE.sub(lambda m: m.group(2) or m.group(1), text)
    return _PUNCT_RE.sub("", text).translate(_CUV_VARIANTS)


# --------------------------------------------------------------------------- #
# 經文索引
# --------------------------------------------------------------------------- #
@dataclass
class ChapterText:
    book: str
    chapter: int
    text: str           # 去標點、異體字統一後串起來的整章經文
    starts: list        # 每一節在 text 裡的起點

    def verse_at(self, pos: int) -> int:
        lo, hi = 0, len(self.starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1


def _load_chapter(path: Path, book: str, chapter: int) -> ChapterText:
    starts, parts, pos = [], [], 0
    for line in path.read_text(encoding="utf-8").splitlines():
        norm = normalize(line)
        starts.append(pos)
        parts.append(norm)
        pos += len(norm)
    return ChapterText(book, chapter, "".join(parts), starts)


@lru_cache(maxsize=4)
def _bible(root: str) -> dict:
    base = Path(root) / "raw_scripture"
    out = {}
    if not base.exists():
        return out
    for book_dir in base.iterdir():
        if not book_dir.is_dir():
            continue
        for f in book_dir.glob("第*章.txt"):
            n = int(re.sub(r"\D", "", f.stem))
            out[(book_dir.name, n)] = _load_chapter(f, book_dir.name, n)
    return out


@lru_cache(maxsize=1)
def _abbrev_of() -> dict:
    try:
        import verify_links
    except ImportError:
        from . import verify_links
    # verify_links 只有「簡稱→全名」，這裡反過來查；同一全名取第一個簡稱
    pairs = {}
    for abbr in ("創 出 利 民 申 書 士 得 撒上 撒下 王上 王下 代上 代下 拉 尼 斯 伯 詩 箴 傳 歌 賽 耶 哀 結 但 何 珥 摩 俄 拿 彌 "
                 "鴻 哈 番 該 亞 瑪 太 可 路 約 徒 羅 林前 林後 加 弗 腓 西 帖前 帖後 提前 提後 多 門 來 雅 彼前 彼後 約壹 約貳 約參 猶 啟").split():
        full = verify_links.expand_book_abbrev(abbr)
        if full != abbr:
            pairs.setdefault(full, abbr)
    # 和合本的慣用簡稱：以斯拉記＝拉、以斯帖記＝斯
    pairs["以斯拉記"] = "拉"
    pairs["以斯帖記"] = "斯"
    return pairs


def _find(frags: list, ch: ChapterText):
    """引句各段依序出現在這一章 → 所有符合的 (起節, 迄節)。"""
    spans = set()
    first = frags[0]
    start = ch.text.find(first)
    while start >= 0:
        pos, ok = start + len(first), True
        for f in frags[1:]:
            nxt = ch.text.find(f, pos)
            if nxt < 0:
                ok = False
                break
            pos = nxt + len(f)
        if ok:
            spans.add((ch.verse_at(start), ch.verse_at(pos - 1)))
        start = ch.text.find(first, start + 1)
    return spans


def locate(quote: str, book: str, chapter: int, root: Path = ROOT) -> str | None:
    """引句 → 經節字串（「3節」「14-15節」「詩33:9」）；找不到或不只一處就回 None。"""
    frags = [normalize(f) for f in re.split(r"[…⋯]+|\.\.\.", quote)]
    frags = [f for f in frags if f]
    if not frags or sum(len(f) for f in frags) < MIN_QUOTE_CHARS:
        return None
    bible = _bible(str(root))
    here = bible.get((book, chapter))
    if here:
        spans = _find(frags, here)
        if len(spans) == 1:
            a, b = next(iter(spans))
            return f"{a}節" if a == b else f"{a}-{b}節"
        if spans:
            return None  # 本章就有好幾處，不猜
    if sum(len(f) for f in frags) < MIN_OTHER_CHAPTER_CHARS:
        return None
    hits = []
    for (bk, n), ch in bible.items():
        if (bk, n) == (book, chapter):
            continue
        for a, b in _find(frags, ch):
            hits.append((bk, n, a, b))
            if len(hits) > 1:
                return None
    if len(hits) != 1:
        return None
    bk, n, a, b = hits[0]
    abbr = _abbrev_of().get(bk)
    if not abbr:
        return None
    return f"{abbr}{n}:{a}" if a == b else f"{abbr}{n}:{a}-{b}"


# --------------------------------------------------------------------------- #
# 逐行處理（跳過標題、表格、callout 標題、程式碼區塊）
# --------------------------------------------------------------------------- #
def _protected_line(line: str) -> bool:
    s = line.lstrip()
    return s.startswith("#") or s.startswith("|") or bool(re.match(r">\s*\[!", s))


def _segments(line: str):
    """把一行切成 (可改?, 文字)：「」引句與 [[連結]] 不可改。"""
    out, pos = [], 0
    for m in re.finditer(r"「(?:[^「」\n]|「[^」\n]*」)+」|\[\[[^\]]+\]\]", line):
        if m.start() > pos:
            out.append((True, line[pos:m.start()]))
        out.append((False, m.group(0)))
        pos = m.end()
    if pos < len(line):
        out.append((True, line[pos:]))
    return out


_CJK = r"[一-鿿（）《》「」『』，。、；：！？]"


def chapter_raw_texts(book: str, chapter: int, root: Path = ROOT) -> dict[str, str]:
    """本章 CT 原檔全文（看署名決定 CT 寫黃迦勒還是周安娜）；找不到就回空 dict。"""
    try:
        manifest = book_directory(root, book) / ".tmp" / f"第{chapter}章" / "source_manifest.md"
        text = manifest.read_text(encoding="utf-8")
    except (OSError, ValueError, KeyError):
        return {}
    m = re.search(r"ccbiblestudy CT[^\n]*?\|\s*(raw_data/[^|\s]+)\s*\|", text)
    if not m:
        return {}
    try:
        return {"CT": (root / m.group(1)).read_text(encoding="utf-8", errors="replace")}
    except OSError:
        return {}


def _names_alt(cjk: bool) -> str:
    """登記的集合名稱（中文：黃迦勒、周安娜、拾穗；英文：KingComments、BibleHub）。"""
    names = [c["name"] for c in source_names.collections()
             if c.get("code") in ("CT", "GT", "KC", "BH")
             and bool(re.match(r"[一-鿿]", c["name"])) == cjk]
    return "|".join(map(re.escape, names))


def replace_codes(text: str, raw_texts: dict[str, str] | None = None) -> tuple[str, int]:
    names = source_names.code_names(raw_texts=raw_texts)
    cjk, latin = _names_alt(True), _names_alt(False)
    count = 0
    out_lines, in_fence = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out_lines.append(line)
            continue
        # 只跳過標題：改了標題會改到網頁的錨點；表格與卡片標題照換
        if in_fence or line.lstrip().startswith("#"):
            out_lines.append(line)
            continue
        parts = []
        for editable, seg in _segments(line):
            if not editable:
                parts.append(seg)
                continue
            # GT《書名》→《書名》（拾穗收錄的各家直接寫書名）
            seg, n = re.subn(r"(?<![A-Za-z])GT\s*(?=《)", "", seg)
            count += n

            def sub(m):
                nonlocal count
                count += 1
                return names[m.group(1)]

            seg = source_names.CODE_RE.sub(sub, seg)
            parts.append(seg)
        line = "".join(parts)
        # 中文名字與中文之間不留空白（「黃迦勒 說」→「黃迦勒說」）；英文名字保留空白
        line = re.sub(r"(" + cjk + r") (?=" + _CJK + ")", r"\1", line)
        line = re.sub(r"(?<=" + _CJK + r") (" + cjk + r")", r"\1", line)
        # 英文名字和中文字之間留一個空白（「與KingComments指出」→「與 KingComments 指出」）
        line = re.sub(r"(" + latin + r")(?=[一-鿿])", r"\1 ", line)
        line = re.sub(r"(?<=[一-鿿])(" + latin + r")", r" \1", line)
        # 舊稿「CT（黃迦勒）」換完會變成「黃迦勒（黃迦勒）」
        line = re.sub(r"(" + cjk + "|" + latin + r")（\1）", r"\1", line)
        out_lines.append(line)
    return "\n".join(out_lines), count


def _after_link(line: str, start: int, end: int) -> int:
    """引句在 [[目標|顯示文字]] 裡面時，節數要放在 ]] 後面，不放進連結文字。"""
    opened = line.rfind("[[", 0, start)
    if opened == -1 or line.rfind("]]", opened, start) != -1:
        return end
    closed = line.find("]]", end)
    return closed + 2 if closed != -1 else end


def annotate_scripture(text: str, book: str, chapter: int, root: Path = ROOT) -> tuple[str, list]:
    added = []
    out_lines, in_fence = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out_lines.append(line)
            continue
        if in_fence or _protected_line(line):
            out_lines.append(line)
            continue
        pieces, pos = [], 0
        for m in _QUOTE_RE.finditer(line):
            if m.start() < pos:
                continue
            end = _after_link(line, m.start(), m.end())
            after = line[end:]
            if _REF_AFTER_RE.match(after):
                continue
            ref = locate(m.group(1), book, chapter, root)
            if not ref:
                continue
            pieces.append(line[pos:end])
            near = _NEAR_REF_RE.match(after)
            if near and near.group(2) == ref.removesuffix("節"):
                # 「起初，神創造天地」開始（第1節）→「起初，神創造天地」（1節）開始：節數搬到引句後面，不重複
                pieces.append(f"（{ref}）{near.group(1)}")
                pos = end + near.end()
            elif after.startswith("（"):
                pieces.append(f"（{ref}；")
                pos = end + 1
            else:
                pieces.append(f"（{ref}）")
                pos = end
            added.append((m.group(1), ref))
        pieces.append(line[pos:])
        out_lines.append("".join(pieces))
    return "\n".join(out_lines), added


def present(org: str, book: str, chapter: int, root: Path = ROOT) -> str:
    """render_chapter 用：代號換名稱＋經文引句補節數。"""
    text, _ = replace_codes(org, chapter_raw_texts(book, chapter, root))
    text, _ = annotate_scripture(text, book, chapter, root)
    return text


# --------------------------------------------------------------------------- #
# 命令列：試跑／套用到章節主檔
# --------------------------------------------------------------------------- #
_ORG_BLOCK_RE = re.compile(r"(## 本章整理\n)(.*?)(\n\*\*參考資料\*\*|\n<!-- appendix-links:start|\n<!-- chapter-navigation:start|\Z)", re.S)


def process_markdown(md: str, book: str, chapter: int, root: Path = ROOT):
    m = _ORG_BLOCK_RE.search(md)
    if not m:
        return md, 0, []
    raw_texts = chapter_raw_texts(book, chapter, root)
    body, codes = replace_codes(m.group(2), raw_texts)
    body, quotes = annotate_scripture(body, book, chapter, root)
    new = md[:m.start(2)] + body + md[m.end(2):]
    # 參考資料的「代號：」說明行：正文已沒有代號就換成「資料來源：」行
    try:
        from render_chapter import SOURCE_LEGEND_PREFIX, source_legend, split_references
    except ImportError:
        from .render_chapter import SOURCE_LEGEND_PREFIX, source_legend, split_references
    ref_m = re.search(r"\*\*參考資料\*\*\n((?:.+\n?)+)", new)
    if ref_m:
        lines = ref_m.group(1).splitlines()
        urls = [l.strip() for l in lines if l.strip().startswith("http")]
        legend = source_legend(urls, body, raw_texts)
        kept = [l for l in lines if not l.startswith((SOURCE_LEGEND_PREFIX, "資料來源："))]
        block = "\n".join(([legend] if legend else []) + kept)
        new = new[:ref_m.start(1)] + block + ("\n" if ref_m.group(1).endswith("\n") else "") + new[ref_m.end(1):]
    return new, codes, quotes


def _chapters(root: Path):
    for book, folder in existing_book_directories(root):
        for p in sorted(folder.glob("第*章.md"), key=lambda p: int(re.sub(r"\D", "", p.stem))):
            yield book, int(re.sub(r"\D", "", p.stem)), p


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="本章整理的呈現前處理（代號換名稱、經文引句補節數）")
    ap.add_argument("book", nargs="?")
    ap.add_argument("chapter", nargs="?", type=int)
    ap.add_argument("--file", help="處理這個檔，而不是章節主檔")
    ap.add_argument("--out", help="和 --file 一起用：結果寫到這裡")
    ap.add_argument("--all", action="store_true", help="全部已完成章節")
    ap.add_argument("--apply", action="store_true", help="寫回章節主檔（預設只試跑）")
    args = ap.parse_args(argv)

    if args.all:
        targets = list(_chapters(ROOT))
    elif args.book and args.chapter:
        path = Path(args.file) if args.file else book_directory(ROOT, args.book) / f"第{args.chapter}章.md"
        targets = [(args.book, args.chapter, path)]
    else:
        ap.error("給書名與章號，或用 --all")

    total_codes = total_quotes = changed = 0
    for book, n, path in targets:
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        md = raw.replace("\r\n", "\n")
        new, codes, quotes = process_markdown(md, book, n, ROOT)
        total_codes += codes
        total_quotes += len(quotes)
        if new != md:
            changed += 1
        if len(targets) == 1:
            print(f"{book} 第{n}章：代號換名稱 {codes} 處，經文引句補節數 {len(quotes)} 處")
            for q, ref in quotes:
                print(f"  「{q[:40]}{'…' if len(q) > 40 else ''}」→（{ref}）")
        dest = Path(args.out) if args.out else (path if args.apply else None)
        if dest and new != md:
            dest.write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    if len(targets) > 1:
        print(f"{len(targets)} 章，{changed} 章有變更：代號換名稱 {total_codes} 處，經文引句補節數 {total_quotes} 處"
              + ("（已寫入）" if args.apply else "（試跑，未寫檔）"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
