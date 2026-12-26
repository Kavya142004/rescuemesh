import pytest
from sqlalchemy import select

from app.db.models import Message, NetworkEvent, Station
from app.ml.triage import count_people, find_reasons, load_model_card, read_message
from app.services.operator import get_operator
from tests.conftest import wait_for


@pytest.fixture
def town(db, program):
    """Center 1, then 2 and 3 on the way to 4. All links are perfect or not there."""
    places = {1: (0, 0), 2: (300, 0), 3: (300, 280), 4: (600, 140)}
    db.add_all(
        Station(id=n, name=f"Place {n}", x=x, y=y, is_center=n == 1) for n, (x, y) in places.items()
    )
    db.commit()
    mesh = get_operator().mesh
    for a in places:
        for b in places:
            mesh.radio.chances[a, b] = 0.0 if {a, b} == {1, 4} else 1.0
    assert mesh.wait_until_healed(15) and wait_for(lambda: mesh.way(4, 1))
    return mesh


@pytest.fixture
def center(make_account):
    return make_account("center@example.com", role="coordinator")


def test_triage_reads_the_need():
    needs, priority = read_message(
        "Two people are injured and bleeding, we need a doctor and medicine"
    )
    assert "medical" in needs and priority == 1
    needs, priority = read_message("We have no drinking water and nothing to eat")
    assert {"water", "food"} <= set(needs) and priority == 2
    assert read_message("The sun is shining")[1] == 3
    assert read_message("???") == ([], 3)
    assert "water" in find_reasons("Hello, we have no drinking water")
    assert find_reasons("The sun is shining") == find_reasons("???") == []
    assert load_model_card()["test"]["messages"] > 1000


@pytest.mark.parametrize(
    ("text", "people"),
    [
        ("We have no water, about 40 people here", "40 people"),
        ("Two injured children and 12 families in the temple", "12 families"),
        ("1,200 people sleep outside", "1200 people"),
        ("three workers are trapped", "3 workers"),
        ("Bridge 12 is damaged, call 5551234", None),
        ("Somebody needs help", None),
    ],
)
def test_number_of_people(text, people):
    assert count_people(text) == people


def test_message_goes_through_the_network(user, center, town):
    body = {"station_id": 4, "text": "We have no drinking water"}
    sent = user.post("/messages", json=body)
    assert sent.status_code == 201
    path = f"/messages/{sent.json['id']}"
    assert wait_for(lambda: user.get(path).json["confirmed_at"])
    message = center.get(path).json
    assert message["way"] in ([4, 2, 1], [4, 3, 1])
    assert message["needs"][0] == "water" and message["priority"] == 2
    assert "water" in message["reasons"]

    answer = center.post(f"{path}/answers", json={"text": "A truck is coming at 5 pm"})
    assert answer.status_code == 201
    assert wait_for(lambda: user.get(path).json["answers"][0]["delivered_at"])
    assert user.get("/notifications").json["items"][0]["title"] == "Answer from the rescue center"
    assert center.post(f"{path}/helped").json["helped_at"]
    assert center.get("/messages").json["total"] == 0
    assert user.get("/messages?status=helped").json["total"] == 1


def test_person_can_say_that_a_life_is_in_danger(user, center, town):
    body = {"station_id": 2, "text": "Please come quickly", "in_danger": True}
    assert user.post("/messages", json=body).json["priority"] == 1
    assert wait_for(lambda: center.get("/notifications").json["unread"] == 1)


def test_message_waits_until_the_station_has_power(user, center, town):
    assert center.post("/stations/4/switch", json={"on": False}).status_code == 204
    number = user.post("/messages", json={"station_id": 4, "text": "Is anybody there?"}).json["id"]
    assert user.get(f"/messages/{number}").json["delivered_at"] is None
    assert center.get(f"/messages/{number}").status_code == 404  # nobody in the center knows it yet
    assert center.get("/messages").json["total"] == 0
    center.post("/network/repair")
    assert wait_for(lambda: user.get(f"/messages/{number}").json["delivered_at"], 25)


def test_network_page_and_healing(user, center, town, db):
    # A way to everybody can exist before the last link is measured
    assert wait_for(lambda: len(user.get("/network").json["links"]) == 5)
    state = user.get("/network").json
    assert [s["is_on"] for s in state["stations"]] == [True] * 4
    assert next(s for s in state["stations"] if s["id"] == 4)["way"][-1] == 1
    assert {(link["a"], link["b"]) for link in state["links"]} == {
        (1, 2),
        (1, 3),
        (2, 3),
        (2, 4),
        (3, 4),
    }

    middle = state["stations"][3]["way"][1]
    center.post(f"/stations/{middle}/switch", json={"on": False})
    assert wait_for(
        lambda: db.scalar(select(NetworkEvent).where(NetworkEvent.kind == "healed")), 25
    )
    assert wait_for(lambda: user.get("/network").json["stations"][3]["way"] == [4, 5 - middle, 1])
    assert user.get("/network").json["events"][0]["seconds"] < 20


def test_exercise(center, town):
    assert len(center.post("/network/break", json={"count": 10}).json["stations"]) == 3
    assert center.post("/network/break", json={"count": 1}).status_code == 400
    states = center.get("/network").json["stations"]
    assert [s["is_on"] for s in states] == [True, False, False, False]


def test_rules(user, make_account, town, db):
    for wrong in ({"station_id": 1, "text": "Hello"}, {"station_id": 9, "text": "Hello"}):
        assert user.post("/messages", json=wrong).status_code in (400, 404)
    assert user.post("/messages", json={"station_id": 2, "text": "मदद " * 40}).status_code == 422
    for path in ("/network/break", "/network/repair", "/stations/2/switch"):
        assert user.post(path, json={"on": False}).status_code == 403
    number = user.post("/messages", json={"station_id": 2, "text": "My message"}).json["id"]
    other = make_account("kabir@example.com")
    assert other.get(f"/messages/{number}").status_code == 404
    assert other.get("/messages?status=all").json["total"] == 0
    assert user.post(f"/messages/{number}/helped").status_code == 403
    assert user.post("/messages/read", json={"text": "we need tents"}).json["needs"] == ["shelter"]
    assert user.get("/model-card").json["radio"]["curve"][0]["chance"] > 0.9
    assert db.scalar(select(Message.id).where(Message.id == number)) == number
