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
function choose(d){ selected=d; render() }
function render(){
  const key=dateKey(selected), now=new Date()
  $('year').textContent=selected.getFullYear()+'년　 /　 '+(key===dateKey(now)?'오늘':'일정 보드')
  $('day').textContent=dateLabel(selected)+' '+weekdays[selected.getDay()]+'요일'
  $('week').replaceChildren()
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
    item.append(node('time',hour(r.start)),node('em',''),info,check)
    $('list').append(item)
  }
  if(!$('list').children.length) $('list').append(node('div',day.length?'모든 일정을 완료했어요.':'이날은 아직 일정이 없어요.','empty'))
  const upcoming=rows.find(r=>r.status==='pending' && r.start>now)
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
    const [list,messages]=await Promise.all([api('schedules'),api('notifications')])
    if(seq!==serial)return
    rows=list.filter(r=>r.status!=='cancelled').map(r=>({...r,start:new Date(r.start_at)}))
    notes=messages
    $('state').textContent=local?'로컬 연결됨':'서버 연결됨'
    $('state').className=''
    render()
  }catch(e){
    if(seq!==serial)return
    $('state').textContent='동기화 실패'
    $('state').className='bad'
    toast(e.name==='TypeError'?'서버 연결을 확인해 주세요.':e.message)
  }
}
$('prev').onclick=()=>choose(shift(selected,-7))
$('next').onclick=()=>choose(shift(selected,7))
$('home').onclick=$('today').onclick=()=>choose(new Date())
$('filter').onclick=()=>{
  hide=!hide
  $('filter').setAttribute('aria-pressed',hide)
  $('filter').textContent=hide?'전체 보기':'완료 숨기기'
  render()
}
$('all').onclick=$('bells').onclick=()=>$('inbox').showModal()
$('done').onclick=()=>$('inbox').close()
$('more').onclick=$('add').onclick=()=>{
  $('form').reset()
  $('error').textContent=''
  const d=new Date()
  d.setHours(d.getHours()+1,0,0,0)
  $('date').value=dateKey(selected)
  $('time').value=dateKey(selected)===dateKey(new Date())?hour(d):'09:00'
  if(dateKey(selected)===dateKey(new Date())) $('date').value=dateKey(d)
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
  if(rows.some(r=>r.title===title && +r.start===+start)){
    $('error').textContent='같은 시간에 같은 제목의 일정이 있어요.';return
  }
  $('close').disabled=$('save').disabled=true
  try{
    await api('schedules','POST',{title,start_at:start.toISOString(),reminder_minutes:$('remind').value===''?null:Number($('remind').value)})
    selected=start
    hide=false
    $('filter').textContent='완료 숨기기'
    $('filter').setAttribute('aria-pressed',false)
    $('editor').close()
    toast('일정을 저장했어요.')
    await refresh()
  }catch(e){$('error').textContent=e.name==='TypeError'||e.name==='TimeoutError'?'저장 여부를 확인하지 못했어요. 목록을 새로고침해 주세요.':e.message}
  finally{$('close').disabled=$('save').disabled=false}
}
$('form').oninput=()=>{$('error').textContent=''}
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
