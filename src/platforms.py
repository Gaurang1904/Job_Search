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

# Trailing words in a sender display name that are not part of the company name,
# e.g. "Texas Instruments Recruiting" -> "Texas Instruments", "Alight Workday" -> "Alight".
_DISPLAY_NAME_SUFFIXES = [
    "talent acquisition team", "talent acquisition", "recruiting team",
    "recruitment team", "hiring team", "careers team", "people team", "hr team",
    "recruiting", "recruitment", "recruiter", "careers", "career", "talent",
    "workday", "hiring", "team", "jobs", "via linkedin", "notifications",
]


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


def company_from_display_name(sender: str) -> str:
    """Best-effort company from a sender's display name.

    'Texas Instruments Recruiting <x@ti.com>' -> 'Texas Instruments'.
    Returns '' when there is no display name (bare address) or nothing is left
    after stripping recruiting-style suffixes.
    """
    name = (sender or "").split("<")[0].strip().strip('"').strip()
    if not name or "@" in name:
        return ""
    low = name.lower()
    for suffix in _DISPLAY_NAME_SUFFIXES:
        if low.endswith(" " + suffix) or low == suffix:
            name = name[: len(name) - len(suffix)].strip(" -,")
            break
    return name.strip()
