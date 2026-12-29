const plan=require('../../../app/static/voice-plan.js')
const inputs=JSON.parse(require('fs').readFileSync(0,'utf8'))
console.log(JSON.stringify(inputs.map(s=>{const a=plan(s,null,new Date(2026,11,29,9)).action;return a==='save'?0:a==='query'?1:2})))
