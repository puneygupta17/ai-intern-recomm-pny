"""POST /applications/{id}/withdraw (student, owner only)."""

from fastapi import APIRouter

from app.core.deps import DB, Student
from app.schemas.application import ApplicationOut
from app.services import application_service

router = APIRouter(prefix="/applications", tags=["applications"])


@router.post("/{application_id}/withdraw", response_model=ApplicationOut)
def withdraw(application_id: int, user: Student, db: DB):
    return application_service.withdraw(db, user, application_id)
