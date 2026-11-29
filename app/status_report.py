import argparse
from datetime import datetime

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Department, Service
from app.services.status import IST_OFFSET
from app.services.status_service import get_service_status, utc_now


def main() -> None:
    parser = argparse.ArgumentParser(description="Print the status of every service.")
    parser.add_argument("--at", help='Pretend it is this Indian time, e.g. "2026-12-01 11:00"')
    args = parser.parse_args()

    if args.at:
        now = datetime.strptime(args.at, "%Y-%m-%d %H:%M") - IST_OFFSET
    else:
        now = utc_now()

    print(f"Time used (IST): {(now + IST_OFFSET):%A %Y-%m-%d %H:%M}")
    with SessionLocal() as db:
        rows = db.execute(
            select(Service, Department)
            .join(Department, Department.id == Service.department_id)
            .order_by(Service.id)
        ).all()
        for service, department in rows:
            status = get_service_status(db, service, now)
            print(f"{service.name_en:32} {department.name_en:30} {status.value}")


if __name__ == "__main__":
    main()
