"""CRF binaire à bords fixes nuls. Chaque lacune redémarre la chaîne."""
import torch as t

def decode(z,y,tr):
    valid=y.ge(0)
    b=t.arange(len(y),device=y.device)
    delta=z[:,0]
    back=[]
    for i in range(y.shape[1]):
        if i:
            cont=valid[:,i-1]&valid[:,i]
            mx,ptr=(delta[:,:,None]+tr).max(1)
            delta=z[:,i]+t.where(cont[:,None],mx,0.)
        else:ptr=None
        back.append((delta.argmax(1),ptr))
    p=t.zeros_like(y)
    for i in reversed(range(len(back))):
        p[:,i]=back[i][0]
        if i+1<len(back):
            p[:,i]=t.where(valid[:,i+1],back[i+1][1][b,p[:,i+1]],p[:,i])
    return p
