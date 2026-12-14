import sys
from pathlib import Path

import mongomock
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import database  # noqa: E402

EXPECTED = Path(__file__).parent / "expected"


@pytest.fixture(scope="session")
def db():
    client = mongomock.MongoClient()
    database_ = client["lego_test"]
    database.load_all(database_)
    return database_
