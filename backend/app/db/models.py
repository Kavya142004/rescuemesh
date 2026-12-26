import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Double,
    ForeignKey,
    Index,
    MetaData,
    String,
    TypeDecorator,
    text,
)
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ROLES = ("citizen", "coordinator", "admin")


class UtcDateTime(TypeDecorator):
    """MySQL does not store a time zone. We save UTC and add the zone again when reading."""

    impl = DATETIME(fsp=6)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(UTC).replace(tzinfo=None) if value else None

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=UTC) if value else None


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    # FLOAT has only 7 digits in MySQL, so numbers are saved as DOUBLE.
    type_annotation_map = {datetime: UtcDateTime, float: Double}


def uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def created() -> Mapped[datetime]:
    return mapped_column(default=lambda: datetime.now(UTC))


def fk(target: str, *, ondelete: str = "CASCADE", **kwargs) -> Mapped:
    return mapped_column(ForeignKey(target, ondelete=ondelete), **kwargs)


def one_of(column: str, values: tuple[str, ...]) -> CheckConstraint:
    allowed = ", ".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=column)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        one_of("role", ROLES),
        one_of("theme", ("system", "light", "dark")),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=ROLES[0])
    is_active: Mapped[bool] = mapped_column(default=True)
    theme: Mapped[str] = mapped_column(String(10), default="system")
    notifications_enabled: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = created()
    last_login_at: Mapped[datetime | None]


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = fk("users.id", index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = created()

    user: Mapped[User] = relationship()


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_created", "user_id", text("created_at DESC")),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = fk("users.id")
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(String(500))
    link: Mapped[str | None] = mapped_column(String(300))
    read_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = created()


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_created", text("created_at DESC")),)

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL")
    action: Mapped[str] = mapped_column(String(50))
    target: Mapped[str] = mapped_column(String(200))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = created()

    actor: Mapped[User | None] = relationship()


class Station(Base):
    """A place with a radio. The number is also the number in the radio packets (1 to 31)."""

    __tablename__ = "stations"
    __table_args__ = (CheckConstraint("id BETWEEN 1 AND 31", name="id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    x: Mapped[float]  # metres from the left edge of the map
    y: Mapped[float]  # metres from the top edge
    is_center: Mapped[bool] = mapped_column(default=False)  # the coordinators sit here
    is_on: Mapped[bool] = mapped_column(default=True)
    battery: Mapped[float] = mapped_column(Double, default=100, server_default="100")  # in %


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("priority BETWEEN 1 AND 3", name="priority"),
        Index("ix_messages_open", "helped_at", "priority", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[uuid.UUID] = fk("users.id", index=True)
    from_id: Mapped[int] = fk("stations.id", ondelete="RESTRICT")
    to_id: Mapped[int] = fk("stations.id", ondelete="RESTRICT")
    answer_to_id: Mapped[int | None] = fk("messages.id")
    text: Mapped[str] = mapped_column(String(200))
    needs: Mapped[list[str]] = mapped_column(JSON, default=list)  # what the network read
    people: Mapped[str | None] = mapped_column(String(30))  # for example "40 people"
    priority: Mapped[int]  # 1: life in danger, 2: basic needs, 3: information
    created_at: Mapped[datetime] = created()
    delivered_at: Mapped[datetime | None]  # it arrived at the other end
    confirmed_at: Mapped[datetime | None]  # the first station knows that it arrived
    way: Mapped[list[int]] = mapped_column(JSON, default=list)  # the stations it went through
    helped_at: Mapped[datetime | None]
    helped_by_id: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL")

    sender: Mapped[User] = relationship(foreign_keys=sender_id)
    answers: Mapped[list["Message"]] = relationship(order_by="Message.id")


class NetworkEvent(Base):
    """What happened in the network, for example a lost station and how long the repair took."""

    __tablename__ = "network_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))
    text: Mapped[str] = mapped_column(String(200))
    seconds: Mapped[float | None]
    created_at: Mapped[datetime] = created()
