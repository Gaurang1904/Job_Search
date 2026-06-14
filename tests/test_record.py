from src.record import ApplicationRecord, COLUMNS, with_review_flag, REVIEW_FLAG


def test_to_row_matches_column_order():
    rec = ApplicationRecord(
        date_applied="2026-06-13", company="Acme", role="Engineer",
        platform="LinkedIn", salary="$100k", job_id="123",
        job_url="http://x", status="Applied", source="Email",
    )
    assert rec.to_row() == [
        "2026-06-13", "Acme", "Engineer", "LinkedIn", "$100k",
        "123", "http://x", "Applied", "Email", "", "",
    ]
    assert len(rec.to_row()) == len(COLUMNS)


def test_dedupe_key_prefers_job_id():
    rec = ApplicationRecord(date_applied="2026-06-13", company="Acme", role="Eng", job_id="J9")
    assert rec.dedupe_key() == "id:j9"


def test_dedupe_key_falls_back_to_company_role_date():
    rec = ApplicationRecord(date_applied="2026-06-13", company="Acme", role="Eng")
    assert rec.dedupe_key() == "crd:acme|eng|2026-06-13"


def test_with_review_flag_set_when_role_missing():
    no_role = with_review_flag(ApplicationRecord(date_applied="2026-06-13", company="Acme"))
    assert no_role.review == REVIEW_FLAG


def test_with_review_flag_blank_when_company_missing_but_role_present():
    # Blank company is normal (e.g. Indeed); only a missing role warrants review.
    no_company = with_review_flag(ApplicationRecord(date_applied="2026-06-13", role="Eng"))
    assert no_company.review == ""


def test_with_review_flag_blank_when_complete():
    full = with_review_flag(ApplicationRecord(date_applied="2026-06-13", company="Acme", role="Eng"))
    assert full.review == ""
