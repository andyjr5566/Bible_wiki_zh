#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""轉述掛名與絕對說法的查核閘門（pending_focus_prompt.md 階段 A2）。

背景：check_quote_fidelity 只比對「」裡的逐字引句；「X 說……」「……（BH）」這種轉述從來沒有回原檔
核對。出15 寫「聖經第一首歌」，但創4:23-24 已有拉麥之歌；〈羔羊之歌〉掛了 BH 沒說過的話、
把 KC 出14 的話搬到出15——這些都是轉述，閘門全綠。

做法分三步，模型只負責「判斷」，證據一律由程式驗：
  1. retrieve：抽出 payload（chapter_content.yaml、entry_content/*.yaml）裡「」外掛了來源的句子，
     到該來源的本章 raw 找最接近的段落（中文來源用字元二元組重疊；英文來源用 embedding，
     端點不通時退回字詞重疊），寫成 claims_packet.md。
  2. judge：逐句判「支持／不支持」，必須回傳 raw 裡的逐字原句與行號。可交模型（--runner claude），
     也可由寫作者照 claims_packet.md 手填 claims_receipt.json（--runner manual 只產生空白回執）。
  3. check：每一句都要有回執、判「支持」，且回執的原句由程式在掛名來源的本章 raw 裡驗到；
     缺回執、判不支持、原句驗不到都列出。run_chapter_manual check 對新章當 error、已完成的章做勘誤當 warning。

另有絕對說法的經文反例檢查（counterexamples）：句子說某人、某地、某詞「第一次／首次／唯一……」時，
在 raw_scripture 找本章以前（「唯一」找全本聖經其他章）有沒有同一個詞，有就列出，交寫作者對經文判斷。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from util.book_paths import BOOKS, book_directory, canonical_book_name  # noqa: E402
from util.check_quote_fidelity import normalize  # noqa: E402
from util.source_excerpts import parse_manifest  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

PACKET_NAME = "claims_packet.md"
RECEIPT_NAME = "claims_receipt.json"

# 「」外的來源標記。GT 的子來源（書名、作者）都在 GT 原檔裡。
SOURCE_RE = re.compile(
    r"CT|GT|KC|BH|KingComments|BibleHub|《[^》]{1,30}》|丁良才|黃迦勒|周安娜|雷氏|丁道爾|啟導本|精讀本|串珠|李道生|馬唐納|馬有藻")
SOURCE_FILE_PREFIX = {"CT": "ccbiblestudy_CT_", "KC": "kingcomments_", "BH": "biblehub_study_",
                      "KingComments": "kingcomments_", "BibleHub": "biblehub_study_"}
ENGLISH_PREFIXES = ("kingcomments_", "biblehub_study_")
ABSOLUTE_RE = re.compile(r"聖經.{0,6}?(?:第一|頭一|首次|唯一|最早)|第一次|頭一次|首次|最早|唯一|從未|從來沒有")
QUOTE_RE = re.compile(r"「(?:[^「」]|『[^『』]*』)*」")
SHORT_QUOTE_RE = re.compile(r"「([^「」『』]{2,8})」|『([^『』]{2,8})』")
WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
SKIP_KEYS = {"sources", "references", "name", "aliases", "surfaces", "related_entries",
             "secondary_types", "type", "status", "verses", "knowledge_nodes"}
VERDICTS = ("支持", "不支持")


# --------------------------------------------------------------------------- #
# 句子
# --------------------------------------------------------------------------- #
def plain(text: str) -> str:
    text = WIKILINK_RE.sub(lambda m: m.group(2) or m.group(1), str(text))
    return text.replace("**", "").replace("==", "")


def outside_quotes(text: str) -> str:
    return QUOTE_RE.sub("「」", text)


def split_sentences(text: str):
    """依「。！？」與換行切句，不切在「」裡；句尾單獨的（出處）跟著前一句。"""
    out = []
    for line in str(text).splitlines():
        line = re.sub(r"^\s*(?:>\s*)?(?:[-*]\s+|\d+[.、]\s*)?", "", line).strip()
        if not line or line.startswith(("#", "|", "```", "<!--")):
            continue
        buf, depth = [], 0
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


def sources_of(sentence: str) -> list[str]:
    return sorted(set(SOURCE_RE.findall(outside_quotes(plain(sentence)))))


def sentence_key(sentence: str) -> str:
    return hashlib.sha1(normalize(sentence).encode("utf-8")).hexdigest()[:16]


def _strings(value, key=None):
    if isinstance(value, dict):
        for k, v in value.items():
            if k not in SKIP_KEYS:
                yield from _strings(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v, key)
    elif isinstance(value, str):
        yield key, value


def payload_paths(tmp: Path) -> list[Path]:
    paths = [tmp / "chapter_content.yaml"]
    entry_dir = tmp / "entry_content"
    if entry_dir.is_dir():
        paths.extend(sorted(entry_dir.glob("*.yaml")))
    return [p for p in paths if p.is_file()]


def attributed_claims(tmp: Path):
    """payload 裡「」外掛了來源的句子：[(檔名, 欄位, 句子, 來源)]，同一句只列一次。"""
    seen, out = set(), []
    for path in payload_paths(tmp):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        for key, text in _strings(data):
            for sent in split_sentences(text):
                srcs = sources_of(sent)
                k = sentence_key(sent)
                if srcs and k not in seen:
                    seen.add(k)
                    out.append((path.name, key, sent, srcs))
    return out


def absolute_claims(tmp: Path):
    seen, out = set(), []
    for path in payload_paths(tmp):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        for key, text in _strings(data):
            for sent in split_sentences(text):
                if ABSOLUTE_RE.search(outside_quotes(plain(sent))) and sentence_key(sent) not in seen:
                    seen.add(sentence_key(sent))
                    out.append((path.name, key, sent))
    return out


# --------------------------------------------------------------------------- #
# 來源檔
# --------------------------------------------------------------------------- #
def chapter_tmp(book: str, chapter: int, root: Path = ROOT) -> Path:
    return book_directory(root, canonical_book_name(book)) / ".tmp" / f"第{int(chapter)}章"


def manifest_files(tmp: Path, root: Path = ROOT) -> list[Path]:
    manifest = tmp / "source_manifest.md"
    if not manifest.is_file():
        return []
    return [Path(p) for _label, p in parse_manifest(manifest, root) if Path(p).is_file()]


def files_for(sources, files):
    """掛名對應的本章 raw 檔。書名與作者都是 GT 的子來源。"""
    chosen = []
    for src in sources:
        prefix = SOURCE_FILE_PREFIX.get(src, "ccbiblestudy_GT_")
        chosen.extend(f for f in files if f.name.startswith(prefix) and f not in chosen)
    return chosen


_LINES = {}


def file_lines(path: Path):
    key = str(path)
    if key not in _LINES:
        _LINES[key] = path.read_text(encoding="utf-8", errors="ignore").splitlines() if path.is_file() else []
    return _LINES[key]


def _bigrams(text: str):
    t = re.sub(r"[\s\W_]+", "", normalize(text))
    return {t[i:i + 2] for i in range(len(t) - 1)}


def _words(text: str):
    return {w.lower() for w in re.findall(r"[A-Za-z]{4,}|\d+", text)}


def _strip_labels(sentence: str) -> str:
    return SOURCE_RE.sub("", outside_quotes(plain(sentence)))


def lexical_candidates(sentence: str, path: Path, top: int = 3):
    lines = file_lines(path)
    english = path.name.startswith(ENGLISH_PREFIXES)
    probe = _words(sentence) if english else _bigrams(_strip_labels(sentence))
    if not probe:
        return []
    scored = []
    for i, line in enumerate(lines):
        if len(line.strip()) < 8:
            continue
        grams = _words(line) if english else _bigrams(line)
        score = len(probe & grams) / (len(probe) or 1)
        if score:
            scored.append((score, i + 1))
    scored.sort(reverse=True)
    return [(ln, round(s, 2)) for s, ln in scored[:top]]


def _cos(a, b):
    num = sum(x * y for x, y in zip(a, b))
    den = (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5)
    return num / den if den else 0.0


def embedding_candidates(pairs, top: int = 3):
    """英文來源：[(句子, 檔)] → {(句子, 檔): [(行號, 分數)]}。每個檔的段落只算一次向量、
    所有句子一次送出（端點有限流）。端點不通時回 None，由呼叫端退回字詞重疊。"""
    try:
        from util import model_client
    except Exception:
        return None
    paths = list(dict.fromkeys(p for _s, p in pairs))
    sentences = list(dict.fromkeys(s for s, _p in pairs))
    try:
        passages = {}
        for path in paths:
            lines = file_lines(path)
            idx = [i for i, line in enumerate(lines) if len(line.strip()) >= 40]
            vecs = model_client.embed_texts([lines[i][:2000] for i in idx], input_type="passage") if idx else []
            passages[path] = list(zip(idx, vecs))
        qvecs = dict(zip(sentences, model_client.embed_texts(
            [_strip_labels(s) for s in sentences], input_type="query")))
    except Exception:
        return None
    out = {}
    for sent, path in pairs:
        scored = sorted(((_cos(qvecs[sent], v), i) for i, v in passages[path]), reverse=True)
        out[(sent, path)] = [(i + 1, round(sc, 3)) for sc, i in scored[:top]]
    return out


# --------------------------------------------------------------------------- #
# 回執
# --------------------------------------------------------------------------- #
def load_receipt(tmp: Path) -> dict:
    path = tmp / RECEIPT_NAME
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8")) or {}
    except json.JSONDecodeError:
        return {}


def quote_in_file(quote: str, path: Path, line: int | None = None) -> bool:
    q = normalize(quote)
    if len(q) < 6:
        return False
    lines = file_lines(path)
    if line:
        window = normalize("".join(lines[max(0, line - 4):line + 3]))
        if q in window:
            return True
    return q in normalize("".join(lines))


def verify_item(item: dict, allowed: list[Path], root: Path = ROOT) -> str | None:
    """回傳問題描述；沒問題回 None。"""
    if item.get("verdict") not in VERDICTS:
        return "回執的 verdict 不是「支持／不支持」"
    if item["verdict"] != "支持":
        return "判定不支持：" + str(item.get("note") or "")[:80]
    rel = str(item.get("file") or "")
    path = (root / rel).resolve()
    if path not in {p.resolve() for p in allowed}:
        return f"佐證檔 {rel or '（空）'} 不是掛名來源的本章 raw"
    if not quote_in_file(str(item.get("quote") or ""), path, int(item.get("line") or 0) or None):
        return f"佐證原句在 {path.name} 驗不到"
    return None


def issues(book: str, chapter: int, root: Path = ROOT, limit: int = 30):
    """check 用：(訊息清單, 總筆數)。"""
    tmp = chapter_tmp(book, chapter, root)
    files = manifest_files(tmp, root)
    receipt = load_receipt(tmp)
    messages, total = [], 0
    for fname, key, sent, srcs in attributed_claims(tmp):
        item = receipt.get(sentence_key(sent))
        allowed = files_for(srcs, files)
        problem = "沒有查核回執" if item is None else verify_item(item, allowed, root)
        if problem:
            total += 1
            if len(messages) < limit:
                messages.append(f"{fname}（{key}）{problem}：{sent[:60]}")
    return messages, total


# --------------------------------------------------------------------------- #
# 經文反例
# --------------------------------------------------------------------------- #
# 「唯一」只在「聖經……唯一」時才查（「唯一真神」不是對經文出現次數的主張）
ABS_TAIL_RE = re.compile(
    r"(?:聖經.{0,6}?(?:第一|頭一|首次|唯一|最早)|第一次|頭一次|首次|最早)"
    r"(?:次|首|個|位|場|件|座|篇|處)?([^\s，。；：、（）「」『』\[\]|]{1,12})")


def _terms(sentence: str):
    terms = []
    text = plain(sentence)
    for m in ABS_TAIL_RE.finditer(outside_quotes(text)):
        tail = re.sub(r"^(?:的|提到|記載|出現|聽到有人|聽到|有人)+", "", m.group(1))
        if 1 <= len(tail) <= 4:
            terms.append(tail)
        terms.extend(tail[-n:] for n in (3, 2) if len(tail) > n)
    for m in WIKILINK_RE.finditer(sentence):
        terms.append((m.group(2) or m.group(1)).split("（")[0])
    for m in SHORT_QUOTE_RE.finditer(sentence):
        terms.append(m.group(1) or m.group(2))
    return [t for t in dict.fromkeys(terms) if 1 <= len(t) <= 8 and t[0] not in "的為了是" and t[-1] not in "的為了"]


def _scripture_chapters(root: Path):
    for book in BOOKS:
        d = root / "raw_scripture" / book
        if not d.is_dir():
            continue
        for p in sorted(d.glob("第*章.txt"), key=lambda x: int(re.search(r"\d+", x.name).group())):
            yield book, int(re.search(r"\d+", p.name).group()), p


def counterexamples(book: str, chapter: int, root: Path = ROOT, per_term: int = 3):
    """[(句子, 詞, [「書卷 章」…])]：「第一次／首次／最早」找本章以前；「唯一／從未」找其他各章。"""
    book = canonical_book_name(book)
    order = {b: i for i, b in enumerate(BOOKS)}
    here = (order.get(book, 0), int(chapter))
    chapters = list(_scripture_chapters(root))
    out = []
    for _fname, _key, sent in absolute_claims(chapter_tmp(book, chapter, root)):
        before_only = not re.search(r"唯一|從未|從來沒有", sent)
        for term in _terms(sent):
            hits = []
            for b, c, p in chapters:
                pos = (order[b], c)
                if pos == here or (before_only and pos > here):
                    continue
                if term in p.read_text(encoding="utf-8", errors="ignore"):
                    hits.append(f"{b}{c}")
                    if len(hits) >= per_term:
                        break
            if hits:
                out.append((sent, term, hits))
    return out


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def cmd_retrieve(args):
    tmp = chapter_tmp(args.book, args.chapter)
    files = manifest_files(tmp)
    lines = [f"# 轉述掛名查核材料：{canonical_book_name(args.book)} 第{args.chapter}章", "",
             "每句判「支持／不支持」，回執寫進 claims_receipt.json（鍵＝key），"
             "支持必須附掛名來源本章 raw 的逐字原句與行號。", ""]
    claims = attributed_claims(tmp)
    english = [(sent, path) for _f, _k, sent, srcs in claims for path in files_for(srcs, files)
               if path.name.startswith(ENGLISH_PREFIXES)]
    embedded = None if args.no_embedding or not english else embedding_candidates(english)
    for fname, key, sent, srcs in claims:
        lines += [f"## {sentence_key(sent)}", f"- 出處欄位：{fname}（{key}）", f"- 句子：{sent}",
                  f"- 掛名：{'、'.join(srcs)}"]
        for path in files_for(srcs, files):
            cands = (embedded or {}).get((sent, path))
            if cands is None:
                cands = lexical_candidates(sent, path)
            for ln, score in cands:
                text = file_lines(path)[ln - 1].strip()
                lines.append(f"  - raw_data/{path.name}:{ln}（{score}）{text[:300]}")
        lines.append("")
    out = tmp / PACKET_NAME
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(claims)} 句 → {out}")
    return 0


JUDGE_PROMPT = """你是查核員。下面每一句研經文字都掛了某一家註釋當出處，後面附了那一家本章原檔裡最接近的段落（檔名:行號）。
逐句判斷：那一家原檔是否支持這句話（翻譯、濃縮可以；加強語氣、加了原檔沒有的理由或結論、掛錯家都算不支持）。
需要時自己打開原檔讀上下文。判「支持」必須附原檔裡一字不差的連續原句（10–80 字）與行號；找不到就判「不支持」。
只輸出一個 JSON 物件，鍵是每句的 key，值是 {"verdict": "支持|不支持", "file": "raw_data/檔名", "line": 行號, "quote": "原句", "note": "一句理由"}。

"""


def cmd_judge(args):
    tmp = chapter_tmp(args.book, args.chapter)
    packet = tmp / PACKET_NAME
    if not packet.is_file():
        cmd_retrieve(args)
    receipt = load_receipt(tmp)
    if args.runner == "manual":
        for _f, _k, sent, srcs in attributed_claims(tmp):
            receipt.setdefault(sentence_key(sent), {"sentence": sent, "sources": srcs, "verdict": "",
                                                     "file": "", "line": 0, "quote": "", "note": ""})
        (tmp / RECEIPT_NAME).write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"空白回執 → {tmp / RECEIPT_NAME}（照 {PACKET_NAME} 填 verdict／file／line／quote）")
        return 0
    from util import model_client
    text = model_client.claude_runner(JUDGE_PROMPT + packet.read_text(encoding="utf-8"), model=args.model)
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        print("❌ 模型沒有回傳 JSON")
        return 1
    verdicts = json.loads(m.group(0))
    keys = {sentence_key(s): (s, srcs) for _f, _k, s, srcs in attributed_claims(tmp)}
    for key, item in verdicts.items():
        if key in keys and isinstance(item, dict):
            item.update(sentence=keys[key][0], sources=keys[key][1], judge=args.model)
            receipt[key] = item
    (tmp / RECEIPT_NAME).write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"回執 {len(verdicts)} 句 → {tmp / RECEIPT_NAME}")
    return cmd_check(args)


def cmd_check(args):
    msgs, total = issues(args.book, args.chapter)
    cx = counterexamples(args.book, args.chapter)
    for sent, term, hits in cx:
        print(f"⚠️ 絕對說法有經文反例候選：「{term}」也見於 {'、'.join(hits)}——{sent[:60]}")
    if msgs:
        print(f"❌ 轉述掛名查核未過 {total} 句：")
        for m in msgs:
            print(f"   - {m}")
        return 1
    print("✅ 轉述掛名查核通過")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("book")
    ap.add_argument("chapter", type=int)
    ap.add_argument("action", nargs="?", default="check", choices=("retrieve", "judge", "check"))
    ap.add_argument("--runner", default="claude", choices=("claude", "manual"))
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--no-embedding", action="store_true", help="英文來源也只用字詞重疊")
    args = ap.parse_args(argv)
    return {"retrieve": cmd_retrieve, "judge": cmd_judge, "check": cmd_check}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
