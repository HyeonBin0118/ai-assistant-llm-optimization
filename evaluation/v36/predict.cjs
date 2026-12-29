const fs=require('fs'),vm=require('vm'),path=require('path')
const ctx=vm.createContext({})
for(const file of ['models35','agenda-parse','voice-plan','inference'])vm.runInContext(fs.readFileSync(path.join(__dirname,'../../app/static',file+'.js'),'utf8'),ctx)
const rows=JSON.parse(fs.readFileSync(0,'utf8'))
console.log(JSON.stringify(rows.map(row=>{
 ctx.s=row.text;ctx.at=row.at
 return vm.runInContext('[voicePlan(s,null,at?new Date(at):new Date(2026,11,29,9)).action,predict(s,models[1])]',ctx)
})))
