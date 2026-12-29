'use strict'
const $=id=>document.getElementById(id)
const fragment=new URLSearchParams(location.hash.slice(1))
if(fragment.has('local')){
  sessionStorage.setItem('dayline',fragment.get('local'))
  history.replaceState(null,'',location.pathname+location.search)
}
const key=sessionStorage.getItem('dayline')
$('back').hidden=location.search.includes('standalone')
const cache='dayline-lab-v32'
let rows=[], selected=0, clips=[], phase='idle', active=null
const pct=n=>n==null?'—':(100*n).toFixed(1)+'%'
const delayText=n=>n==null?'—':(n/1000).toFixed(2)+'초'
function message(text,bad=false){
  $('status').textContent=text
  $('status').className=bad?'error':''
}
function persist(){
  try{sessionStorage.setItem(cache,JSON.stringify(rows))}catch{message('임시 저장이 안 돼요. 결과 JSON을 저장해 주세요.',true)}
}
function success(i){return rows.some(r=>r.id===i+1&&r.status==='ok')}
function latest(i){return rows.filter(r=>r.id===i+1&&r.status==='ok').at(-1)}
function render(){
  const [kind,ref]=prompts[selected], s=summarize(rows), row=latest(selected)
  $('tag').textContent=kind
  $('sentence').textContent=ref
  $('number').textContent=String(selected+1).padStart(2,'0')+' / '+prompts.length
  $('fill').style.width=100*s.scored/s.total+'%'
  $('retries').textContent='첫 시도 성공 '+prompts.filter((_,i)=>rows.find(r=>r.id===i+1)?.status==='ok').length+'문장 · 실패 '+s.failedAttempts+'회'
  $('progress').textContent=s.scored+' / '+s.total+'문장 완료'
  $('exact').textContent='일치 A '+s.exact+' · B '+summarize(rows.map(r=>r.b||r)).exact
  $('cer').textContent=pct(s.cer)
  $('median').textContent=pct(summarize(rows.map(r=>r.b||r)).cer)
  $('heard').textContent=row?'A　'+(row.text||'인식 보류'):'녹음을 마치면 인식한 문장이 여기에 표시돼요.'
  $('device').textContent=row?row.device+' · A '+delayText(row.latencyMs)+' / B '+delayText(row.b.latencyMs):'로컬 Whisper'
  $('difference').textContent=row?'B　'+(row.b.text||'인식 보류')+'　 ·　오류율 A '+pct(row.cer)+' / B '+pct(row.b.cer):''
  $('difference').className=row?.edits||row?.b.edits?'bad':''
  $('cases').replaceChildren()
  prompts.forEach(([tag],i)=>{
    const btn=document.createElement('button')
    const stat=document.createElement('span')
    const first=rows.find(r=>r.id===i+1&&r.status==='ok')
    stat.textContent=first?pct(first.cer)+' / '+pct(first.b.cer):rows.some(r=>r.id===i+1)?'다시 읽기':'—'
    btn.textContent=String(i+1).padStart(2,'0')+'　'+tag
    btn.append(stat)
    btn.className=i===selected?'current':''
    btn.setAttribute('aria-pressed',i===selected)
    btn.onclick=()=>choose(i)
    $('cases').append(btn)
  })
  $('audio').hidden=!clips.length
  $('audio').textContent='원본 ZIP 저장 · '+clips.length+'개'
  $('next').textContent=s.scored===s.total?'결과 저장 ↓':selected===prompts.length-1?'남은 문장 →':'다음 문장 →'
  controls()
}
function controls(){
  const busy=phase!=='idle'
  for(const b of document.querySelectorAll('#cases button,#next,#clear,#keep,#audio'))b.disabled=busy
  $('report').disabled=busy||!rows.length
  $('record').disabled=!key||(busy&&phase!=='record')
  $('record').classList.toggle('live',phase==='record')
  $('verb').textContent=({idle:success(selected)?'다시 읽기':'녹음 시작',prepare:'준비 중',record:'녹음 정지',process:'인식 중'})[phase]
  if(busy)$('back').setAttribute('inert','')
  else $('back').removeAttribute('inert')
}
function choose(i){
  selected=i
  render()
  message(success(i)?'다시 읽어도 첫 성공 점수는 유지돼요.':'Alt + M으로도 시작하고 멈출 수 있어요.')
}
function save(blob,name){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(blob)
  a.download=name
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
$('report').onclick=()=>{
  const firstAttempts=prompts.map((_,i)=>rows.find(r=>r.id===i+1)).filter(Boolean)
  const data={version:32,firstAttempts:summarize(firstAttempts),summaryB:summarize(rows.map(r=>r.b||r)),metric:'normalized CER v1; first comparable pair per prompt',summary:summarize(rows),
    prompts:prompts.map(([category,reference],i)=>({id:i+1,category,reference})),attempts:rows}
  save(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}),'Dayline-V32-results.json')
  message('결과 JSON에는 문장과 측정값만 들어 있어요.')
}
$('audio').onclick=async()=>{
  if(!clips.length)return
  const file=await audioArchive(clips)
  save(file,'Dayline-V32-recordings.zip')
}
$('keep').onchange=()=>{
  if(!$('keep').checked&&clips.length){
    if(!confirm('임시 보관 중인 원본도 모두 지울까요?')){$('keep').checked=true;return}
    clips=[]
    render()
  }
}
$('clear').onclick=()=>{
  if(!confirm('이 탭의 평가 기록과 임시 녹음을 지울까요? 다운로드한 파일은 유지돼요.'))return
  rows=[];clips=[];$('keep').checked=false;persist();choose(0)
}
$('next').onclick=()=>{
  if(prompts.every((_,i)=>success(i))){$('report').click();return}
  if(selected===prompts.length-1)choose(prompts.findIndex((_,i)=>!success(i)))
  else choose(selected+1)
  $('sentence').scrollIntoView({block:'center'})
}
function release(a){
  clearInterval(a.clock)
  clearTimeout(a.timer)
  a.stream?.getTracks().forEach(t=>t.stop())
}
function finish(a){
  release(a)
  if(active===a){active=null;phase='idle';render()}
}
function stop(cancel=false){
  const a=active
  if(!a)return
  if(cancel){a.cancelled=true;a.abort.abort()}
  if(phase!=='record')return
  a.end=performance.now()
  phase='process';controls()
  if(a.recorder.state==='recording')a.recorder.stop()
  release(a)
  message(cancel?'녹음을 취소했어요.':'같은 녹음을 A와 B로 비교하고 있어요.')
}
async function post(path,body,a){
  const timer=setTimeout(()=>a.abort.abort(),56000)
  try{
    const res=await fetch('/speech'+path,{method:'POST',headers:{Authorization:'Bearer '+key},body,signal:a.abort.signal})
    if(res.status===401)throw Error('세션이 만료됐어요. 실행 파일을 다시 열어 주세요.')
    const data=await res.json()
    if(res.headers.get('X-Dayline-Empty')==='1')return {text:''}
    if(!res.ok)throw Error(data.detail||'인식에 실패했어요.')
    return data
  }finally{clearTimeout(timer)}
}
async function recognize(a){
  release(a)
  try{
    if(a.cancelled)return
    if(!a.end)throw Error('녹음이 중단됐어요. 다시 시도해 주세요.')
    const blob=new Blob(a.chunks,{type:a.recorder.mimeType||a.chunks[0]?.type||'audio/webm'})
    const pair={}
    const order=selected%2?['b','a']:['a','b']
    for(const mode of order){
      const begin=performance.now()
      const data=await post(mode==='b'?'?alternate=true':'',blob,a)
      if(a.cancelled)return
      pair[mode]={id:selected+1,status:'ok',text:data.text,device:data.device||'unknown',
        latencyMs:Math.round(performance.now()-begin),...score(prompts[selected][1],data.text)}
    }
    if(!pair.a.text && !pair.b.text)throw Error('두 설정 모두 인식하지 못했어요. 다시 읽어 주세요.')
    const row={...pair.a,b:pair.b,order,attempt:rows.length+1,reference:prompts[selected][1],
      durationMs:Math.round(a.end-a.start)}
    rows.push(row)
    if(a.retain){
      const ext=blob.type.includes('mp4')?'m4a':blob.type.includes('ogg')?'ogg':'webm'
      clips.push({name:'clip-'+row.id+'-'+row.attempt+'.'+ext,row,blob})
    }
    persist()
    message(prompts.every((_,i)=>success(i))?'20문장 완료! 결과 JSON을 저장해 주세요.':'결과를 확인한 뒤 다음 문장을 눌러 주세요.')
  }catch(e){
    if(!a.cancelled){
      rows.push({id:selected+1,attempt:rows.length+1,status:'failed',reason:e.name==='AbortError'?'timeout':'transcription'})
      persist()
      message(e.name==='AbortError'?'처리 시간이 초과됐어요. 다시 시도해 주세요.':e.message,true)
    }
  }finally{
    if(a.cancelled)message('녹음을 취소했어요.')
    finish(a)
  }
}
$('record').onclick=async()=>{
  if(phase==='record'){stop();return}
  if(phase!=='idle')return
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){message('Chrome 또는 Edge를 사용해 주세요.',true);return}
  const a={chunks:[],abort:new AbortController(),retain:$('keep').checked}
  active=a
  phase='prepare';controls()
  message('마이크 권한을 확인하고 있어요.')
  try{
    if(!(await post('/prepare',undefined,a)).available)throw Error('로컬 Whisper가 없어요. README의 모델 경로를 확인해 주세요.')
    a.stream=await navigator.mediaDevices.getUserMedia({audio:true,video:false})
    if(a.cancelled||document.hidden){finish(a);message('녹음을 취소했어요.');return}
    a.recorder=new MediaRecorder(a.stream,{audioBitsPerSecond:64000})
    a.recorder.ondataavailable=e=>{if(e.data.size)a.chunks.push(e.data)}
    a.recorder.onerror=()=>{a.cancelled=true;release(a)}
    a.recorder.onstop=()=>recognize(a)
    a.recorder.start()
    a.start=performance.now()
    phase='record';controls()
    const tick=()=>message('녹음 중 · '+Math.ceil(Math.max(0,15000-performance.now()+a.start)/1000)+'초 남음 · Esc로 취소')
    tick()
    a.clock=setInterval(tick,250)
    a.timer=setTimeout(()=>stop(),15000)
  }catch(e){
    finish(a)
    message(a.cancelled?'취소했어요.':e.name==='NotAllowedError'?'마이크 권한을 허용한 뒤 다시 시도해 주세요.':e.message,true)
  }
}
document.addEventListener('keydown',e=>{
  if(e.key==='Escape')stop(true)
  if(e.altKey&&e.code==='KeyM'&&!e.repeat){e.preventDefault();$('record').click()}
})
document.addEventListener('visibilitychange',()=>{if(document.hidden&&phase==='record')stop(true)})
window.addEventListener('pagehide',()=>{stop(true);clips=[]})
window.addEventListener('beforeunload',e=>{if(clips.length||active){e.preventDefault();e.returnValue=''}})
try{rows=JSON.parse(sessionStorage.getItem(cache)||'[]')}catch{rows=[]}
$('keep').checked=false
choose(Math.max(0,prompts.findIndex((_,i)=>!success(i))))
if(!key)message('Dayline 실행 파일로 다시 열어 주세요.',true)
// ZIP STORE, no compression. Browser holds only explicitly retained clips.
async function audioArchive(clips){
  const enc=new TextEncoder(),parts=[],dir=[]
  let offset=0
  const word=(size,...fields)=>{
    const out=new Uint8Array(size),view=new DataView(out.buffer)
    let p=0
    for(const [n,v] of fields){
      if(n===4)view.setUint32(p,v,true)
      else view.setUint16(p,v,true)
      p+=n
    }
    return out
  }
  const manifest=clips.map(c=>({file:c.name,...c.row}))
  for(const clip of [...clips,{name:'manifest.json',blob:new Blob([JSON.stringify(manifest,null,2)])}]){
    const name=enc.encode(clip.name),bytes=new Uint8Array(await clip.blob.arrayBuffer())
    let crc=-1
    for(const byte of bytes){
      crc^=byte
      for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)
    }
    const meta=[[2,20],[2,0],[2,0],[2,0],[2,33],[4,~crc],[4,bytes.length],[4,bytes.length],[2,name.length],[2,0]]
    parts.push(word(30,[4,0x04034b50],...meta),name,bytes)
    dir.push(word(46,[4,0x02014b50],[2,20],...meta,[2,0],[2,0],[2,0],[4,0],[4,offset]),name)
    offset+=30+name.length+bytes.length
  }
  const n=dir.length/2
  const end=word(22,[4,0x06054b50],[2,0],[2,0],[2,n],[2,n],[4,dir.reduce((s,p)=>s+p.length,0)],[4,offset],[2,0])
  return new Blob([...parts,...dir,end],{type:'application/zip'})
}
