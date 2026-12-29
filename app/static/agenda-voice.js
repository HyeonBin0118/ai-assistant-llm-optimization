'use strict'
// Explicit push-to-talk only. Transcription never submits the form.
async function setupVoice(){
  const mic=$('mic'), field=$('phrase'), feedback=$('voiceStatus')
  if(!local)return
  $('labLink').hidden=false
  mic.hidden=false
  let recording=null, stream=null, timeout, busy=false, cancelled=false
  const label=s=>{mic.textContent=s}
  const release=()=>{
    clearTimeout(timeout)
    stream?.getTracks().forEach(t=>t.stop())
    stream=null
    mic.classList.remove('recording')
  }
  function reset(){
    release()
    recording=null
    busy=false
    field.readOnly=false
    mic.disabled=false
    label('음성')
    mic.setAttribute('aria-pressed','false')
  }
  function stop(discard){
    if(!recording || recording.state!=='recording')return
    cancelled=discard
    recording.stop()
    release()
    mic.disabled=true
  }
  mic.onclick=async()=>{
    if(recording?.state==='recording'){stop(false);return}
    if(busy)return
    if(!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder){
      feedback.textContent='이 브라우저에서는 녹음을 사용할 수 없어요.'
      return
    }
    if(field.value.trim() && !confirm('입력 중인 문장을 음성 인식 결과로 바꿀까요?'))return
    busy=true
    mic.disabled=true
    cancelled=false
    $('hint').textContent=''
    feedback.textContent='로컬 음성 입력을 준비하고 있어요.'
    try{
      if(!(await api('speech/prepare','POST')).available)throw Error('로컬 Whisper 모델이 없어요. README의 설정을 확인해 주세요.')
      stream=await navigator.mediaDevices.getUserMedia({audio:true,video:false})
      if(document.hidden || cancelled){reset();feedback.textContent='녹음을 취소했어요.';return}
      const chunks=[]
      recording=new MediaRecorder(stream,{audioBitsPerSecond:64000})
      recording.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
      recording.onerror=()=>{cancelled=true;release()}
      recording.onstop=async()=>{
        release()
        try{
          if(cancelled){feedback.textContent='녹음을 취소했어요.';return}
          label('변환 중')
          feedback.textContent='이 PC에서 Whisper로 글을 만들고 있어요.'
          const type=recording.mimeType || chunks[0]?.type || 'audio/webm'
          const res=await fetch('/speech',{method:'POST',headers:{Authorization:'Bearer '+token},
            body:new Blob(chunks,{type}),signal:AbortSignal.timeout(55000)})
          const data=await res.json()
          if(!res.ok)throw Error(data.detail || '음성을 변환하지 못했어요.')
          if(cancelled){feedback.textContent='변환 결과를 버렸어요.';return}
          field.value=data.text
          feedback.textContent=(data.device || '로컬')+' · 인식한 문장을 확인해 주세요. 아직 저장되지 않았어요.'
          field.focus()
        }catch(e){feedback.textContent=e.message}
        finally{reset()}
      }
      field.readOnly=true
      recording.start()
      mic.disabled=false
      mic.classList.add('recording')
      mic.setAttribute('aria-pressed','true')
      label('정지')
      feedback.textContent='듣고 있어요 · 최대 15초 · Esc로 취소'
      timeout=setTimeout(()=>stop(false),15000)
    }catch(e){
      feedback.textContent=e.name==='NotAllowedError'?'마이크 권한이 꺼져 있어요. 글로도 입력할 수 있어요.':e.message
      reset()
    }
  }
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape' && busy){cancelled=true;stop(true)}
    if(e.altKey && e.code==='KeyM' && !e.repeat && !document.querySelector('dialog[open]')){
      e.preventDefault()
      mic.click()
    }
  })
  document.addEventListener('visibilitychange',()=>{if(document.hidden && busy){cancelled=true;stop(true)}})
  window.addEventListener('pagehide',()=>{cancelled=true;stop(true);release()})
}
setupVoice()
