"""STEP 原文資料寫進正文時沒轉成白話的地方：斜線分段詞形與英文欄位名。

STEP 逐字表的音譯欄把字首、字尾用斜線切開（naf.Sh/o、le./'Ish、va/i.yikh.Rot），
原文欄也一樣（בְּ/יָד）；欄位名是英文（context gloss、brief lexicon）。照抄進正文，
讀者看不懂。正文的寫法見 agent_maintenance_prompt.md〈STEP 原文資料寫給讀者看的寫法〉：
音譯寫原形（lexicon 欄括號裡的拼寫），要講字首字尾時寫「原形＋白話說明」。

check_readability（JARGON／E-JARGON）與 run_chapter_manual check 共用這裡的判準。
「」裡是逐字引句（引句閘門另外比對），連結、網址、反引號裡的字不算正文，都先遮掉。
"""
import re

# 斜線分段音譯：斜線兩邊都是拉丁字母，而且整個詞裡有音節點。
# morphology 代碼（HNcfsc/Sp3ms）沒有音節點、and/or 也沒有，不會命中。
LATIN_SLASH_RE = re.compile(
    r"(?<![A-Za-z'/:.])[A-Za-z'.]*[A-Za-z'](?:\.[A-Za-z'.]*/|/[A-Za-z'.]*\.)[A-Za-z'./]*[A-Za-z']"
)
HEBREW_SLASH_RE = re.compile(r"[֐-׿]+(?:/[֐-׿]+)+")
LABEL_RE = re.compile(r"簡要詞典義|簡要義域|簡要辭典|詞典義|context gloss|brief lexicon|lexicon|逐字解", re.I)
# STEP 字典欄原樣照抄：括號或頓號後面接「字頭: 英文義」或「英文: 英文」（ge.vul: border: boundary、army: duty）。
RAW_LEXICON_RE = re.compile(r"(?<=[，（、；])\s?[a-z'][a-z.' ]*[a-z']: (?=[A-Za-z<\[(])")

_QUOTE_RE = re.compile(r"「(?:[^「」]|『[^『』]*』)*」")
_MASK_RE = re.compile(r"\[\[[^\]]*\]\]|https?://\S+|`[^`]*`|<[^>]*>")


def _mask(text):
    text = _QUOTE_RE.sub(lambda m: " " * len(m.group(0)), text)
    return _MASK_RE.sub(lambda m: " " * len(m.group(0)), text)


def find_issues(text):
    """回傳 [(類別, 命中字串)]，類別是「斜線音譯」「斜線原文字」「詞典欄位」「字典原格式」。"""
    masked = _mask(text)
    out = []
    for kind, pattern in (("斜線音譯", LATIN_SLASH_RE), ("斜線原文字", HEBREW_SLASH_RE), ("詞典欄位", LABEL_RE),
                          ("字典原格式", RAW_LEXICON_RE)):
        out.extend((kind, m.group(0)) for m in pattern.finditer(masked))
    return out


def lemma_map(document):
    """STEP 文件 → {詞形音譯或原文字: (原形音譯, Strong, morphology, 本節英文)}，供報錯時直接給建議。"""
    out = {}
    for words in document.verses.values():
        for w in words:
            lemma = w.lexicon_transliteration
            if not lemma:
                continue
            info = (lemma, w.main_strong, w.morphology_raw or w.morphology, w.gloss)
            for key in (w.transliteration, w.transliteration.rstrip("-"), w.word.replace("\\", "")):
                out.setdefault(key, info)
    return out


def describe(kind, token, lemmas=None):
    """一筆問題的白話說明；查得到原形就附上。"""
    if kind == "詞典欄位":
        return f"欄位名「{token}」不寫進正文：簡要詞典義／簡要義域寫成「字典的意思是「…」」，context gloss／逐字解寫成「這一節譯作「…」」"
    if kind == "字典原格式":
        return f"STEP 字典欄照抄「{token.strip()}…」：寫成「字典的意思是「英文」（中譯）」，字頭跟前面的原形相同就不重複"
    info = (lemmas or {}).get(token) or (lemmas or {}).get(token.rstrip("-"))
    if info:
        lemma, strong, morph, gloss = info
        hint = f"原形 {lemma}（{strong}，{morph}，本節 {gloss}）"
    else:
        hint = "原形取 STEP 原檔該字那一列最後一欄括號裡的拼寫"
    if kind == "斜線原文字":
        return f"帶斜線的原文字「{token}」不照抄：改用白話交代組成；{hint}"
    return f"斜線詞形「{token}」改寫原形；要講字首字尾就寫「原形＋白話說明」；{hint}"


# 不帶斜線、但不是原形的帶點音譯（Po.ked、ba.Nim）。句子講的正是這一節的詞形時可以保留，
# 程式判不準是不是在講詞形，所以只當提醒：同句有下面這些線索字眼就不報。
DOTTED_RE = re.compile(r"(?<![A-Za-z'’./\\-])['’A-Za-z]+(?:\.['’A-Za-z]+)+-?(?![A-Za-z'’./\\])")
FORM_HINT_RE = re.compile(
    r"連用|重複|疊用|強調|語幹|寫法|詞形|字形|字尾|字首|人稱|單數|複數|陰性|陽性|雙同字|不定詞|分詞|完成式|未完成式|命令|"
    r"Qal|Niphal|Piel|Pual|Hiphil|Hophal|Hithpael|Hitpael|Polel|Pilpel")
_SENT_END = "。！？；\n"


def _fold(token):
    return token.lower().replace("’", "").replace("'", "").replace("/", "").rstrip("-")


def find_form_issues(text, lemmas):
    """[(詞形, 建議原形)]：帶點音譯不是本章原形、同句也沒有講詞形的線索字眼。lemmas＝lemma_map() 的結果。"""
    if not lemmas:
        return []
    originals = {info[0] for info in lemmas.values()}
    folded = {_fold(o): o for o in originals}
    masked = _mask(text)
    out = []
    for m in DOTTED_RE.finditer(masked):
        token = m.group(0)
        if token in originals:
            continue
        start = max(masked.rfind(c, 0, m.start()) for c in _SENT_END) + 1
        ends = [i for i in (masked.find(c, m.end()) for c in _SENT_END) if i != -1]
        if FORM_HINT_RE.search(masked[start:min(ends) if ends else len(masked)]):
            continue
        info = lemmas.get(token) or lemmas.get(token.rstrip("-"))
        suggest = info[0] if info else folded.get(_fold(token))
        if suggest and suggest != token:
            out.append((token, suggest))
    return out
