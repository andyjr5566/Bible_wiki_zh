"""A3 全庫逐句查的分流：替 claims.py 抽出的句子備好原檔候選段落，打包給模型判，再回收判定。

python -X utf8 review_tool/claimpack.py build [--block 定義] [--kind entry] [--ids ids.txt] [--claims all.jsonl]
                                              [--size 25] --out <目錄>
  每句附候選段落：中文來源（CT、GT）字元二元組重疊最高的 4 行，英文來源（KC、BH）embedding 最近的 3 段
  （段落向量快取在 .tmp/pending/claims/emb/），該句可引各章經文重疊最高的 2 節。掛了來源的句子只找掛名那幾家；
  沒掛來源的找四家。輸出 <目錄>/pack_NNN.md（給模型看）與 pack_NNN.jsonl（句子清單）。
python -X utf8 review_tool/claimpack.py collect <目錄> [--out verdicts.jsonl]
  讀 <目錄>/out_NNN.json（模型回的 JSON），轉成 claims.py 的判定格式；佐證原句交 claims.py verify 驗。
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "review_tool"))

from util import model_client  # noqa: E402
from util.check_quote_fidelity import normalize  # noqa: E402
from util.check_claims import SOURCE_FILE_PREFIX, outside_quotes, plain, SOURCE_RE, _terms, _scripture_chapters  # noqa: E402
from util.book_paths import BOOKS  # noqa: E402

CLAIMS = ROOT / ".tmp" / "pending" / "claims"
EMB = CLAIMS / "emb"
EN_PREFIX = ("kingcomments_", "biblehub_study_")
COMMENTARY = ("ccbiblestudy_CT_", "ccbiblestudy_GT_", "kingcomments_", "biblehub_study_")
_LINES = {}


def lines_of(rel):
    if rel not in _LINES:
        p = ROOT / rel
        _LINES[rel] = p.read_text(encoding="utf-8", errors="ignore").splitlines() if p.is_file() else []
    return _LINES[rel]


def bigrams(text):
    t = re.sub(r"[\s\W_A-Za-z0-9]+", "", normalize(text))
    return {t[i:i + 2] for i in range(len(t) - 1)}


def probe_text(sentence):
    return SOURCE_RE.sub("", outside_quotes(plain(sentence))) + " " + "".join(re.findall(r"「([^」]*)」", sentence))


def target_files(rec):
    raw = [f for f in rec["raw"] if Path(f).name.startswith(COMMENTARY)]
    if not rec["sources"]:
        return raw
    out = []
    for src in rec["sources"]:
        prefix = SOURCE_FILE_PREFIX.get(src, "ccbiblestudy_GT_")
        out.extend(f for f in raw if Path(f).name.startswith(prefix) and f not in out)
    return out or raw


def scripture_files(rec):
    out = []
    for f in rec["raw"]:
        m = re.match(r"raw_data/stepbible_", f)
        if m:
            continue
    chapters = set()
    if rec["kind"] == "chapter" or rec.get("chapter"):
        chapters.add((rec["book"], rec["chapter"]))
    for tag in rec.get("accum", []) if rec["block"] in ("定義", "主題發展") else []:
        m = re.match(r"(.+?)(\d+)$", tag)
        chapters.add((m.group(1), int(m.group(2))))
    for b, c in sorted(chapters, key=lambda x: (x[0], x[1] or 0)):
        if c:
            out.append(f"raw_scripture/{b}/第{c}章.txt")
    return out


def lexical_top(probe, files, top):
    scored = []
    for f in files:
        for i, line in enumerate(lines_of(f)):
            if len(line.strip()) < 8:
                continue
            s = len(probe & bigrams(line))
            if s:
                scored.append((s / (len(probe) or 1), f, i + 1))
    scored.sort(reverse=True)
    return scored[:top]


def emb_key(rel):
    return EMB / (hashlib.sha1(rel.encode()).hexdigest()[:16] + ".npz")


def passage_vectors(rels):
    """英文檔段落向量（快取）。一次把沒快取的檔一起送，端點有限流。"""
    EMB.mkdir(parents=True, exist_ok=True)
    need = [r for r in rels if not emb_key(r).exists()]
    batch_texts, owners = [], []
    for r in need:
        idx = [i for i, line in enumerate(lines_of(r)) if len(line.strip()) >= 40]
        for i in idx:
            batch_texts.append(lines_of(r)[i][:2000])
            owners.append((r, i))
    if batch_texts:
        print(f"  embedding {len(need)} 檔 {len(batch_texts)} 段……", flush=True)
        vecs = model_client.embed_texts(batch_texts, input_type="passage", batch_size=256)
        per = {}
        for (r, i), v in zip(owners, vecs):
            per.setdefault(r, ([], []))
            per[r][0].append(i)
            per[r][1].append(v)
        for r in need:
            idx, vs = per.get(r, ([], []))
            np.savez_compressed(emb_key(r), idx=np.array(idx, dtype=np.int32),
                                vec=np.array(vs, dtype=np.float32).reshape(len(idx), -1) if vs else np.zeros((0, 1)))
    out = {}
    for r in rels:
        d = np.load(emb_key(r))
        v = d["vec"]
        if len(v):
            v = v / np.linalg.norm(v, axis=1, keepdims=True)
        out[r] = (d["idx"], v)
    return out


_SCRIPTURE = None


def counter_lines(rec, per_term=3):
    """絕對說法的經文反例候選：「第一次／首次」找這一章以前，「唯一／從未」找全本其他各章。"""
    global _SCRIPTURE
    if _SCRIPTURE is None:
        _SCRIPTURE = [(b, c, p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8", errors="ignore").splitlines())
                      for b, c, p in _scripture_chapters(ROOT)]
    order = {b: i for i, b in enumerate(BOOKS)}
    here = (order.get(rec["book"], 0), int(rec.get("chapter") or 0))
    before_only = not re.search(r"唯一|從未|從來沒有", rec["sentence"])
    out = []
    for term in _terms(rec["sentence"])[:4]:
        n = 0
        for b, c, rel, lines in _SCRIPTURE:
            pos = (order[b], c)
            if pos == here or (before_only and pos > here):
                continue
            for i, line in enumerate(lines):
                if term in line:
                    out.append(f"  - {rel}:{i + 1}　（反例候選「{term}」）{line[:200]}")
                    n += 1
                    break
            if n >= per_term:
                break
    return out


def snippet(line, probe, width=420):
    if len(line) <= width:
        return line
    best, pos = -1, 0
    for start in range(0, len(line) - width + 1, 40):
        s = len(probe & bigrams(line[start:start + width]))
        if s > best:
            best, pos = s, start
    return ("…" if pos else "") + line[pos:pos + width] + "…"


def cmd_build(args):
    recs = [json.loads(l) for l in Path(args.claims).read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.ids:
        keep = set(Path(args.ids).read_text(encoding="utf-8").split())
        recs = [r for r in recs if r["id"] in keep]
    if args.block:
        recs = [r for r in recs if r["block"] in args.block.split(",")]
    if args.kind:
        recs = [r for r in recs if r["kind"] == args.kind]
    if args.cats:
        recs = [r for r in recs if set(r["cats"]) & set(args.cats.split(","))]
    if args.book:
        recs = [r for r in recs if r["book"] in args.book.split(",")]
    print(f"{len(recs)} 句")
    en_files = sorted({f for r in recs for f in target_files(r) if Path(f).name.startswith(EN_PREFIX)})
    vecs = passage_vectors(en_files) if en_files else {}
    en_recs = [r for r in recs if any(Path(f).name.startswith(EN_PREFIX) for f in target_files(r))]
    qv = {}
    if en_recs:
        print(f"  query embedding {len(en_recs)} 句……", flush=True)
        q = model_client.embed_texts([probe_text(r["sentence"])[:1500] for r in en_recs], input_type="query", batch_size=256)
        for r, v in zip(en_recs, q):
            v = np.array(v, dtype=np.float32)
            qv[r["id"]] = v / np.linalg.norm(v)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for n in range(0, len(recs), args.size):
        chunk = recs[n:n + args.size]
        md = [PROMPT, ""]
        for r in chunk:
            probe = bigrams(probe_text(r["sentence"]))
            files = target_files(r)
            cn = [f for f in files if not Path(f).name.startswith(EN_PREFIX)]
            en = [f for f in files if Path(f).name.startswith(EN_PREFIX)]
            md += [f"## {r['id']}", f"- 出處：{r['path']} 第{r['line']}行〈{r['block']}〉",
                   f"- 掛名：{'、'.join(r['sources']) or '（沒掛來源）'}", f"- 句子：{r['sentence']}",
                   f"- 可查的檔：{'、'.join(r['raw'])}", "- 候選："]
            for _s, f, ln in lexical_top(probe, cn, 4):
                md.append(f"  - {f}:{ln}　{snippet(lines_of(f)[ln - 1], probe)}")
            if en and r["id"] in qv:
                scored = []
                for f in en:
                    idx, v = vecs[f]
                    if len(v):
                        sims = v @ qv[r["id"]]
                        for k in np.argsort(-sims)[:3]:
                            scored.append((float(sims[k]), f, int(idx[k]) + 1))
                for _s, f, ln in sorted(scored, reverse=True)[:3]:
                    md.append(f"  - {f}:{ln}　{lines_of(f)[ln - 1][:600]}")
            if "STEP" in r["sentence"]:
                strongs = re.findall(r"[HG]\d{1,4}[A-Z]?", r["sentence"])
                step = [f for f in r["raw"] if Path(f).name.startswith("stepbible_")]
                shown = 0
                for f in step:
                    for i, line in enumerate(lines_of(f)):
                        if line.startswith("| ") and any(f"| {sg} |" in line or f"| {sg}" in line for sg in strongs):
                            md.append(f"  - {f}:{i + 1}　{line[:300]}")
                            shown += 1
                            if shown >= 4:
                                break
                    if shown >= 4:
                        break
            if r.get("bible_first") or "a" in r.get("cats", []):
                md += counter_lines(r)
            for _s, f, ln in lexical_top(probe, scripture_files(r), 2):
                md.append(f"  - {f}:{ln}　{lines_of(f)[ln - 1][:300]}")
            md.append("")
        k = n // args.size + 1
        (out / f"pack_{k:03d}.md").write_text("\n".join(md), encoding="utf-8")
        (out / f"pack_{k:03d}.jsonl").write_text("\n".join(json.dumps({"id": r["id"]}, ensure_ascii=False) for r in chunk), encoding="utf-8")
    print(f"→ {out}（{(len(recs) + args.size - 1) // args.size} 包）")


PROMPT = """# 查核：研經文字的每一句是否忠於來源

下面每一句出自一個聖經研經知識庫（繁體中文）。「掛名」是句子「」外標的出處：CT、GT（GT 是多本中文註釋的彙編，書名與作者如《啟導本》《精讀本》《串珠》《雷氏》《丁道爾》丁良才都在 GT 原檔裡）、KC（KingComments，英文）、BH（BibleHub Study，英文）。每句下面附了原檔裡最接近的幾行（檔名:行號）與相關經文（raw_scripture 是和合本）。

逐句判斷，五選一，另加一個「需人工」：
- 對：每一個事實與詮釋主張，都能在掛名那一家的候選原文（或經文）找到；沒掛來源的句子，經文確實這樣寫或某一家確實這樣說。翻譯、改寫、濃縮可以，意思要一樣。
- 掛錯來源：內容在候選裡找得到，但出自另一家（檔名前綴不同），或 GT 裡另一本書的段落。
- 來源沒說：候選裡完全沒有這個說法，而且看起來是作者自己的判斷（「這是最關鍵的一點」「本章真正的轉折」、替人物補動機）。
- 說法被加強或改變：候選有相近的話，但句子加強了（可能→就是、之一→唯一）、加了原文沒有的理由或結論、或改了意思。
- STEP 原文資料（stepbible_ 開頭的檔，逐字表一列一個字）是原文證據，不是註釋；句子說「STEP 顯示……」時對逐字表的 Strong、詞形、英文義判斷。
- 跟經文矛盾：與附的經文事實矛盾（人名、數字、先後、「第一次／最後一次／唯一」有反例）。
- 需人工：用候選和下面的搜尋都還判斷不了（句子只是小標或殘句、要人讀整段上下文）。

候選不夠時自己查：shell 不能用，改用 hermes-scripture MCP 的 read_chapter_source（讀某卷某章某一家註釋或 STEP 的全文）、
query_step_context（查 STEP 的經節、Strong）、read_wiki_entry（讀條目）。每句「可查的檔」列出它可以引用的 raw 檔
（檔名裡有書卷英文名與章號）。英文來源先找到該節的段落再讀。只能讀，不能寫任何檔。
絕對說法（第一／首次／唯一／從未）附了「反例候選」：那是程式在更早（或其他）經文找到同一個詞的地方，要看它是不是真的反例
（同一件事、同一種東西才算；只是同一個字不算）。真的反例就判「跟經文矛盾」，file／line／quote 填反例經文。

鐵則：判「對」必須在 quote 貼出候選原文裡一字不差的連續片段（10–60 字，英文就貼英文），file 與 line 照候選前面的標示。程式會回原檔驗證，貼錯就算錯。不可憑記憶或常識判斷。

只輸出一個 JSON 陣列，每句一筆，不要其他文字：
[{"id": "E012345", "verdict": "對", "file": "raw_data/xxx.txt", "line": 12, "quote": "……", "note": "一句中文理由（非『對』時必填）"}]
"""


def cmd_collect(args):
    d = Path(args.dir)
    out = []
    for f in sorted(d.glob("out_*.json")):
        text = f.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"\[\s*\{.*\}\s*\]", text, re.S)
        try:
            if m:
                items = json.loads(m.group(0))
            else:  # 一行一筆的 JSONL
                items = [json.loads(l) for l in text.splitlines() if l.strip().startswith("{")]
        except json.JSONDecodeError as exc:
            print("JSON 錯誤", f.name, exc)
            continue
        if not items:
            print("無法解析", f.name)
            continue
        for it in items:
            ev = it.get("evidence") or ([{"file": it.get("file", ""), "line": it.get("line", 0), "quote": it.get("quote", "")}] if it.get("quote") else [])
            out.append({"id": it["id"], "verdict": it.get("verdict", "需人工"), "evidence": ev, "note": it.get("note", "")})
    Path(args.out).write_text("\n".join(json.dumps(v, ensure_ascii=False) for v in out) + "\n", encoding="utf-8")
    print(f"{len(out)} 筆 → {args.out}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build")
    p.add_argument("--claims", default=str(CLAIMS / "all.jsonl"))
    p.add_argument("--ids"); p.add_argument("--block"); p.add_argument("--kind"); p.add_argument("--cats"); p.add_argument("--book")
    p.add_argument("--size", type=int, default=25); p.add_argument("--out", required=True)
    p.set_defaults(f=cmd_build)
    p = sub.add_parser("collect"); p.add_argument("dir"); p.add_argument("--out")
    p.set_defaults(f=cmd_collect)
    args = ap.parse_args()
    if args.cmd == "collect" and not args.out:
        args.out = str(Path(args.dir) / "verdicts.jsonl")
    args.f(args)


if __name__ == "__main__":
    main()
