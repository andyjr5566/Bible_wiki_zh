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


def code_names(path: str | None = None) -> dict[str, str]:
    """代號 → 正文名稱（CT → 黃迦勒）。"""
    return {c["code"]: c["name"] for c in collections(path) if c.get("code")}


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


def references_legend(references: list[str], path: str | None = None) -> str:
    """參考資料開頭的「資料來源：」行，只列 references 實際出現的來源。"""
    parts = []
    for c in collections(path):
        hint = c.get("url_hint")
        if hint and any(re.search(hint, ref, re.I) for ref in references):
            parts.append(c.get("legend") or c["title"])
    return "資料來源：" + "；".join(parts) if parts else ""
