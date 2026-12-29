const parse = require('../../app/static/agenda-parse.js')
const assert = require('node:assert/strict')
const date=new Date(2026,11,25,10)
const test=text=>parse(text,date)
const cases=[
 ['내일 오후 3시 회의 있어','회의',15,0,''],
 ['내일 오후 3시에 면접 연습.','면접 연습',15,0,''],
 ['내일 15:05 디자인 리뷰','디자인 리뷰',15,5,''],
 ['내일 오후 12시 점심','점심',12,0,''],
 ['내일 오전 12시 마감','마감',0,0,''],
 ['내일 오후 5시 반에 서류 제출.','서류 제출',17,30,''],
 ['내일 저녁 7시에 운동하기','운동하기',19,0,''],
 ['내일 오전 9시 30분 진료, 1시간 전 알림','진료',9,30,'60'],
 ['내일 오후 3시에 팀 회의 있어. 10분 전에 알려줘.','팀 회의',15,0,'10'],
 ['내일 오후 3시 회의, 30분 전 알람','회의',15,0,'30']
]
for(const [input,title,h,m,minutes] of cases)assert.deepEqual(test(input),{
  action:'preview',title,date:new Date(2026,11,26,h,m),minutes
},input)
const queries=['오늘 일정 있어?', '내일 오후 3시에 회의 있어?', '모레 일정 보여 줘', '다음 주 월요일 일정 조회','오늘 일정 알려줘']
for(const q of queries)assert.equal(test(q).action,'query',q)
const ambiguous=['오늘 일정 있어','오늘 일정 있어요.', '회의', '오늘 3시 팀 회의','내일 24:30 출근','내일 11:60 점심','2월 30일 오후 2시 회의','내일 오후 3시 취소해','내일 오후 3시', '오늘 오후 3시 회의 5분 전 알림', '오늘 오후 3시 회의 말고 내일', '오늘 14:00 회의 15:00 발표']
for(const q of ambiguous)assert.equal(test(q).action,'clarify',q)
assert.deepEqual(test('다음 주 월요일 14:00 회의').date,new Date(2026,11,28,14))
assert.deepEqual(test('1월 1일 08:00 산책').date,new Date(2027,0,1,8))
assert.deepEqual(test('내일, 오후 4시, 발표 30분 전 알림'),{action:'preview',title:'발표',date:new Date(2026,11,26,16),minutes:'30'})
assert.equal(test('오늘, 저녁 8시 반에 독서').title,'독서')
assert.equal(test('내일, 오전 10시에 보고서 수정하기').title,'보고서 수정하기')
assert.equal(test('내일 오전 10시 회의 수정해줘').action,'clarify')
assert.equal(test('올해 오전 10시 독서').action,'clarify')
assert.deepEqual(test('이번 주 금요일에 약속 있나요?'),{action:'query',date:new Date(2026,11,25)})
assert.deepEqual(test('이번 주 월요일 일정 조회').date,new Date(2026,11,21))
assert.deepEqual(test('오늘, 저녁, 일곱시에, 산책하기.'),{action:'preview',date:new Date(2026,11,25,19),title:'산책하기',minutes:''})
assert.equal(test('내일 오전 열두 시 반에 운동').date.getHours(),0)
console.log('Parser assertions:',cases.length+queries.length+ambiguous.length+11)
