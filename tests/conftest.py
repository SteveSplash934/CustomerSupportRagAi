import sys
from pathlib import Path
import pytest
from src.core.database import engine

# Add project root directory to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


@pytest.fixture(scope="session", autouse=True)
async def cleanup_database_engine():
    """Session-scoped fixture disposing SQLAlchemy async engine on test completion."""
    yield
    await engine.dispose()