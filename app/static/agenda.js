'use strict'
const $ = id => document.getElementById(id)
const params = new URLSearchParams(location.hash.slice(1))
if (params.has('local')) {
  sessionStorage.setItem('dayline', params.get('local'))
  history.replaceState(null, '', location.pathname)
}
const local = sessionStorage.getItem('dayline')
const token = local || localStorage.getItem('access_token')
if (!token) location.replace('login.html')
$('chat').hidden = !!local
let selected = new Date(), rows = [], notes = [], hide = false, timer, serial=0
const pad = n => String(n).padStart(2,'0')
const dateKey = d => [d.getFullYear(), pad(d.getMonth()+1), pad(d.getDate())].join('-')
const dateLabel = d => (d.getMonth()+1)+'월 '+d.getDate()+'일'
const hour = d => pad(d.getHours())+':'+pad(d.getMinutes())
const weekdays = '일월화수목금토'
function shift(d,n) {
  const x = new Date(d)
  x.setDate(x.getDate()+n)
  return x
}
function node(tag, text, cls='') {
  const el = document.createElement(tag)
  el.className = cls
  el.textContent = text
  return el
}
function toast(text) {
  clearTimeout(timer)
  $('toast').textContent=text
  $('toast').hidden=false
  timer=setTimeout(()=>$('toast').hidden=true,4000)
}
async function api(path, method='GET', body) {
  const res = await fetch('/'+path,{method,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(10000)})
  if (res.status===401) {
    if (!local) location.replace('login.html')
    throw Error('연결이 만료됐어요. 실행 파일을 다시 열어 주세요.')
  }
  const data = await res.json()
  if (!res.ok) throw Error(typeof data.detail==='string'?data.detail:'입력값을 다시 확인해 주세요.')
  return data
}
let upcoming=null, editing=null, loadedKey=''
let monthly=true
function monthGrid(day){
  const first=new Date(day.getFullYear(),day.getMonth(),1)
  const start=shift(first,-((first.getDay()+6)%7))
  const size=7*Math.ceil(((first.getDay()+6)%7+new Date(day.getFullYear(),day.getMonth()+1,0).getDate())/7)
  return {start,size}
}
function boardRange(day){
  if(monthly){
    const {start,size}=monthGrid(day)
    return new URLSearchParams({start:start.toISOString(),end:shift(start,size).toISOString()}).toString()
  }
  const a=shift(day,-((day.getDay()+6)%7))
  a.setHours(0,0,0,0)
  return new URLSearchParams({start:a.toISOString(),end:shift(a,7).toISOString()}).toString()
}
function choose(d){
  selected=d
  if(loadedKey!==boardRange(d)){
    loadedKey=''
    rows=[]
    render()
    $('list').textContent='일정을 불러오는 중…'
    return refresh()
  }
  render()
}
function render(){
  const key=dateKey(selected), now=new Date()
  $('year').textContent=monthly?'월간 일정':selected.getFullYear()+'년 · 주간 일정'
  $('day').textContent=monthly?selected.getFullYear()+'년 '+(selected.getMonth()+1)+'월':dateLabel(selected)+' '+weekdays[selected.getDay()]+'요일'
  $('chosen').textContent=dateLabel(selected)+' '+weekdays[selected.getDay()]+'요일'+(key===dateKey(now)?' · 오늘':'')
  $('week').replaceChildren()
  $('month').replaceChildren()
  if(monthly){
    const {start,size}=monthGrid(selected)
    const grouped=new Map()
    for(const r of rows){
      const k=dateKey(r.start)
      if(!grouped.has(k))grouped.set(k,[])
      grouped.get(k).push(r)
    }
    for(const wd of '월화수목금토일')$('month').append(node('div',wd,'weekday'))
    for(let i=0;i<size;i++){
      const d=shift(start,i),k=dateKey(d),events=grouped.get(k)||[]
      const btn=node('button','','cell')
      btn.dataset.date=k
      btn.classList.toggle('outside',d.getMonth()!==selected.getMonth())
      btn.setAttribute('aria-pressed',k===key)
      btn.setAttribute('aria-label',dateLabel(d)+' '+weekdays[d.getDay()]+'요일 일정 '+events.length+'개')
      const num=node('b',d.getDate())
      if(k===dateKey(now))btn.setAttribute('aria-current','date')
      btn.append(num)
      for(const r of events.slice(0,2)){
        const chip=node('span',r.title,r.status==='completed'?'chip finished':'chip')
        chip.title=hour(r.start)+' '+r.title
        btn.append(chip)
      }
      if(events.length>2)btn.append(node('small','+'+(events.length-2)+'개'))
      btn.onclick=async()=>{
        await choose(d)
        if(matchMedia('(max-width:940px)').matches)document.querySelector('.details').scrollIntoView({block:'start'})
      }
      $('month').append(btn)
    }
  }else{
  const dates = new Set(rows.map(r=>dateKey(r.start)))
  for(let i=0;i<7;i++){
    const d=shift(selected,i-(selected.getDay()+6)%7), k=dateKey(d)
    const btn=node('button',weekdays[d.getDay()],(k===key?'selected ':'')+(dates.has(k)?'has':''))
    btn.append(node('b',d.getDate()))
    btn.setAttribute('aria-label', dateLabel(d)+' '+weekdays[d.getDay()]+'요일')
    btn.setAttribute('aria-pressed',k===key)
    btn.onclick=()=>choose(d)
    $('week').append(btn)
  }
  }
  const day=rows.filter(r=>dateKey(r.start)===key)
  const done=day.filter(r=>r.status==='completed').length
  const percent=day.length?Math.round(100*done/day.length):0
  $('ratio').textContent=percent+'%'
  $('progress').value=percent
  $('summary').textContent='완료 '+done+'개　·　남은 일정 '+(day.length-done)+'개'
  $('count').textContent=day.length
  $('list').replaceChildren()
  for(const r of day){
    const completed=r.status==='completed'
    if (completed && hide) continue
    const item=node('div','',completed?'item complete':'item')
    const info=node('div','')
    const alarm=r.notify_at && new Date(r.notify_at)
    const label=alarm?(dateKey(alarm)===key?'':dateLabel(alarm)+' ')+hour(alarm)+' 알림':'사전 알림 없음'
    info.append(node('b',r.title),node('div',completed?'완료':label))
    const check=node('button',completed?'✓':'')
    check.title=completed?'완료 취소':'완료하기'
    check.setAttribute('aria-label',r.title+' '+check.title)
    check.onclick=async()=>{
      check.disabled=true
      try{
        await api('schedules/'+r.id+'/status','PATCH',{status:completed?'pending':'completed'})
        await refresh()
      }catch(e){toast(e.message)}finally{check.disabled=false}
    }
    const edit=node('button','수정','edit')
    edit.setAttribute('aria-label',r.title+' 수정')
    edit.onclick=()=>openEditor(r)
    item.append(node('time',hour(r.start)),node('em',''),info,check,edit)
    $('list').append(item)
  }
  if(!$('list').children.length) $('list').append(node('div',day.length?'모든 일정을 완료했어요.':'이날은 아직 일정이 없어요.','empty'))

  $('soon').textContent=upcoming?upcoming.title:'예정된 일정이 없어요'
  $('when').textContent=upcoming?(dateKey(upcoming.start)===dateKey(now)?'오늘':dateLabel(upcoming.start))+' · '+hour(upcoming.start):'새 일정을 추가해 보세요.'
  renderNotes()
}
function renderNotes(){
  $('unread').textContent=notes.filter(n=>!n.is_read).length||''
  $('recent').textContent=notes[0]?.message||'아직 도착한 알림이 없어요.'
  $('messages').replaceChildren()
  if(!notes.length) $('messages').textContent='아직 도착한 알림이 없어요.'
  for(const n of notes){
    const m=node('div',n.message,'msg')
    if(!n.is_read){
      const btn=node('button','읽음 표시')
      btn.onclick=async()=>{try{await api('notifications/'+n.id+'/read','PATCH');await refresh()}catch(e){toast(e.message)}}
      m.append(btn)
    }
    $('messages').append(m)
  }
}
async function refresh(){
  const seq=++serial
  try{
    const range=boardRange(selected)
    const [board,messages]=await Promise.all([api('schedules/board?'+range),api('notifications')])
    if(seq!==serial)return
    if(range!==boardRange(selected))return
    loadedKey=range
    upcoming=board.upcoming && {...board.upcoming,start:new Date(board.upcoming.start_at)}
    rows=board.items.map(r=>({...r,start:new Date(r.start_at)}))
    notes=messages
    $('state').textContent=local?'로컬 연결됨':'서버 연결됨'
    $('state').className=''
    render()
  }catch(e){
    if(seq!==serial)return
    if(loadedKey!==boardRange(selected))$('list').textContent='일정을 불러오지 못했어요.'
    $('state').textContent='동기화 실패'
    $('state').className='bad'
    toast(e.name==='TypeError'?'서버 연결을 확인해 주세요.':e.message)
  }
}
function movePage(n){
  if(!monthly)return choose(shift(selected,7*n))
  const d=new Date(selected.getFullYear(),selected.getMonth()+n,1)
  d.setDate(Math.min(selected.getDate(),new Date(d.getFullYear(),d.getMonth()+1,0).getDate()))
  return choose(d)
}
function setMode(value){
  monthly=value
  document.body.classList.toggle('monthly',value)
  $('monthly').setAttribute('aria-pressed',value)
  $('weekly').setAttribute('aria-pressed',!value)
  $('prev').setAttribute('aria-label',value?'이전 달':'이전 주')
  $('next').setAttribute('aria-label',value?'다음 달':'다음 주')
  choose(selected)
}
$('weekly').onclick=()=>setMode(false)
$('monthly').onclick=()=>setMode(true)
$('prev').onclick=()=>movePage(-1)
$('next').onclick=()=>movePage(1)
$('home').onclick=$('today').onclick=()=>choose(new Date())
$('filter').onclick=()=>{
  hide=!hide
  $('filter').setAttribute('aria-pressed',hide)
  $('filter').textContent=hide?'전체 보기':'완료 숨기기'
  render()
}
$('all').onclick=$('bells').onclick=()=>$('inbox').showModal()
$('done').onclick=()=>$('inbox').close()
$('more').onclick=$('add').onclick=()=>openEditor()
function openEditor(row=null,preview=false){
  editing=row?.id??null
  $('formTitle').textContent=editing?'일정 수정':preview?'저장 전 확인':'일정 추가'
  $('previewNote').hidden=!preview
  $('remove').hidden=!editing
  $('remove').textContent='삭제'
  $('remove').disabled=false
  $('save').textContent=editing?'변경 저장':'저장하기'
  $('remind').querySelector('[data-extra]')?.remove()
  $('form').reset()
  $('error').textContent=''
  const d=new Date()
  d.setHours(d.getHours()+1,0,0,0)
  $('date').value=dateKey(selected)
  $('time').value=dateKey(selected)===dateKey(new Date())?hour(d):'09:00'
  if(dateKey(selected)===dateKey(new Date())) $('date').value=dateKey(d)
  if(row){
    $('title').value=row.title
    $('date').value=dateKey(row.start)
    $('time').value=hour(row.start)
    const minutes=preview?row.minutes:row.notify_at?String(Math.round((row.start-new Date(row.notify_at))/60000)):''
    if(minutes && ![...$('remind').options].some(o=>o.value===minutes)){
      const opt=new Option(minutes+'분 전',minutes)
      opt.dataset.extra='1'
      $('remind').add(opt)
    }
    $('remind').value=minutes
  }
  $('editor').showModal()
}
$('close').onclick=()=>$('editor').close()
$('editor').oncancel=e=>{if($('save').disabled)e.preventDefault()}
$('form').onsubmit=async e=>{
  e.preventDefault()
  if($('save').disabled)return
  const title=$('title').value.trim()
  const start=new Date($('date').value+'T'+$('time').value)
  if(!title){$('error').textContent='제목을 입력해 주세요.';return}
  if(rows.some(r=>r.id!==editing && r.title===title && +r.start===+start)){
    $('error').textContent='같은 시간에 같은 제목의 일정이 있어요.';return
  }
  $('remove').disabled=$('close').disabled=$('save').disabled=true
  try{
    await api(editing?'schedules/'+editing:'schedules',editing?'PUT':'POST',{title,start_at:start.toISOString(),reminder_minutes:$('remind').value===''?null:Number($('remind').value)})
    selected=start
    hide=false
    $('filter').textContent='완료 숨기기'
    $('filter').setAttribute('aria-pressed',false)
    $('editor').close()
    toast(editing?'일정을 변경했어요.':'일정을 저장했어요.')
    $('phrase').value=''
    await refresh()
  }catch(e){$('error').textContent=e.name==='TypeError'||e.name==='TimeoutError'?'저장 여부를 확인하지 못했어요. 목록을 새로고침해 주세요.':e.message}
  finally{$('remove').disabled=$('close').disabled=$('save').disabled=false}
}
$('form').oninput=()=>{$('error').textContent='';$('remove').textContent='삭제'}
$('remove').onclick=async()=>{
  if(!editing)return
  if($('remove').textContent==='삭제'){
    $('remove').textContent='휴지통으로 이동'
    return
  }
  $('remove').disabled=$('close').disabled=$('save').disabled=true
  try{
    await api('schedules/'+editing+'/status','PATCH',{status:'cancelled'})
    $('editor').close()
    toast('휴지통으로 옮겼어요.')
    await refresh()
  }catch(e){$('error').textContent=e.message}
  finally{$('remove').disabled=$('close').disabled=$('save').disabled=false}
}
$('binClose').onclick=()=>$('bin').close()
$('trash').onclick=async()=>{
  $('binError').textContent=''
  $('deleted').textContent='불러오는 중…'
  $('bin').showModal()
  try{
    const items=await api('schedules/trash')
    $('deleted').textContent=items.length?'':'휴지통이 비어 있어요.'
    for(const r of items){
      const line=node('div','','row'), d=new Date(r.start_at)
      const restore=node('button','복원')
      restore.onclick=async()=>{
        restore.disabled=true
        try{
          await api('schedules/'+r.id+'/status','PATCH',{status:'pending'})
          $('bin').close()
          selected=d
          await refresh()
          toast('일정을 복원했어요.')
        }catch(e){$('binError').textContent=e.message}
        finally{restore.disabled=false}
      }
      line.append(node('span',dateKey(d)+' '+hour(d)+' · '+r.title),restore)
      $('deleted').append(line)
    }
  }catch(e){$('deleted').textContent='';$('binError').textContent=e.message}
}
$('quick').onsubmit=async e=>{
  e.preventDefault()
  if($('phrase').readOnly)return
  $('voiceStatus').textContent=''
  const result=parseAgenda($('phrase').value)
  $('hint').textContent=''
  if(result.action==='clarify'){$('hint').textContent=result.hint;return}
  if(result.action==='query'){
    hide=false
    $('filter').textContent='완료 숨기기'
    $('filter').setAttribute('aria-pressed',false)
    selected=result.date
    await refresh()
    if(!$('state').classList.contains('bad'))toast(dateLabel(selected)+' 전체 일정을 열었어요.')
    return
  }
  openEditor({...result,start:result.date},true)
}
$('phrase').oninput=()=>$('hint').textContent=''
for(const btn of $('examples').children)btn.onclick=()=>{
  if($('phrase').readOnly)return
  $('phrase').value=btn.textContent
  $('quick').requestSubmit()
}
if(token){
  refresh()
  setInterval(()=>{if(!document.hidden && !$('editor').open)refresh()},30000)
  if(local) setInterval(async()=>{
    if(document.hidden) return
    const before=serial
    try {
      const incoming=await api('notifications')
      if(before===serial && JSON.stringify(incoming)!==JSON.stringify(notes)){
        notes=incoming
        renderNotes()
        if(notes[0] && !notes[0].is_read) toast(notes[0].message)
      }
    } catch { /* The regular refresh handles disconnection. */ }
  },5000)
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()})
}
