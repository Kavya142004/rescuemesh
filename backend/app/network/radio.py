"""The air between the stations.

All stations run on one computer, so they would always hear each other. This program stands in between: it
gets every packet and gives it only to the stations that could receive it. How far a radio reaches is not
invented, radio.json was fitted to measurements in a city (ml/fit_radio.py).
"""

import json
import math
import random
import socket
import threading
import time
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

FIT = json.loads((Path(__file__).parent / "radio.json").read_text())
PACKET = 512


def signal_strength(a: tuple[float, float], b: tuple[float, float], street: float) -> float:
    """Average signal in dBm. street is how much better or worse this way is than others."""
    distance = max(math.dist(a, b), 1.0)
    return FIT["start"] - 10 * FIT["n"] * math.log10(distance) + street


def chance(signal: float) -> float:
    """How many packets arrive (0 to 1), when the signal changes a little from packet to packet."""
    return 0.5 * (1 + math.erf((signal - FIT["weakest"]) / (FIT["noise"] * math.sqrt(2))))


def street_factor(a: int, b: int, seed: int = 0) -> float:
    """Buildings between two stations. The same pair always gets the same value."""
    return random.Random(f"{seed}-{min(a, b)}-{max(a, b)}").gauss(0, FIT["walls"])


@dataclass
class Hop:
    """One message went from one station to the next. The web page shows it."""

    message: int
    a: int
    b: int
    receipt: bool
    at: float


@dataclass
class State:
    """What a station said about itself: its queue, its ways and its links."""

    waiting: int
    next: dict[int, int]  # to every station: the next one on the way
    links: dict[int, int]  # neighbours with the cost of the link
    at: float


class Radio(threading.Thread):
    def __init__(
        self, positions: dict[int, tuple[float, float]], on_event: Callable | None, seed: int
    ):
        """positions: number of the station -> place in metres"""
        super().__init__(daemon=True, name="radio")
        self.positions = positions
        self.on_event = on_event  # function(what, message, station, first station, way, text)
        self.seed = seed
        self.chances: dict[tuple[int, int], float] = {}
        self.lock = threading.Lock()
        self.addresses: dict[int, tuple[str, int]] = {}
        self.states: dict[int, State] = {}
        self.hops: deque[Hop] = deque(maxlen=200)
        self.sent: Counter[int] = Counter()  # packets of each station, every packet costs energy
        self.random = random.Random()
        self.running = True
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("127.0.0.1", 0))
        self.socket.settimeout(0.5)
        self.port = self.socket.getsockname()[1]
        for number in self.positions:
            self.calculate(number)

    def calculate(self, number: int):
        """The chances between one station and all others, again after it moved."""
        for other, place in self.positions.items():
            if other != number:
                strength = signal_strength(
                    self.positions[number], place, street_factor(number, other, self.seed)
                )
                self.chances[number, other] = self.chances[other, number] = chance(strength)

    def run(self):
        while self.running:
            try:
                packet, address = self.socket.recvfrom(PACKET)
            except (TimeoutError, ConnectionError):
                continue
            except OSError:
                break  # closed
            if len(packet) >= 2:
                self.receive(packet, address)

    def receive(self, packet: bytes, address: tuple[str, int]):
        kind, sender = packet[0:1], packet[1]
        if sender not in self.positions:
            return
        with self.lock:
            self.addresses[sender] = address
            if kind == b"S":
                self.states[sender] = read_state(packet)
                return
            others = [(n, a) for n, a in self.addresses.items() if n != sender]
        if kind == b"E":
            if self.on_event:
                self.on_event(*read_event(packet))
            return
        self.sent[sender] += 1
        for number, other in others:
            if self.random.random() < self.chances.get((sender, number), 0):
                if kind == b"M" and packet[2] == number:
                    message = int.from_bytes(packet[3:7])
                    self.hops.append(Hop(message, sender, number, bool(packet[10]), time.time()))
                self.send(packet, other)

    def send(self, packet: bytes, address: tuple[str, int]):
        try:
            self.socket.sendto(packet, address)
        except OSError:
            pass  # this station was just switched off

    def forget(self, number: int):
        """A station that is off hears and says nothing."""
        with self.lock:
            self.addresses.pop(number, None)
            self.states.pop(number, None)

    def close(self):
        self.running = False
        self.socket.close()


def read_state(packet: bytes) -> State:
    rows = [packet[i : i + 3] for i in range(3, len(packet) - 2, 3)]
    ways = {number: row[0] for number, row in enumerate(rows, 1) if row[0]}
    links = {number: row[2] for number, row in enumerate(rows, 1) if row[2]}
    return State(packet[2], ways, links, time.time())


def read_event(packet: bytes) -> tuple[str, int, int, int, list[int], str]:
    end = 9 + packet[8]
    text = packet[end:].decode("utf-8", "replace")
    return (
        chr(packet[2]),
        int.from_bytes(packet[3:7]),
        packet[1],
        packet[7],
        list(packet[9:end]),
        text,
    )
