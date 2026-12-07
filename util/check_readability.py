#!/usr/bin/env python3
"""本章整理與條目的可讀性報告——只列數字與候選，不擋提交。

本專案綜覽四套註釋，有價值的說法即使只有一家提到也照寫；可讀性的毛病不在
內容多，而在呈現：每段都以「CT 說／GT 說／KC 說」開頭，讀者一路在比對註釋書，
跟不上經文。這支工具把這件事量化，供改寫前後對照：

本章整理（章節主檔的「## 本章整理」）
- 來源代號密度：散文裡 CT／GT／KC／BH／STEP 每千字出現幾次（「」引文內不算）。
- 代號開頭段落比例：以來源代號當第一個字的段落占多少。
- 來源提及密度：代號之外，GT 底下的書名（《丁道爾》）與作者（丁良才）也算來源；
  只數代號會漏掉「把 GT《丁道爾》指出 換成 《丁道爾》說」這種換湯不換藥（創1–9 實例：
  代號每千字 9→6，連書名一起算仍是 12→13）。
- 「X說」密度：來源當主語接「說／認為／指出……」的句子每千字幾句。
- FOOTNOTE：一段裡有 4 個以上帶來源的括號（「……（CT）。……（KC）。……（《精讀本》）」），
  是 SAYLIST 的另一端——每句尾掛一個出處，讀起來像註腳堆；同一家連講時點名一次、同見解合句。
- SAYLIST：一段裡有 3 處以上「X說」——同一件事各家一句排成清單，正是要改掉的寫法；
  看法相同的引一兩家原句、其他家寫「也這樣解釋」。後面緊接「」原句的「X說」不算（那是要的寫法）。
- NAMEONLY：掛名卻看不到來源原話的句子——作者自己的結論後面掛一串來源名（聯名括號
  「（BibleHub、丁良才）」）、幾家來源當主語（「BibleHub、黃迦勒與拾穗綜合……理解為」），或「部分學者認為……
  （X）」，而且同一句裡沒有 8 字以上的「」原句。使用者 2026-11-23：掛名的說法要先引原句、再下總結。
  2026-12 主題單元寫法：句子裡點名的每一家，在同一個 ###／#### 單元的正文或表格裡已有自己的原句，
  這句就是收束（「所以黃迦勒認為……；《雷氏研讀本》也說……」），不算（卡片預設收起，卡片裡的原句不算）。
- CROWD：同一段裡有兩家以上各自的「」原句——多家原話擠成一段。使用者 2026-10-28、2026-11-23 都說過：
  表格以外，一段不擠多家原話；並排比較改用表格；同見解只寫「X、Y 也這樣解釋」、不另引的不算。
- TABLEECHO：表格後面接著兩段以上原話段落，引的都是表格裡已經列過的來源——表格下面逐家重述
  （創1〈空虛混沌〉舊稿表格下又排七段）。表格下面只寫一兩句結論或這組比較回答了什麼。
- QUOTECHAIN：同一單元連續三段以上幾乎全是引文（「」占七成以上）——資料堆疊、沒有白話講述把它們接起來。
- TRANSITION：「第N節接著寫……」這類轉場句當一段——導覽口吻；單元最後一句要回答小標。
- ORIG：本章整理的正文（卡片以外的段落、條列、表格）出現希伯來字或 Strong 編號——原文資料要收進
  `> [!original]-` 卡片（使用者 2026-11-29 定案，創1 範本）。「」引文內不算。
- LINKPAREN：括號裡只有連結（可帶「見」、經節、分隔號）——「（[[創造（從無到有）]]）」「（見[[三位一體在創造中的隱現|三位一體]]）」
  「（第3-25節；[[六日復造的結構]]）」。網站上讀者只看到括號裡一串條目名，像去掉連結後留下的內部標題
  （2026-12-07 創1 盲讀驗收）。修法：連結掛在句子本來就有的詞上。連結顯示的是經節（「（見[[…|創9:3]]）」）不算。
- DOUBLEATTR：同一句裡先點名一家（「KingComments 說：」），原句後面的括號又掛同一家（「……」（KingComments：中譯））——
  網站把英文換成中譯後讀成「KingComments 說：『……』（KingComments）」。同一段同一家只標一次。
- STACK：引號和引號黏在一起、中間沒有字把它們接成句子（『形像』「指裏面的性情……」、
  「……」「……」），其中一邊是 6 字以上的「」原句。讀者分不出哪個是詞、哪個是誰的話（使用者 2026-11-27
  創1〈什麼是神的形像？〉）。修法：補上連接的字寫成句子；對照的材料改用表格。『A』『B』這種詞的並列不算。
- FRAG：一段裡有 6 處以上「」——原話被切成碎片堆在一起，通常該拆段或改用表格。
- LEAD：第一個 ### 之前有沒有一段白話導覽，且不以來源代號開頭。
- OPEN：小節的第一段就以來源代號開頭（先講經文，再講各家）。
- JARGON：STEP 資料照抄時沒轉成白話的地方——斜線分段的音譯
  （va/i.yikh.Rot、naf.Sh/o）、帶斜線的原文字（בְּ/יָד）、「簡要詞典義」「簡要義域」「context gloss」之類的詞典欄位名。
  Strong 編號本身不算 JARGON（本章整理的原文資料放在哪裡由 ORIG 另列；條目照舊可寫在括號裡）。
- STYLE：不是X而是Y、值得注意的是……等 AI 腔（「」引文內不算）。

條目（link_folder/**.md）
- E-本章：「## 定義」寫了「本章」；條目是跨章的活文件，定義不該指向某一章。
- E-節：定義或主題發展裡沒有書卷章號的「第N節」（AGENTS.md 要求寫「申32:15」）。
- E-STYLE：定義或主題發展裡的 AI 腔。
- E-符號：累積區塊用「A = B」筆記符號代替句子。
- E-概述欠帳：累積 ≥3 章，定義卻不到門檻字數（啟發式，需人工判斷）。
- E-JARGON：定義或主題發展裡的 JARGON（同本章整理的 JARGON）。
- 報告項（不算改版完成條件）：E-累積JARGON／E-累積STYLE，「## 按書卷累積」各章區塊裡的 JARGON 與 AI 腔。

全部是啟發式，不判定通過或失敗；改成閘門前要先全庫實測誤報。

    python util/check_readability.py 約書亞記 24 24
    python util/check_readability.py 約書亞記            # 整卷
    python util/check_readability.py .tmp/rewrite/書24_org.md   # 改寫中的檔，渲染前量
    python util/check_readability.py --all-books          # 所有有章節檔的書卷
    python util/check_readability.py --entries [類型或條目路徑]
    python util/check_readability.py --entries --first 創世記 14   # 首建於這一章的條目
    python util/check_readability.py --entries --unmarked          # 沒有任何累積標記的條目
    加 --list 逐項列出，--json <path> 輸出明細
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from util import console  # noqa: E402
from util.book_paths import BOOK_NUMBERS, book_directory, existing_book_directories  # noqa: E402
from util import step_writing  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LINK_FOLDER = ROOT / "link_folder"

# 2026-11-22 分層寫法：正文改寫名稱（黃迦勒、拾穗、KingComments、BibleHub），代號與名稱都算來源標籤，
# 否則改寫後的章節 LEAD／OPEN 與密度指標會看不見來源。
SOURCE_LABEL_RE = re.compile(r"(?<![A-Za-z])(CT|GT|KC|BH|STEP|KingComments|BibleHub|黃迦勒|周安娜|拾穗)(?![A-Za-z])")
# GT 子來源的作者（raw 標記「──丁良才《…》」的作者欄，出現 ≥3 次者）與常見簡稱。
SOURCE_AUTHORS = (
    "蔡哲民|丁良才|唐佑之|李道生|華爾頓|柯勒|艾基斯|包忠傑|賈斯樂郝威|賈斯樂|郝威|倪柝聲|張向晨"
    "|王國顯|蘇佐揚|馬唐納|黃共明|陳則信|葉靈力|曾祥新|何曉東|馬有藻|趙世光|衛恩禮|陳瑞庭|張慕皚"
    "|巴斯德|石新我|賈玉銘|雷建生|鄭天福|陳希曾|李慕聖|克萊格季納|江守道|黃迦勒|周安娜|丁道爾"
)
SOURCE_NAME_RE = re.compile(
    r"(?<![A-Za-z])(?:CT|GT|KC|BH|STEP|BibleHub|Kingcomments|KingComments|拾穗)(?![A-Za-z])"
    r"|《(?![^》]*史詩)[^》]{1,30}》"
    r"|(?:" + SOURCE_AUTHORS + r")"
)
SAY_RE = re.compile(
    r"(?:" + SOURCE_NAME_RE.pattern + r")\s*(?:等|也|則|另|又|再|更|卻|並|還|進一步|直接|同樣)?"
    r"(?:說|認為|指出|主張|提到|強調|解作|解釋|表示|寫道|記載|註)"
)
SAYLIST_MIN = 3
# 「X說：「……」」：後面緊接原句的點名是要的寫法，不算進 SAYLIST
SAY_THEN_QUOTE_RE = re.compile(r"^[：:，,]?\s*「")
# NAMEONLY（掛名卻沒有原句）
_NAME_ALT = SOURCE_NAME_RE.pattern + r"|黃迦勒|KingComments"
NAME_ANY_RE = re.compile(_NAME_ALT)
_NAME_SEP = r"[、，,；;與和及跟\s]|以及|還有|等"
SUBJECT_LIST_RE = re.compile(
    r"(?:" + _NAME_ALT + r")(?:\s*(?:" + _NAME_SEP + r")\s*(?:" + _NAME_ALT + r"))+"
    r"[^。！？「」]{0,6}?(?:都|皆|均|一致|綜合|同樣|也)?"
    r"(?:說|認為|指出|主張|解釋|理解|讀|視為|看作|強調|綜合|歸納|提到|一致)")
GENERIC_SCHOLAR_RE = re.compile(
    r"(?:部分|有些|有的|多數|不少|許多|一些|各家|多位|多家|幾家|有)(?:的)?"
    r"(?:學者|註釋家|註釋書|註釋|解經家|解經者|釋經者)"
    r"[^。！？]{0,4}?(?:認為|主張|指出|理解|解釋|看作|視為|讀作|說)")
# 單一來源當主語、後面是轉述（沒有原句）：「《丁道爾》認為，第24節的三類動物……」（創1 實例）
SINGLE_SAY_RE = re.compile(
    r"(?:" + _NAME_ALT + r")[^。！？「」，,]{0,6}?(?:說(?![法明])|認為|指出|主張|解釋|提到|寫道|讀成|看作|視為)")
# 句號在「」裡面不斷句
SENTENCE_RE = re.compile(r"(?:「[^」]*」|[^。！？「]|「)+[。！？]?")
NAMEONLY_QUOTE_MIN = 8
# CROWD：來源名稱後面不隔句號就接「原句」，算那一家在這段有原話
QUOTED_SOURCE_RE = re.compile(r"(" + _NAME_ALT + r")[^。！？「」\n]{0,20}「")
SAME_VIEW_RE = re.compile(r"也(?:都)?(?:這樣|如此|同樣|是這個意思)|同樣(?:這樣)?(?:解釋|說|認為)")
PAREN_RE = re.compile(r"（[^（）]*）")
FOOTNOTE_MIN = 4
QUOTE_RE = re.compile(r"「[^」]*」")
WIKILINK_RE = re.compile(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]")
FENCE_RE = re.compile(r"```.*?```", re.S)
ORG_RE = re.compile(r"^## 本章整理\s*\n(.*?)(?=^\*\*參考資料\*\*|^<!-- appendix-links|^## |\Z)", re.S | re.M)
ACCUM_BLOCK_RE = re.compile(
    r"<!-- accumulation:[^:]+:\d+:start -->(.*?)<!-- accumulation:[^:]+:\d+:end -->", re.S
)

# 判準與 run_chapter_manual check 共用（util/step_writing.py）
JARGON_PATTERNS = [
    ("斜線音譯", step_writing.LATIN_SLASH_RE),
    ("斜線原文字", step_writing.HEBREW_SLASH_RE),
    ("詞典欄位", step_writing.LABEL_RE),
]
STYLE_PATTERNS = [
    ("對仗", re.compile(r"不是[^。；，\n]{1,40}而是|並不是[^。；，\n]{1,40}而是|不只是[^。；\n]{1,20}更是")),
    ("AI腔", re.compile(r"值得注意的是|值得一提的是|更值得注意|值得記住|讓我們|這提醒我們|這體現了|這反映了")),
    ("編輯口吻", re.compile(r"我們不能|我們必須|我們應該|詳見|不替讀者")),
]
BARE_VERSE_RE = re.compile(
    r"(?<![章:：0-9０-９一二三四五六七八九十百])第[0-9０-９一二三四五六七八九十百零]+"
    r"(?:\s*[至到\-–—、,，]\s*[0-9０-９一二三四五六七八九十百零]+)*節"
)
ACCUM_SHORTHAND_RE = re.compile(r"\S\s+=\s+\S")
DEFAULT_OVERVIEW_MIN = 150


def _outside_quotes(text):
    return QUOTE_RE.sub("「」", text)


def _plain(text):
    """去掉 wiki-link 目標、粗體與高亮記號，只留讀者看到的字。"""
    text = WIKILINK_RE.sub(r"\1", text)
    return text.replace("**", "").replace("==", "")


def _blocks(org):
    """organization → [(kind, text)]：heading／para／callout／item；表格與圖略過。"""
    org = FENCE_RE.sub("", org)
    out = []
    for raw in re.split(r"\n\s*\n", org):
        block = raw.strip()
        if not block:
            continue
        first = block.splitlines()[0].lstrip()
        if first.startswith("#"):
            out.append(("heading", first.lstrip("#").strip()))
            rest = "\n".join(block.splitlines()[1:]).strip()
            if rest:
                out.extend(_blocks(rest))
            continue
        if first.startswith("|"):
            continue
        if first.startswith(">"):
            body = [re.sub(r"^>\s?", "", ln) for ln in block.splitlines()]
            if body and re.match(r"^\[![^\]]+\]", body[0].strip()):
                body = body[1:]
            current = []
            for line in body + [""]:
                # 卡片裡的條列一條算一段（每一家各一條，正是要的版面）
                if re.match(r"^\s*(?:[-*+]|\d+[.、)])\s", line) and current:
                    out.append(("callout", " ".join(current)))
                    current = []
                if line.strip() and not line.lstrip().startswith("|"):
                    current.append(line.strip())
                elif current:
                    out.append(("callout", " ".join(current)))
                    current = []
            continue
        if re.match(r"^(?:[-*+]|\d+[.、)])\s", first):
            for line in block.splitlines():
                m = re.match(r"^\s*(?:[-*+]|\d+[.、)])\s+(.*)$", line)
                if m:
                    out.append(("item", m.group(1)))
            continue
        out.append(("para", " ".join(ln.strip() for ln in block.splitlines())))
    return out


def _starts_with_label(text):
    head = _plain(text).lstrip("「『（(　 ")
    return bool(SOURCE_LABEL_RE.match(head))


def _pattern_hits(patterns, text):
    hits = []
    for name, pattern in patterns:
        for match in pattern.finditer(text):
            hits.append(f"{name}「{match.group(0)}」")
    return hits


def _count_says(text):
    """「X說」次數；後面緊接「」原句的不算。text 已是 _outside_quotes 後的字串。"""
    return sum(1 for m in SAY_RE.finditer(text) if not SAY_THEN_QUOTE_RE.match(text[m.end():]))


def _joint_paren(sentence):
    for m in PAREN_RE.finditer(sentence):
        inner = m.group(0)[1:-1]
        names = {n.group(0) for n in NAME_ANY_RE.finditer(inner)}
        rest = re.sub(_NAME_SEP, "", NAME_ANY_RE.sub("", inner))
        if len(names) >= 2 and len(rest) <= 4:
            return True
    return False


_SCRIPTURE_REF_AFTER_RE = re.compile(r"^（(?:見|參)?(?:第?\d|[一-鿿]{1,2}\d+:)")
# 從某處到句號為止（「」裡的句號不算），最多 200 字
_REST_OF_SENTENCE_RE = re.compile(r"(?:「[^」]*」|[^。！？「]|「){0,200}")


def quoted_sources(text):
    """這一段裡有自己「」原句（8 字以上、後面不是經節括號）的來源，去重、照出現順序。"""
    plain = _plain(text)
    found = []
    for m in QUOTED_SOURCE_RE.finditer(plain):
        # 「丁良才說，「神」這個字「原文並非……」」：名稱後面同一句裡任何一段夠長的原句都算
        window = _REST_OF_SENTENCE_RE.match(plain, m.end() - 1).group(0)
        # 同一句裡又點名下一家，就只算到那裡（下一家的原句算下一家的）
        masked = QUOTE_RE.sub(lambda q: "「" + " " * (len(q.group(0)) - 2) + "」", window)
        nxt = NAME_ANY_RE.search(masked, 1)
        if nxt:
            window = window[:nxt.start()]
        for q in QUOTE_RE.finditer(window):
            if len(q.group(0)) - 2 >= NAMEONLY_QUOTE_MIN and not _SCRIPTURE_REF_AFTER_RE.match(window[q.end():]):
                found.append(m.group(1))
                break
    return list(dict.fromkeys(found))


def name_only_sentences(text):
    """掛名卻看不到原話的句子：[(原因, 句子)]。"""
    hits, prev_quoted = [], False
    for sentence in SENTENCE_RE.findall(_plain(text)):
        quoted = any(len(q) - 2 >= NAMEONLY_QUOTE_MIN for q in QUOTE_RE.findall(sentence))
        # 「丁良才說：「……」CT、《啟導本》也這樣解釋。」：接在原句後面的「也這樣解釋」是要的寫法
        echo = prev_quoted and SAME_VIEW_RE.search(sentence)
        prev_quoted = quoted
        if quoted or echo:
            continue
        outside = _outside_quotes(sentence)
        if _joint_paren(sentence):
            reason = "聯名括號"
        elif SUBJECT_LIST_RE.search(outside):
            reason = "多家當主語"
        elif SINGLE_SAY_RE.search(outside) and not SAME_VIEW_RE.search(outside):
            reason = "單家轉述"
        elif GENERIC_SCHOLAR_RE.search(outside) and any(
                NAME_ANY_RE.search(m.group(0)) for m in PAREN_RE.finditer(sentence)):
            reason = "泛稱學者"
        else:
            continue
        hits.append((reason, sentence.strip()))
    return hits


STACK_GAP_RE = re.compile(r"\s*[：:]?\s*")
STACK_QUOTE_MIN = 6
FRAG_MIN = 6

# 2026-12 主題單元寫法（使用者 2026-12-07 定案）：以 ###／#### 單元為範圍的檢查
HEADING_LINE_RE = re.compile(r"^#{3,4}\s", re.M)
HEBREW_RE = re.compile(r"[֐-׿]")
STRONG_NO_RE = re.compile(r"(?<![A-Za-z0-9])[HG]\d{3,4}[A-Z]?(?![A-Za-z0-9])")
TRANSITION_RE = re.compile(
    r"^(?:第\s*\d+(?:\s*[-–]\s*\d+)?\s*節(?:前半|後半|上|下)?)?\s*(?:接著|接下來)"
    r"[^。！？]{0,6}?(?:寫|說|記載|講)")
QUOTECHAIN_MIN = 3
QUOTECHAIN_SHARE = 0.7
TABLEECHO_MIN = 2
# 代號與渲染後的名稱是同一家（present_organization 會把代號換成名稱）
_SOURCE_ALIASES = {"CT": "黃迦勒", "GT": "拾穗", "KC": "KingComments",
                   "Kingcomments": "KingComments", "BH": "BibleHub"}


def _source_key(name):
    name = name.strip().strip("《》")
    return _SOURCE_ALIASES.get(name, name)


def _same_source(a, b):
    """《雷氏研讀本》與《創世記雷氏研讀本》、《精讀本》與《聖經精讀本》算同一家。"""
    ka, kb = _source_key(a), _source_key(b)
    return ka == kb or (min(len(ka), len(kb)) >= 2 and (ka in kb or kb in ka))


def _units(org):
    """organization → 以 ###／#### 標題切開的單元（第一個標題前的導覽段自成一個單元）。"""
    org = FENCE_RE.sub("", org)
    starts = [m.start() for m in HEADING_LINE_RE.finditer(org)]
    bounds = [0] + starts + [len(org)]
    return [org[a:b] for a, b in zip(bounds, bounds[1:]) if org[a:b].strip()]


def _raw_blocks(text):
    """單元 → [(kind, text)]，kind 為 heading／table／callout／list／para；表格保留（_blocks 會略過表格）。"""
    out = []
    for raw in re.split(r"\n\s*\n", text):
        lines = [ln for ln in raw.strip().splitlines()]
        while lines and lines[0].lstrip().startswith("#"):
            out.append(("heading", lines.pop(0).lstrip("#").strip()))
        if not lines:
            continue
        first = lines[0].lstrip()
        if first.startswith("|"):
            out.append(("table", "\n".join(lines)))
        elif first.startswith(">"):
            out.append(("callout", "\n".join(lines)))
        elif re.match(r"^(?:[-*+]|\d+[.、)])\s", first):
            out.append(("list", "\n".join(lines)))
        else:
            out.append(("para", " ".join(ln.strip() for ln in lines)))
    return out


# 出處放在原句後面的寫法：「……」（KingComments：中譯）、「……」（《丁道爾》）、「……」（22節；《丁道爾》）
QUOTE_THEN_SOURCE_RE = re.compile(r"「[^」]{8,}」[。．]?\s*（[^（）「」]{0,12}?(" + _NAME_ALT + r")")


def _unit_quoted_sources(blocks):
    """單元裡（卡片以外）有自己 8 字以上原句的來源；表格逐列算。"""
    found = []
    for kind, text in blocks:
        if kind in ("para", "list", "table"):
            for line in text.splitlines() if kind != "para" else [text]:
                found.extend(quoted_sources(line))
                found.extend(m.group(1) for m in QUOTE_THEN_SOURCE_RE.finditer(_plain(line)))
    return found


def _quote_share(text):
    plain = _plain(text)
    quoted = sum(len(q) for q in QUOTE_RE.findall(plain))
    return quoted / len(plain) if plain else 0.0


# LINKPAREN：括號裡只有連結（加上「見」、經節、分隔號）
_LINK_FULL_RE = re.compile(r"\[\[([^\]]*)\]\]")
_LINK_TOKEN_RE = re.compile("\x00(\\d+)\x00")
_VERSE_REF = (r"(?:[一-鿿]{1,3}\s*)?\d+(?:\s*[:：]\s*\d+)?"
              r"(?:\s*[-–~～]\s*\d+(?:\s*[:：]\s*\d+)?)?\s*[章節篇]?")
SCRIPTURE_DISPLAY_RE = re.compile(rf"^(?:{_VERSE_REF}|第\s*\d+(?:\s*[-–]\s*\d+)?\s*[章節])$")
LINKPAREN_REST_RE = re.compile(rf"另見|參見|詳見|見|參|[；;、，,\s]|第\s*\d+(?:\s*[-–]\s*\d+)?\s*[章節]|{_VERSE_REF}")


def link_only_parens(text):
    """括號裡只有 wiki 連結（加上「見」、經節、分隔號）的地方，回傳讀者看到的括號文字。

    連結顯示文字本身是經節（「（見[[創世記9章洪水後准吃肉|創9:3]]）」）是經文出處，不算。
    """
    displays = []

    def keep(match):
        inner = match.group(1).replace("\\|", "|")
        target, sep, alias = inner.partition("|")
        displays.append((alias if sep else target).strip())
        return f"\x00{len(displays) - 1}\x00"

    masked = _LINK_FULL_RE.sub(keep, text)
    hits = []
    for m in re.finditer(r"（([^（）]*)）", masked):
        inner = m.group(1)
        idx = [int(t) for t in _LINK_TOKEN_RE.findall(inner)]
        if not idx or all(SCRIPTURE_DISPLAY_RE.match(displays[i]) for i in idx):
            continue
        if not LINKPAREN_REST_RE.sub("", _LINK_TOKEN_RE.sub("", inner)):
            hits.append("（" + _LINK_TOKEN_RE.sub(lambda t: displays[int(t.group(1))], inner) + "）")
    return hits


_VERSE_MENTION_RE = re.compile(r"\d+\s*節|[一-鿿]{1,2}\d+:\d+")


def unattributed_claims(org):
    """來源關的逐句清單：正文（卡片、表格以外）裡沒有 4 字以上原話、沒有點名來源、也沒有經節的句子。

    這些句子要嘛是經文寫明的事，要嘛是整理者自己的話；來源關逐句判斷（使用者 2026-12-07：
    「人類墮落前大家都是吃素的」核了兩次都沒抓到，因為核對沒有固定清單）。問句（引出）不列。
    """
    hits = []
    for kind, text in _blocks(org):
        if kind not in ("para", "item"):
            continue
        # 英文原句連同緊接的中譯括號整段拿掉（那是來源的話，不是整理者的）
        plain = re.sub(r"「[^「」]*[A-Za-z][^「」]*」（[^（）]*(?:（[^（）]*）[^（）]*)*）", "", _plain(text))
        # 「……也這樣解釋，這就是……」：掛名之後接上的結論子句要單獨看
        clauses = []
        for sentence in SENTENCE_RE.findall(plain):
            masked = QUOTE_RE.sub(lambda m: "\x01" * len(m.group(0)), sentence)
            start = 0
            for m in re.finditer(r"[；;]|，(?=這就是|所以|因此|可見)", masked):
                clauses.append(sentence[start:m.start()])
                start = m.end()
            clauses.append(sentence[start:])
        for clause in clauses:
            s = clause.strip().strip("）)")
            if len(s) < 6 or s.endswith(("？", "?")):
                continue
            if any(len(q) - 2 >= 4 for q in QUOTE_RE.findall(s)):
                continue
            if NAME_ANY_RE.search(_outside_quotes(s)) or _VERSE_MENTION_RE.search(s):
                continue
            hits.append(s[:80])
    return hits


def double_attribution(text):
    """同一句裡先點名一家、原句後面的括號又掛同一家：「KingComments 說：「……」（KingComments：中譯）」。"""
    hits = []
    for sentence in SENTENCE_RE.findall(_plain(text)):
        first_quote = sentence.find("「")
        if first_quote <= 0:
            continue
        before = {m.group(0) for m in NAME_ANY_RE.finditer(sentence[:first_quote])}
        if not before:
            continue
        after = [m.group(1) for m in QUOTE_THEN_SOURCE_RE.finditer(sentence)]
        if any(_same_source(a, b) for a in after for b in before):
            hits.append(sentence.strip()[:70])
    return hits


def audit_units(org):
    """以單元為範圍的檢查：收束句放行後的 NAMEONLY、TABLEECHO、QUOTECHAIN、TRANSITION、ORIG，
    以及 LINKPAREN、DOUBLEATTR（卡片以外的正文）。"""
    nameonly, tableecho, quotechain, transition, orig = [], [], [], [], []
    linkparen, doubleattr = [], []
    for unit in _units(org):
        raw = _raw_blocks(unit)
        backed = _unit_quoted_sources(raw)
        for kind, text in _blocks(unit):
            if kind not in ("para", "callout", "item"):
                continue
            for reason, sentence in name_only_sentences(text):
                names = {m.group(0) for m in NAME_ANY_RE.finditer(_outside_quotes(sentence))}
                if names and all(any(_same_source(n, s) for s in backed) for n in names):
                    continue
                nameonly.append(f"{reason}「{sentence[:70]}」")
        table_names, echo_run, chain = None, [], []
        for kind, text in raw + [("heading", "")]:
            # QUOTECHAIN：連續幾段幾乎全是引文
            if kind == "para" and _quote_share(text) >= QUOTECHAIN_SHARE:
                chain.append(text)
            elif kind in ("para", "table", "heading"):
                if len(chain) >= QUOTECHAIN_MIN:
                    quotechain.append(_plain(chain[0])[:50])
                chain = []
            # TABLEECHO：表格後面緊接著的原話段落，引的都是表格裡列過的來源
            echo = False
            if kind == "para" and table_names is not None:
                srcs = quoted_sources(text) + [m.group(1) for m in QUOTE_THEN_SOURCE_RE.finditer(_plain(text))]
                echo = bool(srcs) and all(any(_same_source(s, t) for t in table_names) for s in srcs)
            if echo:
                echo_run.append(text)
            elif kind in ("para", "table", "heading"):
                if len(echo_run) >= TABLEECHO_MIN:
                    tableecho.append(_plain(echo_run[0])[:50])
                echo_run = []
                table_names = ({m.group(0) for m in NAME_ANY_RE.finditer(_plain(text))}
                               if kind == "table" else None)
            if kind == "para" and TRANSITION_RE.match(_plain(text)):
                transition.append(_plain(text)[:50])
            if kind in ("para", "list", "table"):
                outside = _outside_quotes(_plain(text))
                hits = HEBREW_RE.findall(outside) or STRONG_NO_RE.findall(outside)
                if hits:
                    orig.append(_plain(text)[:50])
                linkparen.extend(link_only_parens(text))
            if kind in ("para", "list"):
                for line in (text.splitlines() if kind == "list" else [text]):
                    doubleattr.extend(double_attribution(line))
    return {"nameonly": nameonly, "tableecho": tableecho, "quotechain": quotechain,
            "transition": transition, "orig": orig, "linkparen": linkparen, "doubleattr": doubleattr}


def stacked_quotes(text):
    """引號黏著引號（中間只有空白或冒號），且其中一邊是 6 字以上的「」原句。"""
    spans = [(m.start(), m.end(), True, len(m.group(0)) - 2) for m in QUOTE_RE.finditer(text)]
    masked = QUOTE_RE.sub(lambda m: "＃" * len(m.group(0)), text)
    spans += [(m.start(), m.end(), False, 0) for m in re.finditer(r"『[^』]*』", masked)]
    spans.sort()
    hits = []
    for a, b in zip(spans, spans[1:]):
        if STACK_GAP_RE.fullmatch(text[a[1]:b[0]]) and any(q and n >= STACK_QUOTE_MIN for _s, _e, q, n in (a, b)):
            hits.append(text[a[0]:b[1]][:60])
    return hits


def organization_of(md_text):
    match = ORG_RE.search(md_text)
    return match.group(1).strip() if match else None


def audit_organization(org):
    blocks = _blocks(org)
    prose = [(k, t) for k, t in blocks if k in ("para", "callout", "item")]
    chars = sum(len(_plain(t)) for _k, t in prose)
    labels = sum(len(SOURCE_LABEL_RE.findall(_outside_quotes(_plain(t)))) for _k, t in prose)
    names = sum(len(SOURCE_NAME_RE.findall(_outside_quotes(_plain(t)))) for _k, t in prose)
    says_per = [_count_says(_outside_quotes(_plain(t))) for _k, t in prose]
    saylist = [_plain(t)[:60] for (_k, t), n in zip(prose, says_per) if n >= SAYLIST_MIN]
    footnote = [_plain(t)[:60] for _k, t in prose
                if sum(1 for m in PAREN_RE.finditer(_plain(t)) if SOURCE_NAME_RE.search(m.group(0)))
                >= FOOTNOTE_MIN]
    units = audit_units(org)
    nameonly = units["nameonly"]
    crowd = [f"{'、'.join(srcs)}「{_plain(t)[:50]}」" for k, t in prose
             if k in ("para", "callout") and len(srcs := quoted_sources(t)) >= 2]
    stack = [h for _k, t in prose for h in stacked_quotes(_plain(t))]
    frag = [_plain(t)[:50] for _k, t in prose if len(QUOTE_RE.findall(_plain(t))) >= FRAG_MIN]
    paragraphs = [t for k, t in prose if k in ("para", "callout")]
    label_led = [t for t in paragraphs if _starts_with_label(t)]

    lead_ok = False
    sections, opens = 0, []
    seen_heading = False
    first_after_heading = None
    for kind, text in blocks:
        if kind == "heading":
            seen_heading = True
            sections += 1
            first_after_heading = text
            continue
        if kind not in ("para", "callout"):
            continue
        if not seen_heading:
            lead_ok = lead_ok or not _starts_with_label(text)
        elif first_after_heading is not None:
            if _starts_with_label(text):
                opens.append(first_after_heading)
            first_after_heading = None

    jargon, style = [], []
    for _kind, text in prose:
        outside = _outside_quotes(_plain(text))
        jargon += _pattern_hits(JARGON_PATTERNS, outside)
        style += _pattern_hits(STYLE_PATTERNS, outside)
    return {
        "prose_chars": chars,
        "labels": labels,
        "label_density": round(1000 * labels / chars, 1) if chars else 0.0,
        "names": names,
        "name_density": round(1000 * names / chars, 1) if chars else 0.0,
        "says": sum(says_per),
        "say_density": round(1000 * sum(says_per) / chars, 1) if chars else 0.0,
        "saylist": saylist,
        "footnote": footnote,
        "nameonly": nameonly,
        "crowd": crowd,
        "stack": stack,
        "frag": frag,
        "paragraphs": len(paragraphs),
        "label_led": len(label_led),
        "label_led_pct": round(100 * len(label_led) / len(paragraphs)) if paragraphs else 0,
        "lead": lead_ok,
        "sections": sections,
        "open_label": opens,
        "jargon": jargon,
        "style": style,
        "tableecho": units["tableecho"],
        "quotechain": units["quotechain"],
        "transition": units["transition"],
        "orig": units["orig"],
        "linkparen": units["linkparen"],
        "doubleattr": units["doubleattr"],
    }


def chapter_paths(book, start=None, end=None):
    directory = book_directory(ROOT, book)
    found = []
    for path in directory.glob("第*章.md"):
        m = re.fullmatch(r"第(\d+)章\.md", path.name)
        if not m:
            continue
        n = int(m.group(1))
        if (start is None or n >= start) and (end is None or n <= end):
            found.append((n, path))
    return [p for _n, p in sorted(found)]


def audit_chapters(paths):
    rows = []
    for path in paths:
        org = organization_of(path.read_text(encoding="utf-8"))
        if org is None:
            continue
        row = audit_organization(org)
        row["path"] = path.relative_to(ROOT).as_posix()
        rows.append(row)
    return rows


def _sections(text):
    parts = re.split(r"(?m)^## (.+)$", text)
    return {parts[i].strip(): (parts[i + 1] if i + 1 < len(parts) else "").strip()
            for i in range(1, len(parts), 2)}


def audit_entry(text, overview_min=DEFAULT_OVERVIEW_MIN):
    sections = _sections(text)
    definition = sections.get("定義", "")
    development = sections.get("主題發展", "")
    accumulations = ACCUM_BLOCK_RE.findall(text)
    def_out = _outside_quotes(_plain(definition))
    dev_out = _outside_quotes(_plain(development))
    accum_out = [_outside_quotes(_plain(block)) for block in accumulations]
    shorthand = [
        line.strip() for block in accumulations for line in block.splitlines()
        if line.lstrip().startswith("-") and ACCUM_SHORTHAND_RE.search(_outside_quotes(line))
    ]
    return {
        "E-本章": ["定義"] if "本章" in def_out else [],
        "E-節": BARE_VERSE_RE.findall(def_out) + BARE_VERSE_RE.findall(dev_out),
        "E-STYLE": _pattern_hits(STYLE_PATTERNS, def_out + "\n" + dev_out),
        "E-符號": shorthand,
        "E-概述欠帳": (
            [f"累積{len(accumulations)}章／定義{len(definition)}字"]
            if len(accumulations) >= 3 and len(definition) < overview_min else []
        ),
        "E-JARGON": _pattern_hits(JARGON_PATTERNS, def_out + "\n" + dev_out),
        "E-累積JARGON": [h for block in accum_out for h in _pattern_hits(JARGON_PATTERNS, block)],
        "E-累積STYLE": [h for block in accum_out for h in _pattern_hits(STYLE_PATTERNS, block)],
    }


ACCUM_START_RE = re.compile(r"<!-- accumulation:([^:]+):(\d+):start -->")


def first_accumulation(text):
    """條目最早的累積章（依聖經書卷順序）→ (書名, 章) 或 None。"""
    blocks = [(BOOK_NUMBERS.get(b, 999), int(c), b) for b, c in ACCUM_START_RE.findall(text)]
    if not blocks:
        return None
    _n, chapter, book = min(blocks)
    return book, chapter


def entries_first_in(book, chapter):
    """首建（最早累積）於某章的條目：整批改寫時「這一章連同它的條目一起做」的清單。"""
    return [p for p in sorted(LINK_FOLDER.rglob("*.md"))
            if first_accumulation(p.read_text(encoding="utf-8")) == (book, chapter)]


def entries_unmarked():
    """沒有任何累積標記的條目：--first 永遠掃不到它們。"""
    return [p for p in sorted(LINK_FOLDER.rglob("*.md"))
            if not ACCUM_START_RE.search(p.read_text(encoding="utf-8"))]


def entry_paths(target=None):
    if target:
        candidate = Path(target)
        if not candidate.is_absolute():
            candidate = ROOT / candidate
        if candidate.is_file():
            return [candidate]
        folder = LINK_FOLDER / target
        if folder.is_dir():
            return sorted(folder.rglob("*.md"))
        raise SystemExit(f"找不到條目或分類：{target}")
    return sorted(LINK_FOLDER.rglob("*.md"))


def audit_entries(paths, overview_min=DEFAULT_OVERVIEW_MIN):
    rows = []
    for path in paths:
        row = audit_entry(path.read_text(encoding="utf-8"), overview_min)
        row["path"] = path.relative_to(ROOT).as_posix()
        rows.append(row)
    return rows


def _print_chapter_summary(rows, show_list):
    if not rows:
        print("沒有可檢查的本章整理")
        return
    chars = sum(r["prose_chars"] for r in rows)
    labels = sum(r["labels"] for r in rows)
    paras = sum(r["paragraphs"] for r in rows)
    led = sum(r["label_led"] for r in rows)
    names = sum(r["names"] for r in rows)
    says = sum(r["says"] for r in rows)
    print(f"章數 {len(rows)}｜來源代號每千字 {round(1000 * labels / chars, 1) if chars else 0}"
          f"｜來源提及（含書名作者）每千字 {round(1000 * names / chars, 1) if chars else 0}"
          f"｜「X說」每千字 {round(1000 * says / chars, 1) if chars else 0}"
          f"｜SAYLIST {sum(len(r['saylist']) for r in rows)}"
          f"｜FOOTNOTE {sum(len(r['footnote']) for r in rows)}"
          f"｜NAMEONLY {sum(len(r['nameonly']) for r in rows)}"
          f"｜CROWD {sum(len(r['crowd']) for r in rows)}"
          f"｜代號開頭段落 {round(100 * led / paras) if paras else 0}%"
          f"｜缺導覽段 {sum(1 for r in rows if not r['lead'])}"
          f"｜小節以代號開頭 {sum(len(r['open_label']) for r in rows)}/{sum(r['sections'] for r in rows)}"
          f"｜JARGON {sum(len(r['jargon']) for r in rows)}"
          f"｜STYLE {sum(len(r['style']) for r in rows)}"
          f"｜STACK {sum(len(r['stack']) for r in rows)}"
          f"｜FRAG {sum(len(r['frag']) for r in rows)}"
          f"｜TABLEECHO {sum(len(r['tableecho']) for r in rows)}"
          f"｜QUOTECHAIN {sum(len(r['quotechain']) for r in rows)}"
          f"｜TRANSITION {sum(len(r['transition']) for r in rows)}"
          f"｜ORIG {sum(len(r['orig']) for r in rows)}"
          f"｜LINKPAREN {sum(len(r['linkparen']) for r in rows)}"
          f"｜DOUBLEATTR {sum(len(r['doubleattr']) for r in rows)}")
    if show_list:
        for r in rows:
            print(f"- {r['path']}：每千字 {r['label_density']}｜含書名 {r['name_density']}"
                  f"｜「X說」{r['say_density']}｜SAYLIST {len(r['saylist'])}｜FOOTNOTE {len(r['footnote'])}｜NAMEONLY {len(r['nameonly'])}｜CROWD {len(r['crowd'])}｜代號開頭 {r['label_led_pct']}%"
                  f"｜導覽 {'有' if r['lead'] else '缺'}｜小節以代號開頭 {len(r['open_label'])}/{r['sections']}"
                  f"｜JARGON {len(r['jargon'])}｜STYLE {len(r['style'])}"
                  f"｜STACK {len(r['stack'])}｜FRAG {len(r['frag'])}"
                  f"｜TABLEECHO {len(r['tableecho'])}｜QUOTECHAIN {len(r['quotechain'])}"
                  f"｜TRANSITION {len(r['transition'])}｜ORIG {len(r['orig'])}"
                  f"｜LINKPAREN {len(r['linkparen'])}｜DOUBLEATTR {len(r['doubleattr'])}")
            for hit in ([f"SAYLIST「{s}…」" for s in r["saylist"]] + [f"FOOTNOTE「{s}…」" for s in r["footnote"]]
                        + [f"NAMEONLY {s}" for s in r["nameonly"]] + [f"CROWD {s}" for s in r["crowd"]]
                        + r["jargon"] + r["style"]
                        + [f"STACK「{s}」" for s in r["stack"]] + [f"FRAG「{s}…」" for s in r["frag"]]
                        + [f"TABLEECHO「{s}…」" for s in r["tableecho"]]
                        + [f"QUOTECHAIN「{s}…」" for s in r["quotechain"]]
                        + [f"TRANSITION「{s}…」" for s in r["transition"]]
                        + [f"ORIG「{s}…」" for s in r["orig"]]
                        + [f"LINKPAREN{s}" for s in r["linkparen"]]
                        + [f"DOUBLEATTR「{s}…」" for s in r["doubleattr"]]):
                print(f"    {hit}")


ENTRY_CODES = ["E-本章", "E-節", "E-STYLE", "E-符號", "E-概述欠帳"]
# 新增欄位接在原有欄位之後，原有欄位的輸出格式不變。
ENTRY_EXTRA_CODES = ["E-JARGON"]
ENTRY_REPORT_CODES = ["E-累積JARGON", "E-累積STYLE"]


def _print_entry_summary(rows, show_list):
    codes = ENTRY_CODES + ENTRY_EXTRA_CODES
    counts = {c: sum(1 for r in rows if r[c]) for c in codes + ENTRY_REPORT_CODES}
    hits = {c: sum(len(r[c]) for r in rows) for c in ENTRY_EXTRA_CODES + ENTRY_REPORT_CODES}
    print(f"條目 {len(rows)}｜" + "｜".join(f"{c} {counts[c]}" for c in ENTRY_CODES)
          + "".join(f"｜{c} {counts[c]}（{hits[c]} 處）" for c in ENTRY_EXTRA_CODES)
          + "｜報告：" + "｜".join(f"{c} {counts[c]}（{hits[c]} 處）" for c in ENTRY_REPORT_CODES))
    if show_list:
        for r in rows:
            hits = [f"{c}: {'、'.join(map(str, r[c][:3]))}" for c in codes if r[c]]
            if hits:
                print(f"- {r['path']}：{'；'.join(hits)}")


def main(argv=None):
    console.utf8_stdio()
    parser = argparse.ArgumentParser(description="本章整理與條目的可讀性報告（不擋提交）")
    parser.add_argument("book", nargs="?", help="書卷名，如 約書亞記")
    parser.add_argument("start", nargs="?", type=int)
    parser.add_argument("end", nargs="?", type=int)
    parser.add_argument("--all-books", action="store_true", help="所有有章節檔的書卷")
    parser.add_argument("--entries", nargs="?", const="", default=None,
                        help="檢查條目；可給分類資料夾名或條目路徑")
    parser.add_argument("--first", nargs=2, metavar=("書名", "章"),
                        help="搭配 --entries：只看最早累積於這一章的條目")
    parser.add_argument("--unmarked", action="store_true",
                        help="搭配 --entries：只看沒有任何累積標記的條目")
    parser.add_argument("--overview-min", type=int, default=DEFAULT_OVERVIEW_MIN)
    parser.add_argument("--list", action="store_true", help="逐項列出")
    parser.add_argument("--claims", action="store_true",
                        help="來源關用：列出正文裡沒有原話、沒有掛名、沒有經節的句子，逐句判斷是不是經文寫明的事")
    parser.add_argument("--json", help="明細輸出路徑")
    args = parser.parse_args(argv)

    if args.entries is not None:
        if args.first:
            paths = entries_first_in(args.first[0], int(args.first[1]))
        elif args.unmarked:
            paths = entries_unmarked()
        else:
            paths = entry_paths(args.entries or None)
        rows = audit_entries(paths, args.overview_min)
        _print_entry_summary(rows, args.list)
    else:
        if args.all_books:
            paths = [p for book, _d in existing_book_directories(ROOT) for p in chapter_paths(book)]
        elif args.book and Path(args.book).is_file():
            # 改寫中的 organization 檔（.tmp/rewrite/書N_org.md），渲染前就能量
            text = Path(args.book).read_text(encoding="utf-8")
            if args.claims:
                for s in unattributed_claims(organization_of(text) or text):
                    print(f"- {s}")
                return 0
            row = audit_organization(organization_of(text) or text)
            row["path"] = args.book
            _print_chapter_summary([row], args.list)
            return 0
        elif args.book:
            end = args.end if args.end is not None else args.start
            paths = chapter_paths(args.book, args.start, end)
            if args.claims:
                for path in paths:
                    print(f"== {path}")
                    org = organization_of(Path(path).read_text(encoding="utf-8")) or ""
                    for s in unattributed_claims(org):
                        print(f"- {s}")
                return 0
        else:
            parser.error("請給書卷名、--all-books 或 --entries")
        rows = audit_chapters(paths)
        _print_chapter_summary(rows, args.list)
    if args.json:
        Path(args.json).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
