"""V6.1: check the target before rendering a preview. Simulation only."""
import re
import unicodedata

from evaluation.intent.confirm_policy import Review
from evaluation.intent.candidate import v59

_EDIT = re.compile(r'대신|앞당겨|미뤄|고쳐|없애|필요없|보류|교체해|수정해|옮겨')
_REF = re.compile(r'^(?:위에?|아래|앞에?|뒤에?|마지막|첫|두|세|네|\d+)(?:번째|번|쪽|에)?(?:거|것|걸|꺼|항목)')
_REMIND = re.compile(r'(?:\d+|한|두|세|네|다섯|십)(?:시간|분|일)(?:뒤|후)에?.*알려(?:줘|주세요)$')


def screen(text):
    if len(text)>512:
        return 'clarify'
    s = ''.join(unicodedata.normalize('NFKC', text.translate(
        str.maketrans('', '', '\u200b\ufeff\u2060'))).split()).rstrip('.!')
    route = v59(text)
    if route=='clarify' or _REF.search(s) or _EDIT.search(s):
        return 'clarify'
    if _REMIND.search(s) and not re.search(r'누구|언제|어디|몇|얼마|뭐|어떤|무슨',s):
        return 'save'
    return route


class ScreenedReview(Review):
    classify = staticmethod(screen)

    def start(self, owner, session, text, now):
        # Use the same confirmation state machine with a stricter front door.
        from evaluation.intent.confirm_policy import Proposal
        if not owner or not session:
            return 'clarify',None
        key = (owner,session)
        self.pending.pop(key,None)
        route = self.classify(text)
        if route!='save':
            return route,None
        p = Proposal(owner,session,text,now)
        self.pending[key] = p
        return 'preview',p


def contextual(text):
    """V6.2. Distinguish a requested edit from a mention in a note or query."""
    first = screen(text)
    if len(text)>512:
        return 'clarify'
    s = ''.join(unicodedata.normalize('NFKC',text.translate(
        str.maketrans('', '', '\u200b\ufeff\u2060'))).split()).rstrip('.!')
    if re.search(r'^(?:맨|방금|아까|앞서|위에서|그|저|이).*(?:걸로|말한|그대로|다시|반복)',s):
        return 'clarify'
    if first != 'clarify' or not _EDIT.search(s):
        return first
    underlying = v59(text)
    if underlying=='query' and re.search(r'얼마|몇|어디|언제|무슨|뭐',s):
        return 'query'
    if underlying=='save' and s.endswith(('가기','오기','두기','놓기','받기','사기')):
        return 'save'
    return 'clarify'


class ContextualReview(ScreenedReview):
    classify = staticmethod(contextual)
