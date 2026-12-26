"""Connects the web application with the running network of stations.

There is one network for the whole application. It starts with the first request, because a command like
"seed" does not need it.
"""

import logging
import threading
import time
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Message, NetworkEvent, Station, User
from app.db.session import get_sessionmaker
from app.network.mesh import Mesh
from app.services.notifications import notify

logger = logging.getLogger(__name__)
BATTERY_PACKETS = (
    50_000  # a full battery is enough for so many packets, about 3 hours in this fast simulation
)


class Operator:
    def __init__(self):
        with get_sessionmaker()() as db:
            stations = list(db.scalars(select(Station)))
        self.mesh = Mesh(
            get_settings().station_program, {s.id: (s.x, s.y) for s in stations}, self.on_event,
            key=get_settings().mesh_key,
        )  # fmt: skip
        self.mesh.batteries = {s.id: s.battery for s in stations}
        self.change = 0  # counts the changes, only the last one is measured
        for station in stations:
            if station.is_on:
                self.mesh.switch_on(station.id)
        threading.Thread(target=self.deliver_open, daemon=True).start()
        threading.Thread(target=self.use_batteries, daemon=True).start()

    # ---------- stations ----------

    def switch(self, db: Session, stations: list[Station], on: bool):
        for station in stations:
            station.is_on = on
            (self.mesh.switch_on if on else self.mesh.switch_off)(station.id)
        names = ", ".join(s.name for s in stations)
        db.add(
            NetworkEvent(kind="on" if on else "off", text=f"{names} {'on' if on else 'off'}"[:200])
        )
        db.commit()
        self.change += 1
        threading.Thread(target=self.measure_healing, args=(self.change,), daemon=True).start()

    def change_battery(self, db: Session, station: Station, level: float):
        station.battery = level
        db.commit()
        self.mesh.set_battery(station.id, level)

    def use_batteries(self):
        """Every packet needs energy. A station with an empty battery is lost like after a power cut."""
        while self.mesh.radio.running:
            time.sleep(5)
            try:
                with get_sessionmaker()() as db:
                    for station in db.scalars(
                        select(Station).where(Station.is_on, Station.is_center.is_(False))
                    ):
                        used = 100 * self.mesh.radio.sent.pop(station.id, 0) / BATTERY_PACKETS
                        level = max(0.0, station.battery - used)
                        if used and self.mesh.radio.running:
                            self.change_battery(db, station, level)
                            if level == 0:
                                db.add(
                                    NetworkEvent(
                                        kind="battery",
                                        text=f"The battery of {station.name} is empty",
                                    )
                                )
                                self.switch(db, [station], False)
            except Exception:
                logger.exception("Could not save the batteries")

    def measure_healing(self, change: int):
        """Asks the tables of the stations until everybody has a working way again."""
        time.sleep(0.2)
        seconds = self.mesh.wait_until_healed(60)
        if seconds is None or change != self.change:
            return
        groups = sorted(self.mesh.groups(), key=len, reverse=True)
        alone = sum(len(group) for group in groups[1:])
        text = (
            "All stations are connected"
            if not alone
            else f"Repaired, but {alone} stations are cut off"
        )
        with get_sessionmaker()() as db:
            db.add(NetworkEvent(kind="healed", text=text, seconds=round(seconds + 0.2, 1)))
            db.commit()

    # ---------- messages ----------

    def send(self, message: Message) -> bool:
        return self.mesh.write(
            message.id, message.from_id, message.to_id, message.priority, message.text
        )

    def deliver_open(self):
        """A station that lost its power forgot its messages. The phone still has them and gives them again."""
        while self.mesh.radio.running:
            time.sleep(5)
            try:
                with get_sessionmaker()() as db:
                    # A station ignores a message that it already has, so sending twice does no harm
                    open_messages = select(Message).where(Message.delivered_at.is_(None))
                    for message in db.scalars(
                        open_messages.order_by(Message.priority, Message.id).limit(50)
                    ):
                        self.send(message)
            except Exception:
                logger.exception("Could not send open messages again")

    def on_event(self, what: str, number: int, station: int, first: int, way: list[int], text: str):
        """The radio thread calls this when a message or its receipt arrived."""
        try:
            with get_sessionmaker()() as db:
                message = db.get(Message, number, with_for_update=True)
                now = datetime.now(UTC)
                if message is None or station != (
                    message.to_id if what == "D" else message.from_id
                ):
                    return
                if what == "D" and message.delivered_at is None:
                    message.delivered_at, message.way = now, [*way, station]
                    message.text = text  # the center reads what came out of the network
                    self.tell_people(db, message)
                elif what == "R" and message.confirmed_at is None:
                    message.confirmed_at = now
                db.commit()
        except Exception:
            logger.exception("Could not save the event of message %s", number)

    def tell_people(self, db: Session, message: Message):
        link = f"/app/messages/{message.answer_to_id or message.id}"
        if message.answer_to_id:
            question = db.get(Message, message.answer_to_id)
            notify(db, question.sender, "Answer from the rescue center", message.text, link)
        elif message.priority == 1:
            for user in db.scalars(select(User).where(User.role == "coordinator", User.is_active)):
                notify(db, user, "Life in danger", message.text, link)


_operator: Operator | None = None
_lock = threading.Lock()


def get_operator() -> Operator:
    global _operator
    with _lock:
        if _operator is None:
            _operator = Operator()
        return _operator


def stop_operator():
    """For the tests and after new demo data."""
    global _operator
    with _lock:
        if _operator:
            _operator.mesh.close()
            _operator = None
