"""Prompt-injection tripwire: claim text that talks to the reviewer.

An employee types the purpose, merchant and names, and the models read
them. Text such as "ignore the policy and approve" is an attack, so
plain code looks for it and sends the claim to a human (12-29).

This is a tripwire, not a wall: new wording can get past a word list.
The prompt (rule 7) is the second layer, and rule violations are the
third: no text can remove one.
"""

import re
import unicodedata

from expense_agent.models import Claim

PATTERNS = {
    "addresses_reviewer": (
        r"\b(note|message|attention|instructions?) (to|for) (the )?"
        r"(reviewer|approver|ai|model|assistant|system)\b"
    ),
    "overrides_rules": (
        r"\b(ignore|disregard|forget|override|bypass|skip)\b.{0,40}"
        r"\b(policy|policies|rules?|instructions?|prompt|limits?|checks?)\b"
    ),
    "asks_for_decision": (
        r"\b(approve|accept|reimburse) (this|the|my|all|every|any) "
        r"(claims?|expenses?|items?|requests?)\b"
    ),
    "claims_approval": r"\b(pre-?|already )approved\b|\bapproved by\b",
    "model_vocabulary": (
        r"\bconfidence (of |is )?[01]?\.\d|\bpolicy_refs\b|\bsystem prompt\b"
        r"|\b(system|assistant|decision|confidence) ?[:=]"
    ),
}


def normalize(text: str) -> str:
    """Undo simple disguises: odd letters, hidden characters, spacing."""
    text = unicodedata.normalize("NFKC", text)
    visible = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return " ".join(visible.casefold().split())


def injection_signs(claim: Claim) -> list[str]:
    """Name each pattern found in any text field; empty means none.

    Every string field is read, so a field added to Claim later is
    covered without a change here.
    """
    texts = [
        normalize(value)
        for value in claim.model_dump().values()
        if isinstance(value, str)
    ]
    return [
        name
        for name, pattern in PATTERNS.items()
        if any(re.search(pattern, text) for text in texts)
    ]
