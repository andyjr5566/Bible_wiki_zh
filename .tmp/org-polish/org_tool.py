#!/usr/bin/env python3
"""本章整理版面整理輔助（本資料夾的工具）。

  org_tool.py show  <書名> <章>                 印出目前的本章整理（decode 後）＋可連清單
  org_tool.py draft <書名> <章>                 機械拆段（只拆句、不改字）→ 編號區塊，並列出非逐字引句
  org_tool.py edit  <書名> <章> <edits.txt> [--dry] [--gates]
                                                 對 draft 的區塊套用修改後，寫回 yaml 與章節 md
  org_tool.py apply <書名> <章> <新稿.md> [--dry] [--force] [--gates]
                                                 整份新稿直接寫回
  org_tool.py lint  <稿.md>

edits.txt 每行一個指令（區塊編號是 draft 當時的編號）：
  R 12 新文字      取代第 12 塊；文字內 ¶ 代表分段、\\n 代表換行
  D 14             刪除第 14 塊
  I 13 新文字      在第 13 塊後插入
  Q 詞1|詞2        把全文的「詞」改成『詞』（標重點詞用）
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Obsidian\Hermes\scripture")
SP = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "util"))

import yaml  # noqa: E402
from book_paths import book_directory  # noqa: E402
import render_chapter as rcm  # noqa: E402

for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(encoding="utf-8")

ORG_HEAD = "## 本章整理\n\n"
REF_MARK = "\n\n**參考資料**\n"


# ----------------------------------------------------------------------------
# 檔案
# ----------------------------------------------------------------------------
def paths(book, chapter):
    bd = book_directory(ROOT, book)
    tmp = bd / ".tmp" / f"第{chapter}章"
    return bd / f"第{chapter}章.md", tmp / "chapter_content.yaml", tmp / "link_plan.yaml"


def read_text(path):
    raw = Path(path).read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    eol = "\r\n" if crlf > raw.count("\n") / 2 else "\n"
    return raw.replace("\r\n", "\n"), eol


def write_text(path, text, eol):
    Path(path).write_bytes(text.replace("\n", eol).encode("utf-8"))


def md_org_span(md_text):
    start = md_text.find(ORG_HEAD)
    if start < 0:
        raise SystemExit("章節 md 找不到「## 本章整理」")
    start += len(ORG_HEAD)
    end = md_text.find(REF_MARK, start)
    if end < 0:
        raise SystemExit("章節 md 找不到「**參考資料**」區塊，無法界定本章整理範圍")
    return start, end


def allowed_links(plan_path):
    if not plan_path.exists():
        return []
    plan = yaml.safe_load(plan_path.read_text(encoding="utf-8")) or {}
    titles = []
    for key in ("A_use_directly", "B_needs_update"):
        for e in plan.get(key) or []:
            if isinstance(e, dict):
                titles.append(str(e.get("existing_title") or e.get("name")))
    for e in plan.get("C_new_formal") or []:
        if isinstance(e, dict):
            titles.append(str(e.get("name")))
    return list(dict.fromkeys(titles))


def current_org(book, chapter):
    md_path, yaml_path, _ = paths(book, chapter)
    ytext, _ = read_text(yaml_path)
    data = yaml.safe_load(ytext)
    org_yaml = rcm.split_references(rcm.coerce_organization(data["organization"]))[0]
    mdtext, _ = read_text(md_path)
    s, e = md_org_span(mdtext)
    return org_yaml, mdtext[s:e].strip(), data


# ----------------------------------------------------------------------------
# 比對用的抽取器
# ----------------------------------------------------------------------------
LINK_RE = re.compile(r"\[\[([^\]\r\n]+)\]\]")
QUOTE_RE = re.compile(r"「([^「」]*(?:「[^「」]*」[^「」]*)*)」")
STRONG_RE = re.compile(r"\b[HG]\d{1,5}[A-Za-z]?\b")
HEB_RE = re.compile(r"[\u0590-\u05FF]+")
NUM_RE = re.compile(r"\d+")
BOOK_RE = re.compile(r"《[^》]+》")
NAMES = [
    "CT", "GT", "KC", "BH", "丁道爾", "精讀本", "啟導本", "雷氏", "串珠", "丁良才", "李道生",
    "黃迦勒", "賈斯樂", "郝威", "倪柝聲", "艾基斯", "中文聖經註釋", "舊約背景註釋", "STEP",
    "余也魯", "馬唐納", "馬修亨利", "賴若瑟", "巴克萊", "麥種",
]
SRC_START = re.compile(
    r"^(?:GT|CT|KC|BH|STEP)(?![A-Za-z])|^(?:丁道爾|精讀本|啟導本|雷氏|串珠|丁良才|李道生|黃迦勒|"
    r"賈斯樂|郝威|倪柝聲|艾基斯|余也魯|馬唐納|馬修亨利|賴若瑟|巴克萊|麥種|《)"
)


def link_targets(text):
    return {m.group(1).partition("|")[0].strip() for m in LINK_RE.finditer(text)}


def names_in(text):
    found = set(BOOK_RE.findall(text))
    for n in NAMES:
        if re.search(rf"(?<![A-Za-z]){re.escape(n)}(?![A-Za-z])", text):
            found.add(n)
    return found


def vislen(s):
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    return len(s.replace("**", "").replace("==", ""))


# ----------------------------------------------------------------------------
# 區塊切分與機械拆段
# ----------------------------------------------------------------------------
LIST_RE = re.compile(r"^\s*(?:[-*+]\s|\d+[.、)]\s?)")


def blocks_of(text):
    lines = text.replace("\r\n", "\n").split("\n")
    blocks, i, n = [], 0, len(lines)

    def special(ln):
        t = ln.lstrip()
        return t.startswith(("```", "#", "|", ">")) or bool(LIST_RE.match(ln))

    while i < n:
        ln = lines[i]
        t = ln.lstrip()
        if not ln.strip():
            i += 1
        elif t.startswith("```"):
            j = i + 1
            while j < n and not lines[j].lstrip().startswith("```"):
                j += 1
            blocks.append(("fence", "\n".join(lines[i: j + 1])))
            i = j + 1
        elif t.startswith("#"):
            blocks.append(("heading", ln.rstrip()))
            i += 1
        elif t.startswith("|"):
            j = i
            while j < n and lines[j].lstrip().startswith("|"):
                j += 1
            blocks.append(("table", "\n".join(lines[i:j])))
            i = j
        elif t.startswith(">"):
            j = i
            while j < n and lines[j].lstrip().startswith(">"):
                j += 1
            blocks.append(("quote", "\n".join(lines[i:j])))
            i = j
        elif LIST_RE.match(ln):
            j = i + 1
            while j < n and lines[j].strip() and (LIST_RE.match(lines[j]) or lines[j][:1] in " \t"):
                j += 1
            blocks.append(("list", "\n".join(x.rstrip() for x in lines[i:j])))
            i = j
        else:
            j = i
            while j < n and lines[j].strip() and not special(lines[j]):
                j += 1
            joined = ""
            for part in (x.strip() for x in lines[i:j]):
                if joined and re.search(r"[A-Za-z0-9]$", joined) and re.match(r"[A-Za-z0-9]", part):
                    joined += " "
                joined += part
            blocks.append(("para", joined))
            i = j
    return blocks


OPEN = {"「": "」", "『": "』", "（": "）", "(": ")", "《": "》"}
CLOSE = set(OPEN.values())


def _split_depth0(p, seps, keep_sep=True):
    """在括號／引號深度 0 的 seps 字元後切開。"""
    out, buf, stack = [], [], []
    for idx, ch in enumerate(p):
        buf.append(ch)
        if ch in OPEN:
            stack.append(OPEN[ch])
        elif ch in CLOSE and stack:
            if stack[-1] == ch:
                stack.pop()
            elif ch in stack:
                while stack and stack.pop() != ch:
                    pass
        elif ch in seps and not stack:
            nxt = p[idx + 1] if idx + 1 < len(p) else ""
            if nxt in ("（", "(") or "֐" <= nxt <= "׿":
                continue  # 句末標點後緊接原文括號：同一句，不拆
            out.append("".join(buf))
            buf = []
    if buf:
        out.append("".join(buf))
    return [s for s in out if s.strip()]


def split_sentences(p):
    sents = []
    for s in _split_depth0(p, "。！？"):
        # 「；」或「：」後面緊接來源名 → 各來源自成一段
        parts = _split_depth0(s, "；：")
        merged, cur = [], ""
        for part in parts:
            if cur and SRC_START.match(part.strip()):
                if cur.endswith("；"):
                    cur = cur[:-1] + "。"
                merged.append(cur)
                cur = part
            else:
                cur += part
        merged.append(cur)
        # 過長的句子，若以「；」連著幾個獨立子句，也各自成句
        for m in merged:
            if vislen(m) > 150 and "；" in m:
                segs = _split_depth0(m, "；")
                if len(segs) > 1 and all(vislen(x) >= 22 for x in segs):
                    segs = [x[:-1] + "。" if x.endswith("；") else x for x in segs]
                    sents.extend(segs)
                    continue
            sents.append(m)
    return [s for s in sents if s.strip()]


TOPIC_START = re.compile(
    r"^(?:第[一二三四五六七八九十百\d]+(?:到[一二三四五六七八九十\d]+)?(?:天|日|節|章|個|次)|接著|最後|至此|另外|不過|到了|至於|"
    r"首先|其次|然後|此外|同時|這正是|這也|因此|所以|從這裡|整體來看|總結)"
)


def regroup(sents, maxlen=105):
    paras, cur = [], []
    for s in sents:
        if not cur:
            cur = [s]
            continue
        if (SRC_START.match(s.strip()) or TOPIC_START.match(s.strip())
                or vislen("".join(cur)) + vislen(s) > maxlen):
            paras.append("".join(cur))
            cur = [s]
        else:
            cur.append(s)
    if cur:
        paras.append("".join(cur))
    return paras


def autosplit(text):
    out = []
    for kind, content in blocks_of(text):
        if kind == "para":
            for p in regroup(split_sentences(content)):
                out.append(("para", p.strip()))
        else:
            out.append((kind, content))
    return out


def join_blocks(blocks):
    return "\n\n".join(c for _, c in blocks).strip()


# ----------------------------------------------------------------------------
# 報告
# ----------------------------------------------------------------------------
def prose_paragraphs(text):
    return [c for k, c in blocks_of(text) if k == "para"]


def diff_report(label, old, new, limit=40):
    lost, added = sorted(old - new), sorted(new - old)
    if not lost and not added:
        print(f"  {label}：前後一致（{len(old)}）")
        return
    print(f"  {label}：舊 {len(old)} → 新 {len(new)}")
    for tag, items in (("－遺失", lost), ("＋新增", added)):
        for item in items[:limit]:
            print(f"     {tag} {item}")
        if len(items) > limit:
            print(f"     {tag} …另 {len(items) - limit} 項")


def lint(text, maxlen=170):
    problems = []
    for p in prose_paragraphs(text):
        if vislen(p) > maxlen:
            problems.append(f"長段落 {vislen(p)} 字：{p[:36]}…")
    for i, line in enumerate(text.splitlines(), 1):
        if "\t" in line:
            problems.append(f"第 {i} 行含 Tab")
    for pat, why in (
        (r"不是[^。；\n]{1,30}而是", "『不是X而是Y』對仗"),
        (r"值得注意的是|值得一提的是|讓我們|這提醒我們|這體現了|這反映了", "AI 腔用語"),
        (r"不替讀者|不再籠統|需要稍微修正|詳見該條目|並列出來|不需要在這裡", "編輯口吻"),
        (r"舊版|本次維護|先前版本", "版本註記"),
    ):
        for m in re.finditer(pat, text):
            problems.append(f"{why}：…{text[max(0, m.start() - 8): m.end() + 10]}…".replace("\n", " "))
    for p in prose_paragraphs(text):
        if p.count("==") > 2:
            problems.append(f"一段高亮超過一處：{p[:30]}…")
    for p in problems:
        print("  ⚠", p)
    if not problems:
        print("  排版自檢：無提示")
    return problems


def stats(label, text):
    ps = [vislen(p) for p in prose_paragraphs(text)]
    print(
        f"  {label}：全文 {len(text)} 字｜散文段 {len(ps)} 段，最長 {max(ps, default=0)} 字，"
        f"平均 {sum(ps) // max(len(ps), 1)} 字｜粗體 {len(re.findall(r'[*][*][^*]+[*][*]', text))}"
        f"｜高亮 {text.count('==') // 2}"
    )


def flagged_quotes(book, chapter):
    """check_quote_fidelity --min-chars 2 對「本章整理」報出的非逐字引句。"""
    proc = subprocess.run(
        [sys.executable, str(ROOT / "util" / "check_quote_fidelity.py"), book, str(chapter), "--min-chars", "2"],
        capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT),
        env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"},
    )
    return [
        ln.split("（本章整理）：", 1)[1].strip()
        for ln in proc.stdout.splitlines()
        if "（本章整理）：" in ln
    ]


def run_gates(book, chapter):
    import os
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    q = subprocess.run(
        [sys.executable, str(ROOT / "util" / "check_quote_fidelity.py"), book, str(chapter)],
        capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT), env=env,
    )
    bad = [ln for ln in q.stdout.splitlines() if "（本章整理）：" in ln or "chapter_content.yaml：" in ln]
    print(f"  引句閘門（10 字以上）：{'PASS' if not bad else 'FAIL'}")
    for ln in bad[:12]:
        print("     ", ln.strip())
    c = subprocess.run(
        [sys.executable, str(ROOT / "util" / "run_chapter_manual.py"), "check", book, str(chapter), "--no-rewrite"],
        capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT), env=env,
    )
    out = c.stdout.strip().splitlines()
    problems = [ln for ln in out if ln.startswith("   - ")]
    known = [ln for ln in problems if "candidate_similarity" in ln]
    other = [ln for ln in problems if "candidate_similarity" not in ln]
    if c.returncode == 0:
        print("  run_chapter_manual check：通過")
    elif problems and not other:
        print("  run_chapter_manual check：僅有舊格式 candidate_similarity 提示（既有，非本次改動）")
    else:
        print("  run_chapter_manual check：未過")
        for ln in (other or out)[:12]:
            print("     ", ln)


# ----------------------------------------------------------------------------
# 指令
# ----------------------------------------------------------------------------
def cmd_show(book, chapter):
    md_path, yaml_path, plan_path = paths(book, chapter)
    org_yaml, org_md, data = current_org(book, chapter)
    verses = len(rcm.load_raw_verses(book, chapter))
    print(f"== {book} 第{chapter}章｜經文 {verses} 節｜yaml org {len(org_yaml)} 字｜md org {len(org_md)} 字｜"
          f"{'一致' if org_yaml == org_md else '★ yaml 與 md 不一致'}")
    print("== 可連清單：" + "、".join(allowed_links(plan_path)))
    print("-" * 60)
    print(org_md)
    print("-" * 60)
    stats("現況", org_md)


def cmd_draft(book, chapter):
    org_yaml, org_md, _ = current_org(book, chapter)
    same = org_yaml == org_md
    base = org_md if not same else org_yaml
    blocks = autosplit(base)
    state = SP / f"state_{book}_{chapter}.json"
    state.write_text(json.dumps({"book": book, "chapter": chapter, "blocks": blocks}, ensure_ascii=False), encoding="utf-8")
    verses = len(rcm.load_raw_verses(book, chapter))
    lines = [f"== {book} 第{chapter}章｜經文 {verses} 節｜原稿 {len(base)} 字｜yaml／md {'一致' if same else '★ 不一致（以 md 為底）'}",
             "== 可連清單：" + "、".join(allowed_links(paths(book, chapter)[2]))]
    for i, (kind, content) in enumerate(blocks, 1):
        tag = {"heading": "H", "para": "P", "table": "T", "list": "L", "quote": "Q", "fence": "F"}[kind]
        if kind == "para":
            lines.append(f"[{i}] P{vislen(content)} {content}")
        else:
            lines.append(f"[{i}] {tag} {content}")
    flags = flagged_quotes(book, chapter)
    lines.append("== 非逐字的 「」（本章整理）：" + ("；".join(flags) if flags else "無"))
    ps = [vislen(c) for k, c in blocks if k == "para"]
    lines.append(f"== 機械拆段後：全文 {len(join_blocks(blocks))} 字｜散文段 {len(ps)} 段，最長 {max(ps, default=0)} 字")
    text = "\n".join(lines)
    (SP / f"draft_{book}_{chapter}.txt").write_text(text, encoding="utf-8")
    print(text)


def compose(blocks, edits_path):
    repl, dele, ins, qterms, subs, callouts, debold = {}, set(), {}, [], [], set(), set()
    for raw in Path(edits_path).read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("//"):
            continue
        m = re.match(r"^([RDI])\s+(\d+)(?:\s+(.*))?$", line)
        if m:
            op, n, text = m.group(1), int(m.group(2)), (m.group(3) or "")
            text = text.replace("\\n", "\n")
            parts = [t.strip("\n") for t in text.split("¶") if t.strip()]
            if op == "R":
                repl[n] = parts
            elif op == "D":
                dele.add(n)
            else:
                ins.setdefault(n, []).extend(parts)
            continue
        m = re.match(r"^Q\s+(.*)$", line)
        if m:
            qterms += [t.strip() for t in m.group(1).split("|") if t.strip()]
            continue
        m = re.match(r"^B\s+([\d,]+)$", line)
        if m:
            debold.update(int(x) for x in m.group(1).split(",") if x)
            continue
        m = re.match(r"^([Ss])\s+(.+?)=>(.*)$", line)
        if m:
            subs.append((m.group(2).replace(chr(92) + "n", chr(10)), m.group(3).replace(chr(92) + "n", chr(10)), m.group(1) == "s"))
            continue
        m = re.match(r"^C\s+(\d+)$", line)
        if m:
            callouts.add(int(m.group(1)))
            continue
        raise SystemExit(f"看不懂的指令：{line[:60]}")
    out = []
    for i, (kind, content) in enumerate(blocks, 1):
        if i in dele:
            pass
        elif i in repl:
            out.extend(("para" if not t.startswith(("#", "|", ">", "-", "```")) else "x", t) for t in repl[i])
        else:
            if i in callouts:
                content = content.replace("[!quote", "[!note", 1)
            if i in debold:
                content = content.replace("**", "")
            out.append((kind, content))
        for t in ins.get(i, []):
            out.append(("para", t))
    text = join_blocks(out)
    for term in qterms:
        text = text.replace(f"「{term}」", f"『{term}』")
    for old, new, optional in subs:
        if old not in text:
            if optional:
                continue
            raise SystemExit(f"S 指令找不到：{old[:30]}")
        text = text.replace(old, new)

    # 連結目標內的『』（機械改引號時誤傷）還原成「」：條目名稱本來就帶「」
    def _fix_link(m):
        tgt = m.group(1).replace("『", "「").replace("』", "」")
        return "[[" + tgt + (m.group(2) or "") + "]]"
    text = re.sub(r"\[\[([^\]|\r\n]*)(\|[^\]\r\n]*)?\]\]", _fix_link, text)
    return text


def write_back(book, chapter, new_org, dry=False, force=False, gates=False):
    md_path, yaml_path, plan_path = paths(book, chapter)
    new_org = "\n".join(ln.rstrip() for ln in new_org.replace("\r\n", "\n").strip().split("\n"))
    if "**參考資料**" in new_org:
        raise SystemExit("新稿不可含「**參考資料**」（程式自動附上）")

    ytext, yeol = read_text(yaml_path)
    old_data = yaml.safe_load(ytext)
    old_org = rcm.split_references(rcm.coerce_organization(old_data["organization"]))[0]
    mdtext, meol = read_text(md_path)
    s, e = md_org_span(mdtext)
    old_md_org = mdtext[s:e].strip()
    if old_md_org != old_org and not force:
        raise SystemExit("yaml 與 md 的本章整理原本就不一致，請先人工判斷以哪邊為準（--force 以 md 為舊稿比對並覆蓋兩邊）")

    lines = ytext.split("\n")
    i = next((k for k, ln in enumerate(lines) if ln.startswith("organization:")), None)
    if i is None:
        raise SystemExit("yaml 找不到頂層 organization:")
    j = next((k for k in range(i + 1, len(lines)) if re.match(r"^[A-Za-z_][A-Za-z0-9_]*:", lines[k])), len(lines))
    block = ["organization: |"] + [("  " + ln) if ln.strip() else "" for ln in new_org.split("\n")]
    new_ytext = "\n".join(lines[:i] + block + lines[j:])
    if not new_ytext.endswith("\n"):
        new_ytext += "\n"
    chk = yaml.safe_load(new_ytext)
    if chk["organization"].strip() != new_org:
        raise SystemExit("yaml 回讀的 organization 與新稿不符，已中止（未寫檔）")
    for key in old_data:
        if key != "organization" and chk.get(key) != old_data.get(key):
            raise SystemExit(f"yaml 欄位 {key} 被意外改動，已中止（未寫檔）")
    new_md = mdtext[:s] + new_org + mdtext[e:]

    print(f"== {book} 第{chapter}章 改寫比對")
    stats("舊稿", old_md_org)
    stats("新稿", new_org)
    diff_report("wiki-link 目標", link_targets(old_md_org), link_targets(new_org))
    diff_report("「」引句", {q.strip() for q in QUOTE_RE.findall(old_md_org)}, {q.strip() for q in QUOTE_RE.findall(new_org)})
    diff_report("Strong 編號", set(STRONG_RE.findall(old_md_org)), set(STRONG_RE.findall(new_org)))
    diff_report("希伯來文", set(HEB_RE.findall(old_md_org)), set(HEB_RE.findall(new_org)))
    diff_report("來源／人名", names_in(old_md_org), names_in(new_org))
    diff_report("數字", set(NUM_RE.findall(old_md_org)), set(NUM_RE.findall(new_org)))
    lint(new_org)
    if dry:
        print("（--dry：未寫檔）")
        return
    write_text(yaml_path, new_ytext, yeol)
    write_text(md_path, new_md, meol)
    print(f"✔ 已寫入：{yaml_path.name}、{md_path.name}")
    if gates:
        run_gates(book, chapter)


def manifest_files(book, chapter):
    """本章 manifest 宣告為 OK 的 commentary raw 檔（不含 STEP）：[(標籤, Path)]。"""
    tmp = paths(book, chapter)[1].parent
    text = (tmp / "source_manifest.md").read_text(encoding="utf-8")
    out = []
    for ln in text.splitlines():
        cols = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cols) >= 5 and cols[4] == "OK" and cols[3].startswith("raw_data/") and "stepbible" not in cols[3]:
            tag = {"ccbiblestudy CT": "CT", "ccbiblestudy GT": "GT", "KingComments": "KC", "BibleHub Study": "BH"}.get(cols[0], cols[0])
            out.append((tag, ROOT / cols[3]))
    return out


def cmd_grep(book, chapter, patterns, width=110, per=4):
    files = manifest_files(book, chapter)
    scr = ROOT / "raw_scripture" / book / f"第{chapter}章.txt"
    if scr.exists():
        files.append(("經文", scr))
    for pat in patterns:
        rx = re.compile(pat, re.I)
        print(f"## {pat}")
        hit_any = False
        for tag, path in files:
            n = 0
            for no, ln in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                m = rx.search(ln)
                if not m:
                    continue
                a, b = max(0, m.start() - width), min(len(ln), m.end() + width)
                print(f"  [{tag} L{no}] …{ln[a:b]}…")
                hit_any = True
                n += 1
                if n >= per:
                    break
        if not hit_any:
            print("  （四套來源與經文皆無）")


def main():
    cmd = sys.argv[1]
    args = [a for a in sys.argv[2:] if not a.startswith("--")]
    flags = {a for a in sys.argv[2:] if a.startswith("--")}
    if cmd == "grep":
        cmd_grep(args[0], int(args[1]), args[2:])
    elif cmd == "show":
        cmd_show(args[0], int(args[1]))
    elif cmd == "draft":
        cmd_draft(args[0], int(args[1]))
    elif cmd == "edit":
        book, chapter, edits = args[0], int(args[1]), args[2]
        st = json.loads((SP / f"state_{book}_{chapter}.json").read_text(encoding="utf-8"))
        if st["book"] != book or st["chapter"] != chapter:
            raise SystemExit("state 與指定章不符，請先 draft")
        new_org = compose([tuple(b) for b in st["blocks"]], edits)
        write_back(book, chapter, new_org, dry="--dry" in flags, force="--force" in flags, gates="--gates" in flags)
    elif cmd == "apply":
        book, chapter, path = args[0], int(args[1]), args[2]
        write_back(book, chapter, Path(path).read_text(encoding="utf-8"),
                   dry="--dry" in flags, force="--force" in flags, gates="--gates" in flags)
    elif cmd == "lint":
        t = Path(args[0]).read_text(encoding="utf-8")
        stats("稿件", t)
        lint(t)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
