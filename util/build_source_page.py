"""由 `_config/source_names.yaml` 產生公開的「資料來源」頁（vault 根目錄 `資料來源.md`）。

網站的來源說明卡與本章導覽都連到這一頁；Obsidian 讀者也看得到。名單只維護在 yaml，
這頁一律由程式產生，不要手改（改了下次會被蓋掉）。頁面是給一般讀者看的，不寫檔名、欄位名。

用法：
  python util/build_source_page.py          # 產生／更新
  python util/build_source_page.py --check  # 只檢查是否需要更新（需要時回傳 1）
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from . import source_names
except ImportError:
    import source_names

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "資料來源.md"


def render(path: str | None = None) -> str:
    data = source_names.load(path)
    lines = [
        "# 資料來源",
        "",
        "每一章的『本章整理』綜合下面四套註釋寫成，希伯來文與希臘文的資料取自 STEP Bible。",
        "正文提到某一家說法時，會在句尾寫出它的名字；在網站上點一下名字，就能看到是哪一本書。",
        "",
        "## 四套註釋與原文資料",
        "",
    ]
    for c in data["collections"]:
        lines.append(f"- **{c['name']}**：{c['title']}。{c.get('note', '')}".rstrip())
    lines += [
        "",
        "## 拾穗收錄的各家",
        "",
        "拾穗彙集多本中文註釋。正文寫出書名或作者的，都摘自拾穗；只寫『拾穗』的，是原文沒有標明出自哪一本的段落。",
        "",
        "| 正文的寫法 | 全名 |",
        "| --- | --- |",
    ]
    for w in data["works"]:
        lines.append(f"| {w['name']} | {w['title']} |")
    lines += [
        "",
        "## 怎麼分辨經文、註釋與整理",
        "",
        "- 「」後面緊接節數的，是經文原句，例如「起初，神創造天地」（1節）。",
        "- 其他的「」是註釋的原句；沒有加「」的，是轉述，出處寫在句尾。",
        "- 原文、背景、應用三種補充資料，收在可以展開的方塊裡，想深入再打開。",
        "- 小標與每章開頭的導覽是整理者寫的，只說明經文發生什麼、這一章從哪裡講到哪裡；解經的說法都會寫出出處。",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="產生公開的「資料來源」頁")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = render()
    current = PAGE.read_text(encoding="utf-8") if PAGE.exists() else ""
    if args.check:
        if current != text:
            print(f"❌ {PAGE.name} 和 _config/source_names.yaml 不一致，請跑 python util/build_source_page.py")
            return 1
        print(f"✅ {PAGE.name} 已是最新")
        return 0
    if current != text:
        PAGE.write_text(text, encoding="utf-8", newline="\n")
        print(f"✅ 已更新 {PAGE.name}")
    else:
        print(f"✅ {PAGE.name} 無變更")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
