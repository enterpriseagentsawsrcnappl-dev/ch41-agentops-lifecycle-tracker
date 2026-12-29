import pytest

from app.seed import seed
from app.store import MemoryStore


@pytest.fixture
def store():
    s = MemoryStore()
    seed(s)
    return s
