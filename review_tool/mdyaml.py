"""條目 md 的〈定義〉〈主題發展〉與首建章 entry_content yaml 的 definition／development 是否一致。

python -X utf8 review_tool/mdyaml.py              比對全庫（去掉空白與換行後比），列出不一致的條目。
python -X utf8 review_tool/mdyaml.py --backfill   以 md 為準寫回 yaml（純文字，寫回後驗證只有這兩欄變了）。
渲染器會把 entry_content 重新寫回首建條目；md 直接改過、yaml 沒跟上的，重新渲染就會被蓋掉。
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def section(text, name):
    m = re.search(rf"^## {name}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


def squash(t):
    return re.sub(r"\s+", "", t or "")


def main():
    entries = {p.stem: p for p in (ROOT / "link_folder").rglob("*.md")}
    bad = 0
    total = 0
    for y in sorted(ROOT.glob("*/.tmp/*/entry_content/*.yaml")):
        md = entries.get(y.stem)
        if not md:
            continue
        try:
            data = yaml.safe_load(y.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            print("yaml 壞", y.relative_to(ROOT).as_posix())
            continue
        text = md.read_text(encoding="utf-8").replace("\r\n", "\n")
        total += 1
        diffs = [f for f, s in (("definition", "定義"), ("development", "主題發展"))
                 if squash(data.get(f)) != squash(section(text, s))]
        if diffs:
            bad += 1
            print(f"{'、'.join(diffs)}\t{md.relative_to(ROOT).as_posix()}\t{y.relative_to(ROOT).as_posix()}")
    print(f"比對 {total} 條，不一致 {bad} 條")


FIELD_SECTION = {"definition": "定義", "development": "主題發展"}


def backfill(md, y, fields):
    """以 md 為準，把〈定義〉〈主題發展〉以純文字寫回 yaml（不 round-trip）；成功回 None，否則回原因。
    原本是 | 或 > 區塊、單行字串、或沒有這個鍵都可以；寫回後重新載入，驗證只有這些欄位變了。"""
    raw = y.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if not t.endswith("\n"):
        t += "\n"
    before = yaml.safe_load(t) or {}
    text = md.read_text(encoding="utf-8").replace("\r\n", "\n")
    for field in fields:
        body = section(text, FIELD_SECTION[field]).strip("\n")
        new_block = f"{field}: |\n" + "".join(("  " + l if l.strip() else "") + "\n" for l in body.split("\n"))
        # 用 yaml 自己的節點位置找出這個鍵的範圍：單引號多行字串的續行不一定縮排，正規式切不準
        span = None
        root = yaml.compose(t)
        for knode, vnode in (root.value if root is not None else []):
            if knode.value == field:
                span = (knode.start_mark.index, vnode.end_mark.index)
        if span:
            a, b = span
            rest = t[b:]
            t = t[:a] + new_block.rstrip("\n") + ("" if rest.startswith("\n") else "\n") + rest
        else:
            t = t + new_block
    try:
        after = yaml.safe_load(t) or {}
    except yaml.YAMLError as exc:
        return f"寫回後 yaml 壞掉：{exc}"
    for k in set(before) | set(after):
        if k in fields:
            if squash(after.get(k)) != squash(section(text, FIELD_SECTION[k])):
                return f"{k} 寫回後仍不一致"
        elif before.get(k) != after.get(k):
            return f"{k} 被動到"
    y.write_bytes(t.replace("\n", nl).encode("utf-8"))
    return None


def cmd_backfill():
    entries = {p.stem: p for p in (ROOT / "link_folder").rglob("*.md")}
    ok = bad = 0
    for y in sorted(ROOT.glob("*/.tmp/*/entry_content/*.yaml")):
        md = entries.get(y.stem)
        if not md:
            continue
        try:
            data = yaml.safe_load(y.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        text = md.read_text(encoding="utf-8").replace("\r\n", "\n")
        fields = [f for f, s in FIELD_SECTION.items() if squash(data.get(f)) != squash(section(text, s))]
        if not fields:
            continue
        why = backfill(md, y, fields)
        if why:
            bad += 1
            print("人工", md.relative_to(ROOT).as_posix(), why)
        else:
            ok += 1
    print(f"回填 {ok} 條；交人工 {bad} 條")


if __name__ == "__main__":
    cmd_backfill() if "--backfill" in sys.argv else main()
