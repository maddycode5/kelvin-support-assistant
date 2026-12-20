import pytest

from src import llm_adapter


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(llm_adapter, "ENABLED", False)

    def deny(*args):
        raise AssertionError("Unexpected model access")

    monkeypatch.setattr(llm_adapter, "request", deny)
