from src.parser import Outcome
from src.record import ApplicationRecord, COLUMNS
from src.sheet_writer import apply_outcomes, filter_new, find_match_row, row_to_key, sync

_STATUS_IDX = COLUMNS.index("Status")


def _row(company, role, status, date="2026-06-13"):
    return ApplicationRecord(
        date_applied=date, company=company, role=role, status=status
    ).to_row()


def _rec(**kw):
    kw.setdefault("date_applied", "2026-06-13")
    return ApplicationRecord(**kw)


def test_row_to_key_matches_record_key():
    rec = _rec(company="Acme", role="Eng", job_id="J1")
    header = COLUMNS
    row = rec.to_row()
    assert row_to_key(row) == rec.dedupe_key()
    assert header  # header unused here, sanity


def test_filter_new_drops_existing_and_intra_batch_dupes():
    existing = {"id:j1"}
    records = [
        _rec(company="Acme", role="Eng", job_id="J1"),   # already in sheet
        _rec(company="Globex", role="Analyst", job_id="J2"),
        _rec(company="Globex", role="Analyst", job_id="J2"),  # dup within batch
    ]
    new = filter_new(records, existing)
    assert [r.job_id for r in new] == ["J2"]


def test_sync_appends_header_then_new_rows(fake_sheet):
    sheet = fake_sheet()  # empty
    records = [_rec(company="Acme", role="Eng", job_id="J1")]
    new = sync(sheet, records)
    assert sheet.get_all_values()[0] == COLUMNS
    assert sheet.get_all_values()[1][1] == "Acme"
    assert len(new) == 1


def test_sync_skips_duplicates_against_existing_rows(fake_sheet):
    existing_row = _rec(company="Acme", role="Eng", job_id="J1").to_row()
    sheet = fake_sheet([COLUMNS, existing_row])
    new = sync(sheet, [_rec(company="Acme", role="Eng", job_id="J1")])
    assert new == []
    assert len(sheet.get_all_values()) == 2  # nothing appended


def test_sync_wraps_job_url_as_hyperlink(fake_sheet):
    sheet = fake_sheet()
    rec = _rec(company="Acme", role="Eng", job_id="J1", job_url="https://x.co/9")
    sync(sheet, [rec])
    job_url_idx = COLUMNS.index("Job URL")
    cell = sheet.get_all_values()[1][job_url_idx]
    assert cell == '=HYPERLINK("https://x.co/9","Open")'


def test_sync_leaves_blank_job_url_empty(fake_sheet):
    sheet = fake_sheet()
    sync(sheet, [_rec(company="Acme", role="Eng", job_id="J2")])
    job_url_idx = COLUMNS.index("Job URL")
    assert sheet.get_all_values()[1][job_url_idx] == ""


def test_find_match_row_by_company_only():
    values = [COLUMNS, _row("Optimspace", "Web Developer Intern", "Applied")]
    outcome = Outcome(company="Optimspace", role="", status="Rejected", date_applied="2026-06-15")
    assert find_match_row(values, outcome) == 2


def test_find_match_prefers_latest_open_row():
    values = [
        COLUMNS,
        _row("Acme", "Engineer", "Applied", date="2026-06-10"),
        _row("Acme", "Engineer", "Applied", date="2026-06-14"),
    ]
    outcome = Outcome(company="Acme", role="Engineer", status="Offer", date_applied="2026-06-15")
    assert find_match_row(values, outcome) == 3  # the later one


def test_find_match_skips_already_resolved_rows():
    values = [COLUMNS, _row("Acme", "Eng", "Rejected")]
    outcome = Outcome(company="Acme", role="", status="Offer", date_applied="2026-06-15")
    assert find_match_row(values, outcome) is None


def test_find_match_requires_company():
    outcome = Outcome(company="", role="", status="Rejected", date_applied="2026-06-15")
    assert find_match_row([COLUMNS], outcome) is None


def test_apply_outcomes_updates_matching_status(fake_sheet):
    sheet = fake_sheet([COLUMNS, _row("Optimspace", "Web Developer Intern", "Applied")])
    outcome = Outcome(
        company="Optimspace", role="Web Developer Intern", status="Rejected", date_applied="2026-06-15"
    )
    updated = apply_outcomes(sheet, [outcome])
    assert updated == 1
    assert sheet.get_all_values()[1][_STATUS_IDX] == "Rejected"


def test_apply_outcomes_ignores_unmatched(fake_sheet):
    sheet = fake_sheet([COLUMNS, _row("Acme", "Eng", "Applied")])
    outcome = Outcome(company="Globex", role="", status="Rejected", date_applied="2026-06-15")
    assert apply_outcomes(sheet, [outcome]) == 0
    assert sheet.get_all_values()[1][_STATUS_IDX] == "Applied"
