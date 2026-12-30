from src.ml import re
TOKEN=re.compile(r"[^\W_]+(?:['’][^\W_]+)*|[^\s]",re.UNICODE)
from unicodedata import name as unicode_name
PAT=re.compile(r'https?://\S+|www\.\S+|'+TOKEN.pattern,re.I)
def eligible(t):
    return any(c.isalpha() for c in t) and all('LATIN' in unicode_name(c,'') for c in t if c.isalpha()) and not re.match(r'https?://|www\.',t,re.I)
def explain(model,x):
    feats=model[0]
    row=feats.transform([x]).tocsr()
    clf=model[-1]
    offset=float(clf.intercept_[0])
    contrib=[]
    start=0
    for block,pipe in feats.transformer_list:
        names=pipe[-1].get_feature_names_out()
        for j,v in zip(row.indices,row.data):
            if start<=j<start+len(names):
                value=float(v*clf.coef_[0,j])
                if value:contrib.append((block,str(names[j-start]),value))
        start+=len(names)
    return offset,sorted(contrib,key=lambda a:-abs(a[-1]))
