import custom_components.climate_group_helper  # noqa: F401
import pytest
from homeassistant.components import climate  # noqa: F401


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations, monkeypatch):
    import custom_components.climate_group_helper as cgh
    import custom_components.climate_group_helper.sync_mode as sm
    monkeypatch.setattr(sm, "STARTUP_BLOCK_DELAY", 0)
    for name in dir(cgh):
        if "card" in name and "register" in name:
            async def _noop(*a, **k):
                return None
            monkeypatch.setattr(cgh, name, _noop)
    yield
