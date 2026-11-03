"""條目〈定義〉〈主題發展〉裡的裸「第N節」與〈定義〉裡的「本章」：列候選、推定書卷章、用經文核對。

python -X utf8 review_tool/bareverse.py <書名> [起章 迄章] [--json 輸出.json] [--list]
  只看首建（最早累積）於這些章的條目；切段與「」外判定照 util/check_readability.py。
  每處輸出：條目、區塊、行號、前後文、推定書卷章、推定依據（同句／同段／小標題／單章條目／無）、
  核對等級（確認：節號後的引句在那一節找得到，或該章累積區塊也提到這一節；可能：只有節數範圍合理；不確定）。
python -X utf8 review_tool/bareverse.py --check <rev>   改完驗收：改動只能是節號／本章換成書卷章節
python -X utf8 review_tool/bareverse.py --apply 決定.json
  決定.json：[{"path", "line", "col", "old", "new"}]（scan 的 --json 輸出改好 new 就能用；沒有 new 用 suggest）；
  有 col 就核對該位置，沒有 col 時 old 必須在該行「」外恰好出現一次。同一行的多處由右往左改。
  同步改 .tmp/第N章/entry_content/<名>.yaml 與 link_updates.yaml（純文字 replace，前後文要唯一，否則列出交人工）。
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from util import check_readability as cr  # noqa: E402
from util.verify_links import expand_book_abbrev  # noqa: E402

ABBRS = ["撒上", "撒下", "王上", "王下", "代上", "代下", "林前", "林後", "帖前", "帖後", "提前", "提後",
         "彼前", "彼後", "約壹", "約貳", "約參", "斯帖",
         "創", "出", "利", "民", "申", "書", "士", "得", "斯", "尼", "伯", "詩", "箴", "傳", "歌", "賽", "耶", "哀",
         "結", "但", "何", "珥", "摩", "俄", "拿", "彌", "鴻", "哈", "番", "該", "亞", "瑪", "太", "可", "路", "約",
         "徒", "羅", "加", "弗", "腓", "西", "多", "門", "來", "雅", "猶", "啟"]
REF_RE = re.compile(r"(" + "|".join(ABBRS) + r")(\d+)[:：](\d+)")
HEAD_ABBRS = ["撒上", "撒下", "王上", "王下", "代上", "代下", "林前", "林後", "創", "出", "利", "民", "申", "書", "士",
              "得", "尼", "伯", "詩", "箴", "賽", "耶", "結", "太", "徒", "羅", "弗", "腓", "啟"]
UNIT = r"(?!\s*(?:公里|公尺|年|次|個|%|％|歲|天|日|人|里|章|篇|節|萬|千|百|英|呎|米|位|座|名|處|份|項|種|代|月|倍))"
HEAD_REF_RE = re.compile(r"(?<![一-鿿])(" + "|".join(HEAD_ABBRS) + r")(\d+)(?![\d:：])" + UNIT)
FULL_TO_ABBR = {expand_book_abbrev(a): a for a in ABBRS}
CN = {c: i for i, c in enumerate("零一二三四五六七八九")}
SENT_END = "。！？；\n"


def cn_num(s):
    s = s.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    if s.isdigit():
        return int(s)
    total, cur = 0, 0
    for ch in s:
        if ch == "百":
            total += (cur or 1) * 100
            cur = 0
        elif ch == "十":
            total += (cur or 1) * 10
            cur = 0
        else:
            cur = CN.get(ch, 0)
    return total + cur


def verse_numbers(match_text):
    return [cn_num(n) for n in re.findall(r"[0-9０-９一二三四五六七八九十百零]+", match_text)]


def quote_spans(line):
    return [m.span() for m in cr.QUOTE_RE.finditer(line)] + [m.span() for m in cr.WIKILINK_RE.finditer(line)]


def inside(pos, spans):
    return any(a <= pos < b for a, b in spans)


def section_lines(text):
    """→ [(區塊, 行號, 行)]，只含〈定義〉〈主題發展〉。"""
    out, current = [], None
    for i, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^## (.+)$", line)
        if m:
            current = m.group(1).strip()
            continue
        if current in ("定義", "主題發展"):
            out.append((current, i, line))
    return out


def chapter_verses(book, chapter):
    p = ROOT / "raw_scripture" / book / f"第{chapter}章.txt"
    if not p.exists():
        return None
    return p.read_text(encoding="utf-8").splitlines()


def accum_block(text, book, chapter):
    m = re.search(rf"<!-- accumulation:{re.escape(book)}:{chapter}:start -->(.*?)<!-- accumulation:", text, re.S)
    return m.group(1) if m else ""


FULL_NAMES = sorted({expand_book_abbrev(a) for a in ABBRS}, key=len, reverse=True)
CN_CH_RE = re.compile(r"(" + "|".join(FULL_NAMES) + r")第?([0-9一二三四五六七八九十百]+)[章篇]")
PAREN_SPAN_RE = re.compile(r"（[^（）]*）|\([^()]*\)")


def refs_before(line, pos):
    """段落中 pos 之前的書卷章線索（括號裡的互證不算）→ [(位置, 書名, 章)]。"""
    parens = [m.span() for m in PAREN_SPAN_RE.finditer(line)]
    found = []
    for rx, kind in ((REF_RE, "ref"), (HEAD_REF_RE, "head"), (CN_CH_RE, "cn")):
        for m in rx.finditer(line, 0, pos):
            if inside(m.start(), parens):
                continue
            if kind == "cn":
                found.append((m.start(), m.group(1), cn_num(m.group(2))))
            else:
                found.append((m.start(), expand_book_abbrev(m.group(1)), int(m.group(2))))
    return sorted(found)


def infer(line, pos, heading, accums, prev_lines=()):
    sent_start = max(line.rfind(c, 0, pos) for c in SENT_END) + 1
    found = refs_before(line, pos)
    if found:
        at, book, ch = found[-1]
        return book, ch, "同句" if at >= sent_start else "同段"
    for prev in reversed(prev_lines):
        found = refs_before(prev, len(prev))
        if found:
            _at, book, ch = found[-1]
            return book, ch, "前段"
    if heading:
        m = HEAD_REF_RE.search(heading) or CN_CH_RE.search(heading)
        if m:
            n = m.group(2)
            return (m.group(1) if m.re is CN_CH_RE else expand_book_abbrev(m.group(1))), cn_num(n), "小標題"
    if len(accums) == 1:
        book, ch = accums[0]
        return book, int(ch), "單章條目"
    return None, None, "無"


def verify(text, line, m, book, chapter):
    verses = chapter_verses(book, chapter) if book else None
    nums = verse_numbers(m.group(0))
    if not verses or not nums or max(nums) > len(verses) or min(nums) < 1:
        return "不確定", "節數超出或無經文檔"
    lo, hi = min(nums), max(nums)
    span_text = "".join(verses[lo - 1:hi])
    after = line[m.end():m.end() + 300]
    q = re.match(r"[^「。]{0,8}「([^」]{2,})」", after)
    if q:
        body = re.sub(r"[，。、；：！？「」『』\s…—]", "", q.group(1))
        plain = re.sub(r"[，。、；：！？「」『』\s…—]", "", span_text)
        pieces = [p for p in re.split(r"…+|……", q.group(1)) if p.strip()]
        if body and (body in plain or all(re.sub(r"[，。、；：！？「」『』\s—]", "", p) in plain for p in pieces)):
            return "確認", "引句在經文中"
    block = accum_block(text, book, chapter)
    for n in nums:
        if re.search(rf"(?<!\d)(?:第{n}節|v{n}(?!\d)|{n}節)", block):
            return "確認", "累積區塊提到同一節"
    if q:
        return "可能", "引句不在推定章（可能是註釋原句）"
    return "可能", "只有節數範圍合理"


def scan(path):
    text = path.read_text(encoding="utf-8")
    accums = cr.ACCUM_START_RE.findall(text)
    rows, heading, prev, cur_sec = [], None, [], None
    for sec, lineno, line in section_lines(text):
        if sec != cur_sec:
            cur_sec, heading, prev = sec, None, []
        if line.startswith("### "):
            heading, prev = line, []
            continue
        spans = quote_spans(line)
        for m in cr.BARE_VERSE_RE.finditer(line):
            if inside(m.start(), spans):
                continue
            book, ch, basis = infer(line, m.start(), heading, accums, prev)
            level, why = verify(text, line, m, book, ch)
            if basis == "無":
                fits = []
                for b, c in dict.fromkeys(accums):
                    lv, wy = verify(text, line, m, b, int(c))
                    if lv == "確認":
                        fits.append((b, int(c), wy))
                if len(fits) == 1:
                    book, ch, why = fits[0]
                    basis, level = "唯一吻合", "確認"
            abbr = FULL_TO_ABBR.get(book, "")
            nums = verse_numbers(m.group(0))
            rows.append({
                "path": path.relative_to(ROOT).as_posix(), "section": sec, "line": lineno, "col": m.start(),
                "kind": "節", "old": m.group(0), "context": line[max(0, m.start() - 40):m.end() + 40],
                "book": book, "chapter": ch, "basis": basis, "level": level, "why": why,
                "suggest": (proposal(m.group(0), abbr, ch, nums)
                            + (" " if re.match(r"[一-鿿]", line[m.end():m.end() + 1]) else "")) if book else "",
            })
        if sec == "定義":
            for m in re.finditer(r"本章(?:第([0-9０-９一二三四五六七八九十百零]+(?:\s*[至到\-–—、,，]\s*[0-9０-９一二三四五六七八九十百零]+)*)節)?", line):
                if inside(m.start(), spans):
                    continue
                # 定義裡的「本章」是首建時寫的，指首建章
                fa = cr.first_accumulation(text)
                book, ch = fa[0], fa[1]
                basis = "單章條目" if len(dict.fromkeys(accums)) == 1 else "首建章"
                abbr = FULL_TO_ABBR.get(book, "")
                nxt = line[m.end():m.end() + 1]
                space = " " if nxt and re.match(r"[一-鿿]", nxt) else ""
                rows.append({
                    "path": path.relative_to(ROOT).as_posix(), "section": sec, "line": lineno, "col": m.start(),
                    "kind": "本章", "old": m.group(0), "context": line[max(0, m.start() - 40):m.end() + 40],
                    "book": book, "chapter": ch, "basis": basis,
                    "level": "確認" if basis == "單章條目" else "可能", "why": "定義裡的本章",
                    "suggest": (proposal(m.group(0), abbr, ch, verse_numbers(m.group(1))) if m.group(1)
                                else f"{abbr}{ch}") + space,
                })
        if line.strip():
            prev.append(line)
    return rows


def proposal(old, abbr, ch, nums):
    seps = re.findall(r"\s*([至到\-–—、,，])\s*", old)
    if len(nums) == 1:
        return f"{abbr}{ch}:{nums[0]}"
    if all(s in "至到-–—" for s in seps) and len(nums) == 2:
        return f"{abbr}{ch}:{nums[0]}-{nums[1]}"
    return "、".join(f"{abbr}{ch}:{n}" for n in nums)


def entries_for(book, start, end):
    out = []
    for p in sorted(cr.LINK_FOLDER.rglob("*.md")):
        fa = cr.first_accumulation(p.read_text(encoding="utf-8"))
        if fa and fa[0] == book and start <= fa[1] <= end:
            out.append((fa[1], p))
    return sorted(out)


def payload_files(md_path):
    """條目對應的 .tmp yaml：首建章 entry_content 與各章 link_updates.yaml 裡寫到這個條目路徑的。"""
    rel = md_path.relative_to(ROOT).as_posix()
    name = md_path.stem
    files = []
    for y in ROOT.glob("*/.tmp/*/entry_content/*.yaml"):
        if y.stem == name:
            files.append(y)
    for y in ROOT.glob("*/.tmp/*/link_updates.yaml"):
        t = y.read_text(encoding="utf-8")
        if rel in t:
            files.append(y)
    return files


def unfold(t):
    """去掉 yaml 長字串的折行（「\」續行與換行縮排）→ (攤平的字串, 每個字在原文的位置)。"""
    out, pos, i = [], [], 0
    while i < len(t):
        m = re.match(r"\\\r?\n[ \t]*(?:\\(?= ))?", t[i:])
        if m:
            i += m.end()
            continue
        m = re.match(r"[ \t]*\r?\n[ \t]+", t[i:])
        if m:
            out.append(" ")
            pos.append(i)
            i += m.end()
            continue
        out.append(t[i])
        pos.append(i)
        i += 1
    return "".join(out), pos


def apply(decisions_path):
    decisions = json.loads(Path(decisions_path).read_text(encoding="utf-8"))
    by_path = {}
    for d in decisions:
        by_path.setdefault(d["path"], []).append(d)
    manual = []
    for rel, ds in by_path.items():
        p = ROOT / rel
        raw = p.read_bytes().decode("utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        lines = raw.split(nl)
        yaml_edits = []
        for d in sorted(ds, key=lambda d: (d["line"], -d.get("col", 0))):
            line = lines[d["line"] - 1]
            new = d.get("new") or d.get("suggest")
            if "col" in d:
                i = d["col"]
                if line[i:i + len(d["old"])] != d["old"]:
                    manual.append((rel, d, "該位置的字已經不同"))
                    continue
            else:
                spans = quote_spans(line)
                hits = [m.start() for m in re.finditer(re.escape(d["old"]), line) if not inside(m.start(), spans)]
                if len(hits) != 1:
                    manual.append((rel, d, f"該行「」外出現 {len(hits)} 次"))
                    continue
                i = hits[0]
            ctx_old = line[max(0, i - 8):i + len(d["old"]) + 6]
            lines[d["line"] - 1] = line[:i] + new + line[i + len(d["old"]):]
            ctx_new = line[max(0, i - 8):i] + new + line[i + len(d["old"]):i + len(d["old"]) + 6]
            yaml_edits.append((ctx_old, ctx_new, d))
        p.write_bytes(nl.join(lines).encode("utf-8"))
        for y in payload_files(p):
            t = y.read_bytes().decode("utf-8")
            changed = False
            for ctx_old, ctx_new, d in yaml_edits:
                norm, pos = unfold(t)
                hits = [m.start() for m in re.finditer(re.escape(ctx_old), norm)]
                if len(hits) == 1:
                    a, b = pos[hits[0]], pos[hits[0] + len(ctx_old) - 1] + 1
                    t = t[:a] + ctx_new + t[b:]
                    changed = True
                elif len(hits) > 1:
                    manual.append((y.relative_to(ROOT).as_posix(), d, f"yaml 前後文出現 {len(hits)} 次"))
            if changed:
                y.write_bytes(t.encode("utf-8"))
                print("yaml", y.relative_to(ROOT).as_posix())
        print("md  ", rel, len(ds))
    for rel, d, why in manual:
        print("人工", rel, d["line"], d["old"], "→", d.get("new") or d.get("suggest"), why)


CHANGE_OK_RE = re.compile(
    r"^(?:" + "|".join(ABBRS) + r")\d+(?:[:：]\d+(?:-\d+)?)?(?:、(?:" + "|".join(ABBRS) + r")\d+[:：]\d+(?:-\d+)?)*\s?$")


def check(rev):
    """比對 rev 與工作樹：條目改動只能是「第N節／本章」換成書卷章節，其餘列出交人工看。"""
    import difflib
    import subprocess
    names = subprocess.run(["git", "diff", "-z", "--name-only", rev, "--", "link_folder"],
                           cwd=ROOT, capture_output=True).stdout.decode("utf-8").split("\0")
    bad = 0
    for rel in [n for n in names if n]:
        old = subprocess.run(["git", "show", f"{rev}:{rel}"], cwd=ROOT, capture_output=True).stdout.decode("utf-8")
        new = (ROOT / rel).read_text(encoding="utf-8")
        sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
        for op, a1, a2, b1, b2 in sm.get_opcodes():
            if op == "equal":
                continue
            o, n = old[a1:a2], new[b1:b2]
            # 擴到完整的節號：difflib 常只換掉數字前後一兩個字
            lo = max(0, a1 - 6)
            window_old = old[lo:a2 + 4]
            ok = bool(re.search(r"第[^節]{0,12}節|本章", window_old)) and (
                CHANGE_OK_RE.match(n.strip("第節 ")) or re.fullmatch(r"[" + "".join(set("".join(ABBRS))) + r"0-9:：\-、 ]*", n))
            if not ok:
                bad += 1
                print("人工看", rel, repr(o), "→", repr(n), "…" + new[max(0, b1 - 20):b2 + 20].replace("\n", " ") + "…")
    print("非節號改動", bad, "處")


def main():
    args = sys.argv[1:]
    if args and args[0] == "--apply":
        apply(args[1])
        return
    if args and args[0] == "--check":
        check(args[1])
        return
    out = None
    if "--json" in args:
        out = args[args.index("--json") + 1]
        args = [a for a in args if a not in ("--json", out)]
    show = "--list" in args
    args = [a for a in args if a != "--list"]
    book = args[0]
    start = int(args[1]) if len(args) > 1 else 1
    end = int(args[2]) if len(args) > 2 else start if len(args) > 1 else 999
    rows = []
    for ch, p in entries_for(book, start, end):
        for r in scan(p):
            r["first"] = ch
            rows.append(r)
    count = {}
    for r in rows:
        k = r["kind"] + r["level"]
        count[k] = count.get(k, 0) + 1
    if show:
        for r in rows:
            print(f"[{r['kind']}{r['level']}/{r['basis']}] {r['path']}:{r['line']} {r['old']} → {r['suggest'] or '?'}  …{r['context']}…")
    print(f"{book} {start}-{end}：{len(rows)} 處，條目 {len({r['path'] for r in rows})} 個；"
          + "、".join(f"{k} {v}" for k, v in sorted(count.items())))
    if out:
        Path(out).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
