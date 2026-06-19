from __future__ import annotations

from schemas import CardProposal, ValidationResponse
from task_validator import validate_proposal


def repair_proposal(proposal: CardProposal) -> tuple[CardProposal, ValidationResponse]:
    """Rule-based stand-in for an LLM repair loop.

    The real version should call an LLM with REPAIR_PROMPT_TEMPLATE. For MVP we
    avoid silently changing user-facing fields and only return validation status.
    """

    return proposal, validate_proposal(proposal)
