import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app import app
from config.database import get_db


@pytest.fixture(scope="session")
def test_engine():
    database_url = os.getenv("MOKART_TEST_DATABASE_URL")
    if not database_url:
        pytest.fail("Set MOKART_TEST_DATABASE_URL to a dedicated PostgreSQL test database")
    url = make_url(database_url)
    if url.get_backend_name() != "postgresql" or url.database != "mokart_test":
        pytest.fail("Integration tests require a dedicated PostgreSQL database named mokart_test")
    engine = create_engine(url.set(drivername="postgresql+psycopg2"))
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db_connection(test_engine):
    with test_engine.connect() as connection:
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()


@pytest.fixture
def client(db_connection, monkeypatch):
    def get_test_db():
        # Route-level commits release savepoints. The outer transaction is rolled back.
        with Session(bind=db_connection, join_transaction_mode="create_savepoint") as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, get_test_db)
    monkeypatch.setenv("DEMO_MODE", "false")
    with TestClient(app) as test_client:
        yield test_client
