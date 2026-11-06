import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import extract_stepbible  # noqa: E402
import step_writing  # noqa: E402


SAMPLE_STEP = """# STEP Bible — Numbers 30

## Numbers 30:2

**Original:** נַפְשׁ֔/וֹ מִן־

| # | 原文 | Transliteration | Context gloss | Strong | Morphology | Brief lexicon |
|---:|---|---|---|---|---|---|
| 1 | נַפְשׁ֔/וֹ | naf.Sh/o | self/ his | H5315I | HNcfsc/Sp3ms — Noun (Singular Feminine, Construct) + Suffix (Third Singular Masculine) | נֶ֫פֶשׁ (ne.phesh): soul: myself |
| 2 | מִן\\־ | min- | from | H4480A | HR — Preposition | from |
"""


class FindIssuesTests(unittest.TestCase):
    def kinds(self, text):
        return [(k, t) for k, t in step_writing.find_issues(text)]

    def test_catches_suffix_and_prefix_forms(self):
        for token in ("naf.Sh/o", "le./'Ish", "ki/n.cha.Lim", "mi./Yom", "va/i.yikh.Rot", "ye.ki.Me./nu"):
            self.assertIn(("斜線音譯", token), self.kinds(f"原文是 {token}（H1）"), token)

    def test_hebrew_slash_and_labels(self):
        self.assertIn(("斜線原文字", "בְּ/יָד"), self.kinds("原文是 בְּ/יָד רָמָה"))
        for label in ("簡要詞典義", "簡要義域", "簡要辭典", "context gloss", "brief lexicon"):
            self.assertEqual([("詞典欄位", label)], self.kinds(f"{label} 是 x"))

    def test_raw_lexicon_and_word_gloss_label(self):
        self.assertIn(("字典原格式", "ge.vul: "), self.kinds("是 ge.vul（H1366G，ge.vul: border: boundary）"))
        self.assertIn(("字典原格式", "army: "), self.kinds("是 tsa.va（H6635I，army: duty）"))
        self.assertIn(("詞典欄位", "逐字解"), self.kinds("本節逐字解 you will cut"))
        self.assertEqual([], self.kinds("字典的意思是「to make: offer」（做；獻）"))

    def test_ignores_morphology_urls_paths_and_quotes(self):
        for text in (
            "HNcfsc/Sp3ms 與 HR/Ncmsc/Sp2ms",
            "and/or",
            "https://biblehub.com/study/numbers/15.htm",
            "raw_data/stepbible_numbers_30.txt",
            "GT 說「原文作 naf.Sh/o」",
            "見 [[a.b/c.d]]",
        ):
            self.assertEqual([], self.kinds(text), text)


class LemmaTests(unittest.TestCase):
    def test_rendered_lexicon_head_gives_lemma(self):
        doc = extract_stepbible.parse_rendered_markdown_text(SAMPLE_STEP)
        words = doc.verses[2]
        self.assertEqual("ne.phesh", words[0].lexicon_transliteration)
        self.assertEqual("", words[1].lexicon_transliteration)  # 詞形就是原形時 lexicon 欄沒有字頭

    def test_describe_suggests_lemma(self):
        doc = extract_stepbible.parse_rendered_markdown_text(SAMPLE_STEP)
        msg = step_writing.describe("斜線音譯", "naf.Sh/o", step_writing.lemma_map(doc))
        self.assertIn("原形 ne.phesh（H5315I", msg)


class FormIssueTests(unittest.TestCase):
    def setUp(self):
        self.lemmas = step_writing.lemma_map(extract_stepbible.parse_rendered_markdown_text(SAMPLE_STEP))

    def test_inflected_form_suggests_lemma(self):
        self.assertEqual([("Ne.Phesh", "ne.phesh")], step_writing.find_form_issues("STEP 是 Ne.Phesh（H5315I）。", self.lemmas))

    def test_lemma_and_hinted_sentence_pass(self):
        self.assertEqual([], step_writing.find_form_issues("原形是 ne.phesh。", self.lemmas))
        self.assertEqual([], step_writing.find_form_issues("這一節用的是 min- 的連寫詞形。", self.lemmas))


if __name__ == "__main__":
    unittest.main()
