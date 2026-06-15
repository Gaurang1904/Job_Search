"""Classify a job-related email into a tracked kind + status, or drop it as noise.

The capture pipeline fetches candidate emails with a broad-ish Gmail query; this
module is the precise filter that decides what actually belongs in the tracker and
what status to give it. Returns None for noise (profile views, invitations, job
alerts, marketing) so those are never logged.
"""
from __future__ import annotations

import re

# Each entry: (kind, status, subject-regex). Order matters — first match wins.
_SUBJECT_RULES = [
    ("incomplete", "Incomplete", re.compile(r"complete your application", re.I)),
    ("bulk", "Applied (bulk)", re.compile(r"you applied for \d+ job", re.I)),
    ("message", "Message", re.compile(r"new message from", re.I)),
    (
        "confirmed",
        "Applied",
        re.compile(
            r"indeed application:"
            r"|application received"
            r"|application has been (?:submitted|received)"
            r"|we have received your application"
            r"|thank you for your application"
            r"|thank you for applying"
            r"|your recent job application"
            r"|application for .+ received"
            r"|your application was sent to"
            r"|you applied (?:to|for)\b",
            re.I,
        ),
    ),
]


def classify(sender: str, subject: str):
    """Return (kind, status) for a tracked email, or None for noise."""
    subject = subject or ""
    for kind, status, pattern in _SUBJECT_RULES:
        if pattern.search(subject):
            return kind, status
    # Indeed "match" outreach: "<Role> @ <Company>" from match.indeed.com
    if "match.indeed.com" in (sender or "").lower() and " @ " in subject:
        return "message", "Message"
    return None


# Follow-up outcome emails. These update an existing application's Status rather
# than creating a row. Order is priority: an offer email may also mention
# interviews; a rejection may mention "we interviewed many candidates" — so
# Offer beats Rejected beats Interview.
_OFFER = re.compile(
    r"pleased to offer|delighted to offer|offer of employment|job offer|"
    r"we'?d like to offer you|extend(?:ing)? (?:you )?an offer",
    re.I,
)
_REJECT = re.compile(
    r"unfortunately|we regret to inform|move forward with other candidates|"
    r"decided not to (?:proceed|move forward)|will not be (?:moving|progressing|proceeding)|"
    r"(?:were|have) not been selected|not to move forward|position has been filled|"
    r"pursue other candidates|not be progressing your application|"
    r"wish you (?:the best|success|luck) (?:in|with) your",
    re.I,
)
_INTERVIEW = re.compile(
    r"invite you to (?:an?\s+)?(?:interview|call|conversation)|"
    r"like to (?:schedule|set up|arrange) (?:an?\s+)?(?:interview|call|time)|"
    r"would like to interview you|move(?:ing)? forward (?:to|with) (?:an?\s+)?interview|"
    r"schedule (?:an?\s+)?interview|share your availability|next steps in (?:the|your)",
    re.I,
)


def detect_outcome(subject: str, body: str):
    """Return 'Offer' / 'Rejected' / 'Interview' if this is an outcome email, else None."""
    text = f"{subject or ''}\n{body or ''}"
    if _OFFER.search(text):
        return "Offer"
    if _REJECT.search(text):
        return "Rejected"
    if _INTERVIEW.search(text):
        return "Interview"
    return None
