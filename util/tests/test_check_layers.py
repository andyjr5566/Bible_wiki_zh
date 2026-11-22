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
    (root / "raw_scripture" / "詩篇").mkdir(parents=True)
    (root / "raw_scripture" / "詩篇" / "第33章.txt").write_text(
        "\n".join(["甲"] * 8 + ["因為他說有，就有，命立，就立。"]) + "\n", encoding="utf-8")
    return tmp, root


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = _root_with_scripture()

    def tearDown(self):
        self.tmp.cleanup()

    def rules(self, org):
        return [f.rule for f in cl.audit(org, "創世記", 1, self.root).findings]

    def test_layered_chapter_is_clean(self):
        org = (
            "整章以「起初，神創造天地」（1節）開始（黃迦勒、《精讀本》）。\n\n"
            "就像詩篇說的：「他說有，就有，命立，就立」（[[詩篇33篇神話語創造|詩33:9]]；另見詩33:6）。\n\n"
            "> [!original]- 「創造」\n> 原文是 בָּרָא（H1254A）。\n\n"
            "> [!background]- 古代近東\n> 背景（《舊約背景註釋》）。\n\n"
            "> [!application]- 靈意\n> 應用（KingComments）。\n"
        )
        self.assertEqual([], self.rules(org))

    def test_codes_hebrew_outside_card_and_other_callouts(self):
        org = "CT 說「創造」是 בָּרָא（H1254A）。\n\n> [!note] 舊式\n> GT 說了一句。\n"
        got = self.rules(org)
        self.assertEqual(2, got.count("CODE"))
        self.assertIn("ORIG", got)
        self.assertIn("CALLOUT", got)

    def test_strong_number_inside_original_card_is_fine(self):
        self.assertEqual([], self.rules("> [!original]- 字\n> STEP：H3772H、H1285。\n"))

    def test_eval_phrases(self):
        self.assertEqual(["EVAL"], self.rules("《丁道爾》從語言學補一筆：蛙可能是擬聲詞。\n"))
        self.assertEqual(["EVAL"], self.rules("《串珠》一句話就點破了這裡的諷刺。\n"))

    def test_scripture_quote_must_match_the_cited_verse(self):
        self.assertEqual([], self.rules("「神的靈運行在水面上」（第2節）\n"))
        self.assertEqual([], self.rules("「神的靈運行在水面上」（2節）\n"))
        self.assertEqual(["SCRQ"], self.rules("「神的靈在水面上孵育」（2節）\n"))
        # 註釋的話引經節佐證要寫「見」，就不算經文引句
        self.assertEqual([], self.rules("「孵育新的生命」（見2節）\n"))
        # 沒有這一卷的經文檔就不判
        self.assertEqual([], self.rules("「隨便一句」（賽40:26）\n"))

    def test_unregistered_commentary_title(self):
        self.assertEqual(["SRCNAME"], self.rules("這是《某某聖經註釋》的看法。\n"))
        self.assertEqual([], self.rules("丁良才《創世紀註釋》說人有永不死的靈。\n"))
        self.assertEqual([], self.rules("古代文獻《奈費爾蒂的異象》也這樣說。\n"))

    def test_fenced_code_is_skipped_except_codes(self):
        self.assertEqual([], self.rules("```mermaid\nflowchart TD\n  A[\"בָּרָא\"]\n```\n"))


class IssuesForCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = _root_with_scripture()

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_chapter_errors_old_chapter_warnings(self):
        org = "CT 說了一句。\n"
        errors, warns = cl.issues_for_check(org, "創世記", 1, True, root=self.root)
        self.assertEqual(1, len(errors))
        self.assertEqual([], warns)
        errors, warns = cl.issues_for_check(org, "創世記", 1, False, root=self.root)
        self.assertEqual([], errors)
        self.assertEqual(1, len(warns))

    def test_srcname_is_only_a_warning(self):
        errors, warns = cl.issues_for_check("《某某聖經註釋》。\n", "創世記", 1, True, root=self.root)
        self.assertEqual([], errors)
        self.assertEqual(1, len(warns))


class OrganizationOfTests(unittest.TestCase):
    def test_cuts_heading_and_references(self):
        md = "# 書\n\n## 本章整理\n\n正文\n\n**參考資料**\n資料來源：甲\nhttps://x\n"
        self.assertEqual("正文", cl.organization_of(md).strip())


if __name__ == "__main__":
    unittest.main()
