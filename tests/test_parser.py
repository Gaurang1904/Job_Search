from src.parser import parse_email
from src.record import REVIEW_FLAG


def test_linkedin_rich(eml):
    rec = parse_email(eml("linkedin_rich.eml"))
    assert rec.company == "Acme Corp"
    assert rec.role == "Senior Backend Engineer"
    assert rec.platform == "LinkedIn"
    assert rec.job_id == "3812345678"
    assert rec.date_applied == "2026-06-12"
    assert rec.source == "Email"
    assert rec.review == ""


def test_indeed_rich(eml):
    rec = parse_email(eml("indeed_rich.eml"))
    assert rec.company == "Globex"
    assert rec.role == "Data Analyst"
    assert rec.platform == "Indeed"
    assert rec.job_id == "abcdef1234567890"
    assert rec.review == ""


def test_naukri_rich(eml):
    rec = parse_email(eml("naukri_rich.eml"))
    assert rec.company == "Initech"
    assert rec.role == "Java Developer"
    assert rec.platform == "Naukri"
    assert rec.job_id == "12345"
    assert "8,00,000" in rec.salary


def test_wellfound_rich(eml):
    rec = parse_email(eml("wellfound_rich.eml"))
    assert rec.company == "Hooli"
    assert rec.role == "Product Designer"
    assert rec.platform == "Wellfound"
    assert rec.job_id == "987654"


def test_workday_bare_is_flagged(eml):
    rec = parse_email(eml("workday_bare.eml"))
    assert rec.platform == "Workday"
    assert rec.company == ""
    assert rec.role == ""
    assert rec.review == REVIEW_FLAG


def test_company_bare_gets_company_from_sender_and_is_flagged(eml):
    rec = parse_email(eml("company_bare.eml"))
    assert rec.company == "Stripe"
    assert rec.role == ""
    assert rec.review == REVIEW_FLAG  # role missing
