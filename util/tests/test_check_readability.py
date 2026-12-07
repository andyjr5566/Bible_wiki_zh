# -*- coding: utf-8 -*-
"""可讀性報告的判定測試：量的是呈現（來源代號的頻率、導覽段、內部寫法），不是內容多寡。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from util import check_readability as cr  # noqa: E402

SOURCE_LED = """書23 約書亞對首領說了臨別的話；這一章他把眾支派召到示劍重新立約。

### 聚集在示劍（v1）

GT 說書23 是約書亞臨別前給領袖的贈言。

KC 也說約書亞在前一章對長老說話。

CT 與 GT 說這裡是亞伯拉罕第一次築壇的地方（創12:6-7）。

### 立約與立石（v25-28）

STEP語言資料顯示「立約」是 va/i.yikh.Rot ... be.Rit（H3772H，簡要詞典義 ka.rat: to cut）。

CT 說石頭「聽見了耶和華」是擬人式的筆法。
"""

QUESTION_LED = """約書亞在離世前把眾支派召到示劍，帶他們重新與耶和華立約。

### 聚集在示劍（v1）

為什麼選在示劍？亞伯拉罕進迦南後第一次在這裡築壇（創12:6-7），雅各也在這裡要全家除掉外邦神（創35:4）（CT、GT）。

不過約書亞記裡，以色列人平常在吉甲或示羅集會（GT《研經資料》）。

### 立約與立石（v25-28）

「立約」的原文字面是「切」，指立約時切開祭牲的作法（H3772H）。

石頭「聽見了耶和華」是擬人的寫法（CT）。
"""


class OrganizationAuditTests(unittest.TestCase):
    def test_source_led_text_scores_high(self):
        row = cr.audit_organization(SOURCE_LED)
        self.assertEqual(row["label_led"], 5)
        self.assertEqual(row["paragraphs"], 6)
        self.assertEqual(row["open_label"], ["聚集在示劍（v1）", "立約與立石（v25-28）"])
        self.assertTrue(row["lead"])
        kinds = {hit.split("「")[0] for hit in row["jargon"]}
        self.assertEqual(kinds, {"斜線音譯", "詞典欄位"})

    def test_question_led_text_scores_low(self):
        row = cr.audit_organization(QUESTION_LED)
        self.assertEqual(row["label_led"], 0)
        self.assertEqual(row["open_label"], [])
        self.assertEqual(row["jargon"], [])
        self.assertLess(row["label_density"], cr.audit_organization(SOURCE_LED)["label_density"])

    def test_bracketed_strong_number_is_not_jargon(self):
        row = cr.audit_organization("### 創造（v1）\n\n「創造」用的是 בָּרָא（H1254A）。\n")
        self.assertEqual(row["jargon"], [])

    def test_missing_lead_paragraph(self):
        row = cr.audit_organization("### 一（v1-3）\n\nCT 說……\n")
        self.assertFalse(row["lead"])
        lead_is_label = cr.audit_organization("KC 說這章……\n\n### 一（v1-3）\n\n經文說……\n")
        self.assertFalse(lead_is_label["lead"])

    def test_labels_inside_quotes_are_not_counted(self):
        row = cr.audit_organization("### 一（v1）\n\n註釋說「CT 與 GT 的看法」。\n")
        self.assertEqual(row["labels"], 0)

    def test_style_patterns_skip_quotes(self):
        hit = cr.audit_organization("### 一（v1）\n\n值得注意的是神先說話。\n")
        self.assertTrue(hit["style"])
        quoted = cr.audit_organization("### 一（v1）\n\n經文說「不是你們揀選了我，是我揀選了你們」。\n")
        self.assertEqual(quoted["style"], [])

    def test_book_names_count_as_sources_and_say_lists_are_flagged(self):
        # 創9 實例：代號換成書名後代號指標下降，但仍是一家一句的清單
        listed = ("### 虹（v13）\n\n虹是不是第一次出現：丁良才說，先前未必無虹；CT 說，此時才以虹為記號；"
                  "《啟導本》說，神只是指定天上的虹；《精讀本》說，以前從未有虹是無理的解釋。\n")
        merged = ("### 虹（v13）\n\n虹不是洪水後才第一次出現，神是在這時才指定它作立約的記號"
                  "（丁良才、CT、《啟導本》、《精讀本》）。\n")
        a, b = cr.audit_organization(listed), cr.audit_organization(merged)
        self.assertEqual(a["labels"], 1)
        self.assertEqual(a["names"], 4)
        self.assertEqual(a["says"], 4)
        self.assertEqual(len(a["saylist"]), 1)
        self.assertEqual(b["names"], 4)
        self.assertEqual(b["says"], 0)
        self.assertEqual(b["saylist"], [])

    def test_name_only_attribution_is_flagged_quote_first_is_not(self):
        # 使用者 2026-11-23：只有結論＋一串來源名，讀者看不到各家實際說了什麼
        merged = ("### 虹（v13）\n\n虹不是洪水後才第一次出現，神是在這時才指定它作立約的記號"
                  "（丁良才、CT、《啟導本》、《精讀本》）。\n")
        subjects = "### 創造（v1）\n\nBibleHub、黃迦勒與拾穗綜合整本聖經的用法，進一步理解為從無到有的創造。\n"
        generic = "### 神（v1）\n\n部分學者認為這裡隱含三位一體的啟示（丁良才《創世紀註釋》）。\n"
        quoted = ("### 虹（v13）\n\n丁良才說：「先前未必無虹，當時神才把虹當作立約的證據。」"
                  "CT、《啟導本》也這樣解釋。所以虹早就有，神這時才指定它作立約的記號。\n")
        self.assertEqual(len(cr.audit_organization(merged)["nameonly"]), 1)
        self.assertEqual(len(cr.audit_organization(subjects)["nameonly"]), 1)
        self.assertEqual(len(cr.audit_organization(generic)["nameonly"]), 1)
        self.assertEqual(cr.audit_organization(quoted)["nameonly"], [])

    def test_single_source_paraphrase_is_flagged(self):
        # 創1 實例（2026-11-27）：單一來源＋認為／指出＋轉述，沒有原話
        para = "### 第六天（v24-25）\n\n《丁道爾》認為，第24節的三類動物可能廣泛而言，是指家畜、小動物和野獸。\n"
        quoted = ("### 第六天（v24-25）\n\n第24節的三類動物，「可能廣泛而言，是指家畜、小動物和野獸」（《丁道爾》）。\n")
        intro = "### 我們（v26）\n\n賈斯樂郝威列出幾種說法。有人說這是神向天使說話，他認為：「這種解釋並不太對」。\n"
        hits = cr.audit_organization(para)["nameonly"]
        self.assertEqual(len(hits), 1)
        self.assertIn("單家轉述", hits[0])
        self.assertEqual(cr.audit_organization(quoted)["nameonly"], [])
        self.assertEqual(cr.audit_organization(intro)["nameonly"], [])

    def test_several_sources_quoted_in_one_paragraph_is_crowded(self):
        # 使用者 2026-10-28、11-23：參考資料全部塞成一段會看起來很混亂
        crowded = ("### 空虛混沌（v2）\n\n認為一開始就是未成形的，拾穗說：「這強調的是一種荒蕪而空曠的狀態。」"
                   "《雷氏研讀本》說：「子句的結構不支持一個連續的陳述句」。\n")
        split = ("### 空虛混沌（v2）\n\n認為一開始就是未成形的，拾穗說：「這強調的是一種荒蕪而空曠的狀態。」\n\n"
                 "《雷氏研讀本》說：「子句的結構不支持一個連續的陳述句」。\n")
        echo = ("### 虹（v13）\n\n丁良才說：「先前未必無虹，當時神才把虹當作立約的證據。」CT、《啟導本》也這樣解釋。\n")
        scripture = "### 創造（v1）\n\n黃迦勒解釋「起初，神創造天地」（1節）這句話，丁良才說：「創造就是使無為有的意思」。\n"
        self.assertEqual(len(cr.audit_organization(crowded)["crowd"]), 1)
        self.assertEqual(cr.audit_organization(split)["crowd"], [])
        self.assertEqual(cr.audit_organization(echo)["crowd"], [])
        self.assertEqual(cr.audit_organization(scripture)["crowd"], [])

    def test_say_followed_by_quote_is_not_a_list(self):
        quoted = ("### 虹（v13）\n\n丁良才說：「先前未必無虹，當時神才把虹當作立約的證據。」"
                  "《啟導本》說：「神只是指定天上的虹為立約的記號。」"
                  "《雷氏研讀本》說：「極可能是一種新的自然現象。」\n")
        self.assertEqual(cr.audit_organization(quoted)["saylist"], [])

    def test_footnote_heap_is_flagged(self):
        heap = ("### 一（v1）\n\n三年表示少壯（CT）。也是牲畜成熟的年期（《啟導本》）。"
                "這五樣是獻祭的主要牲畜（丁良才）。鳥沒有劈開可能因為太小（《雷氏研讀本》）。\n")
        flowing = ("### 一（v1）\n\n三年表示少壯，也是牲畜成熟的年期（CT、《啟導本》）；"
                   "丁良才並說，這五樣是後來獻祭的主要牲畜。\n")
        self.assertEqual(len(cr.audit_organization(heap)["footnote"]), 1)
        self.assertEqual(cr.audit_organization(flowing)["footnote"], [])

    def test_epic_titles_are_not_sources(self):
        row = cr.audit_organization("### 一（v1）\n\n《吉加墨斯史詩》也有放鳥的情節（《舊約背景註釋》）。\n")
        self.assertEqual(row["names"], 1)

    def test_callout_paragraphs_are_split_on_blank_quote_lines(self):
        org = "### 一（v1）\n\n> [!note] 各家\n> CT 說甲。\n>\n> KC 說乙。\n"
        row = cr.audit_organization(org)
        self.assertEqual(row["paragraphs"], 2)
        self.assertEqual(row["label_led"], 2)

    def test_stacked_quotes_are_flagged(self):
        org = ("### 一（v1）\n\n『形像』「指裏面的性情，包括心思」（黃迦勒）。\n\n"
               "『形像』是指「裏面的性情，包括心思」（黃迦勒）。\n\n"
               "這字有『跌倒者』『墮落者』的意思。\n")
        row = cr.audit_organization(org)
        self.assertEqual(len(row["stack"]), 1)
        self.assertEqual(row["frag"], [])

    def test_fragment_pile_is_flagged(self):
        org = "### 一（v1）\n\n" + "".join(f"甲「第{i}句話」，" for i in range(6)) + "。\n"
        self.assertEqual(len(cr.audit_organization(org)["frag"]), 1)

    def test_closing_sentence_backed_by_quotes_in_the_same_unit(self):
        # 2026-12 主題單元：收束句點名的每一家，在同一單元已有自己的原句（含表格與句尾出處），就不算 NAMEONLY
        org = ("### 各從其類（v11-12）\n\n#### 『各從其類』指什麼？\n\n"
               "黃迦勒說：「可見動植物的種類，是出於神的創造，也是神所定規的」。\n\n"
               "「生物的繁殖變種有不能超越的界限，但類相當於哪一層無法知道」（《創世記雷氏研讀本》）。\n\n"
               "所以黃迦勒認為這個界限是神所定規的；《雷氏研讀本》也說繁殖有界限。\n\n"
               "#### 下一個單元\n\n所以黃迦勒認為這個界限是神所定規的。\n")
        hits = cr.audit_organization(org)["nameonly"]
        self.assertEqual(len(hits), 1)  # 下一個單元裡黃迦勒沒有原句，照樣列出
        table = ("### 我們（v26）\n\n#### 「我們」是誰？\n\n| 讀法 | 出處 | 原話 |\n| --- | --- | --- |\n"
                 "| 威嚴的複數 | 《雷氏研讀本》 | 「這裏使用複數來表達一種威嚴」 |\n\n"
                 "所以《雷氏研讀本》把它讀成表達威嚴的複數。\n")
        self.assertEqual(cr.audit_organization(table)["nameonly"], [])

    def test_table_echo_is_flagged(self):
        # 創1〈空虛混沌〉舊稿：表格列過的各家，表格下面又一家一段重述
        table = "| 立場 | 主要代表 |\n| --- | --- |\n| 間隔說 | 丁良才、李道生 |\n| 未成形說 | 拾穗 |\n\n"
        echo = ("### 空虛混沌（v2）\n\n" + table
                + "認為有間隔的，說「在這兩節當中大概間隔好些年代。」（丁良才）\n\n"
                + "地原本不荒涼：「最初神創造大地，並非使地荒涼」。（李道生）\n\n"
                + "認為未成形的，說「這強調的是一種荒蕪而空曠的狀態。」（拾穗）\n")
        closing = "### 空虛混沌（v2）\n\n" + table + "所以兩派的分別在於第2節寫的是起初還是後來。\n"
        self.assertEqual(len(cr.audit_organization(echo)["tableecho"]), 1)
        self.assertEqual(cr.audit_organization(closing)["tableecho"], [])

    def test_transition_quote_chain_and_original_language(self):
        org = ("### 一（v1-3）\n\n#### 甲\n\n第2節說神的靈運行在水面上。\n\n"
               "第3節接著寫：「神說：要有光，就有了光」。\n\n"
               "「第一段幾乎全是引文的句子在這裡」（甲）\n\n「第二段幾乎全是引文的句子在這裡」（乙）\n\n"
               "「第三段幾乎全是引文的句子在這裡」（丙）\n\n"
               "「創造」用的是 בָּרָא（H1254A）。\n\n> [!original]- 「創造」\n> 原文是 בָּרָא（H1254A）。\n")
        row = cr.audit_organization(org)
        self.assertEqual(len(row["transition"]), 1)
        self.assertEqual(len(row["quotechain"]), 1)
        self.assertEqual(len(row["orig"]), 1)  # 卡片裡的原文不算

    def test_link_only_parens(self):
        # 2026-12-07 創1 盲讀驗收：網站上只看到括號裡一串條目名
        org = ("### 全章\n\n全章從神起初創造天地開始（[[創造（從無到有）]]）。"
               "後三天前後呼應（第3-25節；[[六日復造的結構]]）。"
               "《啟導本》也提到三位一體（見[[三位一體在創造中的隱現|三位一體]]）。\n\n"
               "| 看法 | 出處 |\n|---|---|\n| 甲（見 [[目標]]） | 乙 |\n\n"
               "洪水後才准吃肉（見[[創世記9章洪水後准吃肉|創9:3]]）。"
               "神照著[[形像與樣式|自己的形像]]造人（[[亞當]]的妻子另外造）。\n\n"
               "> [!application]- 卡片\n> 卡片裡（[[條目]]）不算。\n")
        hits = cr.audit_organization(org)["linkparen"]
        self.assertEqual(hits, ["（創造（從無到有））", "（第3-25節；六日復造的結構）", "（見三位一體）", "（見 目標）"])

    def test_unattributed_claims(self):
        org = ("### 甲\n\n黃迦勒說：「在人尚未墮落之前，神定規人只吃素」；《精讀本》也這樣解釋，這就是人類墮落前大家都是吃素的。\n\n"
               "神把人安置在園中（15節）。\n\n"
               "「God forms man out of the earth.」（KingComments：神用土地造人。）\n\n"
               "人和動物起初只吃植物嗎？\n\n> [!commentary]- 卡片\n> 卡片裡的結論不列。\n")
        self.assertEqual(cr.unattributed_claims(org), ["這就是人類墮落前大家都是吃素的。"])

    def test_double_attribution(self):
        org = ("### 甲\n\nKingComments 說：「This ‘moving’ has the meaning of breeding」（KingComments：這運行有孵育的意思）。\n\n"
               "丁良才說：「當時神只叫人吃蔬菜，世上沒有流血的事」。\n\n"
               "日月受神管理：「The celestial bodies are subject to God」（KingComments：日月星辰受神管理）。\n")
        hits = cr.audit_organization(org)["doubleattr"]
        self.assertEqual(len(hits), 1)
        self.assertTrue(hits[0].startswith("KingComments 說"))

    def test_mermaid_and_tables_are_ignored(self):
        org = ("### 一（v1）\n\n經文說神領他們出來。\n\n"
               "| 來源 | 看法 |\n|---|---|\n| CT | 甲 |\n\n"
               "```mermaid\nflowchart LR\n  A[\"CT\"] --> B[\"GT\"]\n```\n")
        row = cr.audit_organization(org)
        self.assertEqual(row["labels"], 0)
        self.assertEqual(row["paragraphs"], 1)


ENTRY = """---
type: 主題
---

# 人的方法與神的應許

## 定義

本章核心主題：人用自己的方法幫助神。第16節值得注意的是撒萊的建議。

## 按書卷累積

<!-- accumulation:創世記:16:start -->
#### 第16章
- 本章重點：
  - 撒萊建議、亞伯蘭聽從 = 人出頭越過神
<!-- accumulation:創世記:16:end -->
<!-- accumulation:創世記:17:start -->
- 本章重點：甲
<!-- accumulation:創世記:17:end -->
<!-- accumulation:創世記:21:start -->
- 本章重點：乙
<!-- accumulation:創世記:21:end -->

## 主題發展

創16:3 撒萊把夏甲給亞伯蘭；創世記第16章第3節也記了年數；第3至4節是轉折。

## 相關條目
"""


class EntryAuditTests(unittest.TestCase):
    def test_entry_findings(self):
        row = cr.audit_entry(ENTRY)
        self.assertEqual(row["E-本章"], ["定義"])
        self.assertEqual(row["E-節"], ["第16節", "第3至4節"])
        self.assertTrue(row["E-STYLE"])
        self.assertEqual(len(row["E-符號"]), 1)
        self.assertTrue(row["E-概述欠帳"])

    def test_clean_entry(self):
        clean = ENTRY.replace(
            "本章核心主題：人用自己的方法幫助神。第16節值得注意的是撒萊的建議。",
            "創世記16章記錄撒萊久未生育，建議亞伯蘭藉使女夏甲生子（創16:1-3）。" * 5,
        ).replace(" = 人出頭越過神", "，人的辦法走在神的應許前面").replace(
            "；第3至4節是轉折", "")
        row = cr.audit_entry(clean)
        self.assertEqual(row["E-本章"], [])
        self.assertEqual(row["E-節"], [])
        self.assertEqual(row["E-STYLE"], [])
        self.assertEqual(row["E-符號"], [])
        self.assertEqual(row["E-概述欠帳"], [])

    def test_quoted_text_is_exempt(self):
        text = ENTRY.replace(
            "本章核心主題：人用自己的方法幫助神。第16節值得注意的是撒萊的建議。",
            "CT 說「本章是第16節的開始」。",
        )
        row = cr.audit_entry(text)
        self.assertEqual(row["E-本章"], [])
        self.assertNotIn("第16節", row["E-節"])


if __name__ == "__main__":
    unittest.main()


class FirstAccumulationTests(unittest.TestCase):
    def test_earliest_by_canonical_book_order(self):
        text = ("<!-- accumulation:約書亞記:24:start -->\n<!-- accumulation:約書亞記:24:end -->\n"
                "<!-- accumulation:申命記:5:start -->\n<!-- accumulation:申命記:5:end -->\n"
                "<!-- accumulation:申命記:15:start -->\n<!-- accumulation:申命記:15:end -->\n")
        self.assertEqual(("申命記", 5), cr.first_accumulation(text))
        self.assertIsNone(cr.first_accumulation("沒有累積"))
