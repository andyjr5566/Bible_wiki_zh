"""條目改版前後：列出舊稿裡帶來源名、但在新稿找不到對應的句子（可能被壓縮掉的有出處內容）。
用法：python lost.py <base-rev> [<new-rev>]"""
import re, subprocess, sys, tempfile
from pathlib import Path

base = sys.argv[1]
new = sys.argv[2] if len(sys.argv) > 2 else None
args = ['git', 'diff', '--name-only', base] + ([new] if new else []) + ['--', 'link_folder']
names = [n for n in subprocess.run(args, capture_output=True, text=True, encoding='utf-8').stdout.split('\n') if n.endswith('.md')]
SRC = re.compile(r'CT|KC|BH|丁良才|華爾頓|《[^》]+》|李道生|倪柝聲|賈斯樂|司可福|GT')
tmp = Path(tempfile.mkdtemp())
total = 0
for f in names:
    o = subprocess.run(['git', 'show', f'{base}:{f}'], capture_output=True, text=True, encoding='utf-8')
    if o.returncode:
        continue
    if new:
        n = subprocess.run(['git', 'show', f'{new}:{f}'], capture_output=True, text=True, encoding='utf-8')
        if n.returncode:
            continue
        ntext = n.stdout
    else:
        if not Path(f).exists():
            continue
        ntext = Path(f).read_text(encoding='utf-8')
    a, b = tmp / 'a.md', tmp / 'b.md'
    a.write_text(o.stdout, encoding='utf-8'); b.write_text(ntext, encoding='utf-8')
    out = subprocess.run([sys.executable, '-X', 'utf8', 'util/check_rewrite_coverage.py', str(a), str(b)],
                         capture_output=True, text=True, encoding='utf-8').stdout
    hits = [l for l in out.split('\n') if SRC.search(l) and re.match(r'\s*\[0', l)]
    if hits:
        total += len(hits)
        print(f'## {f.split("/")[-1]}  ({len(hits)})')
        for h in hits:
            print('   ' + h.strip()[:220])
print('合計', total)

