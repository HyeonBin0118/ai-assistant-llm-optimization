'use strict'
// Pure preview: the caller must obtain confirmation before writing.
function parseAgenda(input, now=new Date()) {
  const text=input.trim().replace(/^(?:아[,.]?\s*맞다[,.]?\s*)/,'')
    .replace(/^(오늘|내일|모레|다음\s*주|이번\s*주|[월화수목금토일]요일)[,，]\s*/,'$1 ')
    .replace(/(요일|오전|오후|저녁|아침|시|분|시에|분에)[,，]\s*(?=\d|[가-힣])/g,'$1 ').replace(/\s+/g,' ').replace(/[.!。]+$/,'')
  const ask=hint=>({action:'clarify',hint})
  if(/취소|삭제|지워|바꿔|말고|하지\s*마|안\s*해|없어|빼줘|수정(?!하기)/.test(text))
    return ask('변경할 일정은 시간표의 수정 버튼을 눌러 주세요.')
  if(/^올해\s*(오전|오후|저녁|아침|\d+시)/.test(text))return ask('정확한 날짜를 확인해 주세요. 오늘, 내일, 모레 중 언제인가요?')
  const day=text.match(/^(오늘|내일|모레|(?:이번|다음)\s*주\s*[월화수목금토일]요일|[월화수목금토일]요일|(\d{1,2})월\s*(\d{1,2})일)(?:에)?\s*/)
  if(!day)return ask('날짜부터 적어 주세요. 예) 내일 오후 3시 면접 연습')
  const date=new Date(now)
  date.setHours(0,0,0,0)
  if(day[2]){
    const month=Number(day[2])-1, num=Number(day[3])
    if(month<now.getMonth() || (month===now.getMonth() && num<now.getDate())) date.setFullYear(date.getFullYear()+1)
    date.setMonth(month,num)
    if(date.getMonth()!==month || num===0)return ask('달력에 있는 날짜인지 확인해 주세요.')
  }else if(day[1].endsWith('요일')){
    const target='월화수목금토일'.indexOf(day[1].at(-3))
    const delta=target-(date.getDay()+6)%7
    date.setDate(date.getDate()+(day[1].startsWith('다음')?7+delta:day[1].startsWith("이번")?delta:(delta+7)%7))
  }else date.setDate(date.getDate()+['오늘','내일','모레'].indexOf(day[1]))
  let tail=text.slice(day[0].length).replace(/^(오전|오후|아침|저녁)\s*(열두|열한|열|아홉|여덟|일곱|여섯|다섯|네|세|두|한)\s*시/,(_,period,n)=>period+' '+('한 두 세 네 다섯 여섯 일곱 여덟 아홉 열 열한 열두'.split(' ').indexOf(n)+1)+'시')
  if(/[?？]$|(?:보여\s*줘|조회|있나요|있나|뭐야|뭐\s*있어|있니|있을까|일정\s*알려줘)$/.test(tail))
    return {action:'query',date}
  if(/^(일정|약속|회의)\s*있어(?:요)?$/.test(tail))
    return ask('조회를 원하면 물음표를 붙이고, 등록하려면 시각과 제목을 적어 주세요.')
  const time=tail.match(/^(?:(오전|오후|아침|저녁)\s*)?(\d{1,2})(?:시(?:\s*(?:(\d{1,2})분|(반)))?|:(\d{2}))(?:에)?\s*/)
  if(!time)return ask('시각을 적어 주세요. 예) 오후 3시 또는 15:00')
  let h=Number(time[2]), m=Number(time[3]||time[5]||(time[4]?30:0))
  if(h>23 || m>59 || (time[1] && (h===0||h>12)))return ask('시각을 확인해 주세요. 예) 오후 3시 30분')
  if(time[1])h=h%12+(['오후','저녁'].includes(time[1])?12:0)
  else if(!time[5] && h>0 && h<=12)return ask('오전인지 오후인지 적어 주세요. 예) 오후 3시 또는 15:00')
  date.setHours(h,m,0,0)
  tail=tail.slice(time[0].length)
  let minutes=''
  const alarm=tail.match(/[., ]*(\d+)\s*(분|시간)\s*전(?:에)?\s*(?:알려\s*줘(?:요)?|알림|알람)$/)
  if(alarm){
    minutes=String(Number(alarm[1])*(alarm[2]==='시간'?60:1))
    if(!['10','30','60'].includes(minutes))return ask('사전 알림은 10분, 30분, 1시간 중 하나를 선택해 주세요.')
    tail=tail.slice(0,alarm.index)
  }
  const title=tail.replace(/\s*(?:있어(?:요)?|등록(?:해\s*줘)?|저장(?:해\s*줘)?|추가(?:해\s*줘)?)$/,'').trim()
  if(!title || title.length>120 || /알려|알람|알림|언제|몇\s*시|오늘|내일|모레|\d+\s*(?:시|:|분\s*전)|[?？]|오전|오후|어제/.test(title))
    return ask('한 번에 일정 하나씩 적어 주세요. 예) 내일 15:00 면접 연습')
  return {action:'preview',date,title,minutes}
}
if(typeof module!=='undefined')module.exports=parseAgenda
