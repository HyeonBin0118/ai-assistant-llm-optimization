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
 await page.waitForSelector('#month .cell')
 await page.click('#weekly')
 await page.waitForSelector('#week button')
 await page.waitForFunction(()=>!document.querySelector('#list').textContent.includes('불러오는'))
 const d=new Date();d.setDate(d.getDate()+1)
 if(d.getDay()===1){await click('next');await page.waitForSelector('.item')}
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
 await page.waitForSelector('#month .cell')
 await page.click('#weekly')
 await page.waitForSelector('#week button')
 await page.waitForFunction(()=>!document.querySelector('#list').textContent.includes('불러오는'))
 if(d.getDay()===1)await click('next')
 await page.locator('#week button').nth((d.getDay()+6)%7).click()
 await page.waitForSelector('.item')
 assert.equal(await page.locator('.item').count(),5)
 await click('filter')
 assert.equal(await page.locator('.item').count(),2)
 await page.locator('.item button:not(.edit)').first().click()
 await page.waitForFunction(()=>document.querySelectorAll('.item').length===1)
 await click('filter')
 await page.locator('.item button:not(.edit)').nth(3).click()
 await page.waitForFunction(()=>document.querySelectorAll('.complete').length===3)
 await click('next')
 await page.waitForSelector('.empty')
 assert.equal(await page.locator('.item').count(),0)
 await click('prev')
 await page.waitForSelector('.item')
 await click('add');await fill('title','면접 발표 연습');await fill('time','21:30');await click('save')
 assert.match(await page.innerText('#error'),/같은/)
 await click('close')
 const phrase=async text=>{
   await fill('phrase',text)
   await page.press('#phrase','Enter')
 }
 await phrase('오늘 일정 있어')
 await page.waitForSelector('#hint:not(:empty)')
 await phrase('내일 오후 3시 회의 있어?')
 await page.waitForSelector('#toast:not([hidden])')
 assert.equal((await req()).length,5)
 await phrase('내일 오후 3시 회의, 10분 전에 알려줘')
 await page.waitForSelector('#editor[open]')
 assert.equal(await page.inputValue('#title'),'회의')
 assert.equal(await page.inputValue('#time'),'15:00')
 assert.equal(await page.inputValue('#remind'),'10')
 assert.equal((await req()).length,5)
 await page.screenshot({path:temp+'/preview27.png'})
 await click('save')
 const edit=title=>page.getByRole('button',{name:title+' 수정',exact:true}).click()
 await edit('회의')
 await fill('title','프로젝트 회의')
 await fill('time','16:20')
 await click('save')
 await edit('프로젝트 회의')
 assert.equal(await page.inputValue('#time'),'16:20')
 await click('remove');await click('remove')
 await page.waitForFunction(()=>document.querySelectorAll('.item').length===5)
 await click('trash')
 await page.getByText('복원',{exact:true}).click()
 await edit('프로젝트 회의')
 await click('remove');await click('remove')
 await page.waitForFunction(()=>document.querySelectorAll('.item').length===5)
 await fill('phrase','내일 오후 3시 회의, 10분 전에 알려줘')
 await page.locator('#phrase').blur()
 await page.waitForSelector('#toast',{state:'hidden',timeout:6000})
 await page.screenshot({path:temp+'/desktop27.png',fullPage:true})
 await page.setViewportSize({width:390,height:844})
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=390))
 await page.screenshot({path:temp+'/mobile27.png',fullPage:true})
 await click('bells');await click('done')
 console.log('UI PASS',dir)
 }finally{await b.close()}
}).then(()=>run(dir,async({req})=>{const rows=await req();assert.equal(rows.length,6);assert.equal(rows.filter(x=>x.status==="cancelled").length,1);assert.equal(rows.filter(x=>x.status==='completed').length,3);console.log('restart OK')})).then(()=>run(path.join(temp,'db'),async({req,headers})=>{
 const monday=new Date()
 monday.setHours(0,0,0,0)
 monday.setDate(monday.getDate()-(monday.getDay()+6)%7)
 const next=new Date(monday);next.setDate(next.getDate()+7)
 const url='schedules/board?'+new URLSearchParams({start:monday.toISOString(),end:next.toISOString()})
 const payload=i=>({title:'일정 '+i,start_at:new Date(monday.getTime()+i*3600000).toISOString()})
 const post=body=>fetch(base+'/schedules',{method:'POST',headers,body:JSON.stringify(body)})
 const res=await Promise.all(Array.from({length:8},()=>post(payload(0))))
 assert.equal(res.filter(r=>r.status===201).length,1)
 assert.equal(res.filter(r=>r.status===409).length,7)
 assert.equal((await fetch(base+'/schedules/board',{headers:{Authorization:'Bearer invalid'}})).status,401)
 assert.equal((await fetch(base+'/schedules/0',{headers,method:'PUT',body:JSON.stringify(payload(1))})).status,404)
 console.log('auth, concurrent duplicate, id zero PASS')
 for(let i=1;i<10;i++)await req('schedules',payload(i))
 const dist=a=>{a.sort((a,b)=>a-b);return [.5,.95].map(p=>a[Math.ceil(p*a.length)-1].toFixed(2))}
 let total=10
 for(const count of [10,100,500,1000]){
 while(total<count){
   await req('schedules',payload(total+158)); total++
 }
 let t=[[],[]], bytes=[]
 for(let i=-6;i<100;i++)for(const k of (i%2?[0,1]:[1,0])){
 const start=performance.now()
 const data=await req(k?url:'schedules')
 if(i>=0)t[k].push(performance.now()-start)
 if(k){
 assert.equal(data.items.length,10)
 assert.equal(data.items[0].title,'일정 0')
 if(count>10)assert(data.upcoming)
 }else assert.equal(data.length,count)
 if(i===0)bytes[k]=Buffer.byteLength(JSON.stringify(data))
 }
 console.log(count,t.map(dist),bytes)
 }
 const n=await req('schedules/1/status',{status:'cancelled'},'PATCH')
 assert.equal((await req('schedules/trash')).length,1)
 await req('schedules',payload(0))
 assert.equal((await fetch(base+'/schedules/1/status',{headers,method:'PATCH',body:JSON.stringify({status:'pending'})})).status,409)
 console.log('restore conflict PASS')
})).then(()=>process.env.DAYLINE_TEST_WAV?run(path.join(temp,'speech'),async({req,token,headers})=>{
 const b=await open()
 try{
 const page=await b.newPage({viewport:{width:1240,height:840}})
 page.on('pageerror',e=>console.log(e.message))
 page.setDefaultTimeout(11000)
 await page.addInitScript(encoded=>{
   const audio=new AudioContext()
   Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
     await audio.resume()
     const dest=audio.createMediaStreamDestination()
     const source=audio.createBufferSource()
     source.buffer=await audio.decodeAudioData(Uint8Array.from(atob(encoded),c=>c.charCodeAt(0)).buffer)
     source.connect(dest)
     source.start(audio.currentTime+0.2)
     return dest.stream
   }})
 },fs.readFileSync(process.env.DAYLINE_TEST_WAV,'base64'))
 await page.goto(base+'/static/agenda.html#local='+token)
 await page.waitForSelector('#month .cell')
 await page.keyboard.press('Alt+m')
 await page.waitForSelector('#voice[data-mode=listening]')
 await page.waitForFunction(()=>Number(document.querySelector('#voice').style.getPropertyValue('--power'))>.12)
 await page.waitForSelector('#receipt:not([hidden]), #voice[data-mode=ask]',{timeout:60000})
 console.log(await page.innerText('#receipt'),await page.innerText('#question'))
 assert.equal((await req()).length,1)
 await page.click('#revert')
 await page.waitForSelector('#receipt',{state:'hidden'})
 assert.equal((await req('schedules/trash')).length,1)
 let transcript=''
 await page.route('**/speech',r=>r.fulfill({status:transcript?200:422,json:{text:transcript}}))
 async function say(text){
   transcript=text
   await page.keyboard.press('Alt+m')
   await page.waitForSelector('#voice[data-mode=listening]')
   await delay(350);await page.click('#speak')
   await page.waitForFunction(()=>!document.querySelector('#voice').open || document.querySelector('#voice').dataset.mode==='ask')
 }
 await say('내일 세 시 회의')
 assert.match(await page.innerText('#question'),/오전/)
 await say('오후')
 await page.waitForSelector('#receipt:not([hidden])')
 assert.equal((await req()).filter(x=>x.status==='pending').length,1)
 await say('오늘 일정 있어')
 await page.getByRole('button',{name:'조회',exact:true}).click()
 await page.waitForSelector('#voice',{state:'hidden'})
 await say('내일 일정 보여줘')
 await page.waitForSelector('.item')
 await say('')
 assert.equal(await page.isVisible('#voice[data-mode=ask]'),true)
 await page.click('#abortVoice')
 await page.setViewportSize({width:390,height:844})
 await page.click('#mic')
 await page.waitForSelector('#voice[data-mode=listening]')
 await page.keyboard.press('Escape')
 await page.waitForSelector('#voice',{state:'hidden'})
 assert.equal((await req()).length,2)
 assert.equal((await fetch(base+'/speech',{method:'POST',headers,body:'{}'})).status,415)
 assert.equal((await fetch(base+'/speech',{method:'POST',headers:{...headers,'content-type':'audio/wav'},body:Buffer.alloc(1500100)})).status,413)
 assert.equal((await fetch(base+'/speech',{headers:{Authorization:'Bearer invalid'}})).status,401)
 console.log('speech PASS')
 }finally{await b.close()}
}):null).then(()=>run(path.join(temp,'bench'),async({req,token})=>{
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
