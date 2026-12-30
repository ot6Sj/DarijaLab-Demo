"""Fenêtres de surface et modèles linéaires de DarijaLab."""
import os
for var in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[var]='1'
from collections import Counter
from functools import lru_cache
from pathlib import Path
import re,json,hashlib
import joblib,numpy as np
from sklearn.svm import LinearSVC
ROOT=Path(__file__).resolve().parents[1]
from src.normalization import normalize
from baseline import LEXICON
from v3 import WORDS
import lookup
MODELS=ROOT/'models'
FILES={'E1':'e1_logistic','E2':'e2_svm','E3':'e3_context','E3B':'e3b_hybrid'}
BINARY=('DAR','FR')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def window(tokens,i):
    return tuple(tokens[j] if 0<=j<len(tokens) else '' for j in range(i-2,i+3))
def samples(rows):
    refs=[(r,i) for r in rows for i,l in enumerate(r['labels']) if l in BINARY]
    return [window(r['tokens'],i) for r,i in refs],[r['labels'][i] for r,i in refs],refs

norm=lru_cache(8192)(normalize)
def words(X,normalized=False):
    return [norm(x[2]) if normalized else x[2] for x in X]
def extra(x,mode):
    a,b,w,c,d=[s.lower() for s in x]
    f={}
    if mode in ('ctx','context','all'):
        f.update({'mot':w,'-2':a,'-1':b,'+1':c,'+2':d,'début':int(not b),'fin':int(not c),
                  'gauche':b+' '+w,'droite':w+' '+c})
        for k,v in [('-1',b),('+1',c)]:
            f[k+' article']=int(v in 'le la les un une du des'.split())
            f[k+' chiffre']=int(bool(re.search('[235789]',v)))
            f[k+' terminaison']=v[-2:]
    if mode in ('morph','context','all'):
        for n in range(1,min(4,len(w))+1):
            f['préfixe'+str(n)]=w[:n]
            f['suffixe'+str(n)]=w[-n:]
        f['longueur']=min(20,len(w))/10
        for k,p in [('Arabizi','[235789]'),('accent','[àâçéèêëîïôùûüœ]'),('répétition',r'(.)\1'),
                    ('élision',"['’]"),('préfixe DAR','^(kan|kat|kay|ghadi|gha|n|t)'),('suffixe DAR','(liya|lik|kom|hom|na|ha)$'),
                    ('négation','^ma.+(ch|sh)$')]:
            if re.search(p,w):f[k]=1
    if mode=='all':
        f['lexique']=LEXICON.get(w,'absent')
        f['lexique normalisé']=WORDS.get(norm(w),'absent')
        f['variante']=int(norm(w)!=w)
    return {k:v for k,v in f.items() if v}
def extras(X,mode):return [extra(x,mode) for x in X]
def predict(model,X):
    z=model.decision_function(X)
    labels=np.where(z>0,model.classes_[1],model.classes_[0])
    conf=np.abs(z)
    if not isinstance(model[-1],LinearSVC):conf=1/(1+np.exp(-conf))
    return labels.tolist(),conf.tolist()
def spans(text,tokens):
    pos=0
    for t in tokens:
        j=text.find(t,pos)
        if j<0:yield None;continue
        pos=j+len(t)
        yield j,pos
def rules(text,tokens):
    out=list(lookup.lookup(text))
    by_span={k:v[1:] for k,v in zip(spans(text,[v[0] for v in out]),out) if k}
    return [by_span.get(k,('UNALIGNED','segment différent')) for k in spans(text,tokens)]
