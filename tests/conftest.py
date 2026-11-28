import pytest


@pytest.fixture(autouse=True)
def _isolated_history(tmp_path, monkeypatch):
    # I backup dei test non devono mai finire in ~/.usage/history (undo reale).
    import cli
    monkeypatch.setattr(cli, "history_dir", lambda: str(tmp_path / "hist"))


@pytest.fixture(autouse=True)
def _isolated_app(tmp_path, monkeypatch):
    # I test non installano mai in /Applications.
    import cli
    monkeypatch.setattr(cli, "app_path", lambda: str(tmp_path / "The Time Tracker.app"))
