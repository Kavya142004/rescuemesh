"""Demo data: a town with 18 stations on both sides of a river and some messages."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import Message, Station, User
from app.ml.triage import count_people, read_message

ACCOUNTS = (
    ("citizen@example.com", "Asha Rao", "citizen"),
    ("coordinator@example.com", "Meera Iyer", "coordinator"),
    ("admin@example.com", "Dev Admin", "admin"),
)
# number, name, metres from the left, metres from the top
STATIONS = (
    (1, "Rescue center", 1180, 470),
    (2, "City hospital", 1420, 330),
    (3, "Railway station", 930, 285),
    (4, "Old market", 1010, 660),
    (5, "North school", 1180, 170),
    (6, "Fire station", 1490, 600),
    (7, "Library", 1260, 750),
    (8, "Bus depot", 900, 130),
    (9, "Bridge tower", 700, 580),
    (10, "Mill", 640, 300),
    (11, "South temple", 1000, 930),
    (12, "Stadium", 1500, 880),
    (13, "Water works", 395, 545),
    (14, "West school", 390, 230),
    (15, "Boat house", 690, 850),
    (16, "Hill farm", 170, 380),
    (17, "Power station", 420, 760),
    (18, "Quarry", 150, 640),
)
# minutes ago, station, text
MESSAGES = (
    (12, 17, "The road to the power station is flooded, trucks cannot pass"),
    (11, 13, "We have no drinking water since yesterday, about 40 people here"),
    (10, 11, "We need food and blankets for 12 families in the temple"),
    (8, 14, "Two children are injured, we need a doctor and medicine"),
    (6, 12, "120 people sleep in the stadium, we need tents before the rain"),
    (4, 18, "Three workers are trapped under the wall, please send a rescue team"),
    (2, 15, "The bridge near the boat house is damaged, do not use it"),
    (1, 10, "My mother has no insulin left, she needs medical help today"),
)


def run(db: Session, password: str) -> list[str]:
    users = [
        User(email=email, full_name=name, role=role, password_hash=hash_password(password))
        for email, name, role in ACCOUNTS
    ]
    db.add_all(users)
    db.add_all(Station(id=n, name=name, x=x, y=y, is_center=n == 1) for n, name, x, y in STATIONS)
    db.flush()
    for minutes, station, text in MESSAGES:
        needs, priority = read_message(text)
        at = datetime.now(UTC) - timedelta(minutes=minutes)
        # No delivery time yet: the stations really bring these messages after the start
        db.add(Message(sender_id=users[0].id, from_id=station, to_id=1, text=text, needs=needs,
                       people=count_people(text), priority=priority, created_at=at))  # fmt: skip
    db.commit()
    return [email for email, _, _ in ACCOUNTS]
