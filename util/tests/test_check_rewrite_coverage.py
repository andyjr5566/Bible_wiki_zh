# -*- coding: utf-8 -*-
"""改寫前後覆蓋比對：只搬動來源標記不算刪內容；刪句、改數字、動引句要被列出。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from util import check_rewrite_coverage as crc  # noqa: E402

BEFORE = """### 聚集在示劍（v1）

GT《研經資料》則覺得奇怪，約書亞記裡以色列人通常在吉甲、示羅集會。

GT 所引華爾頓說，約書亞攻取的城市名單裡沒有示劍，以色列人可能沒有經過重大爭戰就取得這城。

GT《串珠》說當時兩國交戰的軍隊人數，有時候只有二十到五十人而已。

CT 說石頭「聽見了耶和華」是擬人式的筆法。
"""


class RewriteCoverageTests(unittest.TestCase):
    def test_moving_source_labels_keeps_full_coverage(self):
        after = BEFORE.replace(
            "GT《研經資料》則覺得奇怪，約書亞記裡以色列人通常在吉甲、示羅集會。",
            "約書亞記裡以色列人通常在吉甲、示羅集會，所以覺得奇怪（GT《研經資料》）。",
        ).replace("CT 說石頭「聽見了耶和華」是擬人式的筆法。", "石頭「聽見了耶和華」是擬人式的筆法（CT）。")
        result = crc.compare(BEFORE, after)
        self.assertEqual(result["weak"], [])
        self.assertEqual(result["missing_numbers"], [])
        self.assertEqual(result["added_quotes"], [])

    def test_dropped_sentence_changed_number_and_quote_are_reported(self):
        after = BEFORE.replace(
            "GT 所引華爾頓說，約書亞攻取的城市名單裡沒有示劍，以色列人可能沒有經過重大爭戰就取得這城。\n", ""
        ).replace("二十到五十", "二三十至五十").replace("「聽見了耶和華」", "「聽見耶和華」")
        result = crc.compare(BEFORE, after)
        self.assertTrue(any("華爾頓" in s for _c, s in result["weak"]))
        self.assertIn("二十", result["missing_numbers"])
        self.assertEqual(result["added_quotes"], ["聽見耶和華"])
        self.assertEqual(result["dropped_quotes"], ["聽見了耶和華"])

    def test_chapter_file_compares_organization_only(self):
        md = "1. 經文……\n\n## 本章整理\n\n" + BEFORE + "\n**參考資料**\nhttps://x.example\n"
        self.assertEqual(crc.organization(md).strip(), BEFORE.strip())


if __name__ == "__main__":
    unittest.main()
