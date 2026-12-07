import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from util import chapter_frontmatter as cf
from util import reader_review as rr

ORG = """本章前言。

#### 星星是什麼？

「And God said, Let there be lights」（KingComments：神說，要有光體。）

> [!original]-
> 卡片內容

| 家 | 說法 |
| --- | --- |
| A | 「The sun and moon」（KingComments：日月星辰受神管理，祂也叫得出它們每一個的名字（賽40:26），它們絕不可被敬拜（申4:19；17:3）。） |

見[[創世記|創1]]與[[日子]]，表格內[[目標\\|文字]]。

#### 人是什麼？

「Only English here」 之後沒有中譯。
"""


class ReaderViewTests(unittest.TestCase):
    def setUp(self):
        self.view = rr.reader_view(ORG)

    def test_callout_removed(self):
        self.assertNotIn("卡片內容", self.view)
        self.assertNotIn("[!original]", self.view)

    def test_english_replaced_by_translation(self):
        # 網站把英文換成中譯時仍標成引句（那還是 KingComments 的話）
        self.assertIn("「神說，要有光體」（KingComments）。", self.view)
        self.assertNotIn("And God said", self.view)

    def test_translation_without_name_and_inner_quotes(self):
        self.assertEqual(rr.reader_view("字典的意思是「to bow」（屈膝）。"), "字典的意思是「屈膝」。")
        self.assertEqual(rr.reader_view("「He said 'go'」（KingComments：他說「去」。）"),
                         "「他說『去』」（KingComments）。")
        # 冒號前不是來源名，整段都是中譯
        self.assertEqual(rr.reader_view("「God said: light」（神說：要有光）"), "「神說：要有光」")
        # 括號裡只有來源名、沒有中譯：只刪英文
        self.assertEqual(rr.reader_view("「Only English」（KingComments）"), "（KingComments）")

    def test_nested_parens_in_table(self):
        self.assertIn(
            "「日月星辰受神管理，祂也叫得出它們每一個的名字（賽40:26），"
            "它們絕不可被敬拜（申4:19；17:3）」（KingComments）。", self.view)
        self.assertNotIn("The sun", self.view)

    def test_english_without_translation_dropped(self):
        self.assertNotIn("Only English", self.view)

    def test_wikilinks(self):
        self.assertIn("見創1與日子，表格內文字。", self.view)
        self.assertNotIn("[[", self.view)

    def test_chinese_quote_kept(self):
        self.assertEqual(rr.reader_view("他說「你好嗎」。"), "他說「你好嗎」。")


class ParseTests(unittest.TestCase):
    HEADINGS = ["星星是什麼？", "人是什麼？"]
    REPLY = """星星是什麼？
答：神造的光體。
卡住：無
#### 人是什麼？
答：答不出
卡住：「某句」讀不通；中譯不通順
[阻擋] 前後矛盾
[建議] 表格太長
BLOCKING: 3
"""

    def test_reader_reply(self):
        p = rr.parse_reader_reply(self.REPLY, self.HEADINGS)
        self.assertEqual(p["answers"], {"星星是什麼？": "神造的光體。", "人是什麼？": "答不出"})
        self.assertEqual(p["blocking"], 3)
        self.assertEqual(p["stuck"], {"人是什麼？": ["「某句」讀不通", "中譯不通順"]})
        self.assertEqual(len(p["problems"]), 2)

    def test_blocking_takes_larger(self):
        p = rr.parse_reader_reply("[阻擋] a\n[阻擋] b\nBLOCKING: 1", [])
        self.assertEqual(p["blocking"], 2)
        p = rr.parse_reader_reply("[阻擋] a\nBLOCKING: 3", [])
        self.assertEqual(p["blocking"], 3)
        p = rr.parse_reader_reply("甲？\n答：x\n卡住：一；二；三\n[阻擋] a\nBLOCKING: 1", ["甲？"])
        self.assertEqual(p["blocking"], 4)

    def test_stuck_split_ignores_semicolons_inside_quotes(self):
        reply = ("甲？\n答：x\n卡住：「這八道命令……衍生物；而因沒有任何仲介者」一句塞太多；"
                 "「人原來也是正直（傳七29）；這兩樣因犯罪而失去了」要回讀\nBLOCKING: 2")
        p = rr.parse_reader_reply(reply, ["甲？"])
        self.assertEqual(len(p["stuck"]["甲？"]), 2)
        self.assertEqual(p["blocking"], 2)

    def test_judge(self):
        text = "星星是什麼？｜MATCH\n人是什麼？｜MISMATCH：讀者答不出\nMISMATCH: 1"
        j = rr.parse_judge(text, self.HEADINGS)
        self.assertEqual(j["mismatch"], 1)
        self.assertTrue(j["verdicts"]["人是什麼？"].startswith("MISMATCH"))

    def test_judge_missing_heading_is_mismatch(self):
        j = rr.parse_judge("星星是什麼？｜MATCH\nMISMATCH: 0", self.HEADINGS)
        self.assertEqual(j["mismatch"], 1)


class KeyAndPassTests(unittest.TestCase):
    def test_missing_key(self):
        answers, missing = rr.key_for(["A？", "B？"], [{"heading": "A？", "answer": "甲"}])
        self.assertEqual(answers, {"A？": "甲"})
        self.assertEqual(missing, ["B？"])

    def test_headings_of(self):
        self.assertEqual(rr.headings_of(ORG), ["星星是什麼？", "人是什麼？"])

    def test_pass(self):
        ok = {"blocked": False, "blocking": 0}
        j0 = {"mismatch": 0}
        both = {"codex": ok, "gemini": ok}
        self.assertTrue(rr.compute_pass(both, {"codex": j0, "gemini": j0}, []))
        self.assertFalse(rr.compute_pass(both, {"codex": j0, "gemini": {"mismatch": 1}}, []))
        self.assertFalse(rr.compute_pass(both, {"codex": j0, "gemini": j0}, ["缺"]))
        self.assertFalse(rr.compute_pass({"codex": ok, "gemini": {"blocked": True}}, {"codex": j0}, []))
        self.assertFalse(rr.compute_pass({"codex": ok, "gemini": {"blocked": False, "blocking": 2}},
                                         {"codex": j0, "gemini": j0}, []))
        self.assertFalse(rr.compute_pass({"codex": ok}, {"codex": j0}, []))


class QualifyFlowTests(unittest.TestCase):
    def test_no_model_calls_in_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(rr, "OUT_DIR", Path(tmp)), \
                mock.patch.dict(rr.CALLERS, {"codex": mock.Mock(side_effect=AssertionError),
                                             "gemini": mock.Mock(side_effect=AssertionError)}):
            f = Path(tmp) / "org.md"
            f.write_text("## 本章整理\n\n" + ORG, encoding="utf-8")
            import contextlib, io
            args = mock.Mock(file=str(f), readers="codex,gemini", no_key=True, dry_run=True)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rr.qualify("創世記", 1, args), 0)
            self.assertTrue((Path(tmp) / "創世記1_view.md").exists())


class AdjudicateTests(unittest.TestCase):
    """合格＝理解測驗 0 錯＋Opus 逐項裁定讀者的阻擋（使用者 2026-12-07）。"""

    def run_adj(self, verdicts, mismatch=0):
        import contextlib, io
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            chap = root / "01 創世記"
            (chap / ".tmp" / "第1章").mkdir(parents=True)
            org_file = root / "org.md"
            org_file.write_text("## 本章整理\n\n" + ORG, encoding="utf-8")
            org = rr.load_organization("創世記", 1, str(org_file))
            qual = {"org_sha256": cf.organization_hash(org), "tainted": False,
                    "readers": {"codex": {"blocked": False, "items": ["阻擋：甲"]},
                                "gemini": {"blocked": False, "items": []}},
                    "judge": {"codex": {"mismatch": mismatch}, "gemini": {"mismatch": 0}}, "pass": False}
            qp = chap / ".tmp" / "第1章" / "qualification.json"
            qp.write_text(json.dumps(qual, ensure_ascii=False), encoding="utf-8")
            adj = root / "adj.yaml"
            adj.write_text(verdicts, encoding="utf-8")
            with mock.patch.object(rr, "book_directory", return_value=chap), \
                    contextlib.redirect_stdout(io.StringIO()):
                code = rr.adjudicate("創世記", 1, str(adj), str(org_file))
            return code, json.loads(qp.read_text(encoding="utf-8"))

    def test_all_not_blocking_passes(self):
        code, data = self.run_adj("- {reader: codex, index: 1, verdict: 不擋, reason: 來源沒有多講}\n")
        self.assertEqual(code, 0)
        self.assertTrue(data["pass"])
        self.assertEqual(data["adjudication"]["items"][0]["verdict"], "不擋")

    def test_real_problem_or_missing_reason_fails(self):
        self.assertEqual(self.run_adj("- {reader: codex, index: 1, verdict: 真問題, reason: 掛名錯}\n")[0], 1)
        self.assertEqual(self.run_adj("- {reader: codex, index: 1, verdict: 不擋, reason: ''}\n")[0], 1)

    def test_judge_mismatch_fails(self):
        code, _ = self.run_adj("- {reader: codex, index: 1, verdict: 不擋, reason: 偏好}\n", mismatch=1)
        self.assertEqual(code, 1)


class LockTests(unittest.TestCase):
    def test_second_run_on_same_chapter_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(rr, "OUT_DIR", Path(tmp)):
            with rr.ChapterLock("創世記1"):
                with self.assertRaises(SystemExit):
                    with rr.ChapterLock("創世記1"):
                        pass
            self.assertFalse((Path(tmp) / "創世記1.lock").exists())


class GuardTests(unittest.TestCase):
    """驗收期間只有本章與驗收工具的變動算數；別章同時在改不影響（2026-12-07 創1／創2 並行）。"""

    def run_guard(self, changed, chapter_paths):
        with mock.patch.object(rr, "git_snapshot", return_value={}), \
                mock.patch.object(rr, "snapshot_changes", return_value=changed):
            return rr._guard({"x": 1}, chapter_paths)

    def test_other_chapter_changes_do_not_taint(self):
        paths = ("01 創世記/第1章.md", "01 創世記/.tmp/第1章/")
        self.assertFalse(self.run_guard(["01 創世記/第2章.md", ".tmp/rewrite/創2_org.md"], paths))

    def test_own_chapter_or_tools_taint(self):
        paths = ("01 創世記/第1章.md", "01 創世記/.tmp/第1章/")
        self.assertTrue(self.run_guard(["01 創世記/.tmp/第1章/reader_answers.yaml"], paths))
        self.assertTrue(self.run_guard(["util/reader_review.py"], paths))

    def test_calibration_keeps_strict_guard(self):
        self.assertTrue(self.run_guard(["writing_rules.md"], ()))


class FrontmatterTests(unittest.TestCase):
    MD = "# 創世記 第1章\n\n## 本章整理\n\n本文。\n\n**參考資料**\n- x\n"

    def _qual(self, tmp, org, passed=True, sha=None):
        d = Path(tmp) / ".tmp" / "第1章"
        d.mkdir(parents=True)
        (d / "qualification.json").write_text(json.dumps(
            {"pass": passed, "org_sha256": sha or cf.organization_hash(org)}), encoding="utf-8")
        return d / "qualification.json"

    def test_new_chapter_gets_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = cf.apply_draft(self.MD, None, Path(tmp) / "no.json")
            self.assertTrue(out.startswith("---\ndraft: true\n---\n\n# 創世記"))

    def test_valid_qualification_no_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            q = self._qual(tmp, "本文。")
            self.assertTrue(cf.apply_draft(self.MD, None, q).startswith("# 創世記"))
            drafted = "---\ndraft: true\n---\n\n" + self.MD
            self.assertTrue(cf.apply_draft(self.MD, drafted, q).startswith("# 創世記"))

    def test_stale_or_failed_qualification_keeps_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            q = self._qual(tmp, "本文。", sha="0" * 64)
            self.assertTrue(cf.apply_draft(self.MD, None, q).startswith("---\ndraft: true"))
        with tempfile.TemporaryDirectory() as tmp:
            q = self._qual(tmp, "本文。", passed=False)
            self.assertTrue(cf.apply_draft(self.MD, None, q).startswith("---\ndraft: true"))

    def test_existing_published_chapter_stays_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(cf.apply_draft(self.MD, self.MD, Path(tmp) / "no.json"), self.MD)

    def test_draft_chapter_stays_draft_without_qualification(self):
        with tempfile.TemporaryDirectory() as tmp:
            drafted = "---\ndraft: true\n---\n\n" + self.MD
            out = cf.apply_draft(self.MD, drafted, Path(tmp) / "no.json")
            self.assertTrue(out.startswith("---\ndraft: true\n---\n\n# 創世記"))
            self.assertEqual(out.count("draft: true"), 1)

    def test_readers_handle_frontmatter(self):
        from util import check_readability, render_chapter
        drafted = cf.DRAFT_BLOCK + self.MD
        self.assertEqual(check_readability.organization_of(drafted), "本文。")
        self.assertEqual(cf.organization_of_markdown(drafted), "本文。")
        _vl, content, _m = render_chapter.parse_chapter(drafted)
        self.assertEqual(content["book"], "創世記")
        self.assertEqual(content["chapter"], 1)
        self.assertEqual(content["organization"], "本文。")

    def test_hash_consistent_with_reader_review(self):
        self.assertEqual(rr.organization_hash("本文。\n"), cf.organization_hash("本文。"))


class CalibrationTests(unittest.TestCase):
    def test_cases_load_and_score(self):
        cases = rr.load_cases()
        self.assertEqual(cases[0]["name"], "創1舊稿")
        scored = rr.score_expect(["數位", "表格"], "太像數位字典")
        self.assertEqual(scored, [("數位", True), ("表格", False)])

    def test_calibration_prompt_uses_reader_format(self):
        p = rr.reader_prompt("x", ["甲？"], "t")
        self.assertIn("卡住：", p)
        self.assertIn("BLOCKING", p)

    def test_calibration_view_keeps_english_drops_callout(self):
        v = rr.calibration_view("「English」（X：中）\n> 卡\n[[a|b]]")
        self.assertIn("English", v)
        self.assertNotIn("卡", v)
        self.assertIn("b", v)


if __name__ == "__main__":
    unittest.main()
