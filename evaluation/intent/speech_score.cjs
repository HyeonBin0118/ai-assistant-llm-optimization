const assert=require('node:assert/strict')
const {prompts,score,summarize}=require('../../app/static/speech-score.js')
assert.equal(prompts.length,10)
for(const [,ref] of prompts)assert.equal(score(ref,ref).cer,0)
assert.equal(score('내일 오후 세 시에 회의 있어','내일 오후 3시에 회의 있어.').cer,0)
assert.equal(score('모레 오전 열 시에 치과 진료','모레 오전 10시에 지과 진료.').edits,1)
assert.equal(score('십 분 전에','10분 전에').edits,0)
assert.equal(score('가','가나다').cer,2)
assert.equal(score('오늘','오').changes[0].type,'del')
assert.equal(score('오','오늘').changes[0].type,'ins')
assert.equal(score('치과','지과').changes[0].type,'sub')
const rows=[{id:1,status:'failed'}, {id:1,status:'ok',latencyMs:222,...score('약속','약수')},
            {id:1,status:'ok',latencyMs:2,...score('약속','약속')},
            {id:2,status:'ok',latencyMs:444,...score('모레치과','모레치과')}]
assert.deepEqual(summarize(rows),{scored:2,total:10,failedAttempts:1,exact:1,errors:1,chars:6,cer:1/6,medianMs:333})
assert.equal(summarize([]).cer,null)
console.log('20 assertions passed')
