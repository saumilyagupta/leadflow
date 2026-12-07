import pytest

from leadflow.heuristic import heuristic_extract, parse_budget, parse_timeline
from leadflow.models import Intent, ServiceCategory


@pytest.mark.parametrize(
    "text,expected",
    [
        ("budget is 2 lakh", 200000),
        ("around 1.5L", 150000),
        ("Rs 50,000 max", 50000),
        ("₹75000", 75000),
        ("we can spend 50k", 50000),
        ("$3000", 255000),
        ("1 cr project", 10000000),
        ("budget for 2 pages", None),
        ("no idea about cost", None),
    ],
)
def test_parse_budget(text, expected):
    assert parse_budget(text)[0] == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("need it ASAP", 7),
        ("launch in 3 weeks", 21),
        ("within 2 months", 60),
        ("agle mahine tak", 45),
        ("no rush at all", 365),
        ("sometime", None),
    ],
)
def test_parse_timeline(text, expected):
    assert parse_timeline(text)[0] == expected


def test_full_hot_message():
    ex = heuristic_extract("I'm the founder of Bloom Cafe in Pune. Need an ecommerce website, budget 3 lakh, ASAP")
    assert ex.service_category == ServiceCategory.WEBSITE
    assert ex.budget_inr == 300000
    assert ex.timeline_days == 7
    assert ex.is_decision_maker is True
    assert ex.location.lower() == "pune"
    assert ex.intent == Intent.PURCHASE


@pytest.mark.parametrize(
    "text,intent",
    [
        ("I am a student, need help with my college project website", Intent.STUDENT_OR_JOB),
        ("We offer cheap backlinks for your site", Intent.SPAM),
        ("just browsing your page", Intent.EXPLORING),
        ("hi", Intent.UNCLEAR),
    ],
)
def test_intents(text, intent):
    assert heuristic_extract(text).intent == intent


def test_hinglish_and_manager_not_decision_maker():
    hinglish = heuristic_extract("bhai apne gym ke liye app banwana hai")
    assert hinglish.service_category == ServiceCategory.MOBILE_APP
    assert hinglish.language == "hinglish"
    assert hinglish.is_decision_maker is True
    employee = heuristic_extract("my manager asked me to get quotes for a CRM")
    assert employee.is_decision_maker is False
