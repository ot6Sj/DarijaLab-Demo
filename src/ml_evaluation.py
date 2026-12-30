from collections import Counter
from src.ml import BINARY
def ratio(a,b):return a/b if b else 0.
def sentence(seq):
    counts=Counter(k for k in seq if k in BINARY)
    n=sum(counts.values())
    kind='MIXED' if len(counts)==2 else (next(iter(counts))+'_ONLY' if n else 'UNDETERMINED')
    dominant='UNDETERMINED' if not n else ('TIE' if counts['DAR']==counts['FR'] else max(counts,key=counts.get))
    points={i for i in range(1,len(seq)) if {seq[i-1],seq[i]}==set(BINARY)}
    return dict(kind=kind,dominant=dominant,dar=ratio(counts['DAR'],n),fr=ratio(counts['FR'],n),switches=len(points)),points
