from datetime import UTC, datetime
from typing import Literal

from flask import Blueprint, g, jsonify
from pydantic import BaseModel, Field, computed_field, field_validator
from sqlalchemy import select

from app.api.deps import login_required, paginate, read_body, read_query
from app.api.network import desk_only, get_station
from app.api.schemas import ApiModel
from app.core.cache import check_rate_limit
from app.core.config import get_settings
from app.core.errors import AppError, Conflict, NotFound
from app.db.models import Message, Station
from app.db.session import get_db
from app.ml.triage import LIFE, count_people, find_reasons, read_message
from app.services.audit import add_audit_log
from app.services.operator import get_operator

bp = Blueprint("messages", __name__, url_prefix="/messages")


class SenderOut(ApiModel):
    full_name: str


class MessageOut(ApiModel):
    id: int
    sender: SenderOut
    from_id: int
    to_id: int
    text: str
    needs: list[str]
    people: str | None
    priority: int
    created_at: datetime
    delivered_at: datetime | None
    confirmed_at: datetime | None
    way: list[int]
    helped_at: datetime | None


class MessageDetail(MessageOut):
    answers: list[MessageOut]

    @computed_field
    @property
    def reasons(self) -> list[str]:
        """The words that explain the triage. They are calculated again, so nothing has to be saved."""
        return find_reasons(self.text)


class TextIn(BaseModel):
    text: str = Field(min_length=3, max_length=200)

    @field_validator("text")
    @classmethod
    def fits_into_a_packet(cls, text: str) -> str:
        if len(text.strip().encode()) > 200:  # Hindi letters need three bytes
            raise ValueError("The message is too long for one radio packet.")
        return text.strip()


class MessageIn(TextIn):
    station_id: int
    in_danger: bool = False


class MessageFilter(BaseModel):
    status: Literal["open", "helped", "all"] = "open"
    priority: int | None = Field(None, ge=1, le=3)


def find_message(number: int) -> Message:
    """Citizens see their own messages, the center sees what arrived. The rest answers "not found"."""
    message = get_db().get(Message, number)
    if message is None or message.answer_to_id:
        raise NotFound("Message not found.")
    has_arrived = g.user.role != "citizen" and message.delivered_at is not None
    if message.sender_id != g.user.id and not has_arrived:
        raise NotFound("Message not found.")
    return message


def send(message: Message) -> None:
    """Save first, then give it to the station. When the station is off, it is sent again later."""
    get_db().add(message)
    get_db().commit()
    get_operator().send(message)


@bp.post("/read")
@login_required
def try_reading():
    """While somebody writes: what does the network understand?"""
    check_rate_limit(f"read:{g.user.id}", 90, 60)
    text = read_body(TextIn).text
    needs, priority = read_message(text)
    return jsonify(
        needs=needs, priority=priority, reasons=find_reasons(text), people=count_people(text)
    )


@bp.post("")
@login_required
def write_message():
    check_rate_limit(f"write:{g.user.id}", get_settings().max_messages_per_minute, 60)
    body = read_body(MessageIn)
    station = get_station(body.station_id)
    center = get_db().scalar(select(Station).where(Station.is_center))
    if station.is_center or center is None:
        raise AppError("Choose the station where you are.")
    needs, priority = read_message(body.text)
    # A person can make a message more urgent, but the network cannot overrule a person
    message = Message(sender_id=g.user.id, from_id=station.id, to_id=center.id, text=body.text,
                      needs=needs, people=count_people(body.text), priority=LIFE if body.in_danger else priority)  # fmt: skip
    send(message)
    return jsonify(MessageDetail.model_validate(message)), 201


@bp.get("")
@login_required
def list_messages():
    filters = read_query(MessageFilter)
    query = select(Message).where(Message.answer_to_id.is_(None))
    if g.user.role == "citizen":
        query = query.where(Message.sender_id == g.user.id)
    else:
        query = query.where(Message.delivered_at.is_not(None))
    if filters.status != "all":
        is_open = Message.helped_at.is_(None)
        query = query.where(is_open if filters.status == "open" else ~is_open)
    if filters.priority:
        query = query.where(Message.priority == filters.priority)
    by_urgency = [Message.priority] if filters.status == "open" else []
    return paginate(query.order_by(*by_urgency, Message.id.desc()), MessageOut)


@bp.get("/<int:number>")
@login_required
def read_one(number: int):
    return jsonify(MessageDetail.model_validate(find_message(number)))


@bp.post("/<int:number>/answers")
@login_required
def answer(number: int):
    """The answer travels back over the same network of stations."""
    desk_only()
    message = find_message(number)
    if message.delivered_at is None:
        raise Conflict("This message has not arrived in the center yet.")
    send(Message(sender_id=g.user.id, from_id=message.to_id, to_id=message.from_id, answer_to_id=message.id,
                 text=read_body(TextIn).text, priority=message.priority))  # fmt: skip
    get_db().refresh(message)
    return jsonify(MessageDetail.model_validate(message)), 201


@bp.post("/<int:number>/helped")
@login_required
def mark_helped(number: int):
    desk_only()
    message = find_message(number)
    if message.helped_at is None:
        message.helped_at, message.helped_by_id = datetime.now(UTC), g.user.id
        add_audit_log(get_db(), g.user, "message.helped", f"Message {message.id}")
        get_db().commit()
    return jsonify(MessageDetail.model_validate(message))
