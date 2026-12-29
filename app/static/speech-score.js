'use strict'
const prompts = [
  [
    "상대 날짜",
    "모레 오전 열 시에 건강 검진"
  ],
  [
    "약속",
    "내일 저녁 일곱 시에 저녁 약속 있어"
  ],
  [
    "일정 조회",
    "오늘 남은 일정 보여줘"
  ],
  [
    "시간",
    "토요일 오후 세 시 반에 영화 보기"
  ],
  [
    "요일",
    "다음 주 목요일 오전 아홉 시에 출발"
  ],
  [
    "알림",
    "내일 오후 두 시 발표 십 분 전에 알려줘"
  ],
  [
    "외래어",
    "모레 오전 열 시에 포트폴리오 검토"
  ],
  [
    "질문",
    "이번 주 금요일에 약속 있나요?"
  ],
  [
    "시간",
    "오늘 저녁 일곱 시에 산책하기"
  ],
  [
    "일상 표현",
    "아 맞다 내일 오후 세 시에 택배 보내기"
  ],
  [
    "채용",
    "다음 주 수요일 오전 열 시에 전형 결과 확인"
  ],
  [
    "약속",
    "이번 주 토요일 저녁에 가족 모임 있어"
  ],
  [
    "연도",
    "올해 마지막 회의는 언제야?"
  ],
  [
    "장소",
    "내일 오후 세 시에 카페에서 친구 만나기"
  ],
  [
    "오전",
    "모레 아침 아홉 시에 운동하기"
  ],
  [
    "업무",
    "금요일 오후 두 시에 팀 회의 자료 준비"
  ],
  [
    "알림",
    "오늘 오후 세 시 미팅 십 분 전에 알림"
  ],
  [
    "예약",
    "모레 오전 아홉 시에 치과 예약 확인"
  ],
  [
    "질문",
    "내일 저녁에 뭐 하기로 했지?"
  ],
  [
    "긴 문장",
    "다음 주 월요일 저녁 일곱 시에 동아리 친구들이랑 저녁 먹기"
  ]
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
