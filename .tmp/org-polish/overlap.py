#!/usr/bin/env python3
"""overlap.py <書名> <起> <迄> [門檻=0.30]

CT／GT 的轉述句查核：把「本章整理」每一句拆開，找出掛名 CT 或 GT 的句子，
拿句子的 3 字片段去比對該家原檔（CT 檔／GT 檔），重疊比例低於門檻的列出來，
交給人回原文判斷是不是來源沒有說的話。KC／BH 是英文，這支工具查不了。
輸出：overlap_書_起-迄.txt
"""
import re
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D))
import audit as au  # noqa: E402
import org_tool as ot  # noqa: E402

sys.path.insert(0, str(ot.ROOT / "util"))
from check_quote_fidelity import normalize  # noqa: E402

SRC = re.compile(r"(?<![A-Za-z])(CT|GT|KC|BH)(?![A-Za-z])")
_cache = {}


def grams(text, n=3):
    t = re.sub(r"[^一-鿿]", "", normalize(text))
    return {t[i:i + n] for i in range(len(t) - n + 1)}


def corpus(book, ch, label):
    key = (book, ch, label)
    if key not in _cache:
        en = au.BOOK_EN[book]
        p = ot.ROOT / "raw_data" / f"ccbiblestudy_{label}_{en}_{ch}.txt"
        _cache[key] = grams(p.read_text(encoding="utf-8", errors="ignore")) if p.is_file() else None
    return _cache[key]


def clean(s):
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = s.replace("**", "").replace("==", "")
    s = re.sub(r"「[^」]*」", "", s)            # 逐字引句已由引句閘門查過
    s = re.sub(r"（[^）]*[֐-׿][^）]*）", "", s)  # 希伯來字注記
    s = re.sub(r"[A-Za-z0-9.'/_-]+", "", s)
    return s


def main():
    book, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    thr = float(sys.argv[4]) if len(sys.argv) > 4 else 0.30
    out = []
    for ch in range(a, b + 1):
        org = ot.current_org(book, ch)[1]
        label = None
        for typ, content in au.paragraphs(org):
            for sent in au.split_sentences(au.strip_markup(content)):
                found = SRC.findall(sent)
                if not found or len(set(found)) != 1:
                    continue
                label = found[0]
                if label not in ("CT", "GT"):
                    continue
                body = clean(sent)
                g = grams(body)
                if len(re.sub(r"[^一-鿿]", "", body)) < 25 or not g:
                    continue
                cp = corpus(book, ch, label)
                if cp is None:
                    continue
                cov = len(g & cp) / len(g)
                if cov < thr:
                    out.append((cov, ch, label, sent.strip()))
    out.sort()
    lines = [f"{c:.2f}｜{book}{ch}｜{lab}｜{s[:170]}" for c, ch, lab, s in out]
    (D / f"overlap_{book}_{a}-{b}.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"{book} {a}-{b}：低於 {thr} 的 CT／GT 句 {len(out)} 句")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
