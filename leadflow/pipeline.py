"""End-to-end orchestration: capture -> qualify -> store -> score -> act.

Plain Python on purpose: the flow is a linear pipeline with explicit branches, which is
easier to test, audit and explain than a graph framework at this size.
"""
import hashlib
import logging
import sqlite3
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from leadflow.config import Settings
from leadflow.delivery import Deliverer, SimulatedDeliverer, channel_for, deliver
from leadflow.extractor import ExtractionError, HeuristicExtractor, degraded_extraction
from leadflow.models import (
    Channel,
    Decision,
    ExtractionResult,
    LeadStatus,
    NormalizedLead,
    PrescreenResult,
    Route,
    ScoreResult,
    ServiceCategory,
)
from leadflow.normalize import lead_text, normalize
from leadflow.notify import Notifier, NullNotifier
from leadflow.policy import defer_reason, send_blocker
from leadflow.prescreen import prescreen, strip_injections
from leadflow.repository import LeadRecord, Repository
from leadflow.retry import retry
from leadflow.router import LeadContext, decide
from leadflow.scoring import score
from leadflow.state_machine import REQUALIFIABLE, transition
from leadflow.templates import build_slots, render

logger = logging.getLogger("leadflow.pipeline")
TRACE_LOGGER = logging.getLogger("leadflow.trace")
S = LeadStatus
CRM_RETRY_ON = (sqlite3.OperationalError,)


class PipelineResult(BaseModel):
    lead_id: Optional[str] = None
    idempotency_key: str
    duplicate_event: bool = False
    new_lead: bool = False
    status: Optional[str] = None
    band: Optional[str] = None
    points: Optional[int] = None
    confidence: Optional[float] = None
    route: Optional[str] = None
    reason: Optional[str] = None
    template: Optional[str] = None
    message_sent: bool = False
    extraction: Optional[Dict[str, Any]] = None
    extractor: Optional[str] = None
    injection_suspected: bool = False
    errors: List[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0


class Pipeline:
    def __init__(
        self,
        repo: Repository,
        settings: Optional[Settings] = None,
        extractor=None,
        deliverer: Optional[Deliverer] = None,
        sleeper: Optional[Callable[[float], None]] = None,
        clock: Optional[Callable[[], datetime]] = None,
        notifier: Optional[Notifier] = None,
    ):
        self.repo = repo
        self.settings = settings or Settings()
        self.extractor = extractor or HeuristicExtractor()
        self.deliverer = deliverer or SimulatedDeliverer()
        self._sleep = sleeper or time.sleep
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self.notifier = notifier or NullNotifier()

    # -- public API ----------------------------------------------------------------
    def process(self, source: str, payload: Dict[str, Any]) -> List[PipelineResult]:
        leads = normalize(source, payload, self.settings.default_country_code)
        return [self.process_lead(lead) for lead in leads]

    def process_lead(self, lead: NormalizedLead) -> PipelineResult:
        started = time.perf_counter()
        result = PipelineResult(idempotency_key=lead.idempotency_key)
        if not self.repo.claim_event(lead.idempotency_key):
            result.duplicate_event = True
            result.lead_id = self.repo.event_lead_id(lead.idempotency_key)
            result.route = Route.NO_ACTION.value
            result.reason = "duplicate webhook event ignored"
            return self._finish(result, started)
        try:
            lead_id, created = self._crm(lambda: self.repo.resolve_lead(lead))
        except CRM_RETRY_ON as exc:
            self.repo.release_event(lead.idempotency_key)
            self.repo.enqueue_error(None, "crm_write", str(exc), {"key": lead.idempotency_key})
            result.errors.append("crm_write: " + str(exc))
            return self._finish(result, started)
        self.repo.bind_event(lead.idempotency_key, lead_id)
        result.lead_id, result.new_lead = lead_id, created
        self._record_inbound(lead_id, lead, created)
        self._qualify_and_act(lead_id, lead, result)
        return self._finish(result, started)

    def finalize_unanswered(self) -> List[PipelineResult]:
        """Leads that never answered a clarifying question are scored conservatively."""
        results = []
        for record in self.repo.list_leads(S.AWAITING_REPLY):
            result = PipelineResult(idempotency_key="finalize:" + record.id, lead_id=record.id)
            started = time.perf_counter()
            self.repo.add_activity(record.id, "no_reply_finalised")
            self._run_decision(record.id, None, result, allow_clarify=False)
            results.append(self._finish(result, started))
        return results

    # -- stages --------------------------------------------------------------------
    def _crm(self, fn):
        return retry(fn, attempts=3, retry_on=CRM_RETRY_ON, base_delay_s=0.1, sleeper=self._sleep)

    def _record_inbound(self, lead_id: str, lead: NormalizedLead, created: bool) -> None:
        text = lead_text(lead)
        if text:
            self.repo.add_message(lead_id, lead.channel.value, text, lead.received_at)
        self.repo.add_activity(
            lead_id, "lead_created" if created else "inbound_merged",
            {"channel": lead.channel.value, "key": lead.idempotency_key},
        )

    def _qualify_and_act(self, lead_id: str, lead: NormalizedLead, result: PipelineResult) -> None:
        record = self.repo.get_lead(lead_id)
        pre = prescreen(lead_text(lead))
        result.injection_suspected = pre.injection_suspected
        self.repo.audit(lead_id, "prescreen", input_text=lead_text(lead), output=pre.model_dump(),
                        decision="injection_flagged" if pre.injection_suspected else None)
        if record.status == S.OPTED_OUT:
            self._no_action(lead_id, result, record.status, "lead previously opted out")
            return
        if record.status == S.HANDED_OVER and not pre.opt_out:
            self.repo.add_activity(lead_id, "inbound_for_human_owner", {"owner": record.owner})
            self._no_action(lead_id, result, record.status, "lead is owned by a human")
            return
        if record.status in REQUALIFIABLE:
            self._move(lead_id, record.status, [S.QUALIFYING])
        if pre.opt_out or pre.sensitive:
            self._apply_prescreen(lead_id, pre, result)
            return
        self._run_decision(lead_id, pre, result, allow_clarify=True)

    def _apply_prescreen(self, lead_id: str, pre: PrescreenResult, result: PipelineResult) -> None:
        empty_score = ScoreResult(band="cold", points=0, confidence=1.0, reason="prescreen", signals={})
        decision = decide(pre, empty_score, None, LeadContext(contact=None), self.settings)
        current = self.repo.get_lead(lead_id).status
        self._move(lead_id, current, [decision.target_status], owner=decision.owner)
        self.repo.audit(lead_id, "decision", decision=decision.route.value, action="none",
                        output={"reason": decision.reason})
        self._fill(result, decision, lead_id)
        self._notify_handover(lead_id, decision, result)

    def _notify_handover(self, lead_id: str, decision: Decision, result: PipelineResult) -> None:
        """Tell a human right away; a failing notifier must never fail the lead."""
        if result.status != S.HANDED_OVER.value:
            return
        summary = {"lead_id": lead_id, "owner": decision.owner, "route": decision.route.value,
                   "band": result.band, "reason": decision.reason}
        try:
            self.notifier.notify_handover(summary)
        except Exception as exc:
            logger.warning("handover notification failed for %s: %s", lead_id, type(exc).__name__)
            self.repo.add_activity(lead_id, "notify_failed", {"error": type(exc).__name__})
        else:
            self.repo.add_activity(lead_id, "handover_notified", {"owner": decision.owner})

    def _cache_key(self, text: str) -> str:
        name = getattr(self.extractor, "name", type(self.extractor).__name__)
        return hashlib.sha256((name + "|" + text).encode("utf-8")).hexdigest()

    def _cached(self, key: str) -> Optional[ExtractionResult]:
        raw = self.repo.cached_extraction(key)
        if raw is None:
            return None
        hit = ExtractionResult.model_validate_json(raw)
        return hit.model_copy(update={"input_tokens": 0, "output_tokens": 0, "raw_output": None})

    def _extract(self, lead_id: str, text: str, result: PipelineResult) -> ExtractionResult:
        """Identical text under the same extractor is never paid for twice; failures are never cached."""
        key = self._cache_key(text)
        cached = self._cached(key)
        if cached is not None:
            result.extractor = cached.extractor
            self.repo.audit(lead_id, "extraction", model=cached.model, prompt_version=cached.prompt_version,
                            input_text=text, decision="cache_hit",
                            output={"extraction": cached.extraction.model_dump(mode="json"),
                                    "extractor": cached.extractor, "dropped": cached.dropped_fields})
            return cached
        try:
            extracted = self.extractor.extract(text)
            if not extracted.used_fallback:  # a backup model's answer must not outlive the outage
                self.repo.cache_extraction(key, extracted.model_copy(update={"raw_output": None}).model_dump_json())
        except ExtractionError as exc:
            self.repo.enqueue_error(lead_id, "extraction", str(exc), {"attempts": exc.attempts})
            result.errors.append("extraction: " + str(exc))
            extracted = degraded_extraction(text)
        self.repo.audit(lead_id, "extraction", model=extracted.model,
                        prompt_version=extracted.prompt_version, input_text=text,
                        output={"extraction": extracted.extraction.model_dump(mode="json"),
                                "extractor": extracted.extractor, "attempts": extracted.attempts,
                                "dropped": extracted.dropped_fields})
        result.extractor = extracted.extractor
        result.input_tokens += extracted.input_tokens
        result.output_tokens += extracted.output_tokens
        return extracted

    def _run_decision(self, lead_id: str, pre: Optional[PrescreenResult], result: PipelineResult,
                      allow_clarify: bool) -> None:
        record = self.repo.get_lead(lead_id)
        text = "\n".join(strip_injections(m) for m in self.repo.messages(lead_id))
        extracted = self._extract(lead_id, text, result)
        ex = extracted.extraction
        scored = score(ex, Channel(record.channel), record.contact,
                       message_words=len(text.split()), dropped_fields=extracted.dropped_fields,
                       used_fallback=extracted.used_fallback)
        self._crm(lambda: self.repo.save_qualification(
            lead_id, ex.model_dump(mode="json"), scored.band.value, scored.points,
            scored.confidence, scored.reason, scored.signals, ex.company))
        ctx = LeadContext(contact=record.contact, clarifications_used=record.clarifications_used,
                          messages_sent=len(self.repo.sent_templates(lead_id)),
                          allow_clarify=allow_clarify)
        decision = decide(pre or PrescreenResult(), scored, ex, ctx, self.settings)
        result.extraction = ex.model_dump(mode="json")
        result.band, result.points, result.confidence = scored.band.value, scored.points, scored.confidence
        self._act(lead_id, record, decision, ex.service_category, result)

    def _act(self, lead_id: str, record: LeadRecord, decision: Decision,
             service: ServiceCategory, result: PipelineResult) -> None:
        path = status_path(decision.target_status)
        current = self.repo.get_lead(lead_id).status
        sent = False
        if decision.template:
            if path[0] == S.SCORED:  # log "scored" before the message so the activity timeline reads in order
                self._move(lead_id, current, [S.SCORED])
                current = S.SCORED
            sent, decision = self._send(lead_id, record, decision, service, current)
            path = status_path(decision.target_status)
        self._move(lead_id, current, path, owner=decision.owner)
        if decision.route == Route.CLARIFY and sent:
            self.repo.increment_clarifications(lead_id)
        self.repo.audit(lead_id, "decision", decision=decision.route.value,
                        action=decision.template if sent else "none",
                        output={"reason": decision.reason})
        result.message_sent = sent
        self._fill(result, decision, lead_id)
        self._notify_handover(lead_id, decision, result)

    def _send(self, lead_id: str, record: LeadRecord, decision: Decision,
              service: ServiceCategory, status: LeadStatus):
        blocker = send_blocker(status, decision.template, self.repo.sent_templates(lead_id), self.settings)
        channel = channel_for(record.contact)
        if blocker is None and channel is None:
            blocker = "no reachable channel"
        if blocker:
            self.repo.add_activity(lead_id, "send_blocked", {"template": decision.template, "why": blocker})
            return False, self._fallback_decision(decision, blocker)
        body = render(decision.template, build_slots(self.settings, record.contact.name, service))
        message_id = self.repo.enqueue_message(lead_id, decision.template, channel, body)
        if message_id is None:
            return False, decision
        held = defer_reason(decision.template, self.settings, self._clock())
        if held:
            self.repo.add_activity(lead_id, "message_deferred", {"template": decision.template, "why": held})
            return False, decision.model_copy(update={"target_status": S.SCORED,
                                                      "reason": decision.reason + " (deferred: " + held + ")"})
        ok = deliver(self.repo, self.deliverer, message_id, lead_id, channel, record.contact, body,
                     sleeper=self._sleep)
        self.repo.add_activity(lead_id, "message_sent" if ok else "message_failed",
                               {"template": decision.template, "channel": channel})
        if not ok:
            return False, self._fallback_decision(decision, "delivery failed")
        return True, decision

    def _fallback_decision(self, decision: Decision, why: str) -> Decision:
        """A hot lead we could not message must still reach a person; others keep their route."""
        if decision.route == Route.BOOK_MEETING and why != "template already sent to this lead":
            return Decision(route=Route.HUMAN_REVIEW, target_status=S.HANDED_OVER,
                            owner=self.settings.owner_sales, reason="hot lead, auto-message blocked: " + why)
        if decision.route == Route.CLARIFY:
            return Decision(route=Route.HUMAN_REVIEW, target_status=S.HANDED_OVER,
                            owner=self.settings.owner_review, reason="could not clarify: " + why)
        if why == "delivery failed":
            # Stay SCORED; delivery.retry_failed() completes the follow-up later.
            return decision.model_copy(update={"target_status": S.SCORED,
                                               "reason": decision.reason + " (delivery pending retry)"})
        return decision

    # -- helpers -------------------------------------------------------------------
    def _move(self, lead_id: str, current: LeadStatus, path: List[LeadStatus],
              owner: Optional[str] = None) -> None:
        status = current
        for target in path:
            if target == status:
                continue
            status = transition(status, target)
            self._crm(lambda: self.repo.set_status(lead_id, status, owner))
            self.repo.add_activity(lead_id, "status_changed", {"to": status.value})

    def _no_action(self, lead_id: str, result: PipelineResult, status: LeadStatus, why: str) -> None:
        self.repo.audit(lead_id, "decision", decision=Route.NO_ACTION.value, action="none",
                        output={"reason": why})
        result.route, result.reason, result.status = Route.NO_ACTION.value, why, status.value

    def _fill(self, result: PipelineResult, decision: Decision, lead_id: str) -> None:
        result.route = decision.route.value
        result.reason = decision.reason
        result.template = decision.template if result.message_sent else None
        result.status = self.repo.get_lead(lead_id).status.value

    @staticmethod
    def _finish(result: PipelineResult, started: float) -> PipelineResult:
        result.latency_ms = round((time.perf_counter() - started) * 1000, 2)
        trace = {
            "lead_id": result.lead_id, "route": result.route, "status": result.status, "band": result.band,
            "confidence": result.confidence, "extractor": result.extractor, "duplicate_event": result.duplicate_event,
            "latency_ms": result.latency_ms, "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens, "error_count": len(result.errors),
        }
        TRACE_LOGGER.info("lead_processed", extra={"trace": trace})
        return result


def status_path(target: LeadStatus) -> List[LeadStatus]:
    """Statuses to walk through from QUALIFYING to reach the target."""
    if target in (S.AWAITING_REPLY, S.OPTED_OUT):
        return [target]
    return [S.SCORED, target]
