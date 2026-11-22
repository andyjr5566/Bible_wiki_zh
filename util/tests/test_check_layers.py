import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check_layers as cl  # noqa: E402


def _root_with_scripture():
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    (root / "raw_scripture" / "創世記").mkdir(parents=True)
    (root / "raw_scripture" / "創世記" / "第1章.txt").write_text(
        "起初，神創造天地。\n地是空虛混沌，淵面黑暗；神的靈運行在水面上。\n", encoding="utf-8")
    return tmp, root


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = _root_with_scripture()

    def tearDown(self):
        self.tmp.cleanup()

    def rules(self, org):
        return [f.rule for f in cl.audit(org, "創世記", 1, self.root).findings]

    def test_codes_cards_and_hebrew_are_not_this_checks_business(self):
        # 代號、callout、句中原文都交給程式與網站處理，不再報
        self.assertEqual([], self.rules("CT 說「創造」是 בָּרָא（H1254A）。\n\n> [!note] 舊式\n> GT 說了一句。\n"))

    def test_scripture_quote_must_match_the_cited_verse(self):
        self.assertEqual([], self.rules("「神的靈運行在水面上」（第2節）\n"))
        self.assertEqual([], self.rules("「神的靈運行在水面上」（2節；《丁道爾》）\n"))
        self.assertEqual(["SCRQ"], self.rules("「神的靈在水面上孵育」（2節）\n"))
        self.assertEqual([], self.rules("「孵育新的生命」（見2節）\n"))
        self.assertEqual([], self.rules("「隨便一句」（賽40:26）\n"))  # 沒有這一卷的經文檔就不判

    def test_eval_phrases(self):
        self.assertEqual(["EVAL"], self.rules("《丁道爾》從語言學補一筆：蛙可能是擬聲詞。\n"))
        self.assertEqual(["EVAL"], self.rules("《串珠》一句話就點破了這裡的諷刺。\n"))

    def test_unregistered_commentary_title(self):
        self.assertEqual(["SRCNAME"], self.rules("這是《某某聖經註釋》的看法。\n"))
        self.assertEqual([], self.rules("丁良才《創世紀註釋》說人有永不死的靈。\n"))
        self.assertEqual([], self.rules("古代文獻《奈費爾蒂的異象》也這樣說。\n"))

    def test_fenced_code_is_skipped(self):
        self.assertEqual([], self.rules("```mermaid\nflowchart TD\n  A[\"說得最尖\"]\n```\n"))


class IssuesForCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = _root_with_scripture()

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_scrq_blocks_and_only_new_chapters(self):
        bad = "「神的靈在水面上孵育」（2節）\n"
        errors, warns = cl.issues_for_check(bad, "創世記", 1, True, root=self.root)
        self.assertEqual((1, 0), (len(errors), len(warns)))
        errors, warns = cl.issues_for_check(bad, "創世記", 1, False, root=self.root)
        self.assertEqual((0, 1), (len(errors), len(warns)))
        errors, warns = cl.issues_for_check("《丁道爾》補一筆。\n", "創世記", 1, True, root=self.root)
        self.assertEqual((0, 1), (len(errors), len(warns)))


class OrganizationOfTests(unittest.TestCase):
    def test_cuts_heading_and_references(self):
        md = "# 書\n\n## 本章整理\n\n正文\n\n**參考資料**\n資料來源：甲\nhttps://x\n"
        self.assertEqual("正文", cl.organization_of(md).strip())


if __name__ == "__main__":
    unittest.main()
