import os

os.environ.setdefault("DATABASE_URL", "mysql+pymysql://user:pass@127.0.0.1:3307/test")

from datetime import datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_db
from app.main import app
from app.models import Base, Department, DepartmentSchedule, Office, Service

IST_OFFSET = timedelta(hours=5, minutes=30)


@pytest.fixture
def db():
    """A fresh in-memory database for each test."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with session_factory() as session:
        yield session
    engine.dispose()


@pytest.fixture
def client(db: Session):
    """A test browser whose API uses the in-memory database."""
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def data(db: Session):
    """One office, one department (Mon-Sat 10:00-17:30, Sunday closed), three services."""
    office = Office(name_en="Test Office")
    dept = Department(office=office, name_en="Revenue")
    db.add_all([office, dept])
    db.flush()
    for weekday in range(7):
        if weekday == 6:
            db.add(DepartmentSchedule(department_id=dept.id, weekday=6, is_closed=True))
        else:
            db.add(
                DepartmentSchedule(
                    department_id=dept.id,
                    weekday=weekday,
                    opens_at=time(10, 0),
                    closes_at=time(17, 30),
                )
            )
    income = Service(department_id=dept.id, name_en="Income certificate", description_en="Sample")
    caste = Service(department_id=dept.id, name_en="Caste certificate")
    hidden = Service(department_id=dept.id, name_en="Hidden service", is_active=False)
    db.add_all([income, caste, hidden])
    db.commit()
    return {"income": income, "caste": caste, "hidden": hidden}


@pytest.fixture
def set_time(monkeypatch):
    """Freeze the clock. set_time(1, 11) means 1 December 2026, 11:00 Indian time."""

    def _set(day: int, hour: int, minute: int = 0) -> datetime:
        moment = datetime(2026, 12, day, hour, minute) - IST_OFFSET
        monkeypatch.setattr("app.routers.public.utc_now", lambda: moment)
        return moment

    return _set
