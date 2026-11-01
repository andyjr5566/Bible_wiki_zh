# usage: python rw.py <entry.md> <spec.txt>
# sections: @@DEF @@DEV @@ACC <ch> @@REPL @@REPLDEV (old ==> new; \n allowed in new) @@DELP @@DELH @@DELTAIL @@APPENDDEV @@REL
import sys, re
sys.stdout.reconfigure(encoding='utf-8')
p = sys.argv[1]
spec = open(sys.argv[2], encoding='utf-8').read()
t = open(p, encoding='utf-8').read()
parts = re.split(r'^@@(\w+)[ \t]*(\S*)\n', spec, flags=re.M)
i = 1
DEVRE = r'(## 主題發展\n+)(.*?)(\n+## 相關條目|\n+## 來源依據|\Z)'
while i < len(parts):
    name, arg, body = parts[i], parts[i+1], parts[i+2].strip('\n')
    i += 3
    if name == 'DEF':
        m = re.search(r'(## 定義\n+)(.*?)(\n+## )', t, flags=re.S)
        assert m, 'no DEF'
        t = t[:m.start(2)] + body + t[m.end(2):]
    elif name == 'DEV':
        m = re.search(DEVRE, t, flags=re.S)
        assert m, 'no DEV'
        t = t[:m.start(2)] + body + t[m.end(2):]
    elif name == 'ACC':
        pat = r'(<!-- accumulation:創世記:%s:start -->\n#### [^\n]*\n)(.*?)(\n<!-- accumulation:創世記:%s:end -->)' % (arg, arg)
        m = re.search(pat, t, flags=re.S)
        assert m, 'no ACC ' + arg
        t = t[:m.start(2)] + body + t[m.end(2):]
    elif name == 'REPL':
        for line in body.split('\n'):
            if not line.strip():
                continue
            o, n = line.split(' ==> ', 1)
            n = n.replace('\\n', '\n')
            assert o in t, 'REPL not found: ' + o[:40]
            t = t.replace(o, n)
    elif name == 'APPENDDEV':
        m = re.search(DEVRE, t, flags=re.S)
        assert m, 'no DEV'
        cur = m.group(2).rstrip('\n')
        new = (cur + '\n\n' + body) if cur else body
        t = t[:m.start(2)] + new + t[m.end(2):]
    elif name == 'REPLDEV':
        m = re.search(DEVRE, t, flags=re.S)
        assert m, 'no DEV'
        d = m.group(2)
        for line in body.split('\n'):
            if not line.strip():
                continue
            o, n = line.split(' ==> ', 1)
            n = n.replace('\\n', '\n')
            assert o in d, 'REPLDEV not found: ' + o[:40]
            d = d.replace(o, n)
        t = t[:m.start(2)] + d + t[m.end(2):]
    elif name == 'DELP':
        for pre in body.split('\n'):
            if not pre.strip():
                continue
            blocks = t.split('\n\n')
            idx = [k for k, b in enumerate(blocks) if b.startswith(pre)]
            assert len(idx) == 1, 'DELP %s matches %d' % (pre, len(idx))
            del blocks[idx[0]]
            t = '\n\n'.join(blocks)
    elif name == 'DELH':
        for pre in body.split('\n'):
            if not pre.strip():
                continue
            m = re.search(r'^### ' + re.escape(pre) + r'[^\n]*\n.*?(?=^### |^## |\Z)', t, flags=re.S | re.M)
            assert m, 'DELH ' + pre
            t = t[:m.start()] + t[m.end():]
    elif name == 'DELTAIL':
        m = re.search(DEVRE, t, flags=re.S)
        assert m
        blocks = m.group(2).split('\n\n')
        while blocks and blocks[-1].lstrip().startswith('- '):
            blocks.pop()
        t = t[:m.start(2)] + '\n\n'.join(blocks) + t[m.end(2):]
    elif name == 'REL':
        m = re.search(r'(## 相關條目\n+)(.*?)(\n+## 來源依據|\Z)', t, flags=re.S)
        assert m, 'no REL'
        t = t[:m.start(2)] + body + t[m.end(2):]
t = re.sub(r'\n{3,}', '\n\n', t)
t = re.sub(r'(## 主題發展)\n+', r'\1\n\n', t)
t = re.sub(r'(## 定義)\n+', r'\1\n\n', t)
open(p, 'w', encoding='utf-8', newline=chr(13) + chr(10)).write(t)
print('ok', p)
