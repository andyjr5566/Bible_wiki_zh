"""條目引句的機械修正：只處理「拿掉標點與空白後，能在原檔逐字找到、而且只對到一種原文」的引句。

python -X utf8 review_tool/quotefix.py <書名> [起章 迄章] [--apply]     首建於這些章的條目
python -X utf8 review_tool/quotefix.py --entry <條目.md>... [--apply]

判定（全部成立才改，其餘一律不動、列給人判斷）：
- 引句在〈定義〉〈主題發展〉、長度 ≥ 2，且 check_quote_fidelity 判定對不上。
- 引句不含 wiki-link、粗體、高亮、省略號、斜線。
- 拿掉標點、空白與引號後的字串，在這個條目的語料（累積各章的正式來源＋全本和合本）裡出現，
  而且每一處對回原檔的那段文字都完全相同；那段原文不跨行、不含「」『』“”"。
- 改法：把「」裡的字換成原檔那段原文（從第一個字到最後一個字，標點照原檔）。內容字一個不增不減。
  引句尾的句號在原檔不屬於那句話、而」後直接接下一句時，句號補到」後（不在表格儲存格與段尾以外的標點前補）。
套用後逐條目驗收：引句閘門的對不上筆數只減不增；entry_content yaml 同步後 definition／development
必須與 md 一致，否則還原該 yaml 並列出。
"""
import re
import sys
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from util import check_quote_fidelity as qf  # noqa: E402
from util import check_readability as cr  # noqa: E402
from util.book_paths import book_directory, canonical_book_name  # noqa: E402
from util.source_excerpts import parse_manifest  # noqa: E402

sys.path.insert(0, str(ROOT / "review_tool"))
from bareverse import unfold  # noqa: E402

BANNED_IN_SOURCE = set("「」『』“”\"\n\r/")
HALF_TO_FULL = str.maketrans(",;()?!", "，；（）？！")
_index_cache = {}


def _keep(ch):
    if ch.isspace() or 0x2000 <= ord(ch) <= 0x200B:
        return False
    return not unicodedata.category(ch).startswith("P") and ch not in "=*'’‘`"


def stripped(text):
    return "".join(c2 for c in text for c2 in unicodedata.normalize("NFKC", c) if _keep(c2))


def index(path):
    """原檔 → (去標點字串, 每個字在原檔的位置)。"""
    if path not in _index_cache:
        text = path.read_text(encoding="utf-8", errors="ignore")
        s, m = [], []
        for i, c in enumerate(text):
            for c2 in unicodedata.normalize("NFKC", c):
                if _keep(c2):
                    s.append(c2)
                    m.append(i)
        _index_cache[path] = (text, "".join(s), m)
    return _index_cache[path]


def corpus_files(entry_path):
    text = entry_path.read_text(encoding="utf-8")
    files, seen = [], set()
    for book, chapter in qf.ACCUM_META_RE.findall(text):
        book = canonical_book_name(book)
        manifest = book_directory(ROOT, book) / ".tmp" / f"第{chapter}章" / "source_manifest.md"
        if not manifest.is_file():
            continue
        for _label, path in parse_manifest(manifest, ROOT):
            path = Path(path)
            if path not in seen and path.is_file():
                seen.add(path)
                files.append(path)
    files.extend(sorted((ROOT / "raw_scripture").glob("*/第*章.txt")))
    return files


PAIRS = ("（）", "()", "《》", "〈〉", "[]", "【】", "〔〕")


def balanced(span):
    for o, c in PAIRS:
        depth = 0
        for ch in span:
            depth += (ch == o) - (ch == c)
            if depth < 0:
                return False
        if depth:
            return False
    return True


def _same(a, b):
    return unicodedata.normalize("NFKC", a) == unicodedata.normalize("NFKC", b)


def candidate(quote, files):
    key = stripped(quote)
    if len(key) < 2:
        return None, "太短"
    found = set()
    for path in files:
        text, s, m = index(path)
        start = s.find(key)
        while start >= 0:
            a, b = m[start], m[start + len(key) - 1] + 1
            # 引句頭尾原本就有、原檔同位置也依序有的標點，保留
            tail = quote[len(quote.rstrip("".join(c for c in quote if not _keep(c)))):]
            for c in tail:
                if b < len(text) and _same(text[b], c):
                    b += 1
                else:
                    break
            head = quote[:len(quote) - len(quote.lstrip("".join(c for c in quote if not _keep(c))))]
            for c in reversed(head):
                if a > 0 and _same(text[a - 1], c):
                    a -= 1
                else:
                    break
            span = text[a:b]
            if not balanced(span):
                found.add(None)
                break
            if sum("一" <= c <= "鿿" for c in span) * 2 > len(span):
                span = span.translate(HALF_TO_FULL)  # 中文原檔的半形標點換全形；閘門以 NFKC 比對，仍是逐字
            found.add(span)
            if len(found) > 1:
                return None, "原檔有不只一種寫法"
            start = s.find(key, start + 1)
    if not found:
        return None, "原檔找不到（不只是標點差異）"
    span = found.pop()
    if span is None:
        return None, "原文那段括號不成對"
    if BANNED_IN_SOURCE & set(span):
        return None, "原文跨行、內含引號或斜線"
    return span, ""


def misses(entry_path):
    _total, miss, _names = qf.check_entry_quotes(entry_path, ROOT, min_chars=2)
    return miss


def plan(entry_path):
    files = corpus_files(entry_path)
    out = []
    for label, quote in misses(entry_path):
        if re.search(r"\[\[|\*\*|==|[⋯…]|／|/", quote):
            out.append((label, quote, None, "含連結、粗體、省略號或斜線"))
            continue
        new, why = candidate(quote, files)
        if new == quote:
            new, why = None, "原文相同（閘門另有原因）"
        out.append((label, quote, new, why))
    return out


def replace_in_sections(text, edits):
    """只在〈定義〉〈主題發展〉裡把「old」換成「new」。"""
    parts = re.split(r"(?m)^(## .+)$", text)
    current = None
    for i, part in enumerate(parts):
        if part.startswith("## "):
            current = part[3:].strip()
            continue
        if current in ("定義", "主題發展"):
            for old, new in edits:
                part = re.sub(re.escape("「" + old + "」") + r"(.?)",
                              lambda m, o=old, n=new: "「" + n + "」" + end_mark(o, n, m.group(1)) + m.group(1),
                              part, flags=re.S)
            parts[i] = part
    return "".join(parts)


END_MARKS = "。！？"
OK_AFTER = " 。，、；：！？）)」』—…|"  # 段尾（換行）也補


def end_mark(old, new, nxt):
    """原檔那句話後面不是句號時，引句尾的句號會被拿掉；句子後面若直接接下一句，句號補到」後。"""
    if old and old[-1] in END_MARKS and (not new or new[-1] not in END_MARKS) and nxt not in OK_AFTER:
        return old[-1]
    return ""


def sections(text):
    return {k: v.strip() for k, v in cr._sections(text).items()}


def sync_yaml(md_path, edits, report):
    for y in ROOT.glob(f"*/.tmp/*/entry_content/{md_path.stem}.yaml"):
        raw = y.read_bytes().decode("utf-8")
        t = raw
        for old, new in edits:
            norm, pos = unfold(t)
            needle = "「" + old + "」"
            for hit in reversed([m.start() for m in re.finditer(re.escape(needle), norm)]):
                a, b = pos[hit], pos[hit + len(needle) - 1] + 1
                nxt = norm[hit + len(needle):hit + len(needle) + 1]
                t = t[:a] + "「" + new + "」" + end_mark(old, new, nxt) + t[b:]
        if t == raw:
            continue
        try:
            data = yaml.safe_load(t)
        except yaml.YAMLError:
            report.append(f"yaml 解析失敗，未改：{y.relative_to(ROOT).as_posix()}")
            continue
        secs = sections(md_path.read_text(encoding="utf-8"))
        ok = True
        for field, sec in (("definition", "定義"), ("development", "主題發展")):
            value = (data.get(field) or "").strip()
            old_value = (yaml.safe_load(raw).get(field) or "").strip()
            if value != old_value and value != secs.get(sec, ""):
                ok = False
        if ok:
            y.write_bytes(t.encode("utf-8"))
            print("  yaml", y.relative_to(ROOT).as_posix())
        else:
            report.append(f"yaml 改後與 md 不一致，未改：{y.relative_to(ROOT).as_posix()}")


def run(paths, do_apply):
    fixed = left = 0
    report = []
    for p in paths:
        rows = plan(p)
        if not rows:
            continue
        edits = [(q, n) for _l, q, n, _w in rows if n]
        rel = p.relative_to(ROOT).as_posix()
        for label, q, n, why in rows:
            print(f"{'改' if n else '留'} {rel}〈{label}〉「{q[:40]}」" + (f" → 「{n[:40]}」" if n else f"（{why}）"))
        fixed += len(edits)
        left += len(rows) - len(edits)
        if do_apply and edits:
            before = len(rows)
            raw = p.read_bytes().decode("utf-8")
            new_text = replace_in_sections(raw, edits)
            assert all(stripped(o) == stripped(n) for o, n in edits)
            p.write_bytes(new_text.encode("utf-8"))
            after = len(misses(p))
            if after > before - len(edits):
                p.write_bytes(raw.encode("utf-8"))
                report.append(f"驗收沒過、已還原：{rel}（{before}→{after}）")
                continue
            sync_yaml(p, edits, report)
    print(f"可機械修正 {fixed} 處；留給人判斷 {left} 處")
    for line in report:
        print("注意", line)


def main():
    args = sys.argv[1:]
    do_apply = "--apply" in args
    args = [a for a in args if a != "--apply"]
    if args and args[0] == "--entry":
        paths = [ROOT / a if not Path(a).is_absolute() else Path(a) for a in args[1:]]
    else:
        book = args[0]
        start = int(args[1]) if len(args) > 1 else 1
        end = int(args[2]) if len(args) > 2 else (start if len(args) > 1 else 999)
        paths = []
        for p in sorted(cr.LINK_FOLDER.rglob("*.md")):
            fa = cr.first_accumulation(p.read_text(encoding="utf-8"))
            if fa and fa[0] == book and start <= fa[1] <= end:
                paths.append(p)
    run(paths, do_apply)


if __name__ == "__main__":
    main()
