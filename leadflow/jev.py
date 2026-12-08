"""Experimental extractor backed by TypeSafe's Jev (a "System One" structured-decision model).

Instead of asking an LLM to generate JSON, every qualification field is asked as a typed
Choice question; Jev returns the chosen option plus calibrated probabilities and a
confidence. Answers are mapped onto the same `Extraction` schema, so the deterministic
rubric, router and guardrails stay exactly as they are and the eval is a fair comparison.

Trade-off vs the LLM extractor: Jev cannot invent free-text values (answers are fixed
options), but it returns no verbatim quotes, so the evidence check cannot run. Instead, any
answer below Jev's own confidence threshold is treated as unknown.
"""
import json
import time
from typing import Any, Callable, Dict, Optional, Tuple

from leadflow.extractor import ExtractionError
from leadflow.llm import LLMError, LLMFatalError, _post_json
from leadflow.models import Extraction, ExtractionResult, Intent, ServiceCategory

QUESTION_SET_VERSION = "jq2"

SERVICE_CRITERIA = {
    "website": "A website, landing page, online store / ecommerce site, Shopify or WordPress site",
    "mobile_app": "An Android, iOS or cross-platform mobile app",
    "digital_marketing": "SEO, Google/Meta ads, social media or Instagram marketing, branding, lead generation",
    "ai_automation": "Chatbots, WhatsApp bots, AI agents, workflow or process automation (e.g. invoices, CRM workflows)",
    "cloud_devops": "AWS/Azure/GCP, cloud migration, servers, hosting, DevOps, Kubernetes",
    "custom_software": "Custom software: ERP, CRM, dashboards, portals, billing or inventory systems",
    "other": "A request for something this agency does not sell: device or laptop repair, hardware, "
             "logo or print design, furniture, loans, insurance, catering",
    "none": "No product or service request is stated (greetings, emojis, 'interested', price asked with no subject)",
}
INTENT_CRITERIA = {
    "purchase": "Wants, asks about, or asks the price of a service, even if vague "
                "('how much for a website?', 'do you make apps?', 'website chahiye')",
    "exploring": "ONLY when the sender explicitly says they are just browsing, checking, curious or have no plans",
    "student_or_job": "Student, college project, internship, job seeker, or asking if the agency is hiring",
    "spam": "A vendor pitching their own services, crypto, follower selling, backlinks, links",
    "support": "An existing customer reporting a problem with work already delivered",
    "unclear": "Greeting, one word, emoji only, or no identifiable request",
}
BUDGET_CRITERIA = {
    "high": "Stated budget of 1 lakh INR (100,000) or more. 1 lakh = 100,000; 1 crore = 10,000,000; "
            "USD x85; EUR x90. Examples: '2 lakh', '5L', '$10k', '20 000 euros', '8,00,000'",
    "mid": "Stated budget from 30,000 up to (not including) 1 lakh INR. Examples: '50k', '60k per month', '40-50 thousand'",
    "low": "Stated budget below 30,000 INR. Examples: '25k per month', '500 rupees'",
    "not_stated": "No budget amount is stated, or it is 'flexible' / 'not sure' / 'decide later'",
}
TIMELINE_CRITERIA = {
    "within_30_days": "Wants to start or launch within about a month: ASAP, urgent, this week, next week, "
                      "'in 3 weeks', 'jaldi', 'start this week'",
    "within_90_days": "Within roughly 1 to 3 months: 'next month', 'agle mahine', 'in 2 months', 'around 3 months'",
    "within_180_days": "Roughly 3 to 6 months: 'in 4 months', 'next few months'",
    "no_rush": "More than about 6 months away or explicitly no rush: 'next year', 'before Diwali next year', 'someday'",
    "not_stated": "No timing is stated",
}
DECISION_CRITERIA = {
    "yes": "The sender owns, founded, runs or directs the business (owner, founder, CEO, CTO, director, "
           "principal, proprietor, 'my clinic', 'apne gym', 'our family bakery')",
    "no": "The sender is clearly not the decision-maker (an employee collecting quotes, 'my manager asked me', intern)",
    "unknown": "The sender's role is not stated or cannot be inferred",
}

QUESTIONS: Dict[str, Dict[str, Any]] = {
    "service_category": {"type": "choice", "criteria": SERVICE_CRITERIA,
                         "instructions": "Which service is this sales enquiry to a tech-services agency asking about?"},
    "intent": {"type": "choice", "criteria": INTENT_CRITERIA,
               "instructions": "What is the sender's intent in contacting the agency?"},
    "budget": {"type": "choice", "criteria": BUDGET_CRITERIA,
               "instructions": "Which budget range does the sender explicitly state? Do not guess from company size."},
    "timeline": {"type": "choice", "criteria": TIMELINE_CRITERIA,
                 "instructions": "When does the sender want to start or launch?"},
    "decision_maker": {"type": "choice", "criteria": DECISION_CRITERIA,
                       "instructions": "Is the sender the person who can approve buying this service?"},
    "hinglish": {"type": "noul", "instructions": "The message mixes Hindi words written in Latin script with English"},
}

# jq2: same questions, but every example phrase is generic. jq1 accidentally reused phrases
# from the eval dataset (test-set leakage), so its scores are not trustworthy.
QUESTIONS_JQ2: Dict[str, Dict[str, Any]] = {
    "service_category": {"type": "choice", "instructions": QUESTIONS["service_category"]["instructions"], "criteria": {
        "website": "A website, landing page, online store / ecommerce site, Shopify or WordPress site",
        "mobile_app": "An Android, iOS or cross-platform mobile app",
        "digital_marketing": "SEO, paid ads, social media marketing, branding, lead generation",
        "ai_automation": "Chatbots, messaging bots, AI agents, workflow or back-office process automation",
        "cloud_devops": "Cloud platforms, migration, servers, hosting, DevOps",
        "custom_software": "Custom business software such as ERP, CRM, dashboards, portals, internal tools",
        "other": "A request for something a software/marketing agency does not sell (physical goods, "
                 "repairs, printing, finance, events)",
        "none": "No product or service request is stated",
    }},
    "intent": {"type": "choice", "instructions": QUESTIONS["intent"]["instructions"], "criteria": {
        "purchase": "Wants, asks about, or asks the price of a service, even if vague "
                    "(e.g. 'what do you charge for an app?', 'can you build an online store?', 'app banwana hai')",
        "exploring": "ONLY when the sender explicitly says they are just browsing, curious or have no plans",
        "student_or_job": "Student work, academic project, internship, or job seeking",
        "spam": "A vendor pitching their own services, crypto, follower selling, link schemes",
        "support": "An existing customer reporting a problem with work already delivered",
        "unclear": "Greeting, a single word, emoji only, or no identifiable request",
    }},
    "budget": {"type": "choice", "instructions": QUESTIONS["budget"]["instructions"], "criteria": {
        "high": "Stated budget of 1 lakh INR (100,000) or more. 1 lakh = 100,000; 1 crore = 10,000,000; "
                "USD x85; EUR x90. e.g. '4.5 lakh', '$4,000'",
        "mid": "Stated budget from 30,000 up to (not including) 1 lakh INR, e.g. '75k'",
        "low": "Stated budget below 30,000 INR, e.g. '15k', '8000 rupees'",
        "not_stated": "No budget amount is stated, or it is undecided / flexible",
    }},
    "timeline": {"type": "choice", "instructions": QUESTIONS["timeline"]["instructions"], "criteria": {
        "within_30_days": "Start or launch within about a month, e.g. 'as soon as possible', 'right away', 'within 10 days'",
        "within_90_days": "Within roughly 1 to 3 months, e.g. 'in 6 weeks', 'by the end of next month'",
        "within_180_days": "Roughly 3 to 6 months away, e.g. 'in 5 months', 'later this half-year'",
        "no_rush": "More than about 6 months away or explicitly no hurry, e.g. 'sometime next year', 'no hurry'",
        "not_stated": "No timing is stated",
    }},
    "decision_maker": {"type": "choice", "instructions": QUESTIONS["decision_maker"]["instructions"], "criteria": {
        "yes": "The sender owns, founded, runs or heads the business or institution "
               "(e.g. owner, founder, CEO, head of the organisation, 'my salon', 'hamari company')",
        "no": "The sender is clearly not the decision-maker (an employee gathering quotes for a boss, an intern)",
        "unknown": "The sender's role is not stated or cannot be inferred",
    }},
    "hinglish": QUESTIONS["hinglish"],
}
QUESTION_SETS = {"jq1": QUESTIONS, "jq2": QUESTIONS_JQ2}

# Representative values so the existing tier-based rubric can be reused unchanged.
BUDGET_VALUE = {"high": 150000, "mid": 50000, "low": 10000, "not_stated": None}
TIMELINE_VALUE = {"within_30_days": 14, "within_90_days": 60, "within_180_days": 135,
                  "no_rush": 365, "not_stated": None}
DECISION_VALUE = {"yes": True, "no": False, "unknown": None}


class JevClient:
    URL = "https://api.typesafe.ai/v1/systemone"

    def __init__(self, api_key: str, model: str = "jev-latest", timeout_s: float = 20.0):
        if not api_key:
            raise ValueError("TYPESAFE_API_KEY is required for JevClient")
        self._api_key = api_key
        self.model = model
        self._timeout = timeout_s

    def ask(self, state: str, questions: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        body = {"state": state, "model": self.model, "questions": questions}
        headers = {"authorization": "Bearer " + self._api_key, "content-type": "application/json"}
        return _post_json("typesafe", self.URL, body, headers, self._timeout)


def _choice(answers: Dict[str, Any], key: str, min_conf: float, unknown: str) -> Tuple[str, float]:
    """Return (option, confidence); options Jev itself is unsure about become `unknown`."""
    answer = answers.get(key) or {}
    option, conf = answer.get("choice", unknown), float(answer.get("confidence", 0.0))
    return (option if conf >= min_conf else unknown), conf


class JevExtractor:
    def __init__(self, client: JevClient, min_answer_confidence: float = 0.5, attempts: int = 3,
                 sleeper: Callable[[float], None] = time.sleep, question_set: str = QUESTION_SET_VERSION):
        if question_set not in QUESTION_SETS:
            raise ValueError("unknown Jev question set: " + question_set)
        self._questions = QUESTION_SETS[question_set]
        self.prompt_version = question_set
        self.name = "jev:" + question_set
        self._client = client
        self._min_conf = min_answer_confidence
        self._attempts = attempts
        self._sleep = sleeper

    def _ask(self, text: str) -> Tuple[Dict[str, Any], int]:
        last_error = "no attempt"
        for attempt in range(self._attempts):
            try:
                return self._client.ask(text, self._questions), attempt + 1
            except LLMFatalError as exc:
                raise ExtractionError("jev fatal: {}".format(exc), attempt + 1)
            except LLMError as exc:
                last_error = str(exc)
                self._sleep(0.5 * (2 ** attempt))
        raise ExtractionError("jev exhausted ({})".format(last_error), self._attempts)

    def to_extraction(self, answers: Dict[str, Any], text: str) -> Tuple[Extraction, Dict[str, float]]:
        service, c_service = _choice(answers, "service_category", 0.0, "none")  # keep best guess
        intent, c_intent = _choice(answers, "intent", self._min_conf, "unclear")
        budget, c_budget = _choice(answers, "budget", self._min_conf, "not_stated")
        timeline, c_timeline = _choice(answers, "timeline", self._min_conf, "not_stated")
        decision, c_decision = _choice(answers, "decision_maker", self._min_conf, "unknown")
        hinglish = float((answers.get("hinglish") or {}).get("noul", 0.0)) >= 0.5
        extraction = Extraction(
            need=text[:200] if service not in ("none", "other") else None,
            service_category=ServiceCategory(service),
            budget_inr=BUDGET_VALUE.get(budget),
            timeline_days=TIMELINE_VALUE.get(timeline),
            is_decision_maker=DECISION_VALUE.get(decision),
            intent=Intent(intent),
            language="hinglish" if hinglish else "en",
        )
        confidences = {"service_category": c_service, "intent": c_intent, "budget": c_budget,
                       "timeline": c_timeline, "decision_maker": c_decision}
        return extraction, confidences

    def extract(self, text: str) -> ExtractionResult:
        data, attempts = self._ask(text)
        answers = data.get("answers") or {}
        try:
            extraction, confidences = self.to_extraction(answers, text)
        except ValueError as exc:  # an option outside our enums would mean a contract change
            raise ExtractionError("jev answer not mappable: {}".format(exc), attempts)
        usage = data.get("usage") or {}
        uncertain = [k for k, c in confidences.items() if k != "service_category" and c < self._min_conf]
        return ExtractionResult(
            extraction=extraction,
            extractor=self.name,
            model=data.get("model", self._client.model),
            prompt_version=self.prompt_version,
            attempts=attempts,
            dropped_fields=uncertain,
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
            raw_output=json.dumps({"answers": answers, "confidences": confidences}),
        )
