from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from backend.database import Base

APPLICATION_STATUSES = ("Planned", "Applied", "Interview", "Offer", "Accepted", "Declined", "Rejected")
_STATUS_VALUES = ", ".join(f"'{status}'" for status in APPLICATION_STATUSES)
APPLICATION_PRIORITIES = ("Dream", "Target", "Backup")
WEBSITE_PATTERN = r"^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+([a-z]{2,63}|xn--[a-z0-9-]{1,59})$"
_PRIORITY_VALUES = ", ".join(f"'{priority}'" for priority in APPLICATION_PRIORITIES)
INTERVIEW_KINDS = ("Phone screen", "Technical", "HR", "Onsite", "Final")
_KIND_VALUES = ", ".join(f"'{kind}'" for kind in INTERVIEW_KINDS)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(btrim(email))", name="email_normalised"),
        CheckConstraint("graduation_year BETWEEN 1990 AND 2100", name="graduation_year_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    full_name: Mapped[str] = mapped_column(String(120), default="", server_default="")
    university: Mapped[str] = mapped_column(String(120), default="", server_default="")
    major: Mapped[str] = mapped_column(String(120), default="", server_default="")
    graduation_year: Mapped[int | None] = mapped_column(SmallInteger)
    target_role: Mapped[str] = mapped_column(String(120), default="", server_default="")

    applications: Mapped[list[Application]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )

    @validates("email")
    def normalise_email(self, key, value):
        return value.strip().lower()


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint("char_length(btrim(company)) > 0", name="company_nonblank"),
        CheckConstraint("char_length(btrim(position)) > 0", name="position_nonblank"),
        CheckConstraint("char_length(notes) <= 2000", name="notes_length"),
        CheckConstraint(f"status IN ({_STATUS_VALUES})", name="status"),
        CheckConstraint(f"priority IN ({_PRIORITY_VALUES})", name="priority"),
        CheckConstraint(f"website = '' OR website ~ '{WEBSITE_PATTERN}'", name="website_host"),
        Index("ix_applications_user_id_status", "user_id", "status"),
        Index("ix_applications_user_id_deadline", "user_id", "deadline"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    company: Mapped[str] = mapped_column(String(120))
    position: Mapped[str] = mapped_column(String(120))
    deadline: Mapped[date] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(String(20), server_default="Planned")
    priority: Mapped[str] = mapped_column(String(10), default="Target", server_default="Target")
    website: Mapped[str] = mapped_column(String(253), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="applications")
    history: Mapped[list[StatusHistory]] = relationship(
        back_populates="application", cascade="all, delete-orphan", passive_deletes=True,
        order_by=lambda: (StatusHistory.changed_at, StatusHistory.id),
    )
    checklist: Mapped[list[ChecklistItem]] = relationship(
        back_populates="application", cascade="all, delete-orphan", passive_deletes=True,
        order_by=lambda: ChecklistItem.id,
    )
    interviews: Mapped[list[Interview]] = relationship(
        back_populates="application", cascade="all, delete-orphan", passive_deletes=True,
        order_by=lambda: (Interview.scheduled_at, Interview.id),
    )


class StatusHistory(Base):
    __tablename__ = "status_history"
    __table_args__ = (
        CheckConstraint(f"from_status IN ({_STATUS_VALUES})", name="from_status"),
        CheckConstraint(f"to_status IN ({_STATUS_VALUES})", name="to_status"),
        CheckConstraint("from_status IS NULL OR from_status <> to_status", name="status_changed"),
        Index("ix_status_history_application_id_changed_at", "application_id", "changed_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped[Application] = relationship(back_populates="history")


class ChecklistItem(Base):
    __tablename__ = "checklist_items"
    __table_args__ = (
        CheckConstraint("char_length(btrim(label)) > 0", name="label_nonblank"),
        Index("ix_checklist_items_application_id", "application_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    label: Mapped[str] = mapped_column(String(80))
    done: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped[Application] = relationship(back_populates="checklist")


class Interview(Base):
    __tablename__ = "interviews"
    __table_args__ = (
        CheckConstraint(f"kind IN ({_KIND_VALUES})", name="kind"),
        CheckConstraint("char_length(notes) <= 1000", name="notes_length"),
        Index("ix_interviews_application_id_scheduled_at", "application_id", "scheduled_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kind: Mapped[str] = mapped_column(String(20))
    interviewer: Mapped[str] = mapped_column(String(120), default="", server_default="")
    location: Mapped[str] = mapped_column(String(200), default="", server_default="")
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped[Application] = relationship(back_populates="interviews")
