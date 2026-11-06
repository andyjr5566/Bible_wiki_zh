"""正文裡帶點的拉丁音譯（Po.ked、ba.Nim）對該章 STEP 原檔分類，列清單、套用決定。

python -X utf8 review_tool/stepform.py [書名 ...] [--json 輸出.json] [--summary]
  掃章節主檔「本章整理」與條目〈定義〉〈主題發展〉〈按書卷累積〉，「」、連結、網址、反引號裡的不算。
  STEP 原檔：章節主檔與累積區塊用該章 manifest 的 stepbible 檔；條目的定義與主題發展用它累積過的各章。
  分類（已經是原形的不列）：
    原形      和原形只差大小寫或重音記號（mo.Sheh → mo.sheh），直接套建議原形
    本節詞形  是 STEP Transliteration 欄的詞形（附原形、Strong、Morphology 白話、本節英文），逐句判斷
    查無      該章 STEP 原檔找不到
  線索：同句有沒有講詞形意義的字眼（連用、重複、強調、語幹名、「這個寫法」等），只是線索。
python -X utf8 review_tool/stepform.py --apply 決定.json
  決定.json：[{"path", "line", "col", "old", "new", "block"}]（--json 輸出改好 new 就能用；沒有 new 用 suggest；
  block 決定 yaml 同步哪些檔，見 apply()）。
  套用照 bareverse.py：有 col 就核對位置；同步改 .tmp 的 yaml（純文字 replace，前後文不唯一就列出交人工）。
  章節主檔同步 .tmp/第N章/chapter_content.yaml；〈按書卷累積〉改完另跑 review_tool/acc_sync.py --apply。
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "util"))

import extract_stepbible  # noqa: E402
from util import step_writing  # noqa: E402
from util.book_paths import book_directory, canonical_book_name  # noqa: E402
from util.source_excerpts import parse_manifest  # noqa: E402

BOOKS = ["創世記", "出埃及記", "利未記", "民數記", "申命記", "約書亞記"]
TOKEN_RE = re.compile(r"(?<![A-Za-z'’./\\-])['’A-Za-z]+(?:\.['’A-Za-z]+)+-?(?![A-Za-z'’./\\])")
NOT_TRANSLIT = {"e.g", "i.e", "etc", "v.s", "a.m", "p.m", "u.s", "st", "vs"}
HINT_RE = re.compile(
    r"連用|重複|疊用|強調|語幹|寫法|詞形|字形|字尾|字首|人稱|單數|複數|陰性|陽性|雙同字|不定詞|分詞|完成式|未完成式|命令|"
    r"Qal|Niphal|Piel|Pual|Hiphil|Hophal|Hithpael|Hitpael|Polel|Pilpel")
ACCUM_START_RE = re.compile(r"<!-- accumulation:([^:]+):(\d+):start -->")
ACCUM_END_RE = re.compile(r"<!-- accumulation:[^:]+:\d+:end -->")
SENT_END = "。！？；"

_STEP = {}


def step_file(book, chapter):
    manifest = book_directory(ROOT, book) / ".tmp" / f"第{chapter}章" / "source_manifest.md"
    if not manifest.is_file():
        return None
    for _label, p in parse_manifest(manifest, ROOT):
        if Path(p).name.startswith("stepbible_") and Path(p).is_file():
            return Path(p)
    return None


def step_words(book, chapter):
    key = (book, chapter)
    if key not in _STEP:
        p = step_file(book, chapter)
        words = []
        if p:
            try:
                doc = extract_stepbible.parse_rendered_markdown(p)
                words = [w for ws in doc.verses.values() for w in ws]
            except Exception:
                words = []
        _STEP[key] = words
    return _STEP[key]


def fold(t):
    """比對用：去掉重音大小寫、撇號（STEP 的 ' 是喉音字母，正文常漏寫）、字尾連字號、斜線。"""
    return t.lower().replace("’", "").replace("'", "").replace("/", "").rstrip("-")


def plain_morph(w):
    return w.morphology or w.morphology_raw


def _segments(t):
    """詞形的各種切法：整個、斜線各段、去掉字首或字尾那一段、連字號前。"""
    parts = [x for x in t.replace("\\", "").split("/") if x]
    out = {t, t.rstrip("-"), "".join(parts)}
    out.update(parts)
    for i in range(1, len(parts)):
        out.add("".join(parts[i:]))
        out.add("".join(parts[:i]))
    return {fold(x) for x in out if x}


def classify(token, chapters):
    words = [w for bc in chapters for w in step_words(*bc)]
    if not words:
        return "查無", None
    lemmas = set()
    for w in words:
        if w.lexicon_transliteration:
            lemmas.add(w.lexicon_transliteration)
            lemmas.update(w.lexicon_transliteration.split())
    if token in lemmas:
        return None, None
    ft = fold(token)
    for w in words:
        lt = w.lexicon_transliteration
        if lt and (fold(lt) == ft or ft in {fold(x) for x in lt.split()}):
            return "原形", w
    for w in words:
        if ft in _segments(w.transliteration):
            return "本節詞形", w
    return "查無", None


def sentence_at(line, pos):
    a = max(line.rfind(c, 0, pos) for c in SENT_END) + 1
    ends = [i for i in (line.find(c, pos) for c in SENT_END) if i != -1]
    return line[a:(min(ends) + 1) if ends else len(line)]


def chapter_targets(book):
    d = book_directory(ROOT, book)
    for p in sorted(d.glob("第*章.md"), key=lambda x: int(re.search(r"\d+", x.name).group())):
        ch = int(re.search(r"\d+", p.name).group())
        lines = p.read_text(encoding="utf-8").splitlines()
        inside = False
        for i, line in enumerate(lines, 1):
            if line.strip() == "## 本章整理":
                inside = True
                continue
            if inside and (line.startswith("**參考資料**") or line.startswith("## ")):
                break
            if inside:
                yield p, "本章整理", i, line, [(book, ch)]


def entry_targets(books):
    for p in sorted((ROOT / "link_folder").rglob("*.md")):
        text = p.read_text(encoding="utf-8")
        accum = [(canonical_book_name(b), int(c)) for b, c in ACCUM_START_RE.findall(text)]
        if not accum or not any(b in books for b, _c in accum):
            continue
        section, cur = None, None
        for i, line in enumerate(text.splitlines(), 1):
            if line.startswith("## "):
                section = line[3:].strip()
                continue
            m = ACCUM_START_RE.search(line)
            if m:
                cur = (canonical_book_name(m.group(1)), int(m.group(2)))
                continue
            if ACCUM_END_RE.search(line):
                cur = None
                continue
            if section in ("定義", "主題發展"):
                if accum[0][0] in books:
                    yield p, section, i, line, accum
            elif section == "按書卷累積" and cur and cur[0] in books:
                yield p, "按書卷累積", i, line, [cur]


def scan(books):
    out = []
    targets = [t for b in books for t in chapter_targets(b)] + list(entry_targets(set(books)))
    for p, block, lineno, line, chapters in targets:
        masked = step_writing._mask(line)
        for m in TOKEN_RE.finditer(masked):
            tok = m.group(0)
            if tok.lower().strip(".") in NOT_TRANSLIT or re.search(r"\.(?:md|txt|yaml|json|py|htm|html|com|org)$", tok, re.I):
                continue
            cls, w = classify(tok, chapters)
            if not cls:
                continue
            sent = sentence_at(line, m.start())
            rec = {"path": p.relative_to(ROOT).as_posix(), "block": block, "line": lineno, "col": m.start(),
                   "old": tok, "class": cls, "suggest": w.lexicon_transliteration if w else "",
                   "context": line[max(0, m.start() - 40):m.end() + 40], "hint": bool(HINT_RE.search(sent))}
            if w:
                rec.update(lemma=w.lexicon_transliteration, lemma_word=w.lexicon_word, strong=w.main_strong,
                           morph=plain_morph(w), gloss=w.gloss, ref=w.reference)
            out.append(rec)
    return out


def apply(decisions_path):
    """依區塊分批套用，yaml 只同步對應的欄位所在的檔：〈定義〉〈主題發展〉→ entry_content；
    〈按書卷累積〉→ link_updates 與 entry_content；本章整理 → chapter_content。
    （前後文只要在檔內唯一就會被換掉，不分批的話〈定義〉的改動可能誤換到 link_updates 的 summary。）"""
    import tempfile
    import bareverse

    original = bareverse.payload_files

    def files_for(block):
        def payload_files(md_path):
            files = original(md_path)
            if block in ("定義", "主題發展"):
                files = [f for f in files if f.parent.name == "entry_content"]
            elif block == "本章整理":
                files = []
            m = re.search(r"第(\d+)章\.md$", md_path.name)
            if m and md_path.parent.parent == ROOT:
                y = md_path.parent / ".tmp" / f"第{m.group(1)}章" / "chapter_content.yaml"
                if y.is_file():
                    files.append(y)
            return files
        return payload_files

    decisions = json.loads(Path(decisions_path).read_text(encoding="utf-8"))
    groups = {}
    for d in decisions:
        groups.setdefault(d.get("block", ""), []).append(d)
    for block, ds in groups.items():
        bareverse.payload_files = files_for(block)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(ds, f, ensure_ascii=False)
        bareverse.apply(f.name)
        Path(f.name).unlink()
    bareverse.payload_files = original
    print("〈按書卷累積〉有改的條目，接著跑：python -X utf8 review_tool/acc_sync.py --apply <條目.md ...>")


def main(argv):
    if argv[:1] == ["--apply"]:
        sys.path.insert(0, str(ROOT / "review_tool"))
        apply(argv[1])
        return
    out_json = None
    if "--json" in argv:
        i = argv.index("--json")
        out_json = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    summary = "--summary" in argv
    books = [canonical_book_name(a) for a in argv if not a.startswith("--")] or BOOKS
    recs = scan(books)
    if out_json:
        Path(out_json).write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
    if not summary:
        for r in recs:
            print(f"{r['path']}:{r['line']} [{r['block']}] {r['class']} {r['old']} → {r['suggest'] or '?'}"
                  f"{' ※線索' if r['hint'] else ''}  …{r['context']}…")
    c = Counter((r["path"].split("/")[0] if not r["path"].startswith("link_folder") else "條目", r["class"]) for r in recs)
    by_book = Counter()
    for r in recs:
        by_book[r["class"]] += 1
    print(f"合計 {len(recs)} 處：" + "、".join(f"{k} {v}" for k, v in by_book.most_common())
          + f"；有線索 {sum(r['hint'] for r in recs)}")
    for k in sorted(c):
        print(f"  {k[0]} {k[1]} {c[k]}")


if __name__ == "__main__":
    main(sys.argv[1:])
