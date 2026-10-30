#!/usr/bin/env python3
"""refcheck.py <書名> <起> <迄>

經節出處查核：「本章整理」每個只掛一家來源（CT／GT／KC／BH）的句子，
抓出裡面的「書卷簡稱＋章:節」，去那一家的原檔找同一組「章:節」數字
（中文數字章如「來十34」、阿拉伯數字如「Heb 10:34」都算）。
原檔找不到的列出來，交人回查（可能是來源沒引、或是寫錯／編造的出處）。
不比對書卷名，只比章節數字，所以是寬鬆的；找不到才報。
輸出：refcheck_書_起-迄.txt
"""
import re
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D))
import audit as au  # noqa: E402
import org_tool as ot  # noqa: E402

SRC = re.compile(r"(?<![A-Za-z])(CT|GT|KC|BH)(?![A-Za-z])")
BOOKS = "創出利民申書士得撒王代拉尼斯伯詩箴傳歌賽耶哀結但何珥摩俄拿彌鴻哈番該亞瑪太可路約徒羅林加弗腓西帖提多門來雅彼猶啟"
REF = re.compile(rf"[{BOOKS}]{{1,2}}\s?(\d{{1,3}})\s?[:：]\s?(\d{{1,3}})")
DIG = "零一二三四五六七八九"
_cache = {}


def cn(n):
    if n < 10:
        return DIG[n]
    if n < 20:
        return "十" + (DIG[n - 10] if n > 10 else "")
    if n < 100:
        t, u = divmod(n, 10)
        return DIG[t] + "十" + (DIG[u] if u else "")
    h, r = divmod(n, 100)
    s = DIG[h] + "百"
    if r == 0:
        return s
    if r < 10:
        return s + "零" + DIG[r]
    return s + cn(r)


def variants(ch, v):
    out = {f"{ch}:{v}", f"{ch}：{v}", f"{ch},{v}", f"{ch}.{v}"}
    for c in {cn(ch), cn(ch).replace("二十", "廿").replace("三十", "卅")}:
        out.add(f"{c}{v}")
        out.add(f"{c} {v}")
        out.add(f"{c}章{v}")
        out.add(f"{c}:{v}")
        out.add(f"{c}：{v}")
    return out


def source_text(book, ch, label):
    key = (book, ch, label)
    if key not in _cache:
        en = au.BOOK_EN[book]
        name = {"CT": f"ccbiblestudy_CT_{en}_{ch}.txt", "GT": f"ccbiblestudy_GT_{en}_{ch}.txt",
                "KC": f"kingcomments_{en}_{ch}.txt", "BH": f"biblehub_study_{en}_{ch}.txt"}[label]
        p = ot.ROOT / "raw_data" / name
        _cache[key] = re.sub(r"[ 　]", "", p.read_text(encoding="utf-8", errors="ignore")) if p.is_file() else None
    return _cache[key]


def expand(seg):
    """'10-13' 之類的範圍展開成端點。"""
    return seg


def main():
    book, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    out = []
    for ch in range(a, b + 1):
        org = ot.current_org(book, ch)[1]
        for typ, content in au.paragraphs(org):
            plain = re.sub(r"「[^」]*」", "「」", au.strip_markup(content))
            for sent in au.split_sentences(plain):
                found = set(SRC.findall(sent))
                if len(found) != 1:
                    continue
                label = next(iter(found))
                txt = source_text(book, ch, label)
                if txt is None:
                    continue
                for m in REF.finditer(sent):
                    c, v = int(m.group(1)), int(m.group(2))
                    if not any(s.replace(" ", "") in txt for s in variants(c, v)):
                        out.append(f"{book}{ch}｜{label}｜{m.group(0)}｜{sent.strip()[:150]}")
    (D / f"refcheck_{book}_{a}-{b}.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"{book} {a}-{b}：原檔找不到的出處 {len(out)} 筆")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
