#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""事實與掛名查核（pending_focus_prompt.md 階段 A1）：抽句、分層抽樣、驗證判定的佐證原句。

三種句子：
  (a) 絕對說法：聖經第一／頭一／首次／最早／唯一／從未／所有……
  (b) 轉述掛名：「」外掛了 CT／GT／KC／BH／書名／作者的句子
  (c) 沒掛來源的詮釋句：〈定義〉〈主題發展〉與本章整理裡，沒掛來源、帶預表／應用／評價線索字眼的句子

用法（repo 根目錄）：
  python -X utf8 review_tool/claims.py extract [--out .tmp/pending/claims/all.jsonl]
  python -X utf8 review_tool/claims.py stats  [all.jsonl]
  python -X utf8 review_tool/claims.py sample [all.jsonl] --n 200 --seed 1105 --out sample.jsonl
  python -X utf8 review_tool/claims.py verify verdicts.jsonl [--claims all.jsonl]
  python -X utf8 review_tool/claims.py rate   verdicts.jsonl [--claims all.jsonl]

判定檔（verdicts.jsonl）一行一筆：
  {"id": "...", "verdict": "對|掛錯來源|來源沒說|說法被加強或改變|跟經文矛盾",
   "evidence": [{"file": "raw_data/xxx.txt", "line": 123, "quote": "逐字原句"}], "note": "..."}
verify 的鐵則：判「對」必須至少一條 evidence，quote 正規化後要出現在該檔 line±3 行內；
驗不到的一律改判為錯（記成「佐證驗不到」）。
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from util.book_paths import book_directory, canonical_book_name  # noqa: E402
from util.check_quote_fidelity import normalize  # noqa: E402
from util.source_excerpts import parse_manifest  # noqa: E402

BOOKS = ["創世記", "出埃及記", "利未記", "民數記", "申命記", "約書亞記"]
DEFAULT_DIR = ROOT / ".tmp" / "pending" / "claims"

SOURCE_RE = re.compile(
    r"CT|GT|KC|BH|KingComments|BibleHub|《[^》]{1,30}》|丁良才|黃迦勒|雷氏|丁道爾|啟導本|精讀本|串珠|李道生|馬唐納|馬有藻")
ABS_RE = re.compile(
    r"第一次|頭一次|首次|最早|唯一|獨一|從未|從來沒有|從沒有|僅有|只有這|最後一次|所有|一切|聖經(?:中|裡|裏)?(?:的)?(?:第一|頭一)")
BIBLE_FIRST_RE = re.compile(r"聖經.{0,6}?(?:第一|頭一|首次|唯一|最早)")
INTERP_RE = re.compile(
    r"預表|豫表|象徵|表明|顯示|說明了|意味|提醒|教導我們|啟示|屬靈|應用|我們|信徒|教會|基督|彌賽亞|"
    r"重要|偉大|美好|真正的|核心|關鍵|本質|榜樣|警戒|教訓|功課|意義")
QUOTE_RE = re.compile(r"「(?:[^「」]|『[^『』]*』)*」")
WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
SENT_END_RE = re.compile(r"(?<=[。！？])")
ACCUM_START_RE = re.compile(r"<!-- accumulation:([^:]+):(\d+):start -->")
ACCUM_END_RE = re.compile(r"<!-- accumulation:[^:]+:\d+:end -->")


def plain(text: str) -> str:
    text = WIKILINK_RE.sub(lambda m: m.group(2) or m.group(1), text)
    return text.replace("**", "").replace("==", "")


def outside_quotes(text: str) -> str:
    return QUOTE_RE.sub("「」", text)


def split_sentences(line: str):
    """依「。！？」切句，但不切在「」裡；句尾的（出處）跟著前一句。"""
    out, buf, depth = [], [], 0
    for ch in line:
        buf.append(ch)
        if ch in "「『":
            depth += 1
        elif ch in "」』":
            depth = max(0, depth - 1)
        elif ch in "。！？" and depth == 0:
            out.append("".join(buf))
            buf = []
    if "".join(buf).strip():
        out.append("".join(buf))
    merged = []
    for s in out:
        if merged and re.fullmatch(r"\s*（[^（）]{1,40}）[。]?\s*", s):
            merged[-1] += s
        else:
            merged.append(s)
    return [s.strip() for s in merged if len(s.strip()) >= 6]


def manifest_files(book: str, chapter: int) -> list[str]:
    manifest = book_directory(ROOT, book) / ".tmp" / f"第{chapter}章" / "source_manifest.md"
    if not manifest.is_file():
        return []
    return [str(Path(p).relative_to(ROOT)).replace("\\", "/") for _l, p in parse_manifest(manifest, ROOT)]


def classify(sentence: str, block: str):
    text = plain(sentence)
    out = outside_quotes(text)
    sources = sorted(set(SOURCE_RE.findall(out)))
    cats = []
    if ABS_RE.search(out):
        cats.append("a")
    if sources:
        cats.append("b")
    elif block in ("導覽", "小節首段", "本章整理", "定義", "主題發展") and INTERP_RE.search(out):
        cats.append("c")
    return cats, sources, bool(BIBLE_FIRST_RE.search(out))


def iter_lines(lines, start, end):
    """跳過程式碼區塊、表格、標題、callout 標題與 HTML 註解。"""
    fence = False
    for i in range(start, end):
        raw = lines[i]
        s = raw.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence or not s or s.startswith("#") or s.startswith("|") or s.startswith("<!--") or s == "---":
            continue
        if re.match(r">\s*\[!", s):
            continue
        s = re.sub(r"^>\s*", "", s)
        s = re.sub(r"^[-*]\s+|^\d+[.、]\s*", "", s)
        yield i + 1, s


def chapter_records(book: str, path: Path):
    m = re.search(r"第(\d+)章\.md$", path.name)
    chapter = int(m.group(1))
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        start = next(i for i, l in enumerate(lines) if l.strip() == "## 本章整理")
    except StopIteration:
        return
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].startswith("**參考資料**") or lines[i].startswith("## ")), len(lines))
    raw = manifest_files(book, chapter)
    # 段落位置：第一個 ### 前是導覽；每個 ### 後的第一段是小節首段
    first_sub = next((i for i in range(start + 1, end) if lines[i].startswith("### ")), end)
    sub_first_para = set()
    i = first_sub
    while i < end:
        if lines[i].startswith("### "):
            j = i + 1
            while j < end and (not lines[j].strip() or lines[j].strip().startswith(">") and "[!" in lines[j]):
                j += 1
            while j < end and lines[j].strip() and not lines[j].startswith("#"):
                sub_first_para.add(j + 1)
                j += 1
            i = j
        else:
            i += 1
    for lineno, text in iter_lines(lines, start + 1, end):
        block = "導覽" if lineno - 1 < first_sub else ("小節首段" if lineno in sub_first_para else "本章整理")
        for sent in split_sentences(text):
            cats, sources, bf = classify(sent, block)
            if cats:
                yield {"kind": "chapter", "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                       "book": book, "chapter": chapter, "block": block, "line": lineno,
                       "sentence": sent, "cats": cats, "sources": sources, "bible_first": bf, "raw": raw}


def entry_records(path: Path):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    accum = [(canonical_book_name(b), int(c)) for b, c in ACCUM_START_RE.findall(text)]
    if not accum:
        return
    first_book = accum[0][0]
    all_raw = []
    for b, c in accum:
        for f in manifest_files(b, c):
            if f not in all_raw:
                all_raw.append(f)
    section, cur_acc = None, None
    for i, line in enumerate(lines):
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        m = ACCUM_START_RE.search(line)
        if m:
            cur_acc = (canonical_book_name(m.group(1)), int(m.group(2)))
            continue
        if ACCUM_END_RE.search(line):
            cur_acc = None
            continue
        if section not in ("定義", "主題發展", "按書卷累積"):
            continue
        if section == "按書卷累積" and not cur_acc:
            continue
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("|") or s.startswith("```") or s.startswith("<!--"):
            continue
        s = re.sub(r"^>\s*", "", s)
        s = re.sub(r"^[-*]\s+|^\d+[.、]\s*", "", s)
        s = re.sub(r"^(本章重點|與本章關聯)[:：]\s*", "", s)
        block = "累積" if section == "按書卷累積" else section
        raw = manifest_files(*cur_acc) if cur_acc else all_raw
        for sent in split_sentences(s):
            cats, sources, bf = classify(sent, block)
            if cats:
                yield {"kind": "entry", "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                       "book": cur_acc[0] if cur_acc else first_book,
                       "chapter": cur_acc[1] if cur_acc else None,
                       "block": block, "line": i + 1, "sentence": sent, "cats": cats,
                       "sources": sources, "bible_first": bf, "raw": raw,
                       "accum": [f"{b}{c}" for b, c in accum]}


def cmd_extract(args):
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    recs = []
    for book in BOOKS:
        d = book_directory(ROOT, book)
        for p in sorted(d.glob("第*章.md"), key=lambda x: int(re.search(r"(\d+)", x.name).group(1))):
            recs.extend(chapter_records(book, p))
    for p in sorted((ROOT / "link_folder").rglob("*.md")):
        recs.extend(entry_records(p))
    for n, r in enumerate(recs):
        r["id"] = f"{'C' if r['kind'] == 'chapter' else 'E'}{n:06d}"
    with out.open("w", encoding="utf-8") as fh:
        for r in recs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(recs)} 句 → {out}")
    _stats(recs)


def load(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def _stats(recs):
    c = Counter()
    for r in recs:
        for cat in r["cats"]:
            c[(r["kind"], cat)] += 1
    for k in sorted(c):
        print(f"  {k[0]:7} {k[1]}  {c[k]}")
    print(f"  聖經第一／唯一類：{sum(r['bible_first'] for r in recs)}")


def cmd_stats(args):
    _stats(load(args.claims))


QUOTA = {"a": 20, "b": 50, "c": 30}   # 每一種（章節／條目）各 100 句的類別配額


def cmd_sample(args):
    recs = load(args.claims)
    rng = random.Random(args.seed)
    per_kind = args.n // 2
    picked = []
    for kind in ("chapter", "entry"):
        for cat, q in QUOTA.items():
            q = round(q * per_kind / 100)
            pool = [r for r in recs if r["kind"] == kind and r["cats"][0] == cat]
            by_book = defaultdict(list)
            for r in pool:
                by_book[r["book"]].append(r)
            books = [b for b in BOOKS if by_book[b]]
            total = sum(len(by_book[b]) for b in books)
            # 每卷至少 1 句，其餘依比例
            alloc = {b: 1 for b in books}
            rest = q - len(books)
            for b in books:
                alloc[b] += int(rest * len(by_book[b]) / total)
            while sum(alloc.values()) < q:
                b = max(books, key=lambda x: len(by_book[x]) / alloc[x])
                alloc[b] += 1
            for b in books:
                picked.extend(rng.sample(by_book[b], min(alloc[b], len(by_book[b]))))
    with Path(args.out).open("w", encoding="utf-8") as fh:
        for r in picked:
            r = dict(r, stratum=f"{r['kind']}/{r['cats'][0]}")
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"抽 {len(picked)} 句 → {args.out}")
    print(Counter((r["kind"], r["cats"][0], r["book"]) for r in picked))


_FILE_CACHE = {}


def file_lines(rel):
    if rel not in _FILE_CACHE:
        p = ROOT / rel
        _FILE_CACHE[rel] = p.read_text(encoding="utf-8", errors="ignore").splitlines() if p.is_file() else None
    return _FILE_CACHE[rel]


def check_evidence(ev):
    lines = file_lines(ev.get("file", ""))
    if lines is None:
        return False, "檔案不存在"
    q = normalize(ev.get("quote", ""))
    if len(q) < 4:
        return False, "原句太短"
    ln = int(ev.get("line") or 0)
    lo, hi = (max(0, ln - 4), min(len(lines), ln + 3)) if ln else (0, len(lines))
    window = normalize("".join(lines[lo:hi]))
    if q in window:
        return True, "ok"
    if q in normalize("".join(lines)):
        return True, "ok（行號不準）"
    return False, "原句不在檔內"


GOOD = "對"


def verified(verdicts):
    out = []
    for v in verdicts:
        evs = v.get("evidence") or []
        results = [check_evidence(e) for e in evs]
        ok = any(r[0] for r in results)
        final = v["verdict"]
        if final == GOOD and not ok:
            final = "佐證驗不到"
        out.append(dict(v, final=final, evidence_check=[r[1] for r in results]))
    return out


def cmd_verify(args):
    vs = verified(load(args.verdicts))
    bad = [v for v in vs if v["final"] != v["verdict"]]
    for v in bad:
        print(f"{v['id']}  判「{v['verdict']}」但 {v['evidence_check']}")
    print(f"{len(vs)} 筆；佐證驗不到改判 {len(bad)} 筆")
    if args.write:
        with Path(args.write).open("w", encoding="utf-8") as fh:
            for v in vs:
                fh.write(json.dumps(v, ensure_ascii=False) + "\n")


def cmd_rate(args):
    claims = {r["id"]: r for r in load(args.claims)}
    vs = verified(load(args.verdicts))
    groups = defaultdict(Counter)
    for v in vs:
        r = claims[v["id"]]
        keys = ["全部", f"類別 {r['cats'][0]}", f"{'章節主檔' if r['kind'] == 'chapter' else '條目'}",
                f"書卷 {r['book']}", f"{'章節主檔' if r['kind'] == 'chapter' else '條目'}/{r['cats'][0]}"]
        for k in keys:
            groups[k][v["final"]] += 1
    for k in sorted(groups, key=lambda x: (x != "全部", x)):
        c = groups[k]
        n = sum(c.values())
        wrong = n - c[GOOD]
        detail = "、".join(f"{a} {b}" for a, b in c.most_common() if a != GOOD)
        print(f"{k:16} {n:4} 句  錯 {wrong:3}（{wrong / n:6.1%}）  {detail}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("extract"); p.add_argument("--out", default=str(DEFAULT_DIR / "all.jsonl")); p.set_defaults(f=cmd_extract)
    p = sub.add_parser("stats"); p.add_argument("claims", nargs="?", default=str(DEFAULT_DIR / "all.jsonl")); p.set_defaults(f=cmd_stats)
    p = sub.add_parser("sample"); p.add_argument("claims", nargs="?", default=str(DEFAULT_DIR / "all.jsonl"))
    p.add_argument("--n", type=int, default=200); p.add_argument("--seed", type=int, default=1105)
    p.add_argument("--out", default=str(DEFAULT_DIR / "sample.jsonl")); p.set_defaults(f=cmd_sample)
    p = sub.add_parser("verify"); p.add_argument("verdicts"); p.add_argument("--write"); p.set_defaults(f=cmd_verify)
    p = sub.add_parser("rate"); p.add_argument("verdicts"); p.add_argument("--claims", default=str(DEFAULT_DIR / "all.jsonl")); p.set_defaults(f=cmd_rate)
    args = ap.parse_args()
    args.f(args)


if __name__ == "__main__":
    main()
