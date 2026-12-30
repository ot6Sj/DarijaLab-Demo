"""Décisions sur texte brut, sans référence humaine."""
import json,re
from functools import lru_cache
from threading import RLock
from time import perf_counter
from src.ml_predictor import PAT, eligible, explain
from src.ml import joblib, BINARY, digest, rules, norm, WORDS, LEXICON, extra, samples, window, predict
from src.ml_evaluation import sentence
from scripts.linear5 import path, A, M, hybrid, spans4
from scripts.direct8 import edges, score
from fastapi import HTTPException

lock=RLock()
hashes=json.loads((A/'lock.json').read_bytes())
architectures={'E0':'Règles et lexiques','E1':'Régression logistique','E2':'SVM linéaire',
 'E3':'Régression contextuelle','E3B':'Régression hybride','E4':'CRF linéaire',
 'E5':'BiLSTM','E6':'CNN caractères + BiLSTM','E7':'BiLSTM + CRF','UNI':'LSTM unidirectionnel','E8':'Frontières directes'}
def kind(k):return k.split('V')[0]
def neural(k):return kind(k) in ('E5','E6','E7','UNI')
def artifact(k):return M/(k+'.pt') if neural(k) else path(k)
registry={k:architectures[kind(k)] for k in ['E0',*hashes] if k=='E0' or artifact(k).is_file()}

if len(registry)!=20:
    raise RuntimeError("Le paquet de mod?les est incomplet. V?rifiez MANIFEST.csv.")

@lru_cache(3)
def load(k):
    if k not in hashes or digest(artifact(k))!=hashes[k]:
        raise HTTPException(409,'Empreinte du modèle invalide.')
    if neural(k):
        from scripts.neural5 import restore
        return restore(k)
    return joblib.load(artifact(k))

def prepare(text):
    found=list(PAT.finditer(text))
    if not found or len(found)>256 or any(len(m[0])>100 for m in found):
        raise HTTPException(422,'Saisissez entre 1 et 256 éléments de 100 caractères maximum.')
    ts=[m[0] for m in found]
    # La valeur DAR sert uniquement de masque de position admissible, comme dans advanced_cli.
    return dict(tokens=ts,text=text,labels=['DAR' if eligible(t) else 'OTHER' for t in ts]),found

def analyze(text,k,index=None):
    if k not in registry or kind(k)=='E8':raise HTTPException(422,'Modèle de langue indisponible.')
    r,found=prepare(text)
    ts=r['tokens']
    if index is not None and index>=len(ts):raise HTTPException(422,'Position invalide.')
    x=samples([r])[0]
    with lock:
        model=load(k) if x and k!='E0' else None
        start=perf_counter()
        decision=[]
        if x:
            if k=='E0':
                triggered=rules(text,ts)
                decision=[(p,None) for (p,_),l in zip(triggered,r['labels']) if l in BINARY]
            elif neural(k):
                from scripts.neural5 import infer
                decision=list(zip(*infer(model,[r])))
            elif kind(k)=='E4':
                chains=[a for a,_ in spans4([r])]
                for chain in chains:
                    pred=model.predict_single(chain)
                    probs=model.predict_marginals_single(chain)
                    decision.extend((l,m[l]) for l,m in zip(pred,probs))
            else:decision=list(zip(*predict(model,x)))
        ms=(perf_counter()-start)*1000
        it=iter(decision)
        tokens=[]
        for i,(m,l) in enumerate(zip(found,r['labels'])):
            label,c=next(it) if l in BINARY else ('OTHER',None)
            w=m[0].lower()
            tokens.append(dict(i=i,start=m.start(),end=m.end(),word=m[0],label=label,score=c,
               norm=norm(w) if l in BINARY else m[0],hybrid=hybrid(w),uncertain=label not in (*BINARY,'OTHER') or
               (c is not None and c<(.5 if kind(k)=='E2' else .7))))
        seq=[t['label'] for t in tokens]
        stats,pts=sentence(seq)
        n=sum(l in BINARY for l in seq)
        result=dict(text=text,model=k,architecture=registry[k],tokens=tokens,ms=ms,points=sorted(pts),
                    n=n,excluded=seq.count('OTHER'),unknown=len(ts)-n-seq.count('OTHER'),**stats)
        if index is None:return result
        i=index
        t=tokens[i]
        w=t['word'].lower()
        features=window(ts,i)
        detail=dict(**t,model=k,architecture=registry[k],dictionary=LEXICON.get(w,WORDS.get(w,'absent')),
             digits=re.findall('[235789]',w),previous=features[1],following=features[3],
             indicators=[a for a,b in extra(features,'morph').items() if b==1 and a!='longueur'],
             prefixes=[w[:j] for j in range(1,min(len(w),4)+1)],
             suffixes=[w[-j:] for j in range(1,min(len(w),4)+1)])
        if r['labels'][i] not in BINARY:return detail
        if k=='E0':detail['rule']=triggered[i][1]
        elif kind(k)=='E4':
            if i and seq[i-1] in BINARY:
                detail['transition']=model.transition_features_.get((seq[i-1],seq[i]),0)
            detail['states']=[(a,b) for (a,l),b in model.state_features_.items()
                if l==t['label'] and a=='raw:'+ts[i]]
        elif not neural(k):
            bias,terms=explain(model,features)
            detail.update(bias=bias,decision=bias+sum(v for _,_,v in terms),terms=terms[:10],
              grams=[term for term in terms if term[0]=='tf'][:8])
        return detail

def direct(text,k):
    if k not in registry or kind(k)!='E8':raise HTTPException(422,'Choisissez une version de E8.')
    r,_=prepare(text)
    pairs=list(edges([r]))
    with lock:
        model=load(k)
        values=score(model,[r]) if pairs else []
        return dict(model=k,threshold=float(model[2]),pairs=[dict(i=i,score=float(p),change=bool(p>=model[2]))
            for (_,i,_),p in zip(pairs,values)])
