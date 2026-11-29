from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Department, Office, Service

OFFICE_NAME = "Demo Taluk Office (sample)"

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
