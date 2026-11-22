import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

UTIL_DIR = Path(__file__).resolve().parents[1]
if str(UTIL_DIR) not in sys.path:
    sys.path.insert(0, str(UTIL_DIR))

import remediation
import verify_links
import validate_knowledge_base as vkb


class FormatFixHintsTests(unittest.TestCase):
    def test_empty_hints_produce_no_block(self):
        self.assertEqual("", remediation.format_fix_hints([]))
        self.assertEqual("", remediation.format_fix_hints([("問題", [])]))

    def test_block_lists_problem_and_actions(self):
        block = remediation.format_fix_hints([("有東西壞了", ["跑 A", "跑 B"])])
        self.assertIn("如何修復", block)
        self.assertIn("有東西壞了", block)
        self.assertIn("→ 跑 A", block)
        self.assertIn("→ 跑 B", block)


class VerifyFixHintsTests(unittest.TestCase):
    def _report(self, broken=0, invalid=0):
        return {
            "broken_links_count": broken,
            "invalid_scripture_refs_count": invalid,
            "unknown_links_count": 0,
        }

    def test_pending_only_yields_no_hints(self):
        self.assertEqual([], verify_links._verify_fix_hints(self._report()))

    def test_broken_and_invalid_each_trigger_a_hint(self):
        hints = verify_links._verify_fix_hints(self._report(broken=2, invalid=1))
        problems = " ".join(p for p, _ in hints)
        self.assertIn("BROKEN", problems)
        self.assertIn("INVALID", problems)

    def test_only_broken_omits_invalid_hint(self):
        hints = verify_links._verify_fix_hints(self._report(broken=1))
        problems = " ".join(p for p, _ in hints)
        self.assertIn("BROKEN", problems)
        self.assertNotIn("INVALID", problems)


class ValidateFixHintsTests(unittest.TestCase):
    def test_ambiguous_wikilink_detected(self):
        hints = vkb.fix_hints_for(["a.md:3: 歧義裸 WikiLink [[摩西]] 必須改用完整 target"])
        self.assertTrue(any("歧義" in p for p, _ in hints))

    def test_protected_region_detected(self):
        hints = vkb.fix_hints_for(["某條目: 既有正式條目的保護區被修改：定義"])
        self.assertTrue(any("保護區" in p for p, _ in hints))

    def test_structural_error_falls_through_to_generic(self):
        hints = vkb.fix_hints_for(["x.md: frontmatter 缺 type 欄位"])
        self.assertTrue(any("結構" in p for p, _ in hints))

    def test_no_errors_no_hints(self):
        self.assertEqual([], vkb.fix_hints_for([]))


class ProtectedErrataTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.name = "link_folder/主題/勘誤.md"
        self.entry = self.root / self.name
        self.entry.parent.mkdir(parents=True)
        self.entry.write_text("## 定義\n原來的寫法\n", encoding="utf-8")
        self.addCleanup(patch.stopall)
        patch.object(vkb, "ROOT", self.root).start()
        patch.object(vkb, "_git", side_effect=self.git).start()
        self.record = {
            "path": self.name,
            "section": "定義",
            "before_sha256": vkb.protected_section_sha256("原來的寫法"),
            "after_sha256": vkb.protected_section_sha256("依來源更正的寫法"),
            "reason": "修正定義中的引文",
            "evidence": [{"source": "raw_data/source.txt", "quote": "依來源更正的寫法"}],
        }
        source = self.root / self.record["evidence"][0]["source"]
        source.parent.mkdir()
        source.write_text("這裡有依來源更正的寫法。", encoding="utf-8")
        self.entry.write_text("## 定義\n依來源更正的寫法\n", encoding="utf-8")

    def git(self, *args):
        if args[0] == "diff":
            self.assertEqual(args, ("diff", "--name-only", "-z", "HEAD", "--", "link_folder"))
            return subprocess.CompletedProcess(args, 0, self.name + "\0", "")
        self.assertEqual(args, ("show", f"HEAD:{self.name}"))
        return subprocess.CompletedProcess(args, 0, "## 定義\n原來的寫法\n", "")

    def write_record(self):
        path = self.root / vkb.PROTECTED_ERRATA_PATH
        path.parent.mkdir()
        path.write_text(json.dumps([self.record], ensure_ascii=False), encoding="utf-8")

    def test_protected_replacement_requires_exact_record(self):
        self.assertIn("保護區被修改", vkb.validate_protected_changes("HEAD")[0])
        self.write_record()
        self.assertEqual([], vkb.validate_protected_changes("HEAD"))
        self.entry.write_text("## 定義\n依來源更正的寫法，附帶其他改動\n", encoding="utf-8")
        self.assertIn("保護區被修改", vkb.validate_protected_changes("HEAD")[0])

    def test_erratum_evidence_must_match_source(self):
        self.record["evidence"][0]["quote"] = "這句沒有出現在來源"
        self.write_record()
        self.assertIn("逐字證據", vkb.validate_protected_changes("HEAD")[0])

    def test_erratum_evidence_must_be_in_source_directory(self):
        self.record["evidence"][0]["source"] = "raw_data/../other.txt"
        self.write_record()
        self.assertIn("不適用的路徑", vkb.validate_protected_changes("HEAD")[0])

    def test_existing_text_can_still_be_extended(self):
        self.entry.write_text("## 定義\n原來的寫法\n補充說明\n", encoding="utf-8")
        self.assertEqual([], vkb.validate_protected_changes("HEAD"))


if __name__ == "__main__":
    unittest.main()
