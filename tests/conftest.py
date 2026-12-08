"""Always use a unique temporary database, including when one test file is run."""
import os
import tempfile
from pathlib import Path
from datetime import datetime,timezone
import pytest

_test_dir=tempfile.TemporaryDirectory(prefix='vmeste_tests_')
os.environ['DATABASE_URL']='sqlite:///'+str(Path(_test_dir.name)/'tests.db')
os.environ['SECRET_KEY']='test-secret'
os.environ['ENABLE_SCHEDULER']='0'
os.environ['MGSU_SOURCE']='raspika_public'

@pytest.fixture(autouse=True)
def fixture_calendar_clock(monkeypatch):
    # Historical schedule fixtures must not age out of apply_remote's rolling window.
    # A test with a different semester can override this clock in its own fixture.
    from app import main
    class FixtureDatetime(datetime):
        @classmethod
        def now(cls,tz=None):return datetime(2026,11,7,12,tzinfo=timezone.utc).astimezone(tz)
    monkeypatch.setattr(main,'datetime',FixtureDatetime)

def pytest_sessionfinish(session,exitstatus):
    from app.database import engine
    engine.dispose()
    _test_dir.cleanup()
