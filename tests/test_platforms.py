from src.platforms import extract_domain, platform_from_sender, company_from_sender


def test_extract_domain():
    assert extract_domain("LinkedIn <jobs-noreply@linkedin.com>") == "linkedin.com"
    assert extract_domain("noreply@indeed.com") == "indeed.com"
    assert extract_domain("no address here") == ""


def test_platform_from_known_domains():
    assert platform_from_sender("x@linkedin.com") == "LinkedIn"
    assert platform_from_sender("x@indeed.com") == "Indeed"
    assert platform_from_sender("x@naukri.com") == "Naukri"
    assert platform_from_sender("Wellfound <team@hi.wellfound.com>") == "Wellfound"
    assert platform_from_sender("x@myworkday.com") == "Workday"


def test_platform_unknown_domain_returns_empty():
    assert platform_from_sender("careers@stripe.com") == ""


def test_company_from_sender_for_company_domain():
    assert company_from_sender("Stripe Careers <careers@stripe.com>") == "Stripe"
    assert company_from_sender("jobs@google.com") == "Google"


def test_company_from_sender_empty_for_known_platform():
    assert company_from_sender("noreply@myworkday.com") == ""
    assert company_from_sender("x@linkedin.com") == ""
