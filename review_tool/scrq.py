# usage: python scrq.py <org.md> <chapter>  : list quotes found in commentary raw but NOT in this chapter's scripture (to check they aren't mis-copied scripture)；書卷用環境變數 SCR_BOOK，預設 創世記
import sys,re,glob,os
sys.stdout.reconfigure(encoding='utf-8')
def norm(s): return re.sub(r'[\s，。、；：！？,.;:!?()（）「」『』“”‘’\-─—―…~～·\[\]【】*<>《》]','',s)
f=sys.argv[1]; ch=sys.argv[2]
scr=norm(open(f'raw_scripture/{os.environ.get("SCR_BOOK", "創世記")}/第{ch}章.txt',encoding='utf-8').read())
t=open(f,encoding='utf-8').read()
t=re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]',r'\1',t); t=re.sub(r'\[\[([^\]]*)\]\]',r'\1',t)
for q in re.findall(r'「([^「」]*(?:『[^』]*』[^「」]*)*)」',t):
    n=norm(q)
    if len(n)<4: continue
    if n in scr: continue
    print('NOTSCR |',q[:90])
