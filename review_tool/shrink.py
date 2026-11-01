"""比較條目改版前後各區塊的字數、引句數、經文引註數、來源提及數。
用法：python shrink.py <base-rev> [<new-rev>]   new-rev 省略＝工作目錄"""
import re, subprocess, sys
from pathlib import Path

base = sys.argv[1]
new = sys.argv[2] if len(sys.argv) > 2 else None
if new:
    names = subprocess.run(['git', 'diff', '--name-only', base, new, '--', 'link_folder'], capture_output=True, text=True, encoding='utf-8').stdout.split('\n')
else:
    names = subprocess.run(['git', 'diff', '--name-only', base, '--', 'link_folder'], capture_output=True, text=True, encoding='utf-8').stdout.split('\n')
names = [n for n in names if n.endswith('.md')]

def show(rev, f):
    r = subprocess.run(['git', 'show', f'{rev}:{f}'], capture_output=True, text=True, encoding='utf-8')
    return r.stdout if r.returncode == 0 else None

def sections(t):
    out = {}
    cur = None
    for line in t.split('\n'):
        m = re.match(r'^## (.+)', line)
        if m:
            cur = m.group(1).strip(); out[cur] = ''
        elif cur:
            out[cur] += line + '\n'
    return out

SRC = re.compile(r'CT|GT|KC|BH|丁良才|華爾頓|《[^》]+》|李道生|倪柝聲|賈斯樂')
REF = re.compile(r'[創出利民申書士得撒王代拉尼斯伯詩箴傳歌賽耶哀結但何珥摩俄拿彌鴻哈番該亞瑪太可路約徒羅林加弗腓西帖提門來雅彼猶啟][一-龥]?\d+[:：]\d+')
def stats(t):
    body = re.sub(r'<!--.*?-->', '', t)
    return len(re.sub(r'\s', '', body)), len(re.findall('「', body)), len(REF.findall(body)), len(SRC.findall(body))

tot_o = tot_n = 0
rows = []
for f in names:
    o = show(base, f)
    n = show(new, f) if new else (Path(f).read_text(encoding='utf-8') if Path(f).exists() else None)
    if o is None or n is None:
        rows.append((f, 'NEW' if o is None else 'DELETED', '', '')); continue
    so, sn = sections(o), sections(n)
    parts = []
    for k in ['定義', '按書卷累積', '主題發展']:
        a, b = stats(so.get(k, '')), stats(sn.get(k, ''))
        parts.append(f'{k[:2]} {a[0]}→{b[0]}')
    a, b = stats(o), stats(n)
    tot_o += a[0]; tot_n += b[0]
    rows.append((f.split('/')[-1], f'全 {a[0]}→{b[0]} ({(b[0]-a[0])*100//max(a[0],1)}%)', ' | '.join(parts), f'「 {a[1]}→{b[1]}  經節 {a[2]}→{b[2]}  來源 {a[3]}→{b[3]}'))
for r in rows:
    print('\t'.join(r))
print(f'合計 {tot_o} → {tot_n}  ({(tot_n-tot_o)*100//max(tot_o,1)}%)')
