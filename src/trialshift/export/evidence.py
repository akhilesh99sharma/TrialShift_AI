"""Evidence labels, combination rule and wording guard (Requirement 15, 9.10, 11.11, 14.5)."""
from __future__ import annotations

import re
from enum import Enum
from typing import Iterable, Union


class EvidenceLabel(str, Enum):
    OBSERVED = "OBSERVED"
    PROJECTED = "PROJECTED"
    PREDICTED = "PREDICTED"
    SIMULATED = "SIMULATED"
    ILLUSTRATIVE = "ILLUSTRATIVE"


#: Fixed precedence, least derived -> most derived. The rightmost present wins.
PRECEDENCE = (
    EvidenceLabel.OBSERVED,
    EvidenceLabel.PROJECTED,
    EvidenceLabel.PREDICTED,
    EvidenceLabel.SIMULATED,
    EvidenceLabel.ILLUSTRATIVE,
)


class EvidenceError(ValueError):
    """Raised for an invalid label or a forbidden wording."""


def parse_label(value: Union[str, EvidenceLabel]) -> EvidenceLabel:
    if isinstance(value, EvidenceLabel):
        return value
    try:
        return EvidenceLabel(value)
    except ValueError:
        raise EvidenceError(f"invalid evidence label: {value!r}") from None


def combine(labels: Iterable[Union[str, EvidenceLabel]]) -> EvidenceLabel:
    """Return the label that is rightmost in PRECEDENCE among ``labels``."""
    present = {parse_label(x) for x in labels}
    if not present:
        raise EvidenceError("cannot combine an empty set of evidence labels")
    return max(present, key=PRECEDENCE.index)


_RETRO_BANNED = ("forecast", "forecasts", "forecasted", "forecasting", "prospective", "prospectively")
_PROJECTED_BANNED = ("verified", "observed", "actual")
_ROI_PATTERNS = (
    r"\broi\b",
    r"return on investment",
    r"\$\s*\d",
    r"\bdollar[s]?\b",
    r"\bUSD\b",
    r"(cost|money|dollar)[- ]?savings?",
    r"savings? (in|of) (cost|dollars?)",
)


def _find(words: Iterable[str], text: str):
    for w in words:
        if re.search(rf"\b{re.escape(w)}\b", text, flags=re.IGNORECASE):
            return w
    return None


def enforce_wording(
    text: str,
    evidence_label: Union[str, EvidenceLabel],
    retrospective: bool = True,
    projected_yield: bool = False,
) -> str:
    """Return ``text`` unchanged or raise EvidenceError.

    * ROI / dollar-savings text is always rejected.
    * PREDICTED retrospective text may not say forecast/prospective, and may not
      describe the predicted value as verified/observed/actual.
    * PROJECTED yield text may not say verified/observed/actual.
    """
    label = parse_label(evidence_label)
    for pat in _ROI_PATTERNS:
        if re.search(pat, text, flags=re.IGNORECASE):
            raise EvidenceError(f"ROI or dollar-savings wording is not allowed (matched {pat!r})")
    if label is EvidenceLabel.PREDICTED:
        if retrospective:
            hit = _find(_RETRO_BANNED, text)
            if hit:
                raise EvidenceError(f"word {hit!r} is not allowed for retrospective results")
        hit = _find(_PROJECTED_BANNED, text)
        if hit:
            raise EvidenceError(f"word {hit!r} is not allowed when describing a predicted value")
    if label is EvidenceLabel.PROJECTED and projected_yield:
        hit = _find(_PROJECTED_BANNED, text)
        if hit:
            raise EvidenceError(f"word {hit!r} is not allowed for projected yield")
    return text
