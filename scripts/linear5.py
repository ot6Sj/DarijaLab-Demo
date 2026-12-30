from src.ml import MODELS,FILES,BINARY,window,extra
import re
M=MODELS/'sequence_models'
A=MODELS
roots='connect partag valid organis organiz prépar prepar telecharg télécharg reserv réserv command'.split()
def hybrid(w):
    match=re.fullmatch('(kan|kat|kay|n|t)('+'|'.join(roots)+')(iha|iw|a|i)',w.lower())
    return match.groups() if match else None

def path(k):
    if k[:2] in ['E1','E2','E3']:
        return (MODELS/'v5' if k.endswith('V5') else MODELS)/(FILES[k[:-2]]+'.joblib')
    return M/(k+'.joblib')
def spans4(rs):
    for r in rs:
        a=[];b=[]
        for i,l in enumerate(r['labels']+['-']):
            if l in BINARY:
                x=window(r['tokens'],i)
                a.append(extra(x,'context')|{'raw':x[2],'len':float(len(x[2]))})
                b.append(l)
            elif a:
                yield a,b
                a=[];b=[]
