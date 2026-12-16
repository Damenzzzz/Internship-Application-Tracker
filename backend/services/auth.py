from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models import User
from backend.security import burn_password_check, create_access_token, hash_password, verify_password
from backend.services.errors import ConflictError


def register_user(db: Session, email: str, password: str) -> User:
    user = User(email=email, password_hash=hash_password(password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if "uq_users_email" not in str(error.orig):
            raise
        raise ConflictError("This email is already registered.") from error
    db.refresh(user)
    return user


def login(db: Session, email: str, password: str) -> str | None:
    user = db.scalars(select(User).where(User.email == email)).first()
    if user is None:
        burn_password_check(password)
        return None
    if not verify_password(user.password_hash, password):
        return None
    return create_access_token(user.id)
