# -*- coding: utf-8 -*-
"""writing_rules.md 是寫作規則唯一的權威版本；M3／M6 prompt 從它讀規則。

使用者 2026-12-07：「prompt 這麼多真的有用嗎」——條文越長、分散在越多檔案，寫的人越抓不到重點，
規則之間也越容易打架。這裡守住三件事：區段都在、prompt 真的從 md 讀、放進 prompt 的總字數有上限。
要放寬上限，先刪掉沒有人驗的規則。
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "util"))

import run_chapter as rc  # noqa: E402

RULES = ROOT / "writing_rules.md"
# 放進 M6（本章整理）與 M3（條目）prompt 的寫作規則總字數上限（2026-12-07 整併後約 3,000／2,300 字）
M6_RULES_MAX = 3500
M3_RULES_MAX = 2800


class WritingRulesTests(unittest.TestCase):
    def test_prompt_sections_exist(self):
        for name in ("acceptance", "common", "chapter", "entry"):
            self.assertTrue(rc.writing_rules_section(name).strip(), name)

    def test_prompt_constants_come_from_the_md(self):
        self.assertEqual(rc.PLAIN_LANGUAGE_RULES, rc.writing_rules_section("common"))
        self.assertEqual(rc.CHAPTER_TEACHING_RULES,
                         rc.writing_rules_section("acceptance") + rc.writing_rules_section("chapter"))
        self.assertEqual(rc.ENTRY_WRITING_RULES, rc.writing_rules_section("entry"))

    def test_inlined_rules_stay_short(self):
        m6 = len(rc.PLAIN_LANGUAGE_RULES) + len(rc.CHAPTER_TEACHING_RULES)
        m3 = len(rc.PLAIN_LANGUAGE_RULES) + len(rc.ENTRY_WRITING_RULES)
        self.assertLessEqual(m6, M6_RULES_MAX, f"M6 寫作規則 {m6} 字，超過上限 {M6_RULES_MAX}")
        self.assertLessEqual(m3, M3_RULES_MAX, f"M3 寫作規則 {m3} 字，超過上限 {M3_RULES_MAX}")

    def test_every_acceptance_criterion_names_who_checks_it(self):
        rows = [ln for ln in rc.writing_rules_section("acceptance").splitlines()
                if re.match(r"^\|\s*\d+\.", ln)]
        self.assertGreaterEqual(len(rows), 5)
        for row in rows:
            cells = [c.strip() for c in row.strip("|").split("|")]
            self.assertEqual(len(cells), 2, row)
            self.assertTrue(cells[1], f"合格標準沒有寫誰來驗：{row}")

    def test_missing_section_is_an_error(self):
        with self.assertRaises(RuntimeError):
            rc.writing_rules_section("不存在的區段")


if __name__ == "__main__":
    unittest.main()
