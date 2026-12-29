'use strict'
function setupVoice(){
  if(!local)return
  const mic=$('mic'),box=$('voice'),primary=$('speak'),cancel=$('abortVoice')
  const status=$('voiceStatus'),receipt=$('receipt')
  mic.hidden=$('labLink').hidden=false
  let active=null,pending=null,saving=false,heard='',receiptTimer,utterance
  function silence(){
    if(utterance){window.speechSynthesis?.cancel();utterance=null}
  }
  function release(t){
    clearTimeout(t.limit);cancelAnimationFrame(t.frame)
    if(t.rec?.state==='recording')t.rec.stop()
    t.stream?.getTracks().forEach(track=>track.stop())
    if(t.audio && t.audio.state!=='closed')t.audio.close().catch(()=>{})
    box.style.setProperty('--power','0')
    mic.classList.remove('recording')
    mic.setAttribute('aria-pressed','false')
  }
  function finish(message){
    silence()
    const t=active
    active=null
    if(t){t.controller.abort();release(t)}
    pending=null;heard='';saving=false;cancel.disabled=false
    if(box.open)box.close()
    status.textContent=message
  }
  function view(mode,stage,title,detail,label,tip=''){
    box.dataset.mode=mode
    $('stage').textContent=stage
    $('question').textContent=title
    $('heard').textContent=detail
    $('options').replaceChildren()
    $('tip').textContent=tip
    primary.textContent=label||'처리 중'
    primary.disabled=!label
    if(!box.open)box.showModal()
  }
  function ask(plan){
    if(active)release(active)
    active=null;pending=plan;saving=false;cancel.disabled=false
    view('ask','다시 확인',plan.question,heard,'다시 말하기','Alt + M으로 답하기  ·  Esc로 취소')
    for(const option of plan.choices||[]){
      const b=node('button',option)
      b.onclick=()=>{silence();resolve(option)}
      $('options').append(b)
    }
    // Only a local Korean voice may read the prompt, never the transcript.
    const voice=window.speechSynthesis?.getVoices().find(v=>v.localService&&/^ko/i.test(v.lang))
    if(voice && plan.action==='ask' && !document.hidden){
      utterance=new SpeechSynthesisUtterance(plan.question)
      utterance.lang='ko-KR';utterance.voice=voice
      window.speechSynthesis.speak(utterance)
    }
  }
  function notify(row,result){
    clearTimeout(receiptTimer)
    receipt.hidden=false
    receipt.querySelector('span').textContent=dateLabel(result.date)+' '+hour(result.date)+' · '+row.title+' 저장됨'+(result.minutes?' · '+result.minutes+'분 전 알림':'')
    const undo=$('revert')
    undo.disabled=false
    undo.onclick=async()=>{
      undo.disabled=true
      try{
        await api('schedules/'+row.id+'/status','PATCH',{status:'cancelled'})
        if(undo.onclick===revertCurrent){receipt.hidden=true;toast('저장을 취소했어요. 휴지통에서 복원할 수 있어요.')}
        await refresh()
      }catch(e){toast(e.message);undo.disabled=false}
    }
    const revertCurrent=undo.onclick
    receiptTimer=setTimeout(()=>receipt.hidden=true,20000)
  }
  $('dismissVoice').onclick=()=>receipt.hidden=true
  async function resolve(text){
    const plan=voicePlan(text,pending)
    if(plan.action==='cancel'){finish('취소했어요.');return}
    if(plan.action==='ask'){ask(plan);return}
    hide=false;$('filter').textContent='완료 숨기기';$('filter').setAttribute('aria-pressed',false)
    if(plan.action==='query'){
      selected=plan.date
      finish(dateLabel(selected)+' 전체 일정 조회 · '+heard)
      await refresh()
    }else{
      saving=true;cancel.disabled=true
      view('thinking','일정 등록','저장하고 있어요',plan.title)
      try{
        const row=await api('schedules','POST',{title:plan.title,start_at:plan.date.toISOString(),reminder_minutes:plan.minutes?Number(plan.minutes):null})
        selected=plan.date
        finish('')
        notify(row,plan)
        await refresh()
      }catch(e){
        if(['TypeError','TimeoutError'].includes(e.name)){
          finish('저장 여부를 확인할 수 없어요. 다시 말하기 전에 일정을 확인해 주세요.')
          await refresh()
        }else ask({question:e.message})
        return
      }
    }
    if(matchMedia('(max-width:940px)').matches)document.querySelector('.details').scrollIntoView({block:'start'})
  }
  async function transcribe(t){
    if(t!==active)return
    release(t)
    view('thinking','로컬 음성 인식','말씀을 확인하고 있어요','')
    try{
      const type=t.rec.mimeType||t.chunks[0]?.type||'audio/webm'
      const res=await fetch('/speech',{method:'POST',headers:{Authorization:'Bearer '+token},body:new Blob(t.chunks,{type}),
        signal:AbortSignal.any([t.controller.signal,AbortSignal.timeout(55000)])})
      const data=await res.json()
      if(t!==active||document.hidden)return
      if(!res.ok||!data.text?.trim()){
        if(res.status===422||res.ok)ask(pending||voicePlan(''))
        else ask({question:data.detail||'음성을 처리할 수 없어요.'})
        return
      }
      heard=pending && heard?heard+' · '+data.text:data.text
      await resolve(data.text)
    }catch(e){if(t===active)ask({question:'음성 연결이 끊겼어요. 다시 시도해 주세요.'})}
  }
  function stop(t){
    if(active!==t||t.rec?.state!=='recording')return
    primary.disabled=true
    t.ended=true
    release(t)
  }
  function animate(t){
    const samples=new Float32Array(t.analyser.fftSize)
    let peak=0,last=0,voiced=0,previous=performance.now(),floor=.005
    function tick(now){
      if(t!==active||t.rec.state!=='recording')return
      t.analyser.getFloatTimeDomainData(samples)
      let sum=0
      for(const v of samples)sum+=v*v
      const rms=Math.sqrt(sum/samples.length)
      peak=Math.max(peak*.85,Math.min(1,Math.sqrt(rms*8)))
      box.style.setProperty('--power',peak.toFixed(3))
      if(rms>Math.max(.012,floor*3)){
        last=now;voiced+=Math.min(now-previous,60)
      }else floor=.97*floor+.03*rms
      previous=now
      if(now-t.started>6500 && voiced===0){ask(pending||voicePlan(''));return}
      if(voiced>230 && now-last>1550){stop(t);return}
      t.frame=requestAnimationFrame(tick)
    }
    t.frame=requestAnimationFrame(tick)
  }
  async function start(){
    if(active||saving||document.hidden)return
    silence()
    const t=active={controller:new AbortController(),chunks:[]}
    status.textContent=$('hint').textContent=''
    view('ready','DAYLINE','마이크를 준비하고 있어요','잠시만 기다려 주세요.')
    try{
      if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder||!window.AudioContext)throw Error('이 브라우저에서는 녹음할 수 없어요.')
      t.audio=new AudioContext()
      await t.audio.resume()
      if(t!==active)return
      const model=await api('speech/prepare','POST')
      if(t!==active)return
      if(!model.available)throw Error('로컬 Whisper 모델 경로를 확인해 주세요.')
      t.stream=await navigator.mediaDevices.getUserMedia({audio:true,video:false})
      if(t!==active||document.hidden){t.stream.getTracks().forEach(track=>track.stop());return}
      t.analyser=t.audio.createAnalyser();t.analyser.fftSize=2048
      t.source=t.audio.createMediaStreamSource(t.stream)
      t.source.connect(t.analyser)
      t.rec=new MediaRecorder(t.stream,{audioBitsPerSecond:64000})
      t.rec.ondataavailable=e=>{if(e.data.size)t.chunks.push(e.data)}
      t.rec.onerror=()=>{if(t===active)ask({question:'녹음이 끊겼어요. 다시 말해 주세요.'})}
      t.rec.onstop=()=>{if(t===active && t.ended)transcribe(t);else if(t===active)ask(voicePlan(''))}
      t.rec.start()
      mic.classList.add('recording');mic.setAttribute('aria-pressed','true')
      view('listening','듣고 있어요',pending?.question||'무엇을 도와드릴까요?',pending?heard:'예시  “내일 오후 세 시에 팀 회의”','말하기 완료','말을 마치면 자동으로 처리해요  ·  최대 15초  ·  Esc 취소')
      t.started=performance.now()
      animate(t)
      t.limit=setTimeout(()=>{if(t===active)ask({question:'15초가 지났어요. 짧게 다시 말해 주세요.'})},15000)
    }catch(e){
      if(t===active)ask({question:e.name==='NotAllowedError'?'마이크 접근을 허용한 뒤 다시 시도해 주세요.':e.message})
    }
  }
  function toggle(){if(active)stop(active);else start()}
  mic.onclick=primary.onclick=toggle
  cancel.onclick=()=>{if(!saving)finish('음성 입력을 취소했어요.')}
  box.oncancel=e=>{e.preventDefault();cancel.click()}
  document.addEventListener('keydown',e=>{
    if(e.altKey&&e.code==='KeyM'&&!e.repeat&&!document.querySelector('dialog[open]:not(#voice)')){
      e.preventDefault();toggle()
    }
  })
  function leave(){if(box.open&&!saving)finish('음성 입력을 취소했어요.')}
  document.addEventListener('visibilitychange',()=>{if(document.hidden)leave()})
  window.addEventListener('pagehide',leave)
}
setupVoice()
