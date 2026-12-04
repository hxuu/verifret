import pytest

from app import guard


@pytest.fixture(autouse=True)
def fresh_rate_limits(monkeypatch):
    """Rate limits are per process; give every test its own window so test order never matters."""
    monkeypatch.setattr(guard, "limits", guard.SlidingWindow())
