from datetime import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Department, DepartmentSchedule, Office, Service

OFFICE_NAME = "Demo Taluk Office (sample)"
OPENS_AT = time(10, 0)
CLOSES_AT = time(17, 30)
SUNDAY = 6

SAMPLE_SERVICES = {
    "Revenue": [
        "Income certificate",
        "Caste certificate",
        "Residence certificate",
        "Land record (RTC) information",
    ],
    "Food and Civil Supplies": [
        "New ration card",
        "Ration card correction",
    ],
    "Birth and Death Registration": [
        "Birth certificate",
        "Death certificate",
    ],
}


def seed_schedule(db: Session, dept: Department) -> None:
    for weekday in range(7):
        existing = db.scalar(
            select(DepartmentSchedule).where(
                DepartmentSchedule.department_id == dept.id,
                DepartmentSchedule.weekday == weekday,
            )
        )
        if existing is not None:
            continue
        if weekday == SUNDAY:
            db.add(DepartmentSchedule(department_id=dept.id, weekday=weekday, is_closed=True))
        else:
            db.add(
                DepartmentSchedule(
                    department_id=dept.id,
                    weekday=weekday,
                    opens_at=OPENS_AT,
                    closes_at=CLOSES_AT,
                )
            )


def seed(db: Session) -> None:
    office = db.scalar(select(Office).where(Office.name_en == OFFICE_NAME))
    if office is None:
        office = Office(name_en=OFFICE_NAME, address="Sample address. Not a real office.")
        db.add(office)
        db.flush()

    for dept_name, service_names in SAMPLE_SERVICES.items():
        dept = db.scalar(
            select(Department).where(
                Department.office_id == office.id, Department.name_en == dept_name
            )
        )
        if dept is None:
            dept = Department(office_id=office.id, name_en=dept_name)
            db.add(dept)
            db.flush()

        seed_schedule(db, dept)

        for service_name in service_names:
            existing = db.scalar(
                select(Service).where(
                    Service.department_id == dept.id, Service.name_en == service_name
                )
            )
            if existing is None:
                db.add(
                    Service(
                        department_id=dept.id,
                        name_en=service_name,
                        description_en="Sample description for demonstration only.",
                    )
                )
    db.commit()


def main() -> None:
    with SessionLocal() as db:
        seed(db)
    print("Sample data loaded.")


if __name__ == "__main__":
    main()
