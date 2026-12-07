"""Deterministic rule-based extractor.

Two jobs: (1) degraded-mode fallback when every LLM call fails, so leads are never lost;
(2) a zero-cost baseline variant in the eval harness. It is intentionally simple and its
weaknesses (paraphrase, sarcasm, unusual phrasing) show up honestly in the eval report.
"""
import re
from typing import Optional, Tuple

from leadflow.models import Extraction, Intent, ServiceCategory

USD_TO_INR = 85
UNIT_MULTIPLIER = {
    "k": 1000, "thousand": 1000, "l": 100000, "lac": 100000, "lacs": 100000,
    "lakh": 100000, "lakhs": 100000, "cr": 10000000, "crore": 10000000, "crores": 10000000,
}
NUM = r"(\d+(?:[.,]\d+)*)"
UNIT = r"(k|thousand|lakhs?|lacs?|l|cr|crores?)\b"
BUDGET_PATTERNS = [
    re.compile(r"(?:₹|rs\.?|inr)\s*" + NUM + r"\s*(?:" + UNIT + ")?", re.I),
    re.compile(r"\$\s*" + NUM + r"\s*(k)?\b", re.I),
    re.compile(NUM + r"\s*" + UNIT, re.I),
    re.compile(r"budget\D{0,20}" + NUM, re.I),
]

TIMELINE_FIXED = [
    (r"\b(asap|urgent\w*|immediately|right away|jaldi|this week|is hafte)\b", 7),
    (r"\bnext week\b", 14),
    (r"\b(this month|end of (the )?month|is mahine)\b", 30),
    (r"\b(next month|agle mahine)\b", 45),
    (r"\b(next quarter)\b", 90),
    (r"\b(next year|no rush|not urgent|someday|no hurry)\b", 365),
]
TIMELINE_RELATIVE = re.compile(r"(\d+)\s*(?:-\s*\d+\s*)?(day|week|month|mahine|hafte)s?\b", re.I)
UNIT_DAYS = {"day": 1, "week": 7, "hafte": 7, "month": 30, "mahine": 30}

DM_YES = re.compile(
    r"\b(founder|co-?founder|owner|ceo|cto|coo|managing director|director|proprietor|"
    r"i run|i own|we own|my (own )?(business|company|startup|shop|store|clinic|restaurant|gym|salon|agency|firm)|"
    r"our (business|company|startup|shop|store|clinic|restaurant)|"
    r"mera (business|dukaan|shop)|meri (company|dukaan)|apn[ae] (business|gym|shop|dukaan|restaurant|clinic))\b",
    re.I,
)
DM_NO = re.compile(
    r"\b(my (boss|manager)|asked by my|on behalf of my (boss|manager)|i'?m an? (intern|employee)|"
    r"need (approval|to check with))\b",
    re.I,
)

SERVICE_KEYWORDS = [
    (ServiceCategory.AI_AUTOMATION, r"\b(automat\w*|chat ?bot|ai agent|\bai\b|whatsapp bot|workflow|llm)\b"),
    (ServiceCategory.MOBILE_APP, r"\b(mobile app|android|ios|app\b|application for (my|our)|apps?)\b"),
    (ServiceCategory.WEBSITE, r"\b(web ?site|landing page|e-?commerce|online store|shopify|wordpress|webpage|site)\b"),
    (ServiceCategory.DIGITAL_MARKETING, r"\b(seo|marketing|google ads|meta ads|social media|ads campaign|lead generation|branding)\b"),
    (ServiceCategory.CLOUD_DEVOPS, r"\b(aws|azure|gcp|cloud|devops|kubernetes|server migration|hosting)\b"),
    (ServiceCategory.CUSTOM_SOFTWARE, r"\b(software|erp|crm|portal|dashboard|billing system|inventory system)\b"),
    (ServiceCategory.OTHER, r"\b(repair|laptop|printer|furniture|loan|insurance|plumb\w*|catering)\b"),
]

SPAM = re.compile(
    r"\b(crypto|bitcoin|forex|buy followers|backlinks?|guest post|we offer|our agency offers|"
    r"earn money|click here|limited offer|seo services for your)\b|https?://",
    re.I,
)
STUDENT_OR_JOB = re.compile(
    r"\b(i am a student|i'?m a student|student here|college project|final year project|"
    r"internship|are you hiring|job opening|vacancy|my resume|my cv|fresher|assignment)\b",
    re.I,
)
EXPLORING = re.compile(
    r"\b(just browsing|just checking|just curious|just looking|only looking|maybe later|"
    r"no plans? yet|bas dekh raha)\b",
    re.I,
)
HINGLISH = re.compile(r"\b(hai|chahiye|karna|mujhe|kitna|bhai|banwana|banana|mera|apne|ke liye)\b", re.I)
CITIES = re.compile(
    r"\b(mumbai|delhi|bangalore|bengaluru|pune|hyderabad|chennai|kolkata|jaipur|ahmedabad|"
    r"lucknow|noida|gurgaon|gurugram|indore|chandigarh|kochi|surat)\b",
    re.I,
)
COMPANY = re.compile(r"\b(?:founder of|owner of|ceo of|from|at)\s+([A-Z][\w&]*(?:\s+[A-Z][\w&]*){0,3})")


def _to_number(raw: str) -> float:
    return float(raw.replace(",", ""))


def parse_budget(text: str) -> Tuple[Optional[int], Optional[str]]:
    for index, pattern in enumerate(BUDGET_PATTERNS):
        match = pattern.search(text)
        if not match:
            continue
        amount = _to_number(match.group(1))
        unit = (match.group(2) or "").lower() if match.lastindex and match.lastindex >= 2 else ""
        if index == 1:  # USD
            amount *= 1000 if unit == "k" else 1
            amount *= USD_TO_INR
        else:
            amount *= UNIT_MULTIPLIER.get(unit, 1)
        if index == 3 and amount < 1000:
            continue  # "budget for 2 pages" is not a budget
        return int(amount), match.group(0).strip()
    return None, None


def parse_timeline(text: str) -> Tuple[Optional[int], Optional[str]]:
    for pattern, days in TIMELINE_FIXED:
        match = re.search(pattern, text, re.I)
        if match:
            return days, match.group(0)
    match = TIMELINE_RELATIVE.search(text)
    if match:
        return int(match.group(1)) * UNIT_DAYS[match.group(2).lower()], match.group(0)
    return None, None


def _service(text: str) -> ServiceCategory:
    for category, pattern in SERVICE_KEYWORDS:
        if re.search(pattern, text, re.I):
            return category
    return ServiceCategory.NONE


def _intent(text: str, service: ServiceCategory) -> Intent:
    if SPAM.search(text):
        return Intent.SPAM
    if STUDENT_OR_JOB.search(text):
        return Intent.STUDENT_OR_JOB
    if EXPLORING.search(text):
        return Intent.EXPLORING
    if service != ServiceCategory.NONE:
        return Intent.PURCHASE
    return Intent.UNCLEAR


def heuristic_extract(text: str) -> Extraction:
    text = text or ""
    service = _service(text)
    budget, budget_text = parse_budget(text)
    days, timeline_text = parse_timeline(text)
    dm_no, dm_yes = DM_NO.search(text), DM_YES.search(text)
    is_dm = False if dm_no else (True if dm_yes else None)
    company = COMPANY.search(text)
    city = CITIES.search(text)
    return Extraction(
        need=text[:200] if service != ServiceCategory.NONE else None,
        service_category=service,
        budget_inr=budget,
        budget_text=budget_text,
        timeline_days=days,
        timeline_text=timeline_text,
        is_decision_maker=is_dm,
        role_text=(dm_no or dm_yes).group(0) if (dm_no or dm_yes) else None,
        company=company.group(1)[:120] if company else None,
        location=city.group(0) if city else None,
        intent=_intent(text, service),
        language="hinglish" if HINGLISH.search(text) else "en",
    )
