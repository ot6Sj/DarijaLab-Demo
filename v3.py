"""DarijaLab v3. All processing is local, using Python 3.9+."""
import re
from collections import Counter
from functools import lru_cache
from math import log
from baseline import LEXICON, EXTRA, lookup as baseline

WORDS = {**LEXICON, **EXTRA}
# Keep the v2 data unchanged for reproducible comparisons.
WORDS.setdefault('raha', 'DAR')
ALPHABET = sorted(set(''.join(WORDS)))
ARTICLES = {'le','la','les','un','une','des','du'}
DEMONSTRATIVES = {'had','dak','dik','hadak','hadik','hadchi'}
GUARDS = {'solo','squad','squade','ok','hello','thanks','please','today','english','python','google'}

def normalized(w):
    # Only propose spellings attested in the lexicons.
    forms = {w}
    for n in (1,2):
        forms.add(re.sub(r'([a-z])\1{2,}', lambda m:m[1]*n,w))
    variants = set(forms)
    for x in forms:
        variants.update([x.replace('5','kh'), x.replace('kh','5'),
                         x.replace('ch','sh'), x.replace('sh','ch'),
                         re.sub(r'^3nd','3and',x)])
    return sorted((variants-{w}) & WORDS.keys())

def one_edit(w):
    """Enumerate known words at Levenshtein distance exactly one."""
    hits=set()
    for i in range(len(w)+1):
        a,b=w[:i],w[i:]
        if b and a+b[1:] in WORDS:
            hits.add(a+b[1:])
        for c in ALPHABET:
            if a+c+b in WORDS:
                hits.add(a+c+b)
            if b and c!=b[0] and a+c+b[1:] in WORDS:
                hits.add(a+c+b[1:])
    return sorted(hits, key=lambda x:(x not in {'cours','examen','projet'},len(x),x))

def grams(word):
    s='^'+word+'$'
    return [s[i:i+3] for i in range(len(s)-2)]

@lru_cache(maxsize=1)
def trigram_model():
    counts={'DAR':Counter(),'FR':Counter()}
    for word,lang in WORDS.items():
        if lang in counts:
            counts[lang].update(grams(word))
    size=len(counts['DAR'].keys() | counts['FR'].keys())
    return {k:(v,sum(v.values())+size) for k,v in counts.items()}

def hint(w):
    model=trigram_model()
    seen=[g for g in grams(w) if any(g in c for c,_ in model.values())]
    if len(set(seen))<3 or len(set(w))<2:
        return 'insufficient evidence'
    # Average log-likelihood gap. This is not a probability.
    scores={k:sum(log((c[g]+1)/total) for g in seen)/len(seen)
            for k,(c,total) in model.items()}
    gap=scores['DAR']-scores['FR']
    return ('inconclusive' if abs(gap)<0.5 else ('DAR' if gap>0 else 'FR')) + f' (margin {abs(gap):.2f})'

def lookup(text,raw=False,v2=False,guess=False):
    rows=list(baseline(text,raw))
    if raw or v2:
        yield from rows
        return
    words=[t.lower() for t,_,_ in rows]
    for i,(token,label,why) in enumerate(rows):
        w=words[i]
        if label!='UNKNOWN':
            continue
        if w in WORDS:
            rows[i]=(token,WORDS[w],'v3 Darija supplement')
            continue
        hits=normalized(w)
        method='variant'
        if not hits and 6<=len(w)<=24 and w.isascii() and w.isalpha() and w not in GUARDS and not token.isupper():
            hits=one_edit(w)
            method='possible typo, distance 1'
        if hits:
            labels={WORDS[x] for x in hits}
            label=next(iter(labels)) if len(labels)==1 else 'REVIEW'
            why=method+' -> '+', '.join(hits[:4])+(' ...' if len(hits)>4 else '')
        else:
            why='no match'
            if guess and 4<=len(w)<=32 and w.isascii() and w not in GUARDS:
                why+='; trigram hint '+hint(w)
        rows[i]=token,label,why
    for i,(token,label,why) in enumerate(rows):
        w=words[i]
        prev=words[i-1] if i else ''
        nxt=words[i+1] if i+1<len(rows) else ''
        prev_lang=rows[i-1][1] if i else ''
        next_lang=rows[i+1][1] if nxt else ''
        if w=='ma' and len(nxt)>3 and nxt.endswith(('ch','sh')) and next_lang=='DAR':
            label,why='DAR','likely ma ... ch negation'
        if w=='la' and label=='REVIEW' and next_lang=='FR' and len(nxt)>2:
            label,why='FR','likely article before inferred French word'
        elif w=='d' and prev_lang=='DAR' and nxt in ARTICLES:
            label,why='DAR','likely Darija linker before French article'
        elif w=='l' and prev in DEMONSTRATIVES and next_lang in {'FR','DAR','REVIEW'}:
            label,why='DAR','likely article after Darija demonstrative'
        elif label=='REVIEW' and LEXICON.get(w)=='REVIEW' and len(w)>3 and w not in EXTRA:
            if prev in ARTICLES or (prev=='l' and i>=2 and words[i-2] in DEMONSTRATIVES and w in {'produit','projet','module','film','contrat','document','programme'}):
                label,why='FR','shared form, tentative French noun reading'
        yield token,label,why

def analyze(text):
    for token,label,_ in lookup(text):
        yield token,label

