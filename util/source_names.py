"""來源名稱清單（`_config/source_names.yaml`）的讀取與比對。

2026-11-22 起本章整理改用分層寫法：正文不寫 CT／GT／KC／BH 代號，改寫讀者看得懂的名稱
（黃迦勒、拾穗、KingComments、BibleHub；拾穗收錄的各家寫書名或作者）。這份清單是唯一真相：
- `util/check_layers.py` 用它認出正文的代號與沒登記的註釋書名；
- `util/render_chapter.py` 用它寫參考資料的「資料來源」說明行；
- 網站同步同一份檔，把正文出現的名稱做成說明卡。
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "_config" / "source_names.yaml"

# 正文裡的四套註釋代號；前後不能接英文字母（避免吃到 CTA、KCl 之類的字）。
CODE_RE = re.compile(r"(?<![A-Za-z])(CT|GT|KC|BH)(?![A-Za-z])")


@lru_cache(maxsize=4)
def load(path: str | None = None) -> dict:
    target = Path(path) if path else REGISTRY_PATH
    data = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    if not isinstance(data.get("collections"), list) or not isinstance(data.get("works"), list):
        raise ValueError(f"{target}：collections 與 works 必須是清單")
    return data


def collections(path: str | None = None) -> list[dict]:
    return list(load(path)["collections"])


def resolve(code: str, raw_text: str | None = None, path: str | None = None) -> dict | None:
    """代號 → 這一章實際的集合。同一代號登記了幾位作者（CT：黃迦勒、周安娜）時，
    看本章原檔署名：檔裡最後出現的 signed 那一位；都沒有署名就用第一位。"""
    entries = [c for c in collections(path) if c.get("code") == code]
    if not entries:
        return None
    best, best_pos = entries[0], -1
    for entry in entries:
        sig = entry.get("signed")
        if not (sig and raw_text):
            continue
        hits = list(re.finditer(sig, raw_text))
        if hits and hits[-1].start() > best_pos:
            best, best_pos = entry, hits[-1].start()
    return best


def code_names(path: str | None = None, raw_texts: dict[str, str] | None = None) -> dict[str, str]:
    """代號 → 正文名稱（CT → 黃迦勒；本章 CT 原檔署名周安娜時 CT → 周安娜）。"""
    codes = dict.fromkeys(c["code"] for c in collections(path) if c.get("code"))
    return {code: resolve(code, (raw_texts or {}).get(code), path)["name"] for code in codes}


@lru_cache(maxsize=4)
def _compiled(path: str | None = None) -> list[tuple[re.Pattern, dict]]:
    data = load(path)
    entries = list(data["collections"]) + list(data["works"])
    out = []
    for entry in entries:
        for pattern in entry.get("patterns") or [re.escape(entry["name"])]:
            out.append((re.compile(pattern), entry))
    return out


def find_names(text: str, path: str | None = None) -> list[tuple[int, int, dict]]:
    """text 裡出現的登記名稱 → [(start, end, entry)]，重疊時取較長者。"""
    spans = []
    for pattern, entry in _compiled(path):
        for m in pattern.finditer(text):
            if m.end() > m.start():
                spans.append((m.start(), m.end(), entry))
    spans.sort(key=lambda s: (s[0], -(s[1] - s[0])))
    chosen, last_end = [], -1
    for start, end, entry in spans:
        if start >= last_end:
            chosen.append((start, end, entry))
            last_end = end
    return chosen


def references_legend(references: list[str], path: str | None = None,
                      raw_texts: dict[str, str] | None = None) -> str:
    """參考資料開頭的「資料來源：」行，只列 references 實際出現的來源。"""
    parts, seen = [], set()
    for entry in collections(path):
        code = entry.get("code")
        if code in seen:
            continue
        seen.add(code)
        c = resolve(code, (raw_texts or {}).get(code), path) if code else entry
        hint = c.get("url_hint")
        if hint and any(re.search(hint, ref, re.I) for ref in references):
            parts.append(c.get("legend") or c["title"])
    return "資料來源：" + "；".join(parts) if parts else ""
