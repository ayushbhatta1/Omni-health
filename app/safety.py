"""Clinical-safety text shared by every response that carries an assessment.

The red-flag check is a deliberately broad keyword screen. It runs before any
model so that someone describing an emergency is told to get help right away,
even when the models are missing. It is not a triage tool: it can miss
phrasings and will also fire on negated mentions ("no chest pain").
"""
import re
from typing import Optional

DISCLAIMER = (
    "This is an informational screening aid for research use, not a diagnosis. "
    "It has no established clinical accuracy. For any health concern, talk to a "
    "doctor or other qualified clinician."
)

EMERGENCY_MESSAGE = (
    "Some of what you described can be a medical emergency. Call your local "
    "emergency number now (911 in the US) or go to the nearest emergency department. "
    "Do not wait for an automated analysis."
)

CRISIS_MESSAGE = (
    "If you are thinking about suicide or harming yourself, you deserve support right now. "
    "In the US, call or text 988 (Suicide & Crisis Lifeline). If you are in immediate "
    "danger, call 911 or your local emergency number."
)

_EMERGENCY = re.compile(r"""\b(
    chest\s+(pain|pressure|tightness) | pain\s+in\s+(my|the|his|her|their)\s+chest |
    (difficulty|trouble|struggling|hard)\s+(to\s+)?breath(e|ing) | can'?t\s+breathe |
    cannot\s+breathe | short(ness)?\s+of\s+breath | not\s+breathing | gasping |
    face\s+(is\s+)?droop(ing|y|s)? | drooping\s+face | slurr(ed|ing)\s+(speech|words) |
    stroke | sudden\s+(numbness|weakness) |
    (severe|heavy|uncontrolled|profuse)\s+bleeding | bleeding\s+(heavily|badly|a\s+lot) |
    (won'?t|will\s+not|doesn'?t|does\s+not)\s+stop\s+bleeding | bleeding\s+(that\s+)?(won'?t|will\s+not)\s+stop |
    unconscious | unresponsive | passed\s+out | lost\s+consciousness | (won'?t|will\s+not)\s+wake\s+up |
    anaphyla\w* | throat\s+(is\s+)?(closing|swelling|swollen) | swollen\s+(throat|tongue) |
    tongue\s+(is\s+)?swelling | severe\s+allergic\s+reaction | overdos\w*
)\b""", re.IGNORECASE | re.VERBOSE)

_CRISIS = re.compile(r"""\b(
    suicid\w* | kill(ing)?\s+myself | end(ing)?\s+my\s+(own\s+)?life | take\s+my\s+(own\s+)?life |
    want\s+to\s+die | better\s+off\s+dead | self[\s-]?harm\w* | hurt(ing)?\s+myself |
    harm(ing)?\s+myself | cut(ting)?\s+myself
)\b""", re.IGNORECASE | re.VERBOSE)


def urgent_message(text: Optional[str]) -> Optional[str]:
    """Return the message to show before anything else, or None if no red flag matched."""
    if not text:
        return None
    messages = []
    if _CRISIS.search(text):
        messages.append(CRISIS_MESSAGE)
    if _EMERGENCY.search(text):
        messages.append(EMERGENCY_MESSAGE)
    return " ".join(messages) or None
