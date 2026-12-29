'use strict'
const prompts = [
  ['기본 일정','내일 오후 세 시에 회의 있어'],
  ['발음 구분','모레 오전 열 시에 치과 진료'],
  ['요일','다음 주 월요일 오후 두 시에 면접'],
  ['시각','오늘 저녁 일곱 시 반에 운동'],
  ['사전 알림','내일 오후 세 시 회의 십 분 전에 알려줘'],
  ['짧은 질문','오늘 일정 있어?'],
  ['자유로운 질문','내일 뭐 해야 하지?'],
  ['긴 문장','이번 주 금요일에 여자친구랑 저녁 약속 있어'],
  ['일상 표현','아 맞다 내일 세 시에 병원 가야 돼'],
  ['외래어','내일 오전 아홉 시에 포트폴리오 수정하기']
]
function normalize(text) {
  const hours={'두':2,'세':3,'일곱':7,'아홉':9,'열':10}
  return text.normalize('NFC').replace(/[\p{P}\s]/gu,'')
    .replace(/(두|세|일곱|아홉|열)시/g,(_,k)=>hours[k]+'시')
    .replace(/십분/g,'10분')
}
function score(reference, heard) {
  const a=Array.from(normalize(reference)), b=Array.from(normalize(heard))
  const dp=Array.from({length:a.length+1},()=>new Uint16Array(b.length+1))
  for(let i=0;i<=a.length;i++)dp[i][0]=i
  for(let j=0;j<=b.length;j++)dp[0][j]=j
  for(let i=1;i<=a.length;i++)for(let j=1;j<=b.length;j++){
    dp[i][j]=Math.min(dp[i-1][j]+1, dp[i][j-1]+1,dp[i-1][j-1]+Number(a[i-1]!==b[j-1]))
  }
  let i=a.length,j=b.length
  const edits=dp[i][j], changes=[]
  while(i||j){
    if(i && j && a[i-1]===b[j-1]){i--;j--}
    else if(i && j && dp[i][j]===dp[i-1][j-1]+1){
      changes.push({type:'sub',from:a[--i],to:b[--j]})
    }else if(i && dp[i][j]===dp[i-1][j]+1){
      changes.push({type:'del',from:a[--i]})
    }else changes.push({type:'ins',to:b[--j]})
  }
  return {referenceChars:a.length,edits,cer:edits/a.length,changes:changes.reverse()}
}
function summarize(rows){
  const first=prompts.map((_,i)=>rows.find(r=>r.id===i+1 && r.status==='ok')).filter(Boolean)
  const chars=first.reduce((n,r)=>n+r.referenceChars,0)
  const errors=first.reduce((n,r)=>n+r.edits,0)
  const times=first.map(r=>r.latencyMs).sort((a,b)=>a-b)
  const n=times.length
  return {scored:n,total:prompts.length,failedAttempts:rows.filter(r=>r.status==='failed').length,
    exact:first.filter(r=>r.edits===0).length,errors,chars,cer:chars?errors/chars:null,
    medianMs:n?(times[Math.floor(n/2)]+times[Math.floor((n-1)/2)])/2:null}
}
if(typeof module!=='undefined')module.exports={prompts,normalize,score,summarize}
