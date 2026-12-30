"""Variantes contrôlées. Les racines servent d'indices, pas de remplacement."""
import re
from functools import lru_cache
from v3 import WORDS,hint

ALIASES={}
for group in ('khasna 5asna khassna','3andi 3ndi','wach wash','bkhir bikhir bekhir',
              'ghadi gadi','dyal dial','daba dba','lyoum lyom','wlahila wlahilla',
              'asahbi asa7bi','atkon atkone atkoune','bghit bghiiit','salam','bzaf'):
    base,*other=group.split()
    ALIASES.update(dict.fromkeys([base,*other],base))

@lru_cache(8192)
def candidates(w,context=False):
    forms={w}
    for n in (1,2):
        forms.add(re.sub(r'([a-z])\1{2,}',lambda m:m[1]*n,w))
    for x in list(forms):
        for a,b in [('5','kh'),('9','q'),('ch','sh'),('ou','u'),('3nd','3and')]+([('7','h')] if context else []):
            for u,v in ((a,b),(b,a)):
                if u in x:forms.add(x.replace(u,v))
    return sorted(x for x in forms-{w} if WORDS.get(x)=='DAR' or x in ALIASES)

def normalize(token,context=False):
    w=token.lower()
    if w in ALIASES:return ALIASES[w]
    if w in WORDS or not w.isalnum() or not any(c.isalpha() for c in w):return w
    hits=candidates(w,context)
    if len(hits)==1 and (context or hits[0] in ALIASES or hint(w).startswith('DAR ')):
        return ALIASES.get(hits[0],hits[0])
    return w

