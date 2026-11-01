import json,sys,glob,os
for f in sys.argv[1:]:
    meta=json.load(open(f.replace('.jsonl','.meta.json'),encoding='utf-8')) if os.path.exists(f.replace('.jsonl','.meta.json')) else {}
    seen={}; agy=0; rawreads=0; gem_chars=0; ids={}
    for line in open(f,encoding='utf-8'):
        try: d=json.loads(line)
        except: continue
        m=d.get('message') or {}
        if d.get('type')=='assistant':
            u=m.get('usage');mid=m.get('id')
            if u and mid: seen[mid]=u
            for c in m.get('content') or []:
                if c.get('type')=='tool_use':
                    inp=json.dumps(c.get('input'),ensure_ascii=False)
                    if 'agy-runner' in inp: agy+=1; ids[c['id']]=1
                    if c['name']=='Read' and 'raw_data' in inp: rawreads+=1
        if d.get('type')=='user':
            for c in m.get('content') or [] if isinstance(m.get('content'),list) else []:
                if c.get('type')=='tool_result' and c.get('tool_use_id') in ids:
                    gem_chars+=len(json.dumps(c.get('content'),ensure_ascii=False))
    tot={k:sum(u.get(k,0) or 0 for u in seen.values()) for k in ['input_tokens','cache_creation_input_tokens','cache_read_input_tokens','output_tokens']}
    print(meta.get('description','?')[:30], '| turns',len(seen),'| in',tot['input_tokens'],'| cache_w',tot['cache_creation_input_tokens'],'| cache_r',tot['cache_read_input_tokens'],'| out',tot['output_tokens'],'| agy',agy,'| raw Reads',rawreads)
