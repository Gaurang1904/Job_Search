from src.record import ApplicationRecord, COLUMNS
from src.sheet_writer import filter_new, row_to_key, sync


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
