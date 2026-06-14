from __future__ import annotations

import re

_SENDER_RE = re.compile(r"[\w.+-]+@([\w.-]+)")

PLATFORM_DOMAINS = {
    "linkedin.com": "LinkedIn",
    "indeed.com": "Indeed",
    "naukri.com": "Naukri",
    "wellfound.com": "Wellfound",
    "angel.co": "Wellfound",
    "greenhouse.io": "Greenhouse",
    "lever.co": "Lever",
    "ashbyhq.com": "Ashby",
    "myworkday.com": "Workday",
    "workday.com": "Workday",
}

_GENERIC_SUBDOMAINS = {
    "careers", "career", "jobs", "job", "mail", "mailer", "email",
    "no-reply", "noreply", "apply", "talent", "recruiting", "hr",
    "notifications", "notification", "hi", "team", "info",
}


def extract_domain(sender: str) -> str:
    match = _SENDER_RE.search(sender or "")
    return match.group(1).lower() if match else ""


def platform_from_sender(sender: str) -> str:
    domain = extract_domain(sender)
    for known, name in PLATFORM_DOMAINS.items():
        if domain == known or domain.endswith("." + known):
            return name
    return ""


def company_from_sender(sender: str) -> str:
    domain = extract_domain(sender)
    if not domain or platform_from_sender(sender):
        return ""
    labels = domain.split(".")
    while len(labels) > 2 and labels[0] in _GENERIC_SUBDOMAINS:
        labels = labels[1:]
    core = labels[0] if len(labels) >= 2 else domain
    return core.replace("-", " ").title()
