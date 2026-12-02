from datetime import date, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Department, DepartmentSchedule, Office, Service, ServiceDocument

OFFICE_NAME = "Demo Taluk Office (sample)"
OPENS_AT = time(10, 0)
CLOSES_AT = time(17, 30)
SUNDAY = 6
SAMPLE_NOTE = "Sample item. Not an official requirement."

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

DEFAULT_DOCUMENTS = [
    ("Identity proof", True),
    ("Address proof", True),
    ("Passport-size photograph", False),
]

EXTRA_DOCUMENTS = {
    "Income certificate": [("Income proof", True)],
    "Land record (RTC) information": [("Survey number details", True)],
    "Birth certificate": [("Hospital birth record", True)],
    "Death certificate": [("Doctor's or hospital death record", True)],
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


def seed_documents(db: Session, service: Service) -> None:
    items = DEFAULT_DOCUMENTS + EXTRA_DOCUMENTS.get(service.name_en, [])
    for order, (name, required) in enumerate(items, start=1):
        existing = db.scalar(
            select(ServiceDocument).where(
                ServiceDocument.service_id == service.id,
                ServiceDocument.name_en == name,
            )
        )
        if existing is None:
            db.add(
                ServiceDocument(
                    service_id=service.id,
                    name_en=name,
                    note_en=SAMPLE_NOTE,
                    is_required=required,
                    sort_order=order,
                    reviewed_on=date.today(),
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
            service = db.scalar(
                select(Service).where(
                    Service.department_id == dept.id, Service.name_en == service_name
                )
            )
            if service is None:
                service = Service(
                    department_id=dept.id,
                    name_en=service_name,
                    description_en="Sample description for demonstration only.",
                )
                db.add(service)
                db.flush()
            seed_documents(db, service)
    db.commit()


def main() -> None:
    with SessionLocal() as db:
        seed(db)
    print("Sample data loaded.")


if __name__ == "__main__":
    main()
