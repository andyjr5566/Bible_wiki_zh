import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run_chapter as rc  # noqa: E402
import run_chapter_manual as manual  # noqa: E402

GOOD = """organization: |
  神創造天地，這一章從混沌講到第七日安息。

  ### 一、起初
  起初神創造天地（創1:1）。這裡的「起初」是時間的開始（CT）。
"""
BAD = """organization: |
  CT 說這一章是開頭。

  ### 一、起初
  這不是一般的開始而是時間本身的開始（CT）。原文是 va/i.yikh.Rot（H3772）。
"""
ENTRY = """name: 起初
definition: |
  起初是時間的開始。第3節說神說要有光。
development: ''
"""


class ReadabilityGateTests(unittest.TestCase):
    def ctx(self, chapter_yaml, entry_yaml=None):
        self.tmpdir = tempfile.TemporaryDirectory()
        root = Path(self.tmpdir.name)
        tmp = root / "01 創世記" / ".tmp" / "第1章"
        (tmp / "entry_content").mkdir(parents=True)
        (tmp / "chapter_content.yaml").write_text(chapter_yaml, encoding="utf-8")
        if entry_yaml:
            (tmp / "entry_content" / "起初.yaml").write_text(entry_yaml, encoding="utf-8")
        return rc.ChapterContext("創世記", 1, root=root)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_clean_payload_passes(self):
        errors, _warnings = manual._readability_issues(self.ctx(GOOD))
        self.assertEqual([], errors)

    def test_lead_style_and_jargon_are_errors(self):
        errors, _warnings = manual._readability_issues(self.ctx(BAD))
        joined = "\n".join(errors)
        self.assertIn("缺導覽段", joined)
        self.assertIn("AI 腔", joined)
        self.assertIn("STEP 寫法", joined)
        self.assertIn("原文（希伯來字、Strong 編號）寫在正文", joined)

    def test_link_only_parens_and_double_attribution_are_errors(self):
        org = GOOD + ("  全章從神起初創造天地開始（[[創造（從無到有）]]）。\n\n"
                      "  KingComments 說：「This moving has the meaning of breeding」（KingComments：這運行有孵育的意思）。\n")
        errors, _warnings = manual._readability_issues(self.ctx(org))
        joined = "\n".join(errors)
        self.assertIn("括號裡只有連結", joined)
        self.assertIn("同一家只標一次", joined)

    def test_entry_bare_verse_is_error(self):
        errors, _warnings = manual._readability_issues(self.ctx(GOOD, ENTRY))
        self.assertTrue(any("E-節" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
