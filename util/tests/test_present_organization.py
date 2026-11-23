import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import present_organization as po  # noqa: E402


def _root():
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    gen = root / "raw_scripture" / "創世記"
    gen.mkdir(parents=True)
    (gen / "第1章.txt").write_text(
        "起初，神創造天地。\n地是空虛混沌，淵面黑暗；神的靈運行在水面上。\n神說：要有光，就有了光。\n"
        "神看光是好的，就把光暗分開了。\n神看光是好的，又說了一次。\n", encoding="utf-8")
    ps = root / "raw_scripture" / "詩篇"
    ps.mkdir(parents=True)
    (ps / "第33章.txt").write_text("\n".join(["甲"] * 8 + ["因為他說有，就有，命立，就立。"]) + "\n", encoding="utf-8")
    po._bible.cache_clear()
    return tmp, root


class ReplaceCodesTests(unittest.TestCase):
    def test_codes_become_names(self):
        text, n = po.replace_codes("CT 說人有靈。KC 指出這點（BH、GT《丁道爾》）。GT 說各家不同。")
        self.assertEqual("黃迦勒說人有靈。KingComments 指出這點（BibleHub、《丁道爾》）。拾穗說各家不同。", text)
        self.assertEqual(5, n)

    def test_headings_quotes_links_untouched_tables_replaced(self):
        src = ("### CT 的看法\n「CT 這樣說」不改。[[CT 條目|CT]] 也不改。\n"
               "| 立場 | 代表 |\n| --- | --- |\n| 甲 | CT（黃迦勒）；GT 中的丁良才 |")
        text, _ = po.replace_codes(src)
        self.assertIn("### CT 的看法", text)
        self.assertIn("「CT 這樣說」", text)
        self.assertIn("[[CT 條目|CT]]", text)
        self.assertIn("| 甲 | 黃迦勒；拾穗中的丁良才 |", text)

    def test_idempotent(self):
        once, _ = po.replace_codes("CT 說。")
        twice, n = po.replace_codes(once)
        self.assertEqual(once, twice)
        self.assertEqual(0, n)


class AnnotateScriptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = _root()

    def tearDown(self):
        self.tmp.cleanup()
        po._bible.cache_clear()

    def ann(self, text):
        return po.annotate_scripture(text, "創世記", 1, self.root)[0]

    def test_unique_quote_in_this_chapter_gets_verse(self):
        self.assertEqual("經文說「神的靈運行在水面上」（2節）。", self.ann("經文說「神的靈運行在水面上」。"))

    def test_existing_parenthesis_is_merged(self):
        self.assertEqual("「神的靈運行在水面上」（2節；《丁道爾》）。", self.ann("「神的靈運行在水面上」（《丁道爾》）。"))

    def test_nearby_verse_number_moves_to_the_quote(self):
        self.assertEqual("整章以「起初，神創造天地」（1節）開始。", self.ann("整章以「起初，神創造天地」開始（第1節）。"))

    def test_skips_short_repeated_annotated_and_see_also(self):
        for src in ("「創造」這個字。", "「神看光是好的」出現兩次。", "「起初，神創造天地」（1節）。",
                    "「起初，神創造天地」（見1節）。", "註釋說「這是另一件事情」。"):
            self.assertEqual(src, self.ann(src))

    def test_other_book_needs_longer_quote(self):
        self.assertEqual("「他說有，就有，命立，就立」（詩33:9）", self.ann("「他說有，就有，命立，就立」"))

    def test_headings_and_tables_untouched(self):
        for src in ("#### 「神的靈運行在水面上」是什麼意思？", "| 「神的靈運行在水面上」 | 甲 |"):
            self.assertEqual(src, self.ann(src))

    def test_wikilink_inside_quote(self):
        self.assertEqual("「[[神的靈的角色|神的靈]]運行在水面上」（2節）", self.ann("「[[神的靈的角色|神的靈]]運行在水面上」"))

    def test_quote_as_link_text_gets_verse_after_link(self):
        self.assertEqual("經文說[[神的靈|「神的靈運行在水面上」]]（2節）。",
                         self.ann("經文說[[神的靈|「神的靈運行在水面上」]]。"))
        self.assertEqual("[[神的靈|「神的靈運行在水面上」]]（2節）", self.ann("[[神的靈|「神的靈運行在水面上」]]（2節）"))


if __name__ == "__main__":
    unittest.main()
