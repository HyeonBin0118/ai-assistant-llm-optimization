"""Offline V5 prototype. A suggestion is never permission to persist a record."""
from dataclasses import dataclass
import re

from app.services.hybrid_intent import rule_intent

@dataclass(frozen=True)
class Turn:
    owner: str
    session: str
    topic: str
    at: int
    intent: str
    confirmed: bool = False
    batch_mode: bool = False


def suggest(text, owner, session, topic, now, last=None, duplicate=False):
    """Call with authenticated account/session metadata, not IDs supplied by chat."""
    if not text.strip() or len(text)>512:
        return "clarify"
    clean = re.sub(r"\s+","",text)
    # Restrict this experiment to ambiguous schedule statements ending with 있어.
    ambiguous = (topic=="schedule" and re.search(r"있어(?:요)?[.!]?$",clean)
                 and not re.search(r"뭐|무슨|어떤|얼마|누구|몇|언제|어디|[?？]",clean))
    if not ambiguous:
        return rule_intent(text) or "defer"
    if not owner or not session or not last or (last.owner,last.session,last.topic)!=(owner,session,topic):
        return "clarify"
    if not last.confirmed or not last.batch_mode or not 0<=now-last.at<=300:
        return "clarify"
    if last.intent=="query":
        return "query"
    if last.intent=="save" and not duplicate:
        return "propose_save"
    return "clarify"
