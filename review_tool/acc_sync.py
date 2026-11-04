"""把條目 md〈按書卷累積〉各章區塊的「本章重點／與本章關聯」寫回來源 yaml。

來源：該章 .tmp/第N章/link_updates.yaml（path 相同的那一筆）；首建章則是 entry_content/<條目名>.yaml 的 accumulations。
只換那一個欄位的文字（單引號單行），其餘原樣；寫回後重新載入，驗證只有該欄位變了。

用法：python acc_sync.py [--apply] [--book 申命記] <md ...>   （不給 md：掃全部 link_folder）
"""
import copy, glob, os, re, sys
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOCK = re.compile(r'<!-- accumulation:([^:]+):(\d+):start -->(.*?)<!-- accumulation:\1:\2:end -->', re.S)
FIELDS = (('summary', '- 本章重點：'), ('relation', '- 與本章關聯：'))


def book_dir(book):
    m = [d for d in glob.glob(os.path.join(ROOT, '* ' + book)) if os.path.isdir(d)]
    return m[0] if m else None


def md_blocks(text):
    text = text.replace('\r\n', '\n')
    for m in BLOCK.finditer(text):
        vals = {}
        for line in m.group(3).split('\n'):
            for key, prefix in FIELDS:
                if line.startswith(prefix):
                    vals[key] = line[len(prefix):]
        yield m.group(1), int(m.group(2)), vals


def item_span(lines, start):
    """start 是 list item（'- '）那一行；回傳 [start, end)。續行可能頂格（雙引號字串），所以只看同層 item 與頂層 key。"""
    ind = len(lines[start]) - len(lines[start].lstrip(' '))
    item = re.compile(r'^ {%d}- ' % ind)
    top = re.compile(r'^ {0,%d}"?[A-Za-z_]+"?:(\s|$)' % max(ind - 1, 0)) if ind else re.compile(r'^"?[A-Za-z_]+"?:(\s|$)')
    end = start + 1
    while end < len(lines) and not item.match(lines[end]) and not top.match(lines[end]):
        end += 1
    return end


def field_span(lines, s, e, key):
    fi = len(lines[s]) - len(lines[s].lstrip(' ')) + 2
    other = re.compile(r'^ {%d}"?[A-Za-z_]+"?:(\s|$)' % fi)
    for i in range(s, e):
        if (i == s and re.match(r'^\s*- "?' + key + r'"?:', lines[i])) or re.match(r'^ {%d}"?%s"?:' % (fi, key), lines[i]):
            j = i + 1
            while j < e and not other.match(lines[j]):
                j += 1
            return i, j
    return None


def quote(v):
    return "'" + v.replace("'", "''") + "'"


def locate(path_rel, book, ch, name):
    d = book_dir(book)
    if not d:
        return []
    out = []
    lu = os.path.join(d, '.tmp', f'第{ch}章', 'link_updates.yaml')
    if os.path.exists(lu):
        out.append(('lu', lu))
    ec = os.path.join(d, '.tmp', f'第{ch}章', 'entry_content', name + '.yaml')
    if os.path.exists(ec):
        out.append(('ec', ec))
    return out


def sync_one(kind, ypath, path_rel, book, ch, vals, apply):
    raw = open(ypath, 'rb').read()
    crlf = b'\r\n' in raw
    text = raw.decode('utf-8').replace('\r\n', '\n')
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return 'yamlerr'
    lines = text.split('\n')
    # 找出那一筆
    if kind == 'lu':
        items = data if isinstance(data, list) else data.get('updates') or data.get('entries') or []
        idx = [i for i, it in enumerate(items) if isinstance(it, dict) and it.get('path') == path_rel]
        if len(idx) != 1:
            return 'nomatch'
        item = items[idx[0]]
        # 文字位置：第 k 個 '- ' 開頭且之後有 path 行
        u0 = next((i for i, l in enumerate(lines) if re.match(r'^"?updates"?:', l)), -1)
        starts = [i for i in range(u0 + 1, len(lines)) if re.match(r'^\s*- ', lines[i])]
        ind0 = min((len(lines[i]) - len(lines[i].lstrip(' ')) for i in starts), default=0)
        starts = [i for i in starts if len(lines[i]) - len(lines[i].lstrip(' ')) == ind0]
        pr = re.compile(r'^\s*(?:- )?"?path"?: ' + "['\"]?" + re.escape(path_rel) + "['\"]?$")
        cand = [s for s in starts if any(pr.match(lines[j]) for j in range(s, item_span(lines, s)))]
        prefix_indent = '  '
    else:
        accs = data.get('accumulations') or []
        idx = [i for i, a in enumerate(accs) if a.get('book') == book and int(a.get('chapter')) == ch]
        if len(idx) != 1:
            return 'nomatch'
        item = accs[idx[0]]
        try:
            a0 = next(i for i, l in enumerate(lines) if re.match(r'^"?accumulations"?:', l))
        except StopIteration:
            return 'nomatch'
        a1 = next((i for i in range(a0 + 1, len(lines)) if re.match(r'^"?[A-Za-z_]+"?:', lines[i])), len(lines))
        starts = [i for i in range(a0 + 1, a1) if re.match(r'^\s*- ', lines[i])]
        ind0 = min((len(lines[i]) - len(lines[i].lstrip(' ')) for i in starts), default=0)
        starts = [i for i in starts if len(lines[i]) - len(lines[i].lstrip(' ')) == ind0]
        cand = []
        for s in starts:
            e = item_span(lines, s)
            blk = '\n'.join(lines[s:e])
            if (re.search(r'book"?: ["\']?' + re.escape(book) + r'["\']?\s*$', blk, re.M)
                    and re.search(r'chapter"?: ["\']?' + str(ch) + r'["\']?\s*$', blk, re.M)):
                cand.append(s)
        prefix_indent = '  '
    if len(cand) != 1:
        return 'nospan'
    changed = []
    for key, _ in FIELDS:
        if key not in vals or item.get(key) is None:
            continue
        if str(item.get(key)).strip() == vals[key].strip():
            continue
        s = cand[0]
        e = item_span(lines, s)
        fs = field_span(lines, s, e, key)
        if not fs:
            return 'nofield'
        i, j = fs
        m = re.match(r'^(\s*(?:- )?"?' + key + r'"?: )', lines[i])
        lines[i:j] = [m.group(1) + quote(vals[key])]
        changed.append(key)
    if not changed:
        return 'same'
    new = '\n'.join(lines)
    try:
        nd = yaml.safe_load(new)
    except yaml.YAMLError:
        return 'verifyfail'
    exp = copy.deepcopy(data)
    tgt = (exp if isinstance(exp, list) else exp.get('updates') or exp.get('entries'))[idx[0]] if kind == 'lu' else exp['accumulations'][idx[0]]
    for key in changed:
        tgt[key] = vals[key]
    if nd != exp:
        return 'verifyfail'
    if apply:
        open(ypath, 'wb').write((new.replace('\n', '\r\n') if crlf else new).encode('utf-8'))
    return 'updated:' + ','.join(changed)


def main():
    args = sys.argv[1:]
    apply = '--apply' in args
    args = [a for a in args if a != '--apply']
    only = None
    if '--book' in args:
        k = args.index('--book'); only = args[k + 1]; del args[k:k + 2]
    mds = args or glob.glob(os.path.join(ROOT, 'link_folder', '*', '*.md'))
    stats = {}
    for md in mds:
        rel = os.path.relpath(os.path.abspath(md), ROOT).replace('\\', '/')
        name = os.path.basename(md)[:-3]
        t = open(md, encoding='utf-8').read()
        for book, ch, vals in md_blocks(t):
            if only and book != only:
                continue
            res = []
            for kind, yp in locate(rel, book, ch, name):
                r = sync_one(kind, yp, rel, book, ch, vals, apply)
                res.append((kind, r))
            ok = [r for k, r in res if r not in ('nomatch',)]
            key = ok[0] if ok else 'NOSOURCE'
            key = key.split(':')[0]
            stats[key] = stats.get(key, 0) + 1
            if key in ('NOSOURCE', 'nospan', 'nofield', 'verifyfail') or (len(ok) > 1):
                print(key, rel, book, ch, res)
            elif key == 'updated':
                print('updated', rel, book, ch, res)
    print(stats)


if __name__ == '__main__':
    main()
