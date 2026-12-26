import json
import random
import time
from datetime import datetime
from pathlib import Path

from flask import Blueprint, g, jsonify
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import login_required, read_body
from app.api.schemas import ApiModel
from app.core.errors import AppError, Forbidden, NotFound
from app.db.models import NetworkEvent, Station
from app.db.session import get_db
from app.ml.triage import load_model_card
from app.network.radio import FIT, chance, signal_strength
from app.services.audit import add_audit_log
from app.services.operator import get_operator

bp = Blueprint("network", __name__)
BENCHMARK = Path(__file__).parents[1] / "network/benchmark.json"


class EventOut(ApiModel):
    id: int
    kind: str
    text: str
    seconds: float | None
    created_at: datetime


class SwitchIn(BaseModel):
    on: bool


class BatteryIn(BaseModel):
    level: int = Field(ge=1, le=100)


class BreakIn(BaseModel):
    count: int = Field(3, ge=1, le=10)


def desk_only() -> None:
    if g.user.role not in ("coordinator", "admin"):
        raise Forbidden("Only the rescue center can do this.")


def get_station(number: int) -> Station:
    station = get_db().get(Station, number)
    if station is None:
        raise NotFound("Station not found.")
    return station


@bp.get("/network")
@login_required
def read_network():
    """What the stations know right now. The page asks every second."""
    db, mesh = get_db(), get_operator().mesh
    stations = list(db.scalars(select(Station).order_by(Station.id)))
    states = mesh.states()
    center = next((s.id for s in stations if s.is_center), None)
    result = []
    for s in stations:
        state = states.get(s.id)
        way = [s.id] if s.id == center else (center and mesh.way(s.id, center, states))
        result.append(
            {"id": s.id, "name": s.name, "x": s.x, "y": s.y, "is_center": s.is_center, "is_on": s.is_on,
             "battery": round(s.battery), "waiting": state.waiting if state else 0, "way": way or None}
        )  # fmt: skip
    links = [
        {"a": a, "b": b, "cost": cost}
        for a, state in states.items()
        for b, cost in state.links.items()
        if a < b and b in states and a in states[b].links
    ]
    since = time.time() - 4
    hops = [
        {"id": f"{h.message}-{h.a}-{h.b}-{h.at:.3f}", "message": h.message, "a": h.a, "b": h.b, "receipt": h.receipt,
         "age": round(time.time() - h.at, 2)}
        for h in list(mesh.radio.hops) if h.at > since
    ]  # fmt: skip
    events = db.scalars(select(NetworkEvent).order_by(NetworkEvent.id.desc()).limit(8))
    return jsonify(
        stations=result, links=links, hops=hops, events=[EventOut.model_validate(e) for e in events]
    )


@bp.post("/stations/<int:number>/switch")
@login_required
def switch_station(number: int):
    desk_only()
    station, on = get_station(number), read_body(SwitchIn).on
    if on and station.battery < 1:
        raise AppError("The battery is empty. Put in a new one first.")
    if station.is_on != on:
        add_audit_log(get_db(), g.user, "station.on" if on else "station.off", station.name)
        get_operator().switch(get_db(), [station], on)
    return "", 204


@bp.post("/stations/<int:number>/battery")
@login_required
def change_battery(number: int):
    """A new battery, or a weak one to see how the network goes around the station."""
    desk_only()
    station, level = get_station(number), read_body(BatteryIn).level
    add_audit_log(get_db(), g.user, "station.battery", f"{station.name} {level}%")
    get_operator().change_battery(get_db(), station, level)
    return "", 204


@bp.post("/network/break")
@login_required
def break_stations():
    """An exercise: some stations lose their power. The center stays on."""
    desk_only()
    query = select(Station).where(Station.is_on, Station.is_center.is_(False))
    stations = list(get_db().scalars(query))
    if not stations:
        raise AppError("All other stations are already off.")
    chosen = random.sample(stations, min(read_body(BreakIn).count, len(stations)))
    add_audit_log(get_db(), g.user, "network.exercise", ", ".join(s.name for s in chosen)[:200])
    get_operator().switch(get_db(), chosen, False)
    return jsonify(stations=[s.name for s in chosen])


@bp.post("/network/repair")
@login_required
def repair_stations():
    desk_only()
    stations = list(get_db().scalars(select(Station).where(Station.is_on.is_(False))))
    if stations:
        add_audit_log(get_db(), g.user, "network.repair", ", ".join(s.name for s in stations)[:200])
        get_operator().switch(get_db(), stations, True)
    return "", 204


@bp.get("/model-card")
@login_required
def model_card():
    """Results of the triage network, the radio and the benchmark."""
    curve = []
    for distance in range(50, 1001, 50):
        signal = signal_strength((0, 0), (distance, 0), 0)
        curve.append({"distance": distance, "chance": round(chance(signal), 3)})
    benchmark = json.loads(BENCHMARK.read_text())
    return jsonify(triage=load_model_card(), radio={**FIT, "curve": curve}, benchmark=benchmark)
