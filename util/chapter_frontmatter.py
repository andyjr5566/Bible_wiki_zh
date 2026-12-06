"""章節主檔的 frontmatter（draft）與出廠驗收的共用函式。

規格：writing_rules.md〈五、驗收怎麼跑〉。
- 驗收結果 `<書卷資料夾>/.tmp/第N章/qualification.json` 綁定「本章整理」全文的 SHA-256。
- 新章或主檔原本就有 `draft: true`、又沒有有效驗收 → 渲染時在最前面加 `draft: true`
  （網站 remove-draft 外掛不發布）；有效驗收 → 不加（原本有就拿掉）。
- 原本就存在、沒有 draft 的主檔（已上站的舊章）一律不加。
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

FRONTMATTER_RE = re.compile(r"\A﻿?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
DRAFT_BLOCK = "---\ndraft: true\n---\n\n"
_DRAFT_LINE_RE = re.compile(r"^draft:\s*true\s*$", re.M | re.I)

ORG_RE = re.compile(r"^## 本章整理\s*\n(.*?)(?=^\*\*參考資料\*\*|^<!-- appendix-links|^## |\Z)", re.S | re.M)


def split_frontmatter(text: str) -> tuple[str, str]:
    """回傳 (frontmatter 內文或 ""，其餘正文)。"""
    match = FRONTMATTER_RE.match(text)
    if not match:
        return "", text
    return match.group(1), text[match.end():].lstrip("\r\n")


def strip_frontmatter(text: str) -> str:
    return split_frontmatter(text)[1]


def has_draft(text: str) -> bool:
    front, _ = split_frontmatter(text)
    return bool(_DRAFT_LINE_RE.search(front))


def organization_hash(org: str) -> str:
    """本章整理全文的 SHA-256（驗收工具與渲染共用同一個算法）。"""
    return hashlib.sha256(org.strip().encode("utf-8")).hexdigest()


def organization_of_markdown(md_text: str) -> str | None:
    match = ORG_RE.search(strip_frontmatter(md_text))
    return match.group(1).strip() if match else None


def qualification_path(chapter_path: Path, chapter: int | str) -> Path:
    return Path(chapter_path).parent / ".tmp" / f"第{chapter}章" / "qualification.json"


def has_valid_qualification(qual_path: Path, org: str | None) -> bool:
    if org is None or not Path(qual_path).is_file():
        return False
    try:
        data = json.loads(Path(qual_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool(data.get("pass") is True and data.get("org_sha256") == organization_hash(org))


def apply_draft(markdown: str, existing_text: str | None, qual_path: Path) -> str:
    """渲染後的主檔文字 → 依規則加上或拿掉 draft frontmatter。

    existing_text 是寫檔前主檔的內容（None＝新章）。
    """
    body = strip_frontmatter(markdown)
    qualified = has_valid_qualification(qual_path, organization_of_markdown(body))
    if qualified:
        return body
    is_new = existing_text is None
    was_draft = existing_text is not None and has_draft(existing_text)
    if is_new or was_draft:
        return DRAFT_BLOCK + body
    return body
