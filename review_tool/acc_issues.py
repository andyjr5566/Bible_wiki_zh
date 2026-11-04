"""列出某卷〈按書卷累積〉區塊裡 STEP 寫法的問題（斜線詞形、斜線原文字、詞典欄位名），附該章 STEP 原形建議。

用法：python acc_issues.py 申命記 [--chapters 1-10] [--count]
"""
import glob, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'util'))
import step_writing as sw  # noqa: E402
import extract_stepbible as es  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acc_sync import md_blocks  # noqa: E402

ENG = {'出埃及記': 'exodus', '利未記': 'leviticus', '民數記': 'numbers', '申命記': 'deuteronomy', '約書亞記': 'joshua'}
_lm = {}


def lemmas(book, ch):
    k = (book, ch)
    if k not in _lm:
        p = os.path.join(ROOT, 'raw_data', f'stepbible_{ENG[book]}_{ch}.txt')
        _lm[k] = sw.lemma_map(es.parse_rendered_markdown_text(open(p, encoding='utf-8').read())) if os.path.exists(p) else {}
    return _lm[k]


def main():
    book = sys.argv[1]
    lo, hi = 1, 999
    if '--chapters' in sys.argv:
        a = sys.argv[sys.argv.index('--chapters') + 1]
        lo, hi = (int(x) for x in a.split('-'))
    count = '--count' in sys.argv
    total = 0
    per = {}
    for md in sorted(glob.glob(os.path.join(ROOT, 'link_folder', '*', '*.md'))):
        rel = os.path.relpath(md, ROOT).replace('\\', '/')
        for b, ch, vals in md_blocks(open(md, encoding='utf-8').read()):
            if b != book or not (lo <= ch <= hi):
                continue
            for key, v in vals.items():
                iss = sw.find_issues(v)
                if not iss:
                    continue
                total += len(iss)
                per[ch] = per.get(ch, 0) + len(iss)
                if count:
                    continue
                print(f'## {rel} | {book}{ch} | {key}')
                for kind, tok in iss:
                    print('  - ' + sw.describe(kind, tok, lemmas(book, ch)))
    print('合計', total, dict(sorted(per.items())))


if __name__ == '__main__':
    main()
