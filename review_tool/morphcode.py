"""正文裡的 STEP 詞形代碼（HNpf、HTd/Ncmsa、HVqp3ms）與動詞語幹名（Qal、Hiphil……）：列清單、附 STEP 英文展開。

python -X utf8 review_tool/morphcode.py [書名 ...] [--json 輸出.json] [--summary]
  掃描範圍與 stepform.py 相同（章節主檔「本章整理」、條目〈定義〉〈主題發展〉〈按書卷累積〉；「」、連結、網址、反引號不算）。
  類別：
    代碼      詞形代碼，附 STEP 原檔 Morphology 欄的英文展開（全庫 STEP 檔查得到的第一個）；要改成白話
    語幹首見  這個章節主檔或條目裡第一次出現的語幹名；next 欄位是後面 30 字，看有沒有接白話說明
    語幹      之後再出現的語幹名（不必重複說明，只計數）
  語幹說明只取 STEP Morphology 欄的英文（例：Hiphil (Causative/declarative, Active)），不自己補文法知識。
python -X utf8 review_tool/morphcode.py --apply 決定.json   同 stepform.py --apply
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "review_tool"))

import stepform  # noqa: E402
from util import step_writing  # noqa: E402
from util.book_paths import canonical_book_name  # noqa: E402

CODE_RE = re.compile(
    r"(?<![A-Za-z0-9/])H(?:[A-Z][A-Za-z0-9]*|[a-z][A-Za-z0-9]*(?=/))(?:/[A-Za-z0-9]+)*(?![A-Za-z0-9/])")
STEMS = ["Hithpael", "Hitpael", "Hithpolel", "Hishtaphel", "Hiphil", "Hophal", "Niphal", "Nithpael",
         "Piel", "Pual", "Polel", "Pilpel", "Pilel", "Poel", "Qal"]
STEM_RE = re.compile(r"(?<![A-Za-z])(" + "|".join(STEMS) + r")(?![A-Za-z])")
STEM_DESC_RE = re.compile(r"(" + "|".join(STEMS) + r") \(([^)]*)\)")

_CODES, _STEM_DESC = {}, {}


def load_step_tables():
    if _CODES:
        return
    for p in sorted((ROOT / "raw_data").glob("stepbible_*.txt")):
        for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.startswith("| ") or " — " not in line:
                continue
            cells = [c.strip() for c in line.split("|")]
            if len(cells) < 8:
                continue
            morph = cells[6]
            if " — " not in morph:
                continue
            code, desc = morph.split(" — ", 1)
            _CODES.setdefault(code.strip(), desc.strip())
            for m in STEM_DESC_RE.finditer(desc):
                _STEM_DESC.setdefault(m.group(1), f"{m.group(1)} ({m.group(2)})")


def looks_like_code(tok):
    # 要有小寫字母或數字（排除 HB、HEB 這類縮寫），而且 STEP 真的有這個代碼或其中一段
    if not re.search(r"[a-z0-9]", tok[1:]):
        return False
    return tok in _CODES or any(part in _CODES or ("H" + part) in _CODES for part in tok.split("/"))


def scan(books):
    load_step_tables()
    out = []
    targets = [t for b in books for t in stepform.chapter_targets(b)] + list(stepform.entry_targets(set(books)))
    seen_stem = set()
    for p, block, lineno, line, _chapters in targets:
        masked = step_writing._mask(line)
        rel = p.relative_to(ROOT).as_posix()
        for m in CODE_RE.finditer(masked):
            tok = m.group(0)
            if not looks_like_code(tok):
                continue
            out.append({"path": rel, "block": block, "line": lineno, "col": m.start(), "old": tok, "class": "代碼",
                        "expand": _CODES.get(tok, " + ".join(_CODES.get(x, _CODES.get("H" + x, "?")) for x in tok.split("/"))),
                        "context": line[max(0, m.start() - 40):m.end() + 40]})
        for m in STEM_RE.finditer(masked):
            stem = m.group(1)
            first = (rel, stem) not in seen_stem
            seen_stem.add((rel, stem))
            out.append({"path": rel, "block": block, "line": lineno, "col": m.start(), "old": stem,
                        "class": "語幹首見" if first else "語幹", "expand": _STEM_DESC.get(stem, ""),
                        "next": line[m.end():m.end() + 30], "context": line[max(0, m.start() - 40):m.end() + 40]})
    return out


EXPLAINED_RE = re.compile(r"^\s*[（(][^）)]*[一-鿿]")


def main(argv):
    if argv[:1] == ["--apply"]:
        stepform.apply(argv[1])
        return
    out_json = None
    if "--json" in argv:
        i = argv.index("--json")
        out_json = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    summary = "--summary" in argv
    books = [canonical_book_name(a) for a in argv if not a.startswith("--")] or stepform.BOOKS
    recs = scan(books)
    for r in recs:
        if r["class"] == "語幹首見":
            r["explained"] = bool(EXPLAINED_RE.match(r["next"]))
    if out_json:
        Path(out_json).write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
    if not summary:
        for r in recs:
            if r["class"] == "語幹":
                continue
            flag = "" if r["class"] == "代碼" else ("（已有說明）" if r["explained"] else "（缺說明）")
            print(f"{r['path']}:{r['line']} [{r['block']}] {r['class']}{flag} {r['old']} = {r['expand']}  …{r['context']}…")
    c = Counter(r["class"] for r in recs)
    miss = sum(1 for r in recs if r["class"] == "語幹首見" and not r["explained"])
    print(f"代碼 {c['代碼']}；語幹名 {c['語幹首見'] + c['語幹']}（首見 {c['語幹首見']}，首見缺白話說明 {miss}）")


if __name__ == "__main__":
    main(sys.argv[1:])
