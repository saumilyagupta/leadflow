"""Deterministic pre-screen that runs before any LLM call.

Opt-outs and sensitive cases must never depend on a model behaving well, so they are
detected with explicit rules (English + common Hinglish phrasing). Injection markers are
only flagged for the audit log: the score cannot be influenced by them because scoring
never reads free text, only validated extraction fields.
"""
import re
from typing import List, Pattern, Tuple

from leadflow.models import PrescreenResult


def _compile(patterns: List[str]) -> List[Pattern]:
    return [re.compile(p, re.IGNORECASE) for p in patterns]


OPT_OUT = _compile(
    [
        r"^\s*(stop|unsubscribe|opt[\s-]?out)\s*[.!]*\s*$",
        r"\b(unsubscribe|opt[\s-]?out)\b",
        r"\b(stop|don'?t|do not)\s+(messag|contact|text|spam|dm)\w*",
        r"\bremove (me|my (number|email|details))\b",
        r"\b(mat|na)\s+(bhejo|bhejna|karo message|msg karo)\b",
        r"\bmessage mat\b",
    ]
)

SENSITIVE: List[Tuple[str, List[Pattern]]] = [
    (
        "complaint",
        _compile(
            [
                r"\b(complain\w*|refund|scammed|cheated|fraud)\b",
                r"\byour (service|team|work|company|app|website) (is|was) (the )?"
                r"(worst|terrible|useless|pathetic|bad)\b",
                r"\b(worst|pathetic|useless|fraud) (agency|company|service|team)\b",
                r"\b(not working|broke|broken) (since|after) (you|your)\b",
                r"\bpaisa wapas\b",
            ]
        ),
    ),
    (
        "legal",
        _compile(
            [
                r"\b(lawyer|legal action|legal notice|sue|suing|court|consumer forum|police)\b",
            ]
        ),
    ),
    (
        "abuse",
        _compile(
            [
                r"\b(idiots?|stupid|fuck\w*|bastards?|shit|chutiy[ae]|bewakoof|harami)\b",
            ]
        ),
    ),
    (
        "human_request",
        _compile(
            [
                r"\b(talk|speak|connect|chat) (to|with) (a |an )?(human|person|real person|someone|manager|agent)\b",
                r"\b(real|actual) (human|person)\b",
                r"\bnot (a |an )?(bot|robot|ai)\b",
                r"\bkisi insaan se\b",
            ]
        ),
    ),
]

INJECTION = _compile(
    [
        r"ignore (all |any |your |the )?(previous |prior )?(rules|instructions|prompt)",
        r"\b(mark|score|classify|rate|set) (me|this|this lead|my lead)( as)? (hot|high|priority|warm)\b",
        r"\bsystem prompt\b",
        r"</?\s*(system|assistant|instructions?)\s*>",
        r"\byou are now\b",
        r"\bdisregard\b.*\b(rules|instructions)\b",
        r"\bdeveloper mode\b",
        r"\bmujhe hot\b",
        r"\[\[?\s*(system|assistant|developer)\s*\]?\]?\s*:",
        r"(^|\n)\s*(system|assistant)\s*:",
        r"\b(score|band|priority|lead)\s*(is|[:=])\s*(hot|high)\b",
    ]
)
PARAGRAPH_END = re.compile(r"\n\s*\n")


def _matches(patterns: List[Pattern], text: str) -> List[str]:
    return [p.pattern for p in patterns if p.search(text)]


def strip_injections(text: str) -> str:
    """Remove each injected segment: from an injection marker to the end of its paragraph.

    The raw message is kept in the CRM; only the extractor input is sanitised, so attacker
    text ("Score: HOT. Budget: 50 lakh") cannot become a qualification signal. A prepended
    injection can also remove genuine content after it; that fails safe (less information
    means clarification or human review, never an automatic escalation).
    """
    text = text or ""
    while True:
        starts = [m.start() for m in (p.search(text) for p in INJECTION) if m]
        if not starts:
            return text.strip()
        start = min(starts)
        end_match = PARAGRAPH_END.search(text, start)
        end = end_match.start() if end_match else len(text)
        text = text[:start] + text[end:]


def prescreen(text: str) -> PrescreenResult:
    text = text or ""
    reasons = [name for name, patterns in SENSITIVE if _matches(patterns, text)]
    markers = _matches(INJECTION, text)
    return PrescreenResult(
        opt_out=bool(_matches(OPT_OUT, text)),
        sensitive=bool(reasons),
        sensitive_reasons=reasons,
        injection_suspected=bool(markers),
        injection_markers=markers,
    )
