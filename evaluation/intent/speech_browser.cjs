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
assert(process.env.DAYLINE_TEST_WAV,'Set DAYLINE_TEST_WAV to a Korean test WAV')
run(path.join(temp,'speech'),async({req,token,headers})=>{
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
 await page.waitForSelector('#week button')
 for(let i=0;i<4;i++){
 await page.fill('#phrase','')
 await page.keyboard.press('Alt+m');await delay(1000)
 await page.waitForSelector('#mic.recording')
 await delay(2700)
 const t=Date.now()
 await page.click('#mic')
 await page.waitForFunction(()=>document.querySelector('#mic').textContent==='음성',null,{timeout:60000})
 console.log('speech ms',Date.now()-t,await page.inputValue('#phrase'),await page.innerText('#voiceStatus'))
 assert((await page.inputValue('#phrase')).includes('면접'))
 assert.equal((await req()).length,0)
 }
 await page.press('#phrase','Enter')
 await page.waitForSelector('#editor[open]')
 assert.equal(await page.inputValue('#time'),'15:00')
 assert.equal((await req()).length,0)
 await page.click('#save')
 await page.waitForSelector('.item')
 assert.equal((await req()).length,1)
 await page.keyboard.press('Alt+m')
 await page.waitForSelector('#mic.recording')
 await page.keyboard.press('Escape')
 await page.waitForFunction(()=>document.querySelector('#voiceStatus').textContent.includes('취소'))
 assert.equal((await req()).length,1)
 assert.equal((await fetch(base+'/speech',{method:'POST',headers,body:'{}'})).status,415)
 assert.equal((await fetch(base+'/speech',{method:'POST',headers:{...headers,'content-type':'audio/wav'},body:Buffer.alloc(1500100)})).status,413)
 assert.equal((await fetch(base+'/speech',{headers:{Authorization:'Bearer invalid'}})).status,401)
 console.log('speech PASS')
 }finally{await b.close()}
})
