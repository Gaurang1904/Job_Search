import base64
import pathlib

from src.gmail_reader import fetch_messages

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


class _Execute:
    def __init__(self, value):
        self._value = value

    def execute(self):
        return self._value


class FakeMessages:
    def __init__(self, raw_by_id):
        self._raw_by_id = raw_by_id

    def list(self, userId, q, maxResults, pageToken=None):
        return _Execute({"messages": [{"id": i} for i in self._raw_by_id]})

    def get(self, userId, id, format):
        return _Execute({"raw": self._raw_by_id[id]})


class FakeUsers:
    def __init__(self, raw_by_id):
        self._messages = FakeMessages(raw_by_id)

    def messages(self):
        return self._messages


class FakeGmail:
    def __init__(self, raw_by_id):
        self._users = FakeUsers(raw_by_id)

    def users(self):
        return self._users


def _raw(name):
    data = (FIXTURES / name).read_bytes()
    return base64.urlsafe_b64encode(data).decode("ascii")


def test_fetch_messages_decodes_raw_into_email_objects():
    gmail = FakeGmail({"m1": _raw("indeed_rich.eml")})
    messages = fetch_messages(gmail, "any query")
    assert len(messages) == 1
    assert messages[0].get("Subject") == "Indeed Application: Data Analyst"


def test_fetch_messages_handles_no_results():
    gmail = FakeGmail({})
    assert fetch_messages(gmail, "any query") == []
