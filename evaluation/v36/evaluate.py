import json,subprocess,sys,csv,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent.parent))
from app.decision import inspect_save
def read(p):
    with open(p,encoding='utf-8-sig') as f:return list(csv.DictReader(f,delimiter='\t'))
def evaluate(name,rows):
    pred=json.loads(subprocess.check_output(['node',str(ROOT/'predict.cjs')],input=json.dumps(rows).encode()))
    scores={}
    changes=[]
    for row,(rule,model) in zip(rows,pred):
        if row.get('tuned'):assert model==row['tuned']
        if row.get('before'):assert model==row['before'][2] and rule==row['before'][0]
        d=inspect_save(row['text'],model)
        if model!=d['action']:changes.append(d['code'])
        row.update(rule=rule,model=model,agree='ask' if model=='save' and rule!='save' else model,v36=d['action'],reason=d['code'])
    for key in ['rule','model','agree','v36']:
        m=[[sum(x['truth']==y and x[key]==p for x in rows) for p in ['save','query','ask']] for y in ['save','query','ask']]
        scores[key]=dict(matrix=m,correct=sum(m[i][i] for i in range(3)),falseSave=m[1][0]+m[2][0],saveHit=m[0][0])
    print(name, scores,collections.Counter(changes))
    print('lost', [i+1 for i,x in enumerate(rows) if x['model']==x['truth']!=x['v36']], 'remaining false saves',[i+1 for i,x in enumerate(rows) if x['truth']!='save' and x['v36']=='save'])
    return dict(name=name,scores=scores,changes=dict(collections.Counter(changes)),n=len(rows))
results=[]
if len(sys.argv)>1:
    original=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig'))['rows']
    results.append(evaluate('voice',[dict(r,text=r['raw']) for r in original]))
if len(sys.argv)>2:results.append(evaluate('prior',read(sys.argv[2])))
results.append(evaluate('fresh',read(ROOT/'fresh.tsv')))
(ROOT/'results.json').write_text(json.dumps(results,indent=2),encoding='utf8')
