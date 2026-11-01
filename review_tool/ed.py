# usage: from ed import edit ; edit(path, [(old,new),...], count=1) preserving line endings
import sys
def edit(p, pairs, allow_multi=False):
    b=open(p,'rb').read()
    crlf=b'\r\n' in b
    t=b.decode('utf-8').replace('\r\n','\n')
    for a,c in pairs:
        k=t.count(a)
        assert k>=1 and (k==1 or allow_multi),(p,a[:40],k)
        t=t.replace(a,c)
    open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))
