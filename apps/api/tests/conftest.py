import os

import pytest

from wbgt_pilot.settings import Settings


def pytest_configure() -> None:
    os.environ.setdefault("SUPERVISOR_USERNAME", "test-supervisor")
    os.environ.setdefault("SUPERVISOR_PASSWORD", "test-only-password-not-for-deployment")


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for field in Settings.model_fields:
        if field not in {"supervisor_username", "supervisor_password"}:
            monkeypatch.delenv(field.upper(), raising=False)
