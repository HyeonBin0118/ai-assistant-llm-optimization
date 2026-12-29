"""V6 offline simulation. Never writes. Requires authenticated event metadata.
A pending proposal is scoped to one account and session. The in-memory state
is intentionally single-threaded. Production needs atomic consumption.
"""
from dataclasses import dataclass
from evaluation.intent.candidate import v59


@dataclass(frozen=True)
class Proposal:
    owner: str
    session: str
    text: str
    created: int


class Review:
    def __init__(self):
        self.pending = {}

    def start(self, owner, session, text, now):
        if not owner or not session:
            return 'clarify', None
        key = (owner,session)
        self.pending.pop(key, None)
        route = v59(text)
        if route != 'save':
            return route, None
        proposal = Proposal(owner,session,text,now)
        self.pending[key] = proposal
        return 'preview', proposal

    def decide(self, owner, session, proposal, now, *, confirmed=False):
        # Object identity is local to this simulation, never a client-provided ID.
        key = (owner,session)
        if proposal is None or self.pending.get(key) is not proposal:
            return 'reject'
        del self.pending[key]
        if confirmed is not True or not 0 <= now-proposal.created <= 300:
            return 'reject'
        return 'confirmed'
