"""Generate the SVG flowcharts used in docs/ (diagrams as code).

  python docs/diagrams/build_diagrams.py

Every diagram shares one visual vocabulary (see LEGEND): colour encodes *who acts*
(deterministic code, LLM, storage, a human, an outbound message, no action).
"""
from pathlib import Path
from typing import List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent
FONT = "Segoe UI, Helvetica, Arial, sans-serif"
TEXT = "#1F2933"
MUTED = "#52606D"
LINE = "#4A5568"

KINDS = {
    "source": ("#E6F0FD", "#3D6FC2"),
    "code": ("#EEF2F7", "#52637A"),
    "llm": ("#F1EAFB", "#7448C2"),
    "store": ("#FFF4DB", "#B7841A"),
    "human": ("#FDE8E5", "#C2483A"),
    "action": ("#E5F4EA", "#2E8049"),
    "terminal": ("#F2F2F2", "#8A8A8A"),
    "decision": ("#FFFFFF", "#B7841A"),
}
LEGEND = [
    ("source", "Inbound source"),
    ("code", "Deterministic code"),
    ("llm", "Model step (Jev / LLM)"),
    ("store", "Storage / queue"),
    ("human", "Human takes over"),
    ("action", "Automated message"),
    ("terminal", "No message / closed"),
]
CHAR_W = 0.56  # average glyph width as a fraction of font size (sans-serif)


class Svg:
    def __init__(self, name: str, width: int, height: int, title: str):
        self.name, self.w, self.h = name, width, height
        self.parts: List[str] = []
        self.warnings: List[str] = []
        self.parts.append(
            '<rect x="0" y="0" width="{}" height="{}" fill="#FFFFFF"/>'.format(width, height)
        )
        if title:
            self.text(24, 34, title, size=17, weight="700")

    # -- primitives --------------------------------------------------------------
    def text(self, x, y, s, size=13, weight="400", color=TEXT, anchor="start"):
        self.parts.append(
            '<text x="{}" y="{}" font-size="{}" font-weight="{}" fill="{}" text-anchor="{}">{}</text>'.format(
                x, y, size, weight, color, anchor, escape(s)))

    def _check(self, s: str, size: float, room: float, where: str) -> None:
        if len(s) * size * CHAR_W > room:
            self.warnings.append("{}: '{}' may overflow ({}px room)".format(where, s, int(room)))

    def box(self, x, y, w, h, kind, lines: Sequence[str], bold_first=True, size=13, radius=10, dashed=False):
        fill, stroke = KINDS[kind]
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        self.parts.append(
            '<rect x="{}" y="{}" width="{}" height="{}" rx="{}" fill="{}" stroke="{}" stroke-width="1.6"{}/>'.format(
                x, y, w, h, radius, fill, stroke, dash))
        line_h = size + 4
        top = y + h / 2 - (len(lines) - 1) * line_h / 2 + size * 0.35
        for i, line in enumerate(lines):
            weight = "700" if bold_first and i == 0 else "400"
            color = TEXT if (bold_first and i == 0) or len(lines) == 1 else MUTED
            self._check(line, size * (1.05 if weight == "700" else 1), w - 16, self.name)
            self.text(x + w / 2, round(top + i * line_h, 1), line, size=size, weight=weight,
                      color=color, anchor="middle")

    def arrow(self, points: Sequence[Tuple[float, float]], label: Optional[str] = None,
              label_at: Optional[Tuple[float, float]] = None, dashed=False, head=True, color=LINE):
        d = " ".join("{},{}".format(px, py) for px, py in points)
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        marker = ' marker-end="url(#arrow)"' if head else ""
        self.parts.append(
            '<polyline points="{}" fill="none" stroke="{}" stroke-width="1.6"{}{}/>'.format(d, color, dash, marker))
        if label:
            lx, ly = label_at or points[len(points) // 2]
            width = len(label) * 11.5 * CHAR_W + 10
            self.parts.append('<rect x="{}" y="{}" width="{}" height="17" rx="4" fill="#FFFFFF"/>'.format(
                round(lx - width / 2, 1), ly - 12, round(width, 1)))
            self.text(lx, ly, label, size=11.5, color=MUTED, anchor="middle")

    def band(self, x, y, w, h, label):
        self.parts.append('<rect x="{}" y="{}" width="{}" height="{}" rx="12" fill="#FAFBFC" stroke="#E1E5EA"/>'.format(x, y, w, h))
        self.text(x + 16, y + 26, label, size=13, weight="700", color=MUTED)

    def legend(self, x, y, cols=4, kinds: Optional[Sequence[str]] = None):
        items = [i for i in LEGEND if kinds is None or i[0] in kinds]
        for index, (kind, label) in enumerate(items):
            cx = x + (index % cols) * 170
            cy = y + (index // cols) * 24
            fill, stroke = KINDS[kind]
            self.parts.append('<rect x="{}" y="{}" width="16" height="12" rx="3" fill="{}" stroke="{}" stroke-width="1.4"/>'.format(cx, cy, fill, stroke))
            self.text(cx + 22, cy + 11, label, size=12, color=MUTED)

    def save(self) -> List[str]:
        head = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            'font-family="{font}" role="img">\n'
            '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
            'markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{line}"/>'
            '</marker></defs>\n').format(w=self.w, h=self.h, font=FONT, line=LINE)
        body = "\n".join(self.parts)
        (OUT / (self.name + ".svg")).write_text(head + body + "\n</svg>\n", encoding="utf-8")
        return self.warnings


# ---------------------------------------------------------------------------------
def end_to_end() -> Svg:
    s = Svg("01_end_to_end_flow", 1120, 1110, "End-to-end lead flow: capture → qualify → store → score → act")
    s.box(250, 56, 280, 56, "source", ["Instagram webhook", "DM · comment · lead form"])
    s.box(590, 56, 280, 56, "source", ["Website form webhook", "POST /webhooks/website"])
    s.arrow([(390, 112), (390, 132), (520, 132), (520, 150)])
    s.arrow([(730, 112), (730, 132), (600, 132), (600, 150)])

    steps = [
        ("code", ["1 · Normalise", "every source → one NormalizedLead schema"]),
        ("code", ["2 · Idempotency gate", "claim the webhook event key (DB primary key)"]),
        ("code", ["3 · Resolve lead (de-duplication)", "match email · phone (E.164) · IG id → one lead"]),
        ("code", ["4 · Prescreen rules (before any model)", "opt-out · sensitive · injection markers"]),
        ("llm", ["5 · Structured extraction", "Jev typed questions · gpt-4o-mini fallback"]),
        ("code", ["6 · Trust gate", "Jev: confidence < 0.5 → unknown · LLM: quote check"]),
        ("code", ["7 · Rubric scorer (pure function)", "band · points · confidence · reason"]),
        ("code", ["8 · Router + policy", "priority rules · state machine · message cap"]),
    ]
    ys = [150 + i * 92 for i in range(len(steps))]
    for (kind, lines), y in zip(steps, ys):
        s.box(360, y, 400, 58, kind, lines)
    for y in ys[:-1]:
        s.arrow([(560, y + 58), (560, y + 92)])

    s.box(800, ys[1], 290, 58, "terminal", ["Event already seen", "→ no action, nothing re-sent"])
    s.arrow([(760, ys[1] + 29), (800, ys[1] + 29)])
    s.box(800, ys[3] - 42, 290, 48, "terminal", ["Opt-out → opted_out", "never contacted again"])
    s.box(800, ys[3] + 26, 290, 48, "human", ["Complaint · legal · abuse · asks for human", "→ human queue, no auto message"], size=12)
    s.arrow([(760, ys[3] + 20), (780, ys[3] + 20), (780, ys[3] - 18), (800, ys[3] - 18)])
    s.arrow([(760, ys[3] + 38), (780, ys[3] + 38), (780, ys[3] + 50), (800, ys[3] + 50)])
    s.box(800, ys[4], 290, 58, "store", ["Jev and gpt-4o-mini both failed", "→ heuristic degraded mode + error queue"], size=12)
    s.arrow([(760, ys[4] + 29), (800, ys[4] + 29)])
    s.arrow([(945, ys[4] + 58), (945, ys[6] + 29), (760, ys[6] + 29)], label="score anyway (conf. −0.1)",
            label_at=(945, ys[5] + 34))

    s.box(30, ys[2], 280, 210, "store", ["SQLite CRM", "leads · identities", "messages · activity history",
                                         "audit log (PII masked)", "outbox · error queue",
                                         "status + owner per lead"])
    s.arrow([(360, ys[2] + 29), (310, ys[2] + 29)], dashed=True)
    s.arrow([(360, ys[6] + 29), (170, ys[6] + 29), (170, ys[2] + 210)], dashed=True,
            label="save score · status · audit", label_at=(260, ys[6] + 24))

    out_y = ys[-1] + 58 + 56
    s.arrow([(560, ys[-1] + 58), (560, out_y - 26)], head=False)
    s.arrow([(105, out_y - 26), (1015, out_y - 26)], head=False)
    outcomes = [
        ("action", ["Hot", "Google Meet booking link"]),
        ("action", ["Warm", "personalised template"]),
        ("action", ["Missing info", "one clarifying question"]),
        ("human", ["Needs a human", "support · near-hot", "low confidence"]),
        ("terminal", ["Cold", "nurture, no message"]),
        ("terminal", ["Disqualified", "park (closed)"]),
    ]
    for i, (kind, lines) in enumerate(outcomes):
        x = 20 + i * 182
        s.box(x, out_y, 170, 62, kind, lines, size=12.5)
        s.arrow([(x + 85, out_y - 26), (x + 85, out_y)])

    o_y = out_y + 62 + 34
    s.box(20, o_y, 534, 58, "action", ["9 · Outbox → delivery (3 retries)",
                                        "each template sent once per lead · failures → error queue"])
    for i in range(3):
        s.arrow([(105 + i * 182, out_y + 62), (105 + i * 182, o_y)])
    s.legend(600, o_y + 8, cols=3)
    return s


def routing() -> Svg:
    s = Svg("02_routing_decision", 980, 986, "Routing priority (leadflow/router.py): the first rule that matches wins")
    rows = [
        (["Lead asked to opt out?"], "terminal", ["Opt out", "status opted_out · no message"]),
        (["Sensitive?", "complaint · legal threat · abuse · asks for a human"], "human",
         ["Human queue immediately", "no automated message"]),
        (["Existing-customer issue?", "extractor says intent = support (any language, sarcasm)"], "human",
         ["Human queue immediately", "no automated message"]),
        (["Disqualified?", "spam · student / job seeker · out-of-scope request"], "terminal",
         ["Park", "status closed"]),
        (["Band = Hot?", "≥ 65 points, or urgent-buyer floor"], "action",
         ["Send Google Meet booking link", "if confidence < 0.5 → sales reviews first"]),
        (["Near-hot?", "Warm with 55–64 points"], "human", ["Sales review", "protects hot-lead recall"]),
        (["Missing need, or budget + timeline?", "not 'exploring' · reachable · max 1 round"], "action",
         ["One clarifying question", "status awaiting_reply"]),
        (["Confidence < 0.5?"], "human", ["Human review queue"]),
        (["Band = Warm?"], "action", ["Personalised warm follow-up"]),
    ]
    y0, step = 64, 86
    for i, (question, kind, result) in enumerate(rows):
        y = y0 + i * step
        s.box(40, y, 470, 58, "decision", question)
        s.box(600, y, 340, 58, kind, result)
        s.arrow([(510, y + 29), (600, y + 29)], label="yes", label_at=(555, y + 24))
        s.arrow([(275, y + 58), (275, y + step)], label="no", label_at=(296, y + 76))
    y_last = y0 + len(rows) * step
    s.box(40, y_last, 470, 50, "terminal", ["Otherwise (Cold)", "nurture list · no message"])
    s.text(40, y_last + 86, "Before any message is queued, policy.py blocks it if the lead opted out, is owned by a human,",
           size=12.5, color=MUTED)
    s.text(40, y_last + 104, "already received 3 automated messages, or already got this template. A blocked Hot lead goes to sales.",
           size=12.5, color=MUTED)
    s.legend(600, y_last + 8, cols=2, kinds=["human", "action", "terminal"])
    return s


def state_machine() -> Svg:
    s = Svg("03_lead_status_state_machine", 1060, 610, "Lead status flow (leadflow/state_machine.py): enforced in code, not prompts")
    s.parts.append('<g transform="translate(0,20)">')
    pill = dict(radius=23)
    s.box(30, 200, 110, 46, "code", ["new"], **pill)
    s.box(200, 200, 140, 46, "code", ["qualifying"], **pill)
    s.box(200, 360, 140, 46, "code", ["awaiting_reply"], **pill)
    s.box(420, 200, 120, 46, "code", ["scored"], **pill)
    s.box(640, 60, 170, 46, "action", ["follow_up_sent"], **pill)
    s.box(640, 160, 170, 46, "terminal", ["nurture"], **pill)
    s.box(640, 260, 170, 46, "human", ["handed_over"], **pill)
    s.box(640, 360, 170, 46, "terminal", ["closed"], **pill)
    s.box(420, 500, 170, 46, "terminal", ["opted_out"], **pill)

    s.arrow([(140, 223), (200, 223)])
    s.arrow([(340, 223), (420, 223)])
    s.arrow([(255, 246), (255, 360)], label="clarify", label_at=(232, 308))
    s.arrow([(290, 360), (290, 246)], label="reply", label_at=(312, 290))
    s.arrow([(340, 383), (480, 383), (480, 246)], label="no reply → finalise", label_at=(410, 378))
    s.arrow([(540, 223), (600, 223)], head=False)
    s.arrow([(600, 83), (600, 383)], head=False)
    for y in (83, 183, 283, 383):
        s.arrow([(600, y), (640, y)])
    s.arrow([(725, 306), (725, 360)], label="human closes", label_at=(770, 338))
    s.arrow([(270, 200), (270, 26 + 22), (880, 48), (880, 283), (810, 283)],
            label="sensitive → straight to a human", label_at=(575, 53))
    s.arrow([(690, 406), (690, 446), (170, 446), (170, 236), (200, 236)],
            label="new inbound message → re-qualify (from follow_up_sent · nurture · closed)", label_at=(430, 451))
    s.box(620, 486, 410, 74, "terminal", ["Any status except opted_out → opted_out", "when the lead opts out. opted_out is terminal:",
                                          "the lead is never contacted again."], size=12.5)
    s.arrow([(620, 523), (590, 523)], dashed=True)
    s.text(30, 575, "Illegal moves (e.g. new → follow_up_sent, handed_over → follow_up_sent) raise InvalidTransition.",
           size=12.5, color=MUTED)
    s.parts.append("</g>")
    return s


def reliability() -> Svg:
    s = Svg("04_reliability_failure_paths", 1120, 650, "Failure paths: nothing is lost, nothing is sent twice")
    s.band(20, 52, 1080, 228, "Extraction (Jev → gpt-4o-mini → heuristic)")
    s.box(200, 100, 170, 56, "llm", ["Jev (TypeSafe)", "typed Choice answers"])
    s.box(420, 100, 170, 56, "code", ["Answers usable?", "known option per field"], size=12.5)
    s.box(640, 100, 180, 56, "code", ["Confidence < 0.5", "→ field = unknown"], size=12.5)
    s.box(200, 196, 170, 56, "terminal", ["Timeout · 5xx · 429", "backoff 0.5 s × 2ⁿ"], size=12.5)
    s.box(420, 196, 400, 56, "llm", ["Fallback: gpt-4o-mini (prompt v3c)",
                                    "JSON → Pydantic → repair turn → evidence check"], size=12.5)
    s.box(870, 100, 210, 56, "code", ["Rubric scorer", "same for every extractor"])
    s.box(870, 196, 210, 56, "store", ["Heuristic degraded mode", "+ error queue · conf. −0.1"], size=12.5)
    s.arrow([(370, 128), (420, 128)])
    s.arrow([(590, 128), (640, 128)], label="yes", label_at=(615, 122))
    s.arrow([(820, 128), (870, 128)])
    s.arrow([(250, 156), (250, 196)], head=False, dashed=True, label="error", label_at=(226, 180))
    s.arrow([(320, 196), (320, 156)], label="retry", label_at=(344, 180))
    s.arrow([(505, 156), (505, 196)], label="no / 3 attempts / 401", label_at=(505, 182))
    s.arrow([(820, 210), (845, 210), (845, 142), (870, 142)], label="ok", label_at=(845, 176))
    s.arrow([(820, 238), (870, 238)], label="fails", label_at=(845, 232))

    s.band(20, 296, 1080, 120, "CRM writes")
    s.box(200, 336, 260, 56, "code", ["Write", "resolve lead · save score · set status"], size=12.5)
    s.box(520, 336, 200, 56, "code", ["Retry × 3", "on sqlite OperationalError"], size=12.5)
    s.box(800, 336, 280, 56, "store", ["Release event key + error queue", "the webhook can be replayed safely"], size=12.5)
    s.arrow([(460, 364), (520, 364)], label="error", label_at=(490, 354))
    s.arrow([(720, 364), (800, 364)], label="still failing", label_at=(760, 354))

    s.band(20, 432, 1080, 200, "Message delivery")
    s.box(200, 478, 170, 56, "store", ["Outbox row", "status pending"])
    s.box(420, 478, 170, 56, "code", ["Send", "3 retries + backoff"])
    s.box(640, 478, 200, 56, "action", ["Sent", "once per template"])
    s.box(420, 560, 170, 56, "store", ["Failed", "→ error queue"])
    s.box(640, 560, 260, 56, "code", ["Retry job", "skips opted-out / handed-over"], size=12.5)
    s.box(890, 478, 190, 56, "human", ["Hot lead not messaged", "→ handed to sales"], size=12.5)
    s.arrow([(370, 506), (420, 506)])
    s.arrow([(590, 506), (640, 506)], label="ok", label_at=(615, 500))
    s.arrow([(505, 534), (505, 560)])
    s.arrow([(590, 588), (640, 588)])
    s.arrow([(770, 560), (770, 534)], label="sent later", label_at=(805, 550))
    return s


def dedup() -> Svg:
    s = Svg("05_dedup_and_idempotency", 1060, 480, "De-duplication and idempotency: one person → one lead → one message")
    for x, label in ((30, "Incoming event"), (360, "Check (database constraints)"), (710, "Result")):
        s.text(x, 70, label, size=13, weight="700", color=MUTED)
    rows = [
        (["Instagram DM (IG id igsid_9)", "\"…ecommerce site, budget 3 lakh…", "email neha@bloom.in\""],
         ["Identities: email + IG id", "no existing match"],
         "action", ["New lead L1 · Hot", "booking link sent"]),
        (["Website form, same person", "email NEHA@bloom.in", "(different case, new channel)"],
         ["Email normalised → matches L1", "merge contact · append message", "re-score"],
         "terminal", ["Same lead L1", "booking template already sent", "→ no second message"]),
        (["Same website webhook", "delivered again (retry / replay)"],
         ["Event key web:s2", "already claimed (primary key)"],
         "terminal", ["No action", "no new lead · no message"]),
    ]
    for i, (event, check, kind, result) in enumerate(rows):
        y = 88 + i * 110
        s.box(30, y, 290, 80, "source", event, size=12.5)
        s.box(360, y, 310, 80, "code", check, size=12.5)
        s.box(710, y, 320, 80, kind, result, size=12.5)
        s.arrow([(320, y + 40), (360, y + 40)])
        s.arrow([(670, y + 40), (710, y + 40)])
    s.text(30, 434, "Guaranteed by constraints, not app logic: webhook_events PRIMARY KEY · lead_identities (kind, value) PRIMARY KEY ·",
           size=12.5, color=MUTED)
    s.text(30, 454, "outbox UNIQUE (lead_id, template). Tested with 5 sequential and 8 concurrent replays of the same webhook.",
           size=12.5, color=MUTED)
    return s


def eval_loop() -> Svg:
    s = Svg("06_evaluation_loop", 1060, 420, "Evaluation loop: measure → explain → change one thing → lock it with a test")
    s.box(30, 64, 250, 70, "store", ["Labelled dataset (82 leads)", "dev 41 (tuned) · holdout 41", "labels written before runs"], size=12.5)
    s.box(330, 64, 240, 70, "code", ["Run the full pipeline", "fresh DB · per variant", "× 3 runs (model variance)"], size=12.5)
    s.box(620, 64, 410, 70, "code", ["Metrics + report", "confusion matrix · P/R · hot recall · routing",
                                      "fields · dedup · injection · latency · cost"], size=12.5)
    s.box(760, 234, 270, 70, "human", ["Failure analysis", "which case · expected vs got", "root cause"], size=12.5)
    s.box(440, 234, 270, 70, "code", ["Change one thing", "a code rule or a prompt version"], size=12.5)
    s.box(120, 234, 270, 70, "action", ["Regression test", "named after the eval case"], size=12.5)
    s.arrow([(280, 99), (330, 99)])
    s.arrow([(570, 99), (620, 99)])
    s.arrow([(895, 134), (895, 234)])
    s.arrow([(760, 269), (710, 269)])
    s.arrow([(440, 269), (390, 269)])
    s.arrow([(255, 234), (255, 184), (450, 184), (450, 134)], label="re-run", label_at=(352, 179))
    s.text(30, 352, "Variants compared: heuristic · gpt-4o-mini + prompts v1–v3c · gpt-4o + v2/v3 · Jev (TypeSafe) jq1/jq2.",
           size=12.5, color=MUTED)
    s.text(30, 372, "Chosen: Jev jq2 (best on the 41-case holdout, ~6× faster, ~5× cheaper), gpt-4o-mini as fallback.",
           size=12.5, color=MUTED)
    return s


if __name__ == "__main__":
    problems = []
    for build in (end_to_end, routing, state_machine, reliability, dedup, eval_loop):
        svg = build()
        problems += svg.save()
        print("wrote", svg.name + ".svg")
    for p in problems:
        print("WARN", p)
