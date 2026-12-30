"""Décodage sur processeur. Les vocabulaires sont embarqués dans les poids."""
from scripts.linear5 import M,BINARY
import torch as T
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence,pad_packed_sequence
T.set_num_threads(2)
device='cpu'
def encode(rs,v):
    w,c=v
    return [([w.get(t.lower(),1) for t in r['tokens']],
        [[c.get(a,1) for a in t.lower()[:32]] for t in r['tokens']],
        [BINARY.index(l) if l in BINARY else -100 for l in r['labels']]) for r in rs]
def batch(rows):
    lens=[len(x[0]) for x in rows]
    m=max(lens)
    k=max(4,max(len(t) for x in rows for t in x[1]))
    def pad(a,n,val=0):return a+[val]*(n-len(a))
    def tensor(x):return T.tensor(x,dtype=T.long,device=device)
    return (tensor([pad(x,m) for x,c,y in rows]),tensor([pad([pad(t,k) for t in c],m,[0]*k) for x,c,y in rows]),
            lens,tensor([pad(y,m,-100) for x,c,y in rows]))

class Tag(nn.Module):
    def __init__(self,v,name):
        super().__init__()
        self.name=name
        self.word=nn.Embedding(len(v[0])+2,64,padding_idx=0)
        if name=='E6':
            self.ch=nn.Embedding(len(v[1])+2,24,padding_idx=0)
            self.conv=nn.ModuleList(nn.Conv1d(24,16,k) for k in (2,3,4))
        self.lstm=nn.LSTM(112 if name=='E6' else 64,48,batch_first=True,bidirectional=name!='UNI')
        self.out=nn.Sequential(nn.Dropout(.3),nn.Linear(48 if name=='UNI' else 96,2))
        if name=='E7':self.trans=nn.Parameter(T.zeros(2,2))
    def forward(self,w,c,lens):
        x=self.word(w)
        if self.name=='E6':
            flat=c.flatten(0,1)
            keep=flat[:,0]!=0
            ids=flat[keep]
            length=ids.ne(0).sum(1)
            z=self.ch(ids).transpose(1,2)
            blocks=[]
            for k,conv in enumerate(self.conv,2):
                h=conv(z).relu()
                mask=T.arange(h.size(-1),device=device)[None,:]<(length-k+1).clamp_min(1)[:,None]
                blocks.append(h.masked_fill(~mask[:,None],-T.inf).amax(2))
            feat=x.new_zeros(len(flat),48)
            feat[keep]=T.cat(blocks,1)
            x=T.cat([x,feat.view(*w.shape,48)],2)
        p=pack_padded_sequence(x,lens,batch_first=True,enforce_sorted=False)
        return self.out(pad_packed_sequence(self.lstm(p)[0],batch_first=True)[0])

def runbatch(model,items):
    w,c,l,y=batch(items)
    z=model(w,c,l)
    if model.name=='E7':
        from scripts.chain7 import decode
        return None,decode(z,y,model.trans),y,None
    return None,z.argmax(2),y,z

def checkpoint(k):return M/(k+'.pt')
def restore(k):
    q=T.load(checkpoint(k),map_location=device,weights_only=True)
    m=Tag(q['v'],q['name']).to(device)
    m.load_state_dict(q['model'])
    return m.eval(),q['v']
@T.no_grad()
def infer(pair,rs):
    m,v=pair
    data=encode(rs,v);out=[];conf=[]
    for i in range(0,len(rs),32):
        _,p,y,z=runbatch(m,data[i:i+32])
        out.extend(BINARY[t] for t in p[y>=0].tolist())
        if z is not None:conf.extend(z.softmax(2).amax(2)[y>=0].tolist())
    return out,conf or [None]*len(out)
