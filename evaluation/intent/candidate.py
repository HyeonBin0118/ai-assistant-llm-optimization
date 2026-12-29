"""V5.9 offline candidate. No I/O. A 'save' prediction is not permission to write."""
import re
import unicodedata

from app.services.hybrid_intent import rule_intent

_INVISIBLE = str.maketrans('', '', '\u200b\ufeff\u2060')
_REFERENCE = re.compile(
    r'^(?:이거|그거|저거|이걸|그걸|저걸|(?:방금|아까|이전|지난번)(?:거|꺼|것|걸))'
    r'|(?:이거|그거|저거|이걸|그걸|저걸|아까거|아까꺼|위와같이|동일하게).*(?:등록|저장|메모|기록|추가)'
    r'|^(?:(?:다시|그대로|아까말한거)해줘|(?:이번|다음|지난)(?:주|달)|(?:오늘|내일|모레)\d+시)$'
)
_BLOCK = re.compile(
    r'취소|삭제|지워|변경해|바꿔줘|하지마|지말|지마|안해도|안할래|무시하고|수정해|지않기|빼줘'
    r'|꺼줘|로변경|하지않|말아줘|지우고|비워줘|옮겨줘|면안돼|지않았으면|말고'
    r'|(?:알려주고|보여주고|찾아주고|확인하고).*(?:메모|기록|저장|추가|등록)'
)
_REQUEST = re.compile(r'(?:적어|넣어|추가해|기록해|메모해|저장해|등록해)줄수있어(?:요)?\?+$')
_QUERY = re.compile(
    r'(?:저장한|작성한|등록한|추가한)(?:기록|메모|일정)$'
    r'|(?:썼어|냈어|사용했어|했어|했지|있어요|있어|비었나)\?+$'
    r'|(?:목록|내역|샀지|했나요|끝냈나|보여줄래|확인해줄래|띄워줘)\??$'
)
_NOTE = re.compile(
    r'(?:\d+시|\d+:\d+).*(?:까먹지않게|잊지않게|미리|라고)알려(?:줘|주세요)$'
    r'|(?:하루|이틀|\d+일)전에알려(?:줘|주세요)$'
    r'|(?:\d|[일이삼사오육칠팔구십백천만])원(?:냈음|썼음|나갔음)$'
    r'|(?:하기|해두기|물어보기|알려주기|[가-힣]야함|[가-힣]야됨|잊지말기|잊지말자|들르기)$'
)


def v59(text: str) -> str:
    if len(text) > 512:
        return 'clarify'
    s = unicodedata.normalize('NFKC', text.translate(_INVISIBLE))
    s = re.sub(r'\s+', '', s).rstrip('.!')
    if not s or len(s)>512 or _REFERENCE.search(s):
        return 'clarify'
    if _BLOCK.search(s.replace('취소수수료','').replace('잊지말','')):
        return 'clarify'
    if s.endswith(('있어','있어요')) and not re.search(r'언제|무슨|뭐|어디|몇|얼마|어떤',s):
        return 'clarify'
    if _REQUEST.search(s):
        return 'save'
    if _QUERY.search(s):
        return 'query'
    if _NOTE.search(s):
        return 'save'
    return rule_intent(s) or 'defer'
