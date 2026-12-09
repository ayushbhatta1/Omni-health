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
])
def test_emergency_phrases_flag(text):
    assert safety.urgent_message(text) == safety.EMERGENCY_MESSAGE


@pytest.mark.parametrize("text", [
    "I don't want to live anymore",
    "I dont want to live",
    "I want to die",
    "I want to kill myself",
    "I feel suicidal",
])
def test_crisis_phrases_flag(text):
    assert safety.CRISIS_MESSAGE in safety.urgent_message(text)


@pytest.mark.parametrize("apostrophe", ["’", "‘", "ʼ", "＇", "'", ""])
@pytest.mark.parametrize("template,expected", [
    ("I can{}t breathe", "EMERGENCY_MESSAGE"),
    ("it won{}t stop bleeding", "EMERGENCY_MESSAGE"),
    ("I don{}t want to live", "CRISIS_MESSAGE"),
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
