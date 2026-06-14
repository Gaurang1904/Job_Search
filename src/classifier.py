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
