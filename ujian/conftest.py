import pytest

from penilai import tetapan


@pytest.fixture(autouse=True)
def no_records_of_the_repository(tmp_path_factory, monkeypatch):
    """The tests start without adapters, whatever rekod/adapter/ holds by now."""
    monkeypatch.setattr(tetapan, "RECORDS", tmp_path_factory.mktemp("rekod") / "adapter")
