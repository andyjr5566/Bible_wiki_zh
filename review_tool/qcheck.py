# usage: python qcheck.py <chapter> <entry paths...>   (書卷用環境變數 RAW_BOOK，預設 genesis；出埃及記用 RAW_BOOK=exodus)
# extracts outermost 「…」 quotes (handles nesting) from definition/dev/ACC and checks they occur (punctuation-insensitive) in raw_data (chapter) or raw_scripture
import sys, re, glob, os
sys.stdout.reconfigure(encoding='utf-8')
ch = sys.argv[1]
def norm(s):
    return re.sub(r'[\s，。、；：！？,.;:!?()（）「」『』“”‘’\-─—―…~～·\[\]【】*<>《》]', '', s)
corpus = ''
for f in glob.glob('raw_data/*_%s_%s.txt' % (os.environ.get('RAW_BOOK', 'genesis'), ch)):
    if 'stepbible' in f:
        continue
    corpus += norm(open(f, encoding='utf-8').read())
for f in glob.glob('raw_scripture/*/*.txt'):
    corpus += norm(open(f, encoding='utf-8').read())
def quotes(text):
    out = []
    depth = 0
    cur = ''
    for c in text:
        if c == '「':
            if depth == 0:
                cur = ''
            else:
                cur += c
            depth += 1
        elif c == '」' and depth > 0:
            depth -= 1
            if depth == 0:
                out.append(cur)
            else:
                cur += c
        elif depth > 0:
            cur += c
    return out
bad = 0
for p in sys.argv[2:]:
    t = open(p, encoding='utf-8').read()
    d = re.search(r'## 定義\n+(.*?)\n+## ', t, flags=re.S)
    v = re.search(r'## 主題發展\n+(.*?)(\n+## 相關條目|\n+## 來源依據|\Z)', t, flags=re.S)
    a = re.search(r'accumulation:創世記:%s:start -->\n(.*?)\n<!-- accumulation:創世記:%s:end' % (ch, ch), t, flags=re.S)
    text = '\n'.join(x.group(1) for x in (d, v, a) if x)
    for q in quotes(text):
        nq = norm(q)
        if len(nq) < 4:
            continue
        # split on ellipsis marks
        segs = [norm(s) for s in re.split(r'……|\.\.\.', q) if len(norm(s)) >= 4]
        if not all(s in corpus for s in segs):
            bad += 1
            print('MISS', os.path.basename(p), '|', q[:80])
print('total miss', bad)
