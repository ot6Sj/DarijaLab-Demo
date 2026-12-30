from src.ml import BINARY,window,extra
def edges(rs):
    for n,r in enumerate(rs):
        for j in range(1,len(r['tokens'])):
            a,b=r['labels'][j-1:j+1]
            if a in BINARY and b in BINARY:yield n,j,int(a!=b)
def boundary(ts,j):
    f={}
    for i,side in [(j-1,'G'),(j,'D')]:
        x=window(ts,i)
        w=' '+x[2].lower()+' '
        f.update({side+k:v for k,v in extra(x,'all').items()})
        for n in (2,3,4):
            for t in range(len(w)-n+1):f[side+':'+w[t:t+n]]=1
    return f
def vectors(rs):
    return [boundary(rs[n]['tokens'],i) for n,i,_ in edges(rs)]
def score(model,rs):
    vec,clf,threshold=model
    return clf.predict_proba(vec.transform(vectors(rs)))[:,1]
