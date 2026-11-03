"""重點改版的逐章工作表：python review_tool/focus_tasks.py <書名> [--write]

依 rewrite_focus_<書名>.md 的 E2、E3 名單與 check_readability 的即時數字，列出每章要做的：
- A：缺導覽段、本章整理 JARGON、SAYLIST、FOOTNOTE（每章完成條件）
- E：首建於該章的條目——E1（E-STYLE）、E2／E3（清單點名的）、E4（E-JARGON）
--write 會把表寫進 rewrite_focus_<書名>.md 的〈逐章工作表〉一節（整節重寫）。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from util import check_readability as cr  # noqa: E402

ABBR = {"出埃及記": "出", "利未記": "利", "民數記": "民", "申命記": "申", "約書亞記": "書"}
SECTION = "## 逐章工作表"


def named_entries(text, heading):
    """清單裡某個 ### 小節點名的條目（表格第一欄或頓號清單）。"""
    m = re.search(rf"^### {re.escape(heading)}.*?$(.*?)(?=^### |^## |\Z)", text, re.S | re.M)
    if not m:
        return set()
    body = m.group(1)
    names = set(re.findall(r"^\| ([^|/\n]+/[^|\n]+?) \|", body, re.M))
    for chunk in re.findall(r"^((?:[^\n|#>]*?[一-龥A-Za-z]+/[^\n]+))$", body, re.M):
        for part in re.split(r"[、，]", chunk):
            part = part.strip().rstrip("。")
            if re.fullmatch(r"[一-龥]+/.+", part):
                names.add(part)
    return {n.strip() for n in names}


def main():
    book = sys.argv[1]
    write = "--write" in sys.argv
    ab = ABBR[book]
    focus = ROOT / f"rewrite_focus_{book}.md"
    text = focus.read_text(encoding="utf-8")
    e2 = named_entries(text, "E2")
    e3 = named_entries(text, "E3")

    by_ch = {}
    for p in sorted(cr.LINK_FOLDER.rglob("*.md")):
        t = p.read_text(encoding="utf-8")
        fa = cr.first_accumulation(t)
        if not fa or fa[0] != book:
            continue
        name = p.relative_to(cr.LINK_FOLDER).with_suffix("").as_posix()
        r = cr.audit_entry(t)
        tags = []
        if r["E-STYLE"]:
            tags.append("E1")
        if name in e2:
            tags.append("E2")
        if name in e3:
            tags.append("E3")
        if r["E-JARGON"]:
            tags.append(f"E4×{len(r['E-JARGON'])}")
        if tags:
            by_ch.setdefault(fa[1], []).append((name, tags))

    rows = []
    for path in cr.chapter_paths(book):
        n = int(re.search(r"第(\d+)章", path.name).group(1))
        org = cr.organization_of(path.read_text(encoding="utf-8"))
        a = []
        if org is not None:
            r = cr.audit_organization(org)
            if not r["lead"]:
                a.append("導覽段")
            if r["jargon"]:
                a.append(f"JARGON×{len(r['jargon'])}")
            if r["saylist"]:
                a.append(f"SAYLIST×{len(r['saylist'])}")
            if r["footnote"]:
                a.append(f"FOOTNOTE×{len(r['footnote'])}")
        ents = by_ch.get(n, [])
        if a or ents:
            rows.append((n, a, ents))

    out = [SECTION, "",
           f"由 `python review_tool/focus_tasks.py {book} --write` 產生；做完一章重跑，該章就會從表上消失。",
           "A＝每章完成條件（本章整理）；E＝首建於該章、要修的條目（E1 AI 腔、E2 定義太短、E3 概念條目定義寫成故事、E4 STEP 欄位名）。",
           "B 組（來源當主語）不在本表，見上方〈B 建議〉。", "",
           "| 章 | A | E 條目 |", "|---|---|---|"]
    for n, a, ents in rows:
        e = "<br>".join(f"{nm}（{'、'.join(tg)}）" for nm, tg in ents) or "—"
        out.append(f"| {ab}{n} | {'、'.join(a) or '—'} | {e} |")
    out.append("")
    table = "\n".join(out)
    print(table)
    print(f"共 {len(rows)} 章；E2 名單 {len(e2)}、E3 名單 {len(e3)}", file=sys.stderr)
    if write:
        if SECTION in text:
            text = re.sub(rf"^{re.escape(SECTION)}\n.*?(?=^## |\Z)", table + "\n", text, count=1, flags=re.S | re.M)
        else:
            text = text.replace("## 進度", table + "\n## 進度", 1)
        focus.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
