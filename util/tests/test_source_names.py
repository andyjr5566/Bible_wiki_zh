import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import source_names as sn  # noqa: E402


class CtAuthorTests(unittest.TestCase):
    """CT 同一個代號，各卷作者不同：看本章原檔的署名。"""

    def test_default_is_first_entry(self):
        self.assertEqual("黃迦勒", sn.code_names()["CT"])
        self.assertEqual("黃迦勒", sn.code_names(raw_texts={"CT": "沒有署名的原檔"})["CT"])

    def test_signature_decides(self):
        isaiah = "一、本章綱要……\n── 周安娜(Anna M. Zhou)\n郵址"
        genesis = "……\n── 黃迦勒《基督徒文摘解經系列──創世記註解》"
        self.assertEqual("周安娜", sn.code_names(raw_texts={"CT": isaiah})["CT"])
        self.assertEqual("黃迦勒", sn.code_names(raw_texts={"CT": genesis})["CT"])
        # 檔尾最後出現的署名為準
        self.assertEqual("周安娜", sn.code_names(raw_texts={"CT": "參考黃迦勒的書。\n── 周安娜"})["CT"])

    def test_legend_follows_signature(self):
        refs = ["https://www.ccbiblestudy.org/Old%20Testament/23Isa/23CT01.htm"]
        self.assertIn("周安娜", sn.references_legend(refs, raw_texts={"CT": "── 周安娜"}))
        self.assertNotIn("黃迦勒", sn.references_legend(refs, raw_texts={"CT": "── 周安娜"}))
        self.assertIn("黃迦勒", sn.references_legend(refs))


if __name__ == "__main__":
    unittest.main()
