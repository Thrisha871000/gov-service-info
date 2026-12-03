from app.models import Service, StaffUser


class PermissionDenied(Exception):
    """The logged-in user may not change this item."""


def can_manage_department(user: StaffUser, department_id: int) -> bool:
    if not user.is_active:
        return False
    if user.role == "admin":
        return True
    return user.department_id is not None and user.department_id == department_id


def ensure_can_manage_service(user: StaffUser, service: Service) -> None:
    if not can_manage_department(user, service.department_id):
        raise PermissionDenied
