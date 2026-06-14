from __future__ import annotations

from dataclasses import dataclass, replace

COLUMNS = [
    "Date Applied", "Company", "Role", "Platform", "Salary",
    "Job ID", "Job URL", "Status", "Source", "Review?", "Notes",
]

REVIEW_FLAG = "⚠ check"  # warning-sign + " check"


@dataclass(frozen=True)
class ApplicationRecord:
    date_applied: str
    company: str = ""
    role: str = ""
    platform: str = ""
    salary: str = ""
    job_id: str = ""
    job_url: str = ""
    status: str = "Applied"
    source: str = "Email"
    review: str = ""
    notes: str = ""

    def to_row(self) -> list[str]:
        return [
            self.date_applied, self.company, self.role, self.platform,
            self.salary, self.job_id, self.job_url, self.status,
            self.source, self.review, self.notes,
        ]

    def dedupe_key(self) -> str:
        if self.job_id.strip():
            return f"id:{self.job_id.strip().lower()}"
        return (
            f"crd:{self.company.strip().lower()}|"
            f"{self.role.strip().lower()}|{self.date_applied.strip()}"
        )

    def needs_review(self) -> bool:
        # Role is the essential field. A blank company is common and acceptable
        # (e.g. Indeed never includes it), so it alone does not warrant review.
        return not self.role.strip()


def with_review_flag(record: ApplicationRecord) -> ApplicationRecord:
    return replace(record, review=REVIEW_FLAG if record.needs_review() else "")
