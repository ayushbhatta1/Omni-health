"""Clinical-safety text shared by every response that carries an assessment.

The red-flag check is a deliberately broad keyword screen. It runs before any
model so that someone describing an emergency is told to get help right away,
even when the models are missing. It is not a triage tool: it can miss
phrasings. Input is normalised first (NFKC, curly apostrophes and quotes made
straight, lowercase, spaces and tabs collapsed, line breaks kept) so "can’t
breathe" and "cant breathe" match too. An emergency phrase directly preceded by
"no", "not", "denies" or "denied" on the same line ("no chest pain") is
skipped; any other negation still flags, which errs on the side of telling
someone to get help. A negation on an earlier line never counts, so a
checklist like "Fever: no" followed by "Chest pain: yes" still flags. Crisis language is never
skipped for negation.
"""
import re
import unicodedata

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
    chest\s+(hurts|is\s+hurting|hurting) | heart\s+attack |
    (difficulty|trouble|struggling|hard)\s+(to\s+)?breath(e|ing) |
    (can'?t|cannot|can\s+not|couldn'?t|could\s+not)\s+breathe? |
    short(ness)?\s+of\s+breath | not\s+breathing | gasping |
    (isn'?t|is\s+not|stopped|no\s+longer)\s+breathing | unable\s+to\s+breathe? |
    face\s+(is\s+)?droop(ing|y|s)? | drooping\s+face | slurr(ed|ing)\s+(speech|words) |
    (having|had|has|signs\s+of|symptoms\s+of)\s+(a\s+)?stroke | stroke\s+(symptoms|signs) |
    (is\s+(this|it|that)|could\s+be|might\s+be|may\s+be)\s+a\s+
    stroke(?![ \t]+of[ \t]+(luck|genius)\b) |
    sudden\s+(numbness|weakness) |
    seizures? | seizing | having\s+a\s+seizure |
    (severe|heavy|uncontrolled|profuse)\s+bleeding | bleeding\s+(heavily|badly|a\s+lot) |
    (won'?t|will\s+not|doesn'?t|does\s+not)\s+stop\s+bleeding |
    bleeding\s+(that\s+)?(won'?t|will\s+not)\s+stop |
    unconscious | unresponsive | passed\s+out | lost\s+consciousness |
    (won'?t|will\s+not)\s+wake\s+up | not\s+waking(\s+up)? |
    (can'?t|cannot|can\s+not|couldn'?t|could\s+not)\s+wake\s+(?!up\b|myself\b)\w+ |
    anaphyla\w* | throat\s+(is\s+)?(closing|swelling|swollen) | swollen\s+(throat|tongue) |
    tongue\s+(is\s+)?swelling | severe\s+allergic\s+reaction | overdos\w* |
    (can'?t|cannot|can\s+not|couldn'?t|could\s+not)\s+feel\s+my\s+\w+ |
    \w+\s+(went|is|feels|felt|has\s+gone|going)\s+numb |
    (cough(ed|ing|s)?|vomit(ed|ing|s)?|throw(ing|s)?\s+up|threw\s+up|spit(ting)?\s+up)
        \s+(up\s+)?blood |
    faint(ed|ing) | choking(?!\s+up\b) |
    (he|she|they|i|we|someone|somebody|mom|mum|dad|mother|father|son|daughter|wife|husband|
        partner|baby|child|kid|friend|brother|sister|grandma|grandpa|grandmother|grandfather|
        patient|man|woman)\s+(has\s+|have\s+|had\s+|just\s+|suddenly\s+)?collaps(ed|es|ing) |
    (has|have|just)\s+collapsed | collapsed\s+and |
    (hard|difficult)\s+time\s+breathing |
    (can'?t|cannot|can\s+not|couldn'?t|could\s+not)\s+catch\s+(my|his|her|their)\s+breath |
    tight\s+chest | pressure\s+in\s+(my|the|his|her|their)\s+chest |
    tightness\s+in\s+(my|the|his|her|their)\s+chest |
    chest\s+(feels|is)\s+(so\s+|very\s+|really\s+)?tight |
    (lips|face|skin)\s+(is\s+|are\s+)?(turning|turned|going)\s+blue |
    turn(ing|ed)\s+blue | (lips|face|skin)\s+(is\s+|are\s+)?blue | blue\s+(lips|face) |
    (it'?s|it\s+is|that'?s)\s+a\s+stroke(?![ \t]+of[ \t]+(luck|genius)\b) |
    worst\s+headache | took\s+too\s+many\s+(pills|tablets) |
    (taken|swallowed)\s+too\s+many\s+(pills|tablets)
)\b""", re.VERBOSE)

_CRISIS = re.compile(r"""\b(
    suicid\w* | kill(ing)?\s+(myself|himself|herself|themselves|themself) |
    end(ing)?\s+my\s+(own\s+)?life | take\s+my\s+(own\s+)?life |
    (wanna|want(s|ed)?\s+to)\s+die | better\s+off\s+dead | self[\s-]?harm\w* |
    harm(ing)?\s+(myself|himself|herself|themselves|themself) |
    (wanna|wants?|wanting|going|gonna|thinking\s+about|keep|urges?|plan|planning)(\s+to)?\s+
        (hurt(ing)?|cut(ting)?|harm(ing)?)\s+(myself|himself|herself|themselves|themself) |
    wish\s+i\s+(was|were)\s+dead | hang(ing)?\s+(myself|himself|herself|themselves|themself) |
    (don'?t|do\s+not|no\s+longer)\s+want\s+to\s+(live|be\s+alive) |
    end\s+it\s+all | no\s+reason\s+to\s+live
)\b""", re.VERBOSE)

_QUOTES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u02bc": "'", "\uff07": "'",
                         "\u201c": '"', "\u201d": '"'})
_NEGATED = re.compile(r"\b(no|not|denies|denied) $")
_SPACES = re.compile(r"[ \t]+")


def _normalise(text: str) -> str:
    """Lowercase and collapse spaces and tabs, keeping one line break between lines."""
    text = unicodedata.normalize("NFKC", text).translate(_QUOTES).lower()
    lines = (_SPACES.sub(" ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def _has_emergency(text: str) -> bool:
    """True if an emergency phrase matches that isn't directly negated on its own line."""
    for m in _EMERGENCY.finditer(text):
        line_before = text[text.rfind("\n", 0, m.start()) + 1:m.start()]
        if not _NEGATED.search(line_before):
            return True
    return False


def urgent_message(text: str | None) -> str | None:
    """Return the message to show before anything else, or None if no red flag matched."""
    if not text:
        return None
    text = _normalise(text)
    messages = []
    if _CRISIS.search(text):
        messages.append(CRISIS_MESSAGE)
    if _has_emergency(text):
        messages.append(EMERGENCY_MESSAGE)
    return " ".join(messages) or None
