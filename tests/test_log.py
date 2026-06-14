from src.log import prompt_record
from src.record import REVIEW_FLAG


def _answers(values):
    it = iter(values)
    return lambda _prompt: next(it)


def test_prompt_record_builds_manual_record():
    answers = _answers(["Acme", "Engineer", "LinkedIn", "$120k", "J7", "http://x"])
    rec = prompt_record(input_fn=answers, today="2026-06-13")
    assert rec.company == "Acme"
    assert rec.role == "Engineer"
    assert rec.platform == "LinkedIn"
    assert rec.salary == "$120k"
    assert rec.job_id == "J7"
    assert rec.job_url == "http://x"
    assert rec.source == "Manual"
    assert rec.date_applied == "2026-06-13"
    assert rec.review == ""


def test_prompt_record_flags_when_role_missing():
    answers = _answers(["Acme", "", "LinkedIn", "", "", ""])
    rec = prompt_record(input_fn=answers, today="2026-06-13")
    assert rec.review == REVIEW_FLAG
