#!/usr/bin/env python3
"""改寫前後逐句覆蓋比對：本章整理或條目只改呈現時，原稿每一句是否仍在新稿裡。

改寫（例如把「CT 說……」改成句尾標註、合併相同說法）不該刪內容、改數字或動引句。
這支工具把原稿切句，去掉來源標記與虛詞後，用四字片段比對新稿，列出覆蓋率偏低的
句子；另列原稿有而新稿沒有的數字，以及增減的「」引句。只是定位線索：被列出的句子
可能是合理的合併改寫，要人工看。

    python util/check_rewrite_coverage.py 改寫前.md 改寫後.md
    python util/check_rewrite_coverage.py 改寫前.md 改寫後.md --threshold 0.5

輸入若是整份章節主檔，只比「## 本章整理」到「**參考資料**」；其餘檔案整份比對。
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from util import console  # noqa: E402

LABEL_RE = re.compile(
    r"(GT\s*)?(《[^》]+》|丁良才|李道生|華爾頓|賈斯樂郝威)"
    r"|(?<![A-Za-z])(CT|GT|KC|BH|STEP)(?![A-Za-z])"
)
FILLER_RE = re.compile(r"指出|認為|說|則|也|還|補充|所引|提出|的|了|是|[，、；：「」『』（）—\s]")
NUM_RE = re.compile(r"[0-9]+(?:[.:：-][0-9]+)*|[一二三四五六七八九十百千零兩]{2,}")
QUOTE_RE = re.compile(r"「([^」]*)」")
DEFAULT_THRESHOLD = 0.6


def organization(text):
    match = re.search(r"## 本章整理\n(.*?)\*\*參考資料", text, re.S)
    return match.group(1) if match else text


def _plain(text):
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    return re.sub(r"^\s*(?:[>#|-]+|\d+\.)\s*", "", text, flags=re.M).replace("**", "").replace("==", "")


def _norm(text):
    return FILLER_RE.sub("", LABEL_RE.sub("", text))


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[。！？])|\n", _plain(text)) if len(_norm(s)) >= 8]


def coverage(sentence, after_norm):
    n = _norm(sentence)
    starts = range(0, len(n) - 3, 2)
    if not starts:
        return 1.0
    return sum(1 for i in starts if n[i:i + 4] in after_norm) / len(starts)


def compare(before, after, threshold=DEFAULT_THRESHOLD):
    before, after = organization(before), organization(after)
    after_norm = _norm(_plain(after))
    weak = sorted(
        (round(c, 2), s) for s in sentences(before)
        if (c := coverage(s, after_norm)) < threshold
    )
    return {
        "chars": (len(_plain(before)), len(_plain(after))),
        "sentences": len(sentences(before)),
        "weak": weak,
        "missing_numbers": sorted(set(NUM_RE.findall(_plain(before))) - set(NUM_RE.findall(_plain(after)))),
        "added_quotes": sorted(set(QUOTE_RE.findall(after)) - set(QUOTE_RE.findall(before))),
        "dropped_quotes": sorted(set(QUOTE_RE.findall(before)) - set(QUOTE_RE.findall(after))),
    }


def main(argv=None):
    console.utf8_stdio()
    parser = argparse.ArgumentParser(description="改寫前後逐句覆蓋比對（定位線索，不擋提交）")
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    args = parser.parse_args(argv)
    result = compare(Path(args.before).read_text(encoding="utf-8"),
                     Path(args.after).read_text(encoding="utf-8"), args.threshold)
    before_chars, after_chars = result["chars"]
    print(f"字數 原 {before_chars} → 新 {after_chars}")
    print(f"原稿句子 {result['sentences']}，覆蓋率 <{args.threshold:.0%} 的 {len(result['weak'])} 句：")
    for cov, sentence in result["weak"]:
        print(f"  [{cov}] {sentence[:90]}")
    print("原稿有、新稿沒有的數字：", result["missing_numbers"])
    print("新稿新增的「」：", result["added_quotes"])
    print("新稿少了的「」：", result["dropped_quotes"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
