"""核對〈按書卷累積〉STEP 寫法改動：新出現的音譯都要是該章 STEP 原檔的原形或詞形；「字典的意思是「X」」的 X 不可是音譯；不可留下語句殘骸。

比較 HEAD 與工作樹。用法：python acc_verify.py
"""
import glob, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acc_issues as A
from acc_sync import md_blocks
import extract_stepbible as es

ROOT = A.ROOT
TOK = re.compile(r"(?<![A-Za-z'.])[A-Za-z']+(?:\.[A-Za-z']+)+(?![A-Za-z'.])")
_forms = {}


def forms(book, ch):
    k = (book, ch)
    if k not in _forms:
        p = os.path.join(ROOT, 'raw_data', f'stepbible_{A.ENG[book]}_{ch}.txt')
        s = set()
        if os.path.exists(p):
            doc = es.parse_rendered_markdown_text(open(p, encoding='utf-8').read())
            for ws in doc.verses.values():
                for w in ws:
                    for t in (w.lexicon_transliteration, w.transliteration):
                        if t:
                            s.add(t.lower().strip('-'))
                            s.update(x.lower() for x in TOK.findall(t))
            # 字典欄裡也會列別的字頭
            s.update(x.lower() for x in TOK.findall(open(p, encoding='utf-8').read()))
        _forms[k] = s
    return _forms[k]


def blocks_at(text):
    return {(b, ch, key): v for b, ch, vals in md_blocks(text) for key, v in vals.items()}


def main():
    names = subprocess.run(['git', '-c', 'core.quotepath=off', 'diff', '--name-only', 'HEAD', '--', 'link_folder'],
                           capture_output=True, text=True, encoding='utf-8', cwd=ROOT).stdout.split('\n')
    bad = 0
    nlines = 0
    for rel in filter(None, names):
        old = subprocess.run(['git', 'show', f'HEAD:{rel}'], capture_output=True, text=True, encoding='utf-8', cwd=ROOT).stdout
        new = open(os.path.join(ROOT, rel), encoding='utf-8').read()
        ob, nb = blocks_at(old), blocks_at(new)
        # 累積區塊以外不可變
        strip = lambda t: re.sub(r'<!-- accumulation:([^:]+):(\d+):start -->.*?<!-- accumulation:\1:\2:end -->', '', t.replace('\r\n', '\n'), flags=re.S)
        if strip(old) != strip(new):
            print('OUTSIDE-CHANGED', rel); bad += 1
        for k, v in nb.items():
            o = ob.get(k)
            if o == v:
                continue
            nlines += 1
            book, ch, key = k
            if book not in A.ENG:
                print('OTHER-BOOK', rel, k); bad += 1; continue
            otoks = {t.lower() for t in TOK.findall(o or '')}
            for t in TOK.findall(v):
                if t.lower() in otoks or t.lower() in forms(book, ch):
                    continue
                print('NEW-TOKEN', rel, f'{book}{ch}', t, '|', v[:160]); bad += 1
            for m in re.finditer(r'字典的意思是「([^」]*)」', v):
                if TOK.search(m.group(1)) and not re.search(r'[a-z]{3,} [a-z]', m.group(1)):
                    print('GLOSS-IS-TRANSLIT', rel, f'{book}{ch}', m.group(0)); bad += 1
            for pat in (r'」\s*為\s', r'字典的意思是「」', r'這一節譯作「」', r'字典的意思是\s*[A-Za-z]', r'（，|，，|、、'):
                if re.search(pat, v):
                    print('DEBRIS', rel, f'{book}{ch}', pat, '|', v[:200]); bad += 1
            if len(v) < 0.6 * len(o or v):
                print('SHRUNK', rel, f'{book}{ch}', len(o), '->', len(v)); bad += 1
    print('changed lines', nlines, 'flags', bad)


if __name__ == '__main__':
    main()
