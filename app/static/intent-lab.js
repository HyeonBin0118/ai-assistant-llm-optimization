'use strict'
const $=id=>document.getElementById(id)
const tokenKey='intent-lab-token',storeKey='dayline-36-labels'
const params=new URLSearchParams(location.hash.slice(1))
if(params.has('local')){
  sessionStorage.setItem(tokenKey,params.get('local'))
  history.replaceState(null,'',location.pathname)
}
const key=sessionStorage.getItem(tokenKey)
const names=['V34 규칙','V35 기초','V35 튜닝','V36 검사 후']
const labels={save:'등록',ask:'재확인',query:'조회',cancel:'취소'}
let intent='',seq=0,pendingTimer
let rows=[],clips=[],active=null,source=null,truth='',result=null,player='',dirty=false
function text(tag,s,cls=''){
  const e=document.createElement(tag);e.textContent=s;e.className=cls;return e
}
function message(s,error=false){$('msg').textContent=s;$('msg').className=error?'error':''}
function persist(){
  try{localStorage.setItem(storeKey,JSON.stringify(rows))}
  catch{message('브라우저에 저장하지 못했어요. JSON을 내려받으세요.',true)}
}
function tableRow(id,values){
  const tr=document.createElement('tr')
  for(const x of values)tr.append(typeof x==='string'?text('td',x):x)
  $(id).append(tr)
}
function classify(s,at){
  if(!s)return null
  const a=voicePlan(s,null,new Date(at))
  return [a.action==='cancel'?'ask':a.action,predict(s,models[0]),predict(s,models[1])]
}
function lengthOK(s){return Array.from(s.replace(/[\s.,!，。]+/g,'').replace(/\d+/g,'0')).length<=54}
function compare(){
  const id=++seq
  clearTimeout(pendingTimer)
  $('commit').disabled=true
  result=null
  for(const b of $('intent').children)b.setAttribute('aria-pressed',b.dataset.label===intent)
  for(const b of $('truth').children)b.setAttribute('aria-pressed',b.dataset.label===truth)
  const raw=source?.raw||'',fixed=$('edit').value.trim(),at=source?.at||new Date().toISOString()
  const valid=lengthOK(raw)&&lengthOK(fixed)
  const before=lengthOK(raw)?classify(raw,at):null,after=lengthOK(fixed)?classify(fixed,at):null
  $('limit').textContent=valid?'말하지 않은 시간이나 의도를 추가하면 비교가 달라져요.':'모델 길이 한도를 넘었어요. 54자 이하로 다시 시도하세요.'
  $('limit').className=valid?'':'error'
  $('changed').textContent=source?(raw===fixed?'원문 그대로':!raw?'전사 누락':'전사 수정'):(fixed?'텍스트만':'입력 대기')
  function draw(decisions={}){
  $('compare').replaceChildren()
  function cell(x){
    const good=x===truth
    return text('td',x?(truth?(good?'✓ ':'✕ '):'')+labels[x]:'—',truth&&x?(good?'ok':'wrong'):'')
  }
  names.forEach((name,i)=>tableRow('compare',[name,cell(before?.[i]),cell(after?.[i])]))
  $('note').textContent=truth&&after?names.map((name,i)=>{
    const ok=after[i]===truth
    return name+' '+(before&&before[i]!==after[i]?(ok?'수정 후 정답':before[i]===truth?'수정 후 오답':'둘 다 오답'):ok?'정답':'오답')
  }).join('  ·  '):'정답을 고르면 맞고 틀린 부분이 표시돼요.'
  for(const b of $('truth').children)b.setAttribute('aria-pressed',b.dataset.label===truth)
  result={intent,decisions,raw:source?raw:null,corrected:fixed,truth,before,after,at,source:source?'voice':'typed',device:source?.device||null}
  $('commit').disabled=!!active||!intent||!truth||!after||!valid||!decisions.after
  }
  draw()
  $('reason').textContent=''
  if(!after||!valid||active)return
  if(!key){$('reason').textContent='Start-V36.cmd에서 열린 탭을 사용하세요.';return}
  $('reason').textContent='등록 조건 검사 중…'
  pendingTimer=setTimeout(async()=>{
    try{
      const pairs=before?[[raw,before],[fixed,after]]:[[fixed,after]]
      const res=await fetch('/decision',{method:'POST',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},
        body:JSON.stringify(pairs.map(([text,p])=>({text,prediction:p[2]}))),signal:AbortSignal.timeout(5000)})
      if(!res.ok)throw Error('validation')
      const values=await res.json()
      if(id!==seq)return
      if(before)before.push(values[0].action)
      const final=values.at(-1)
      after.push(final.action)
      $('reason').textContent='V35 '+labels[after[2]]+' → V36 '+labels[final.action]+'　·　'+final.message+
        (before && values[0].code!==final.code?'\n원문 판정 근거　'+values[0].message:'')
      draw({before:before?values[0]:null,after:final})
    }catch(e){if(id===seq)$('reason').textContent='검사 서버에 연결할 수 없어요. Start-V36.cmd 실행 창을 확인해 주세요.'}
  },120)
}
function stats(){
  const voice=rows.filter(x=>x.source==='voice'),neg=voice.filter(x=>x.truth!=='save')
  $('count').textContent=rows.length+'건'
  $('summary').textContent='녹음 '+voice.length+'건 · 전사 수정 '+voice.filter(x=>x.raw!==x.corrected).length+'건 · 직접 입력 '+(rows.length-voice.length)+'건'
  $('totals').replaceChildren()
  const summary=names.map((name,i)=>{
    const rawCorrect=voice.filter(x=>x.before?.[i]===x.truth).length
    const correct=voice.filter(x=>x.after[i]===x.truth).length
    const falseSave=neg.filter(x=>x.after[i]==='save').length
    const ratio=(n,d)=>d?n+' / '+d:'—'
    tableRow('totals',[name,ratio(rawCorrect,voice.length),ratio(correct,voice.length),ratio(falseSave,neg.length)])
    return {name,rawCorrect,voiceTotal:voice.length,correct,total:voice.length,typedCorrect:rows.filter(x=>x.source==='typed'&&x.after[i]===x.truth).length,typedTotal:rows.length-voice.length,falseSave,nonSaveTotal:neg.length,
      fixedAfterEdit:voice.filter(x=>x.before?.[i]!==x.truth&&x.after[i]===x.truth).length,
      lostAfterEdit:voice.filter(x=>x.before?.[i]===x.truth&&x.after[i]!==x.truth).length}
  })
  $('download').disabled=$('clear').disabled=!rows.length
  $('archive').hidden=!clips.length
  $('history').replaceChildren()
  for(const x of [...rows].reverse()){
    const row=text('div','','entry'),content=text('div',x.corrected+'　·　'+labels[x.truth])
    if(x.source==='voice'&&x.raw!==x.corrected)content.append(text('small','원문　'+(x.raw||'전사 없음')))
    content.append(text('small',names.map((n,i)=>n+' '+labels[x.after[i]]).join('　')))
    const del=text('button','삭제')
    del.onclick=()=>{
      if(!confirm('이 평가와 임시 보관한 원음을 지울까요?'))return
      rows=rows.filter(y=>x.id!==y.id);clips=clips.filter(c=>c.row.id!==x.id)
      persist();stats()
    }
    row.append(content,del);$('history').append(row)
  }
  return summary
}
function saveAs(blob,name){
  const link=document.createElement('a')
  link.href=URL.createObjectURL(blob);link.download=name;link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),30000)
}
$('download').onclick=()=>saveAs(new Blob([JSON.stringify({version:'36',summary:stats(),rows},null,2)],{type:'application/json'}),'Dayline-V36-results.json')
$('archive').onclick=async()=>saveAs(await audioArchive(clips),'Dayline-V36-audio.zip')
function clearInput(){
  $('audio').pause();$('audio').removeAttribute('src')
  if(player)URL.revokeObjectURL(player)
  player='';source=null;truth='';intent='';dirty=false
  $('play').disabled=$('restore').disabled=true
  $('edit').value='';$('raw').textContent='녹음을 마치면 여기에 원문이 표시돼요.'
  compare()
}
function discard(){return !dirty||confirm('아직 기록하지 않은 문장을 지울까요?')}
$('clear').onclick=()=>{if(confirm('모든 평가 기록과 임시 보관한 원음을 지울까요?')){rows=[];clips=[];persist();stats()}}
$('reset').onclick=()=>{if(discard()){clearInput();message('새 문장을 녹음하거나 입력하세요.')}} 
$('commit').onclick=()=>{
  if($('commit').disabled)return
  const row={...result,id:crypto.randomUUID()}
  if(source?.retain){
    const ext=source.blob.type.includes('mp4')?'m4a':source.blob.type.includes('ogg')?'ogg':'webm'
    row.audioFile='voice-'+row.id+'.'+ext
    clips.push({name:row.audioFile,row,blob:source.blob})
  }
  rows.push(row);stats();clearInput()
  message(row.audioFile?'기록했어요. 원음 ZIP도 저장해 주세요.':'기록했어요. 다음 문장을 말해 보세요.');persist()
}
$('edit').oninput=()=>{dirty=!!source||!!$('edit').value;compare()}
$('restore').onclick=()=>{$('edit').value=source.raw;compare()}
$('play').onclick=()=>{$('audio').currentTime=0;$('audio').play().catch(()=>message('재생할 수 없어요.',true))}
for(const b of $('intent').children)b.onclick=()=>{intent=b.dataset.label;compare()}
for(const b of $('truth').children)b.onclick=()=>{truth=b.dataset.label;compare()}
function controls(){
  const busy=!!active,live=active?.rec?.state==='recording'
  $('record').disabled=busy&&!live
  $('record').textContent=live?'■ 녹음 정지':busy?'처리 중':'● 녹음 시작'
  $('record').classList.toggle('live',live)
  $('abort').hidden=!busy
  for(const b of [$('edit'),$('reset'),$('keep'),...$('truth').children,...$('intent').children])b.disabled=busy
  $('play').disabled=$('restore').disabled=busy||!source
  compare()
}
function release(a){
  clearTimeout(a.timer)
  a.stream?.getTracks().forEach(t=>t.stop())
}
function stop(cancel=false){
  const a=active;if(!a)return
  if(cancel){active=null;a.abort.abort();message('취소했어요.')}
  if(a.rec?.state==='recording'){a.stopped=true;a.rec.stop()}
  release(a);controls()
}
async function post(a,suffix,body){
  const res=await fetch('/speech'+suffix,{method:'POST',headers:{Authorization:'Bearer '+key},body,
    signal:AbortSignal.any([a.abort.signal,AbortSignal.timeout(56000)])})
  if(res.headers.get('X-Dayline-Empty')==='1')return {text:''}
  if(res.status===401)throw Error('실행 창에서 새로 열린 탭을 사용해 주세요.')
  const d=await res.json()
  if(!res.ok)throw Error(d.detail||'전사에 실패했어요.')
  return d
}
async function transcribe(a){
  release(a);if(active!==a)return
  try{
    if(!a.stopped)throw Error('녹음이 중단됐어요.')
    message('이 PC에서 Whisper가 듣고 있어요.')
    const blob=new Blob(a.chunks,{type:a.rec.mimeType||a.chunks[0]?.type||'audio/webm'})
    const d=await post(a,'',blob)
    if(active!==a)return
    clearInput()
    source={blob,raw:d.text,at:a.at,device:d.device,retain:a.retain}
    dirty=true;player=URL.createObjectURL(blob);$('audio').src=player
    $('raw').textContent=d.text||'전사 없음 · 직접 적어 주세요.'
    $('edit').value=d.text
    message((d.device||'로컬')+' · 전사를 확인하고 정답을 골라 주세요.')
  }catch(e){if(active===a)message(e.message,true)}
  finally{if(active===a){active=null;controls()}}
}
$('record').onclick=async()=>{
  if(active){if(active.rec?.state==='recording')stop();return}
  if(!key||location.protocol==='file:'){message('Start-V36.cmd로 실행한 탭을 사용해 주세요.',true);return}
  if(!discard())return
  $('audio').pause()
  const a=active={chunks:[],abort:new AbortController(),retain:$('keep').checked}
  controls();message('Whisper와 마이크 준비 중…')
  try{
    if(!(await post(a,'/prepare')).available)throw Error('기존 Whisper 모델 경로를 확인하세요.')
    if(active!==a)return
    a.stream=await navigator.mediaDevices.getUserMedia({audio:true,video:false})
    if(active!==a){release(a);return}
    a.rec=new MediaRecorder(a.stream,{audioBitsPerSecond:64000})
    a.rec.ondataavailable=e=>{if(e.data.size)a.chunks.push(e.data)}
    a.rec.onstop=()=>transcribe(a)
    a.rec.onerror=()=>{if(active===a){stop(true);message('녹음이 중단됐어요.',true)}}
    a.at=new Date().toISOString();a.rec.start()
    a.timer=setTimeout(()=>{if(active===a)stop()},15000)
    controls();message('녹음 중 · 최대 15초 · Esc 취소')
  }catch(e){
    release(a)
    if(active===a){active=null;controls();message(e.name==='NotAllowedError'?'마이크 권한을 허용해 주세요.':e.message,true)}
  }
}
document.addEventListener('keydown',e=>{
  if(e.key==='Escape')stop(true)
  if(e.altKey&&e.code==='KeyM'&&!e.repeat){e.preventDefault();$('record').click()}
})
document.addEventListener('visibilitychange',()=>{if(document.hidden&&active?.rec?.state==='recording')stop(true)})
window.addEventListener('pagehide',()=>stop(true))
window.addEventListener('beforeunload',e=>{if(dirty||clips.length){e.preventDefault();e.returnValue=true}})
try{rows=JSON.parse(localStorage.getItem(storeKey)||'[]')}catch{message('이전 기록을 불러올 수 없어요.',true)}
controls();stats()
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
