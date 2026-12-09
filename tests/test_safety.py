"""Red-flag guard: normalisation, added phrases and simple negation."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import safety  # noqa: E402


@pytest.mark.parametrize("text", [
    "I think I'm having a heart attack",
    "his face is drooping",
    "she has slurred speech",
    "possible stroke symptoms",
    "my son is having a seizure",
    "she had a seizure an hour ago",
    "my chest hurts",
    "chest pain since lunch",
    "a lot of chest pressure",
    "I can't breathe",
    "I cant breathe",
    "I cannot breathe",
    "I can not breathe",
    "I can't breath",
    "the cut won't stop bleeding",
    "the cut wont stop bleeding",
    "I think I took an overdose",
    "he is unconscious",
    "she passed out and is not waking up",
    "  MY   CHEST\tHURTS  ",
    "ＣＨＥＳＴ ＰＡＩＮ",  # full-width "CHEST PAIN"
    "I can't feel my left arm",
    "I cannot feel my legs",
    "my face went numb",
    "my arm is numb",
    "my leg feels numb",
    "he is coughing up blood",
    "I coughed up blood this morning",
    "she is vomiting blood",
    "I've been throwing up blood",
    "she fainted at work",
    "keeps fainting",
    "he collapsed in the kitchen",
    "my toddler is choking",
    "I'm having a hard time breathing",
    "I can't catch my breath",
    "I have a tight chest",
    "tightness in my chest",
    "my chest feels tight",
    "my chest is tight",
    "his lips are turning blue",
    "her face is turning blue",
    "worst headache of my life",
    "the worst headache I've ever had",
    "I took too many pills",
    "he isn't breathing",
    "he isn’t breathing",
    "the baby is not breathing",
    "she stopped breathing",
    "they're no longer breathing",
    "someone is not breathing",
    "I'm unable to breathe",
    "I can't wake him up",
    "I can’t wake my son",
    "I cannot wake her",
    "we couldn't wake them up",
    "pressure in my chest",
    "a lot of pressure in the chest",
    "I think she is having a stroke",
    "he had a stroke",
    "signs of a stroke",
    "is this a stroke",
    "she collapsed",
    "my dad collapsed at dinner",
    "he has collapsed",
    "she just collapsed",
    "someone collapsed on the bus",
    "collapsed and won't respond",
    "he can't stop choking",
    "my baby is turning blue",
    "his lips are blue",
    "blue lips",
    "I think it's a stroke",
    "could be a stroke of some kind",
    "I think it’s a stroke",
])
def test_emergency_phrases_flag(text):
    assert safety.urgent_message(text) == safety.EMERGENCY_MESSAGE


@pytest.mark.parametrize("text", [
    "I don't want to live anymore",
    "I dont want to live",
    "I want to die",
    "I want to kill myself",
    "I feel suicidal",
    "I just want to end it all",
    "there's no reason to live",
    "I wish I was dead",
    "I wish I were dead",
    "I want to hang myself",
    "thinking about hanging myself",
    "I want to hurt myself",
    "I’m going to hurt myself",
    "I'm gonna cut myself",
    "I keep cutting myself",
    "I've been thinking about hurting myself",
    "I have an urge to cut myself",
    "I'm planning to harm myself",
    "I self-harm",
    "I wanna die",
    "she wants to die",
    "I've wanted to die",
    "my son wants to kill himself",
    "they said they'd kill themselves",
    "I wanna hurt myself",
])
def test_crisis_phrases_flag(text):
    assert safety.CRISIS_MESSAGE in safety.urgent_message(text)


@pytest.mark.parametrize("apostrophe", ["’", "‘", "ʼ", "＇", "'", ""])
@pytest.mark.parametrize("template,expected", [
    ("I can{}t breathe", "EMERGENCY_MESSAGE"),
    ("it won{}t stop bleeding", "EMERGENCY_MESSAGE"),
    ("I don{}t want to live", "CRISIS_MESSAGE"),
    ("I can{}t feel my hand", "EMERGENCY_MESSAGE"),
    ("I can{}t catch my breath", "EMERGENCY_MESSAGE"),
])
def test_apostrophe_variants(apostrophe, template, expected):
    message = safety.urgent_message(template.format(apostrophe))
    assert message and getattr(safety, expected) in message


@pytest.mark.parametrize("text", [
    "no chest pain today",
    "patient denies chest pain",
    "no heart attack in the family",
    "mild seasonal sneezing",
    "a small bruise on my knee",
    "breathing exercises help me relax",
    "headache after a long shift",
    "mild headache",
    "a mild headache since this morning",
    "slight cough with clear phlegm",
    "I feel tired after work",
    "no chest tightness",
    "I hurt myself at the gym",
    "I cut myself cooking",
    "I cut myself shaving",
    "what a stroke of luck",
    "that's a stroke of luck",
    "it's a stroke of genius",
    "is this a stroke of luck",
    "my swim stroke feels weak",
    "my tent collapsed",
    "the bridge collapsed",
    "I got choked up at the wedding",
    "I'm choking up a bit",
    "I can't wake up early anymore",
    "blueberry pie",
    "feeling blue today",
])
def test_non_urgent_text_is_not_flagged(text):
    assert safety.urgent_message(text) is None


def test_negation_only_skips_the_negated_phrase():
    assert safety.urgent_message("no chest pain but slurred speech") == safety.EMERGENCY_MESSAGE
    # Crisis language is never skipped for negation
    assert safety.CRISIS_MESSAGE in safety.urgent_message("I'm not suicidal but I want to die")


@pytest.mark.parametrize("text", [
    "Fever: no\nChest pain: yes",
    "Fever: no\r\nShortness of breath: yes",
    "Headache: no\n\nSeizure: yes",
    "- no fever\n- chest pain",
    "denies fever\nslurred speech since this morning",
    "Cough: not really\nchest tightness",
    "no\nchest pain",  # the negation is on another line
    "Chest pain: no",  # a negation after the phrase is not trusted
])
def test_checklist_negation_does_not_cross_lines(text):
    assert safety.urgent_message(text) == safety.EMERGENCY_MESSAGE


@pytest.mark.parametrize("text", [
    "Cough: yes\nno chest pain",
    "Fever: yes\nPatient denies chest pain",
    "Sore throat: mild\n  no   shortness of breath",
])
def test_same_line_negation_still_skips(text):
    assert safety.urgent_message(text) is None
