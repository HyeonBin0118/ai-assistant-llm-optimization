import torch, json, time, copy, subprocess, statistics, math, random, sys
from torch import nn
from safetensors.torch import save_file, load_file
from data import ROOT, LABELS, norm, data
torch.set_num_threads(1)
DEVICE='cuda' if torch.cuda.is_available() else 'cpu'
N=56

class Intent(nn.Module):
    def __init__(self,v):
        super().__init__()
        self.emb=nn.Embedding(v,24,padding_idx=0)
        self.conv=nn.ModuleList([nn.Conv1d(24,32,k) for k in (2,3,5)])
        self.head=nn.Linear(96,3)
        self.drop=nn.Dropout(.25)
    def forward(self,x):
        z=self.emb(x).transpose(1,2)
        return self.head(self.drop(torch.cat([c(z).relu().amax(2) for c in self.conv],1)))

def encode(s,vocab):
    seq=[2]+[vocab.get(c,1) for c in norm(s)[:N-2]]+[3]
    return seq+[0]*(N-len(seq))
def score(truth,pred):
    m=[[0]*3 for _ in range(3)]
    for a,b in zip(truth,pred):m[a][b]+=1
    f=[2*m[i][i]/max(1,sum(m[i])+sum(x[i] for x in m)) for i in range(3)]
    return dict(correct=sum(m[i][i] for i in range(3)),macroF1=round(sum(f)/3,4),false_save=m[1][0]+m[2][0],matrix=m)
def train(net,xy,epochs,lr,dev=None):
    x,y=xy
    optimizer=torch.optim.AdamW(net.parameters(),lr=lr)
    weights=(y.bincount().float().mean()/y.bincount()).sqrt()
    criterion=nn.CrossEntropyLoss(weight=weights)
    best=1e10
    for epoch in range(epochs):
        net.train()
        for idx in torch.randperm(len(x),device=DEVICE).split(128):
            optimizer.zero_grad(set_to_none=True)
            loss=criterion(net(x[idx]),y[idx])
            loss.backward()
            optimizer.step()
        net.eval()
        if dev:
            with torch.inference_mode():
                val=nn.functional.cross_entropy(net(dev[0]),dev[1]).item()
            if val<best:
                best=val;state=copy.deepcopy(net.state_dict());step=epoch+1
    if dev:net.load_state_dict(state)
    return step if dev else epochs

def main():
    torch.manual_seed(35)
    torch.backends.cudnn.deterministic=True
    parts=data()
    src,target,dev,test=parts
    vocab={c:i+4 for i,c in enumerate(sorted(set(''.join(norm(s) for s,_ in src+target))))}
    def batch(rows):
        return torch.tensor([encode(s,vocab) for s,y in rows],device=DEVICE),torch.tensor([y for _,y in rows],device=DEVICE)
    a,b,d,t=map(batch,parts)
    print(DEVICE,[len(p) for p in parts],len(vocab),flush=True)
    basic=Intent(len(vocab)+4).to(DEVICE)
    init=copy.deepcopy(basic)
    start=time.perf_counter()
    train(basic,a,24,.004)
    basic.cpu().eval()
    save_file(basic.state_dict(),ROOT/'base.safetensors')
    tuned=Intent(len(vocab)+4)
    tuned.load_state_dict(load_file(ROOT/'base.safetensors'))
    tuned.to(DEVICE)
    torch.manual_seed(135)
    ep=train(tuned,b,20,.0025,d)
    tuned.cpu().eval()
    print('finetuned',ep,round(time.perf_counter()-start,2),flush=True)
    torch.manual_seed(135)
    ep0=train(init,b,20,.0025,d)
    init.cpu().eval()
    save_file(tuned.state_dict(),ROOT/'intent.safetensors')
    (ROOT/'vocab.json').write_text(json.dumps(vocab,ensure_ascii=False),encoding='utf8')
    truth=[i for s,i in test]
    rules=json.loads(subprocess.check_output(['node',str(ROOT/'baseline.cjs')],input=json.dumps([s for s,i in test]).encode()))
    preds={'V34':rules}
    tx=t[0].cpu()
    with torch.inference_mode():
        for name,model in [('base',basic),('scratch',init),('tuned',tuned)]:
            preds[name]=model(tx).argmax(1).tolist()
        samples=[]
        for i in range(660):
            msg=test[i%len(test)][0]
            now=time.perf_counter_ns()
            z=tuned(torch.tensor([encode(msg,vocab)])).argmax(1).item()
            if i>=60:samples.append((time.perf_counter_ns()-now)/1e6)
    results={k:score(truth,v) for k,v in preds.items()}
    for k,v in results.items():print(k,v)
    metrics={'counts':[len(p) for p in parts],'parameters':sum(p.numel() for p in tuned.parameters()),'device':DEVICE,'epochs':[24,ep0,ep],'cpu_ms':[statistics.median(samples),sorted(samples)[569]],'metrics':results}
    print(metrics['parameters'],metrics['cpu_ms'])
    (ROOT/'metrics.json').write_text(json.dumps(metrics,indent=2))
    with open(ROOT/'test.tsv','w',encoding='utf8') as out:
        print('text','truth',*preds.keys(),sep='\t',file=out)
        for i,(text,y) in enumerate(test):print(text,LABELS[y],*[LABELS[p[i]] for p in preds.values()],sep='\t',file=out)
    (ROOT/'weights.json').write_text(json.dumps({k:x.tolist() for k,x in tuned.state_dict().items()},separators=(',',':')))
if __name__=='__main__':main()
