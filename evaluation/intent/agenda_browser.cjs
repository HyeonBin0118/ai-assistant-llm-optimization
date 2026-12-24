// From the repository root with Python and Playwright installed.
const {chromium}=require('playwright')
const open=()=>chromium.launch()
const path=require('node:path')
const os=require('node:os')
const {spawn}=require('child_process'),fs=require('fs'),assert=require('assert/strict')
const delay=t=>new Promise(r=>setTimeout(r,t))
const base='http://127.0.0.1:18726'
async function run(dir,task){
 const proc=spawn(process.env.PYTHON||'python',['-B','-m','app.local_agenda','--test-dir',dir],{windowsHide:true,stdio:['ignore','inherit','inherit']})
 try{
 for(let i=0;i<40;i++){
  await delay(250)
  if(proc.exitCode!==null)throw Error('server failed')
  try{if((await fetch(base+'/schedules')).status===401)break}catch{}
  if(i===39)throw Error('unreachable')
 }
 const token=fs.readFileSync(dir+'/session','utf8')
 const headers={Authorization:'Bearer '+token,'content-type':'application/json'}
 const req=async(path='schedules',body,method=body?'POST':'GET')=>{
 const r=await fetch(base+'/'+path,{method,headers,body:JSON.stringify(body)})
 if(!r.ok)throw Error(r.status+' '+await r.text())
 return r.json()
 }
 await task({req,token,headers})
 }finally{proc.kill();await delay(300)}
}

const temp = fs.mkdtempSync(path.join(os.tmpdir(),'dayline-'))
console.log('Synthetic test files:',temp)
const dir=path.join(temp,'ui')
run(dir,async({req,token})=>{
 const b=await open()
 try{
 const page=await b.newPage({viewport:{width:1360,height:900}})
 page.on('pageerror',e=>console.log('Browser error',e.message))
 const click=s=>page.locator('#'+s).click({timeout:3000})
 const fill=(s,v)=>page.locator('#'+s).fill(v)
 const when=(h,m=0)=>{let d=new Date();d.setDate(d.getDate()+1);d.setHours(h,m,0,0);return d.toISOString()}
 for (const [title,h,m,c] of [['아침 산책',8,0,1],['포트폴리오 디자인 리뷰',11,0,1],['팀 프로젝트 회의',15,30,1],['저녁 식사',20,0,0]]){
 const r=await req('schedules',{title,start_at:when(h,m)})
 if(c)await req('schedules/'+r.id+'/status',{status:'completed'},'PATCH')
 }
 await page.goto(base+'/static/agenda.html#local='+token)
 page.setDefaultTimeout(4500)
 await page.waitForSelector('#week button')
 const d=new Date();d.setDate(d.getDate()+1)
 if(d.getDay()===1)await click('next')
 await page.locator('#week button').nth((d.getDay()+6)%7).click()
 const today=new Date(); const key=new Date(today-today.getTimezoneOffset()*60000).toISOString().slice(0,10)
 await click('add')
 await fill('title','면접 발표 연습')
 const tomorrow=await page.inputValue('#date')
 await fill('date', key)
 await fill('time','00:00')
 await page.selectOption('#remind','10')
 await click('save')
 await page.waitForSelector('#error:not(:empty)')
 await fill('date',tomorrow)
 await fill('time','21:30')
 assert.equal(await page.innerText('#error'),'')
 await page.screenshot({path:temp+'/create25.png'})
 await click('save')
 await page.getByText('면접 발표 연습',{exact:true}).first().waitFor()
 await page.reload()
 await page.waitForSelector('#week button')
 if(d.getDay()===1)await click('next')
 await page.locator('#week button').nth((d.getDay()+6)%7).click()
 await page.waitForSelector('.item')
 assert.equal(await page.locator('.item').count(),5)
 await click('filter')
 assert.equal(await page.locator('.item').count(),2)
 await page.locator('.item button').first().click()
 await page.waitForFunction(()=>document.querySelectorAll('.item').length===1)
 await click('filter')
 await page.locator('.item button').nth(3).click()
 await page.waitForFunction(()=>document.querySelectorAll('.complete').length===3)
 await click('next')
 assert.equal(await page.locator('.item').count(),0)
 await click('prev')
 await click('add');await fill('title','면접 발표 연습');await fill('time','21:30');await click('save')
 assert.match(await page.innerText('#error'),/같은/)
 await click('close')
 await page.screenshot({path:temp+'/desktop25.png',fullPage:true})
 await page.setViewportSize({width:390,height:844})
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=390))
 await page.screenshot({path:temp+'/mobile25.png',fullPage:true})
 await click('bells');await click('done')
 console.log('UI PASS',dir)
 }finally{await b.close()}
}).then(()=>run(dir,async({req})=>{const rows=await req();assert.equal(rows.length,5);assert.equal(rows.filter(x=>x.status==='completed').length,3);console.log('restart OK')})).then(()=>run(path.join(temp,'bench'),async({req,token})=>{
 const due=Date.now()+20000
 const r=await req('schedules',{title:'알림 시간 점검',start_at:new Date(due+600000).toISOString(),reminder_minutes:10})
 const b=await open()
 try{
 const page=await b.newPage()
 await page.goto(base+'/static/agenda.html#local='+token)
 await page.waitForSelector('.item')
 const check=async()=>{
 for(let i=0;i<85;i++){const n=await req('notifications');if(n.length){console.log('db delay ms',Date.now()-due,n.length);return}await delay(1000)}
 throw Error('no notification')}
 const ui=page.waitForSelector('#unread:not(:empty)',{timeout:110000}).then(()=>console.log('UI delay ms',Date.now()-due))
 const watch=check()
 const dist=a=>{a.sort((a,b)=>a-b);return [.5,.95].map(p=>a[Math.ceil(p*a.length)-1].toFixed(2))}
 for(let size of [10,100,500]){
 const start=(await req()).length
 const t=[]
 for(let i=start;i<size;i++){
 let time=performance.now()
 const row=await req('schedules',{title:'기능 시험 '+i,start_at:new Date(due+86400000+i*60000).toISOString()})
 t.push(performance.now()-time)
 assert.equal(row.title,'기능 시험 '+i)
 }
 const a=[]
 for(let i=0;i<100;i++){
 let time=performance.now()
 const rows=await req()
 a.push(performance.now()-time)
 assert.equal(rows.length,size)
 }
 console.log(size,dist(a),dist(t))
 }
 await Promise.all([watch,ui])
 await page.click('#bells')
 await page.getByText('읽음 표시').click()
 await page.waitForFunction(()=>!document.querySelector('#unread').textContent)
 assert((await req('notifications'))[0].is_read)
 console.log('read OK')
 }finally{await b.close()}
}))
