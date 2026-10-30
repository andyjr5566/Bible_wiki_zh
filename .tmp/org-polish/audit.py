#!/usr/bin/env python3
"""audit.py <書名> <起章> <迄章> [--no-quote]

依 GOAL.md 的標準，逐章驗收「本章整理」，只讀不寫（除了輸出檔）。
輸出：
  audit_<書名>_<起>-<迄>.txt   每章一行的摘要表
  audit_<書名>_<起>-<迄>.json  每章每項的詳細位置

項目（代號）：
  LONG   段落過長（散文段、說明框內的段、清單項 > 170 字）
  MULTI  一段裡同時點名 2 家以上來源（CT／GT／KC／BH）且超過 110 字，疑似多家擠在同一段
  BOLD   粗體 ** 或高亮 == 在同一段內不成對
  STYLE  AI 腔、對仗（不是X而是Y）、誇飾、編輯口吻、版本註記（已排除「」內的來源原文）
  PRON   KC 或 BH 後面出現「牠」
  BARE   疑似只剩出處、沒有內容的短句（交給人判斷）
  QUOTE  「」引句閘門（--min-chars 2）未過
  SYNC   chapter_content.yaml 與主檔的本章整理不一致
  LINK   連結目標不在本章可連清單
  ATTR   掛名可疑：CT／GT 後面的「逐字引句」在該家的原檔找不到（可能張冠李戴，需人回查）
"""
import json
import re
import subprocess
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D))
import org_tool as ot  # noqa: E402

sys.path.insert(0, str(ot.ROOT / "util"))
from check_quote_fidelity import normalize  # noqa: E402

BOOK_EN = {"創世記": "genesis", "出埃及記": "exodus", "利未記": "leviticus", "民數記": "numbers", "申命記": "deuteronomy", "約書亞記": "joshua", "士師記": "judges", "路得記": "ruth"}
_RAW_CACHE = {}


def raw_norm(book, ch, label):
    key = (book, ch, label)
    if key not in _RAW_CACHE:
        en = BOOK_EN.get(book)
        name = {"CT": f"ccbiblestudy_CT_{en}_{ch}.txt", "GT": f"ccbiblestudy_GT_{en}_{ch}.txt"}.get(label)
        path = ot.ROOT / "raw_data" / name if name else None
        _RAW_CACHE[key] = normalize(path.read_text(encoding="utf-8", errors="ignore")) if path and path.is_file() else None
    return _RAW_CACHE[key]

SRC = re.compile(r"(?<![A-Za-z])(CT|GT|KC|BH)(?![A-Za-z])")
STYLE_PATTERNS = [
    ("對仗", r"不是[^。；\n]{1,40}而是|並不是[^。；\n]{1,40}而是|不只是[^。；\n]{1,20}更是"),
    ("AI腔", r"值得注意的是|值得一提的是|更值得注意|值得記住|最值得|讓我們|這提醒我們|這體現了|這反映了"),
    ("編輯口吻", r"我們不能|我們必須|我們不需要|我們需要|我們應該|不宜壓平|詳見|不替讀者"),
    ("版本註記", r"舊版|本次維護|先前版本|應並陳"),
    ("誇飾", r"一針見血|說得(最|更|很)(直接|清楚|透徹|短|白|直白|準|生動|精采|漂亮|深)|極其|生動地|最扎|很扎|最漂亮|極好|很傳神|最精準|非常重要"),
]


def strip_markup(s):
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    return s.replace("**", "").replace("==", "")


def drop_quotes(s):
    return re.sub(r"「[^」]*」", "「」", s)


def paragraphs(text):
    """回傳 [(類型, 內容)]，類型：para／callout／item。標題、表格、圖不算。"""
    out = []
    for kind, content in ot.blocks_of(text):
        if kind == "para":
            out.append(("para", content))
        elif kind == "list":
            for ln in content.splitlines():
                m = re.match(r"^\s*(?:[-*]|\d+\.)\s+(.*)$", ln)
                if m:
                    out.append(("item", m.group(1)))
        elif kind == "quote":
            cur = []
            lines = content.splitlines()
            for ln in lines[1:]:
                body = re.sub(r"^>\s?", "", ln)
                if body.strip() == "":
                    if cur:
                        out.append(("callout", " ".join(cur)))
                        cur = []
                elif body.startswith(("|", "```")):
                    if cur:
                        out.append(("callout", " ".join(cur)))
                        cur = []
                elif re.match(r"^(?:[-*]|\d+\.)\s+", body):
                    if cur:
                        out.append(("callout", " ".join(cur)))
                        cur = []
                    out.append(("item", re.sub(r"^(?:[-*]|\d+\.)\s+", "", body)))
                else:
                    cur.append(body)
            if cur:
                out.append(("callout", " ".join(cur)))
    return out


def split_sentences(plain):
    return [x for x in re.split(r"(?<=[。！？])", plain) if x.strip()]


def check_para(typ, content, book, ch):
    """回傳 [(代號, 說明)]。typ：para／callout／item。"""
    out = []
    plain = strip_markup(content)
    def _drop_en(m):
        body = m.group(1)
        return "" if body and sum(c.isascii() for c in body) / len(body) > 0.7 else m.group(0)
    # 希伯來字注記、英文原句（照規定附在「」裡的 KC／BH 英文）不算讀者要讀的字數
    n = ot.vislen(re.sub(r"「([^」]*)」", _drop_en, re.sub(r"（[^）]*[֐-׿][^）]*）", "", content)))
    head = plain[:28]
    if n > 190:
        out.append(("LONG", f"{n}字｜{head}…"))
    if typ != "item" and n > 110:
        sents = [x for x in split_sentences(plain) if SRC.search(x)]
        sets = [frozenset(SRC.findall(x)) for x in sents]
        union = set().union(*sets) if sets else set()
        if len(sents) >= 2 and len(union) >= 2 and any(a != b and not (a <= b or b <= a) for a in sets for b in sets):
            out.append(("MULTI", f"{'/'.join(sorted(union))}｜{n}字｜{head}…"))
    if content.count("**") % 2 or content.count("==") % 2:
        out.append(("BOLD", f"{head}…"))
    outside = drop_quotes(plain)
    for name, pat in STYLE_PATTERNS:
        m = re.search(pat, outside)
        if m:
            out.append(("STYLE", f"{name}「{m.group(0)}」｜{head}…"))
    if re.search(r"(KC|BH)[^。；，]{0,12}牠", outside):
        out.append(("PRON", f"{head}…"))
    for m in re.finditer(r"(CT|GT)(?![A-Za-z])(?:(?!(?<![A-Za-z])(?:CT|GT|KC|BH)(?![A-Za-z]))[^「」]){0,40}「([^」]{8,})」", plain):
        label, q = m.group(1), m.group(2)
        corpus = raw_norm(book, ch, label)
        if corpus is None:
            continue
        for seg in re.split(r"……|…|⋯+|\.{3,}|／", q):
            nseg = normalize(seg)
            if len(nseg) >= 6 and nseg not in corpus:
                out.append(("ATTR", f"{label}｜{seg[:40]}"))
                break
    if typ in ("para", "callout") and n < 50 and SRC.search(plain) and not plain.rstrip().endswith(("：", ":")):
        if re.search(r"進一步|同說|同樣|相同|也(?:說|指出|提到|引)|亦|則說|另指|並引|引用|討論|探討|一致", plain) and not re.search(r"「[^」]{6,}」", plain):
            out.append(("BARE", f"{n}字｜{plain}"))
    return out


def audit_chapter(book, ch, with_quote=True):
    res = {"LONG": [], "MULTI": [], "BOLD": [], "STYLE": [], "PRON": [], "BARE": [], "QUOTE": [], "SYNC": [], "LINK": [], "ATTR": []}
    org_yaml, org_md, _ = ot.current_org(book, ch)
    if org_yaml != org_md:
        res["SYNC"].append("yaml 與主檔的本章整理不一致")
    allowed = set(ot.allowed_links(ot.paths(book, ch)[2]))
    for m in re.finditer(r"\[\[([^\]|\n]+)(?:\|[^\]\n]*)?\]\]", org_md):
        if m.group(1) not in allowed and m.group(1) not in res["LINK"]:
            res["LINK"].append(m.group(1))
    for typ, content in paragraphs(org_md):
        for code, msg in check_para(typ, content, book, ch):
            res[code].append(msg)
    if with_quote:
        try:
            r = subprocess.run([sys.executable, "util/check_quote_fidelity.py", book, str(ch), "--min-chars", "2"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ot.ROOT), timeout=300)
            link_text = "\n".join(re.findall(r"\[\[([^\]]+)\]\]", org_md))
            for ln in r.stdout.splitlines():
                if "（本章整理）：" in ln:
                    q = ln.split("（本章整理）：", 1)[1].strip()
                    if q not in link_text:
                        res["QUOTE"].append(q[:60])
        except Exception as exc:  # noqa: BLE001
            res["QUOTE"].append(f"閘門執行失敗：{exc}")
    return res


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    book, a, b = args[0], int(args[1]), int(args[2])
    with_quote = "--no-quote" not in sys.argv
    results = {}
    lines = [f"{'章':<4}" + "".join(f"{k:<7}" for k in ("LONG", "MULTI", "BOLD", "STYLE", "PRON", "BARE", "QUOTE", "SYNC", "LINK", "ATTR")) + "判定"]
    for ch in range(a, b + 1):
        try:
            r = audit_chapter(book, ch, with_quote)
        except Exception as exc:  # noqa: BLE001
            lines.append(f"{ch:<4}審核失敗：{exc}")
            continue
        results[ch] = r
        hard = [k for k in ("LONG", "MULTI", "BOLD", "STYLE", "PRON", "QUOTE", "SYNC", "LINK", "ATTR") if r[k]]
        verdict = "不及格：" + "、".join(hard) if hard else ("待人判斷：BARE" if r["BARE"] else "及格")
        lines.append(f"{ch:<4}" + "".join(f"{len(r[k]):<7}" for k in ("LONG", "MULTI", "BOLD", "STYLE", "PRON", "BARE", "QUOTE", "SYNC", "LINK", "ATTR")) + verdict)
    stem = f"audit_{book}_{a}-{b}"
    (D / f"{stem}.txt").write_text("\n".join(lines), encoding="utf-8")
    (D / f"{stem}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
