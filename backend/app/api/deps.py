"""FastAPI dependencies including authentication (Phase 7)."""

from typing import Annotated, NamedTuple

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.student_user import StudentUser
from app.models.user import User
from app.services.auth_service.service import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
optional_oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login", auto_error=False
)
student_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/student/login")


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    """Get the current authenticated staff user from JWT token."""
    payload = decode_access_token(token)
    if payload is None or payload.get("user_type") == "student":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id: int | None = payload.get("user_id")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_student_user(
    token: str = Depends(student_oauth2_scheme), db: Session = Depends(get_db)
) -> StudentUser:
    """Get the current authenticated student from JWT token."""
    payload = decode_access_token(token)
    if payload is None or payload.get("user_type") != "student":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id: int | None = payload.get("user_id")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.query(StudentUser).filter(StudentUser.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_optional_staff_user(
    token: str | None = Depends(optional_oauth2_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """Resolve the calling staff user when a bearer token is supplied.

    Unlike :func:`get_current_user` this does not reject anonymous requests;
    it returns ``None`` when no token is present, while still rejecting a
    present-but-invalid token or a student token with 401. Endpoints that are
    open only while the system is uninitialised (first-admin bootstrap) use
    this to check whether the caller is already an admin afterwards.
    """
    if not token:
        return None
    payload = decode_access_token(token)
    if payload is None or payload.get("user_type") == "student":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id: int | None = payload.get("user_id")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_placement_officer(current_user: User = Depends(get_current_user)) -> User:
    """Dependency requiring placement_officer or admin role."""
    if not current_user.is_placement_officer():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Placement officer or admin role required",
        )
    return current_user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Dependency requiring admin role."""
    if not current_user.is_admin():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required",
        )
    return current_user


class Actor(NamedTuple):
    """An authenticated caller, whether staff or student.

    Some endpoints are read-only and legitimately shared (a student viewing the
    drives they may apply to, for example). Those accept either token type but
    still need to know which one it is, so the pair is returned explicitly
    instead of pretending the two models are interchangeable.
    """

    user_type: str
    user: User | StudentUser

    @property
    def is_student(self) -> bool:
        return self.user_type == "student"

    @property
    def username(self) -> str:
        if self.is_student:
            return getattr(self.user, "email", "")
        return getattr(self.user, "username", "")


def get_current_actor(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> Actor:
    """Resolve either a staff or a student token."""
    payload = decode_access_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id: int | None = payload.get("user_id")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.get("user_type") == "student":
        student = db.query(StudentUser).filter(StudentUser.id == user_id).first()
        if student is None or not student.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return Actor("student", student)

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Actor("staff", user)


CurrentUser = Annotated[User, Depends(get_current_user)]
PlacementOfficerUser = Annotated[User, Depends(require_placement_officer)]
AdminUser = Annotated[User, Depends(require_admin)]
StudentUserDep = Annotated[StudentUser, Depends(get_current_student_user)]
AnyUser = Annotated[Actor, Depends(get_current_actor)]

__all__ = [
    "get_db",
    "get_current_user",
    "get_optional_staff_user",
    "get_current_student_user",
    "get_current_actor",
    "require_placement_officer",
    "require_admin",
    "Actor",
    "CurrentUser",
    "PlacementOfficerUser",
    "AdminUser",
    "StudentUserDep",
    "AnyUser",
    "oauth2_scheme",
    "student_oauth2_scheme",
]
