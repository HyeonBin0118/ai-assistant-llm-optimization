'use strict'
// The reply only fills a known missing field. Each completed sentence is parsed again.
function voicePlan(raw, pending=null, now=new Date()){
  const parse=typeof module==='undefined'?parseAgenda:require('./agenda-parse.js')
  const ask=(question,choices=[],kind='',parts={})=>({action:'ask',question,choices,kind,...parts})
  let s=raw.trim().replace(/[，,]/g,' ').replace(/\s+/g,' ').replace(/[.!。]+$/,'').trim()
  if(/^(취소|그만|아니|됐어|취소해 줘)$/.test(s))return {action:'cancel'}
  if(!s)return ask('잘 못 들었어요. 다시 말해 줄래요?')
  const day=/^(오늘|내일|모레|(?:다음|이번)\s*주\s*[월화수목금토일]요일|[월화수목금토일]요일|\d{1,2}월\s*\d{1,2}일)(?:에)?\s*/
  const time=/^(?:(?:오전|오후|아침|저녁)\s*)?(?:\d{1,2}:\d{2}|(?:\d{1,2}|열두|열한|열|아홉|여덟|일곱|여섯|다섯|네|세|두|한)\s*시(?:\s*(?:반|\d+분))?)(?:에)?\s*/
  if(pending && !day.test(s)){
    const answer=s.replace(/(으로|이요|요|해줘|해 줘)$/,'').trim()
    if(pending.kind==='period' && /^(오전|오후|아침|저녁)$/.test(answer))s=pending.d+' '+answer+' '+pending.rest
    else if(pending.kind==='date' && /^(오늘|내일|모레)$/.test(answer))s=answer+' '+pending.rest
    else if(pending.kind==='intent' && /^(조회|검색|보여줘|보여 줘)$/.test(answer))s=pending.d+' 일정 보여줘'
    else if(pending.kind==='intent' && /^(등록|추가|저장)$/.test(answer))return ask('몇 시에 어떤 일정을 등록할까요?',[],'details',{d:pending.d})
    else if(pending.kind==='time' && time.exec(s)?.[0]===s)s=pending.d+' '+s+' '+pending.rest
    else if(pending.kind==='details' && time.test(s))s=pending.d+' '+(pending.period&&!/^(오전|오후|아침|저녁)/.test(s)?pending.period+' ':'')+s
    else if(pending.kind==='title' && !time.test(s) && !/^(네|응|예|아니요|오전|오후|다시|조회|등록)$/.test(s))s=pending.prefix+' '+s
    else return pending
  }else if(pending?.kind==='date' && day.exec(s)?.[0]===s)s+=' '+pending.rest
  s=s.replace(/^아\s*맞다[. ]*\s*/,'').replace(/(^|\s)(삼십|십)\s*분\s*전/,(_,gap,n)=>gap+(n==='삼십'?'30':'10')+'분 전')
    .replace(/(?:일정\s*)?(?:잡아|기록해|등록해|추가해|저장해)\s*줘(?:요)?[?？]?$/,'').trim()
  if(/취소|삭제|지워|하지\s*마|말고|수정(?!하기)|바꿔|안\s*해|없어|빼줘|안\s*돼|아니|하지\s*않|않을|하지\s*말|필요\s*없/.test(s))
    return ask('저장하지 않았어요. 새 일정을 다시 말해 줄래요?')
  const match=day.exec(s)
  if(!match){
    if(time.test(s))return ask('어느 날로 할까요?',['오늘','내일','모레'],'date',{rest:s})
    return ask('날짜를 포함해 다시 말해 줄래요?')
  }
  const d=match[1],rest=s.slice(match[0].length)
  if(/(?:있는지|있냐|있었나|있을까|있을지|있죠|몇\s*시야|뭐\s*있지|보여\s*줘|확인해\s*줘|조회해\s*줘|검색해\s*줘|뭐였지|뭐지)[.?!]*$/.test(rest) || /있(는지|나요|을까|냐|었나|지).*(확인|알려|보여)/.test(rest))return parse(d+' 일정 보여줘',now)
  const result=parse(s,now)
  if(result.action==='query')return result
  if(/^(일정|약속|회의)\s*있어(요)?$/.test(rest))
    return ask('일정을 조회할까요, 새로 등록할까요?',['조회','등록'],'intent',{d})
  if(/^(?:일정|약속)?\s*(?:좀\s*)?(?:뭐\s*있지|뭐야|알려\s*줘|보여\s*줘|조회해\s*줘|어떻게\s*돼|뭐\s*있어)(?:요)?$/.test(rest))return parse(d+' 일정 보여줘',now)
  const tm=time.exec(rest)
  if(!tm){
    if(/^(오전|오후|저녁|아침)$/.test(rest))return ask('몇 시에 어떤 일정인가요?',[],'details',{d,period:rest})
    if(!rest)return ask('몇 시에 어떤 일정을 등록할까요?',[],'details',{d})
    if(!/시|분|오전|오후|저녁|아침|\d|언제|조회|알려|있니|있나요|내일|모레|오늘|요일/.test(rest))
      return ask('몇 시로 할까요? 오전이나 오후도 말해 주세요.',[],'time',{d,rest})
    return ask('날짜와 시각, 할 일을 다시 말해 줄래요?')
  }
  if(!/^(오전|오후|저녁|아침)/.test(rest)&& !tm[0].includes(':') && !/^(?:1[3-9]|2[0-3]|0)\s*시/.test(rest))
    return ask('오전인가요, 오후인가요?',['오전','오후'],'period',{d,rest})
  if(tm[0]===rest)return ask('어떤 일정인가요?',[],'title',{prefix:s})
  if(result.action!=='preview')return ask(result.hint.replace('적어','말해'))
  if(result.date<=now || (result.minutes && +result.date-Number(result.minutes)*60000<=+now))
    return ask('이미 지난 시각이에요. 날짜와 시간을 바꿔 다시 말해 줄래요?')
  if(/(?:있나|되어 있|있을|없나|인가요|되나요|할래|됐나|뭐지|있던|같아|있는데|했지|인지|변경|미뤄|미루|취소|안 할|아냐|하지 말|잡지|등록하지|저장하지|아니야|언제|있을|있지|있을까|되나|맞아|궁금|조회|보여|검색|일까|하자고|하지마|할까|인가|아닌|안\s*가|못\s*가|다음\s*주|요일|월\s*\d+일|\d+\s*분|한\s*시|두\s*시|세\s*시|대신|아마|쯤|매주|매일|반복|말아|하지마|^부터|^까지|^일정$|^있어$)/.test(result.title))
    return ask('정확한 일정 하나만 다시 말해 줄래요?')
  return {...result,action:'save'}
}
if(typeof module!=='undefined')module.exports=voicePlan
