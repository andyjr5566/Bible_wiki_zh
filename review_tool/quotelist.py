"""條目〈定義〉〈主題發展〉裡對不上原檔的舊引句清單，附「在別的 raw_data 找得到嗎」（pending_focus_prompt.md 階段 0 第 3 項）。

python -X utf8 review_tool/quotelist.py <書名> [--min-chars 2] [--out .tmp/pending/quotes_<書名>.txt]
  首建於這一卷的條目，跑 check_quote_fidelity 的條目模式（語料＝該條目累積各章的正式來源＋全本和合本）；
  對不上的每一句，再拿全庫 raw_data＋raw_scripture 搜一次（同樣的正規化，含省略號分段）：
    別處找得到：列出檔名（多半是引了別章、別卷的註釋，或掛錯來源）
    全庫查無：改寫過或編的
  每行：條目路徑<TAB>區塊<TAB>分類<TAB>找到的檔<TAB>引句全文
"""
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from util import check_quote_fidelity as qf  # noqa: E402
from util import check_readability as cr  # noqa: E402
from util.book_paths import canonical_book_name  # noqa: E402

_FULL = None


def full_corpus():
    global _FULL
    if _FULL is None:
        _FULL = []
        for p in sorted((ROOT / "raw_data").glob("*.txt")) + sorted((ROOT / "raw_scripture").glob("*/第*章.txt")):
            _FULL.append((p.relative_to(ROOT).as_posix(), qf.normalize(p.read_text(encoding="utf-8", errors="ignore"))))
    return _FULL


def where(quote, limit=4):
    pieces = [f.strip() for f in qf.ELLIPSIS_RE.split(quote) if f.strip()] if qf.ELLIPSIS_RE.search(quote) else [quote]
    pieces = [qf.normalize(p) for p in pieces if len(p) >= 2]
    hits = []
    for rel, text in full_corpus():
        if pieces and all(p in text for p in pieces):
            hits.append(rel)
            if len(hits) >= limit:
                break
    return hits


def main(argv):
    book = canonical_book_name(argv[0])
    min_chars = int(argv[argv.index("--min-chars") + 1]) if "--min-chars" in argv else 2
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else ROOT / ".tmp" / "pending" / f"quotes_{book}.txt"
    entries = []
    for p in sorted((ROOT / "link_folder").rglob("*.md")):
        fa = cr.first_accumulation(p.read_text(encoding="utf-8"))
        if fa and fa[0] == book:
            entries.append(p)
    rows, kinds = [], Counter()
    for p in entries:
        _total, misses, _names = qf.check_entry_quotes(p, min_chars=min_chars)
        for label, quote in misses:
            hits = where(quote)
            kind = "別處找得到" if hits else "全庫查無"
            kinds[kind] += 1
            rows.append("\t".join([p.relative_to(ROOT).as_posix(), label, kind, "、".join(hits), quote]))
    out.write_text("\n".join(rows) + ("\n" if rows else ""), encoding="utf-8")
    print(f"{book}：首建條目 {len(entries)} 個，對不上 {len(rows)} 句（" + "、".join(f"{k} {v}" for k, v in kinds.items()) + f"）→ {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
