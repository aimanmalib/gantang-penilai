import pytest

from penilai import tetapan

REPOSITORY = tetapan.RECORDS


@pytest.fixture(autouse=True)
def no_records_of_the_repository(tmp_path_factory, monkeypatch):
    """The tests start without adapters, whatever rekod/adapter/ holds by now."""
    monkeypatch.setattr(tetapan, "RECORDS", tmp_path_factory.mktemp("rekod") / "adapter")


@pytest.fixture
def records_of_the_repository(no_records_of_the_repository, monkeypatch):
    """For the tests that are about those records."""
    monkeypatch.setattr(tetapan, "RECORDS", REPOSITORY)
