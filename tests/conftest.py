import email
import pathlib

import pytest

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def _load(name):
    with open(FIXTURES / name, "rb") as fh:
        return email.message_from_binary_file(fh)


@pytest.fixture
def eml():
    return _load


class FakeSheet:
    """In-memory stand-in for the GoogleSheet adapter."""

    def __init__(self, values=None):
        self.values = [list(r) for r in (values or [])]

    def get_all_values(self):
        return [list(r) for r in self.values]

    def append_rows(self, rows):
        for row in rows:
            self.values.append([str(c) for c in row])


@pytest.fixture
def fake_sheet():
    return FakeSheet
