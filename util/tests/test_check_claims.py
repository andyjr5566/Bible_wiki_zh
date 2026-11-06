import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_claims  # noqa: E402

MANIFEST = """| 來源 | 類型 | URL | raw_data 檔案 | 狀態 |
|------|------|-----|---------------|------|
| ccbiblestudy CT | 逐節註解 | https://x/CT | raw_data/ccbiblestudy_CT_exodus_15.txt | OK |
| ccbiblestudy GT | 拾穗 | https://x/GT | raw_data/ccbiblestudy_GT_exodus_15.txt | OK |
| KingComments | 研經註解 | https://x/KC | raw_data/kingcomments_exodus_15.txt | OK |
"""

CHAPTER = """organization: |
  以色列人過了紅海才唱歌，我們信徒也常常等到回頭看，才發覺自己身歷一個神蹟（CT）。
  KC 說這是聖經第一次有人唱歌。
  摩西帶百姓往前走。
"""


class ClaimsTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        root = self.root = Path(self.tmpdir.name)
        (root / "raw_data").mkdir()
        (root / "raw_data" / "ccbiblestudy_CT_exodus_15.txt").write_text(
            "【從歌頌神到埋怨神】\n(二)我們信徒也常常等到回頭看所經歷過的事，才發覺自己身歷一個神蹟。\n", encoding="utf-8")
        (root / "raw_data" / "ccbiblestudy_GT_exodus_15.txt").write_text("“唱”——以色列人蒙了神的拯救以後，才有歌唱\n", encoding="utf-8")
        (root / "raw_data" / "kingcomments_exodus_15.txt").write_text(
            "For the first time in the Bible we hear of a song.\n", encoding="utf-8")
        tmp = self.tmp = root / "02 出埃及記" / ".tmp" / "第15章"
        tmp.mkdir(parents=True)
        (tmp / "source_manifest.md").write_text(MANIFEST, encoding="utf-8")
        (tmp / "chapter_content.yaml").write_text(CHAPTER, encoding="utf-8")
        for book, ch, text in (("創世記", 31, "我就歡樂、唱歌、擊鼓、彈琴的送你回去"),
                               ("出埃及記", 15, "那時，摩西和以色列人向耶和華唱歌")):
            d = root / "raw_scripture" / book
            d.mkdir(parents=True, exist_ok=True)
            (d / f"第{ch}章.txt").write_text(text, encoding="utf-8")

    def tearDown(self):
        self.tmpdir.cleanup()

    def receipt(self, items):
        (self.tmp / check_claims.RECEIPT_NAME).write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")

    def claims(self):
        return {s: k for _f, _key, s, k in check_claims.attributed_claims(self.tmp)}

    def test_only_attributed_sentences(self):
        claims = self.claims()
        self.assertEqual(2, len(claims))
        self.assertNotIn("摩西帶百姓往前走。", claims)

    def test_missing_receipt_is_reported(self):
        msgs, total = check_claims.issues("出埃及記", 15, root=self.root)
        self.assertEqual(2, total)
        self.assertTrue(all("沒有查核回執" in m for m in msgs))

    def test_verified_quote_passes_and_fabricated_fails(self):
        ct, kc = sorted(self.claims(), key=lambda s: "KC" in s)
        self.receipt({
            check_claims.sentence_key(ct): {"verdict": "支持", "file": "raw_data/ccbiblestudy_CT_exodus_15.txt",
                                             "line": 2, "quote": "我們信徒也常常等到回頭看所經歷過的事"},
            check_claims.sentence_key(kc): {"verdict": "支持", "file": "raw_data/kingcomments_exodus_15.txt",
                                             "line": 1, "quote": "This is the first song ever written"},
        })
        msgs, total = check_claims.issues("出埃及記", 15, root=self.root)
        self.assertEqual(1, total)
        self.assertIn("驗不到", msgs[0])

    def test_quote_from_wrong_source_fails(self):
        ct = next(s for s in self.claims() if "CT" in s)
        self.receipt({check_claims.sentence_key(ct): {
            "verdict": "支持", "file": "raw_data/ccbiblestudy_GT_exodus_15.txt", "line": 1,
            "quote": "以色列人蒙了神的拯救以後，才有歌唱"}})
        msgs, _ = check_claims.issues("出埃及記", 15, root=self.root)
        self.assertTrue(any("不是掛名來源" in m for m in msgs))

    def test_split_keeps_trailing_attribution(self):
        self.assertEqual(["甲說了一句話。（CT）"], check_claims.split_sentences("甲說了一句話。（CT）"))
        self.assertEqual(["他說：「到了。走吧。」然後走了。"], check_claims.split_sentences("他說：「到了。走吧。」然後走了。"))

    def test_counterexample_finds_earlier_song(self):
        hits = check_claims.counterexamples("出埃及記", 15, root=self.root)
        self.assertIn(("唱歌", ["創世記31"]), [(t, h) for _s, t, h in hits])


if __name__ == "__main__":
    unittest.main()
