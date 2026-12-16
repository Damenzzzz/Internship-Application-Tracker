from sqlalchemy.orm import Session

from backend.models import User
from backend.schemas.profile import PasswordChange, ProfileUpdate
from backend.security import hash_password, verify_password
from backend.services.errors import ServiceError


def update_profile(db: Session, user: User, data: ProfileUpdate) -> User:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user


def change_password(db: Session, user: User, data: PasswordChange) -> None:
    if not verify_password(user.password_hash, data.current_password):
        raise ServiceError("Current password is incorrect.")
    if data.new_password == data.current_password:
        raise ServiceError("Choose a new password that differs from the current one.")
    user.password_hash = hash_password(data.new_password)
    db.commit()
