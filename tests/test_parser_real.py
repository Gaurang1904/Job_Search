"""Parser tests against the shapes of the user's real confirmation emails."""
from src.parser import parse_email, parse_outcome
from src.platforms import company_from_display_name
from src.record import REVIEW_FLAG


def test_indeed_apply_role_only_no_company(eml):
    rec = parse_email(eml("real_indeed_apply.eml"))
    assert rec.role == "Full Stack Developer"
    assert rec.company == ""          # Indeed never includes the company
    assert rec.platform == "Indeed"
    assert rec.status == "Applied"
    assert rec.review == ""           # blank company alone is not flagged


def test_indeed_complete_is_incomplete_status(eml):
    rec = parse_email(eml("real_indeed_complete.eml"))
    assert rec.role == "Backend Developer - AI Trainer"
    assert rec.status == "Incomplete"


def test_recooty_role_and_company_from_body(eml):
    rec = parse_email(eml("real_recooty.eml"))
    assert rec.role == "Web Developer Intern"
    assert rec.company == "Optimspace"
    assert rec.status == "Applied"


def test_texas_instruments_job_id_and_company_from_sender(eml):
    rec = parse_email(eml("real_texas.eml"))
    assert rec.role == "Software Engineer"
    assert rec.job_id == "25010951"
    assert rec.company == "Texas Instruments"


def test_workday_company_from_sender_role_from_body(eml):
    rec = parse_email(eml("real_workday.eml"))
    assert rec.company == "Alight"
    assert rec.role == "Architect"
    assert rec.platform == "Workday"


def test_indeed_message_role_company_salary(eml):
    rec = parse_email(eml("real_indeed_message.eml"))
    assert rec.role == "Applied AI Engineer"
    assert rec.company == "Ohmyweb"
    assert rec.status == "Message"
    assert "20,000" in rec.salary


def test_keka_role_from_subject_company_from_sender(eml):
    rec = parse_email(eml("real_keka.eml"))
    assert rec.role == "Software Developer (AI)"
    assert rec.company == "TRU"


def test_naukri_bulk_is_flagged_summary(eml):
    rec = parse_email(eml("real_naukri_bulk.eml"))
    assert rec.status == "Applied (bulk)"
    assert rec.role == ""
    assert rec.review == REVIEW_FLAG


def test_noise_returns_none(eml):
    assert parse_email(eml("noise_profile_views.eml")) is None
    assert parse_email(eml("noise_job_alert.eml")) is None


def test_company_from_display_name_helper():
    assert company_from_display_name("Texas Instruments Recruiting <x@ti.com>") == "Texas Instruments"
    assert company_from_display_name("Alight Workday <x@myworkday.com>") == "Alight"
    assert company_from_display_name("TRU Hiring team <x@kekamail.com>") == "TRU"
    assert company_from_display_name("Optimspace <x@recooty.com>") == "Optimspace"
    assert company_from_display_name("<bare@example.com>") == ""


def test_parse_outcome_rejection(eml):
    outcome = parse_outcome(eml("outcome_rejection.eml"))
    assert outcome.status == "Rejected"
    assert outcome.company == "Optimspace"


def test_parse_outcome_offer(eml):
    outcome = parse_outcome(eml("outcome_offer.eml"))
    assert outcome.status == "Offer"
    assert outcome.company == "Alight"


def test_parse_outcome_interview(eml):
    outcome = parse_outcome(eml("outcome_interview.eml"))
    assert outcome.status == "Interview"
    assert outcome.company == "TRU"


def test_parse_outcome_rejection_hidden_in_html(eml):
    # LinkedIn stubs text/plain and hides the rejection in the HTML part;
    # the company comes from the subject ("... at Recro").
    outcome = parse_outcome(eml("outcome_linkedin_html.eml"))
    assert outcome.status == "Rejected"
    assert outcome.company == "Recro"
    assert outcome.role == "Generative AI Engineer"


def test_parse_outcome_none_for_application(eml):
    assert parse_outcome(eml("real_indeed_apply.eml")) is None


def test_prose_body_does_not_produce_garbage_company_or_role(eml):
    # "...applying to join Nagarro ... at the end of it" must NOT yield
    # company "the end of it" or a sentence-long role; company falls back to the
    # sender name "Nagarro" and the role stays empty (then gets flagged).
    rec = parse_email(eml("real_nagarro.eml"))
    assert rec.company == "Nagarro"
    assert rec.role == ""
    assert rec.review == REVIEW_FLAG
