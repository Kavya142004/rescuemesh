"""Starts one C program (mesh/station.c) for each station and asks them what they know.

Python never decides about a way. It only switches stations on and off, gives them messages and listens.
"""

import secrets
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

from app.network.radio import Radio, State

GOOD = 0.7  # links that lose more packets come and go, nobody should depend on them


class Mesh:
    def __init__(
        self,
        program: Path,
        positions: dict[int, tuple[float, float]],
        on_event: Callable | None = None,
        fixed: bool = False,
        seed: int = 0,
        key: str | None = None,
    ):
        self.radio = Radio(dict(positions), on_event, seed)
        # All stations of a network have the same secret key. Packets with a wrong signature are ignored.
        self.environment = {"MESH_KEY": key or secrets.token_hex(16)}
        self.batteries = dict.fromkeys(positions, 100)
        self.program = [str(program)]
        self.options = ["fixed"] if fixed else []
        self.processes: dict[int, subprocess.Popen] = {}
        self.lock = threading.Lock()
        self.radio.start()

    def is_on(self, number: int) -> bool:
        process = self.processes.get(number)
        return process is not None and process.poll() is None

    def switch_on(self, number: int):
        with self.lock:
            if not self.is_on(number):
                words = [*self.program, str(number), str(self.radio.port), *self.options]
                self.processes[number] = subprocess.Popen(
                    words, stdin=subprocess.DEVNULL, env=self.environment
                )

    def switch_off(self, number: int):
        """Like a power cut: the program gets no chance to say goodbye."""
        with self.lock:
            process = self.processes.pop(number, None)
            if process:
                process.kill()
                process.wait()
            self.radio.forget(number)

    def write(self, message: int, a: int, b: int, priority: int, text: str) -> bool:
        """Gives a message to station a. False when the station cannot be reached."""
        address = self.radio.addresses.get(a)
        if not self.is_on(a) or address is None:
            return False
        packet = b"W\0" + message.to_bytes(4) + bytes([b, priority]) + text.encode()[:200]
        self.radio.send(packet, address)
        return True

    def set_battery(self, number: int, level: float):
        """The station gets the level like from a sensor. Below 50% it asks the others to go around it."""
        self.batteries[number] = level
        address = self.radio.addresses.get(number)
        if address:
            self.radio.send(b"B\0" + bytes([round(level)]), address)

    def states(self) -> dict[int, State]:
        with self.radio.lock:
            return dict(self.radio.states)

    def close(self):
        for number in list(self.processes):
            self.switch_off(number)
        self.radio.close()

    def way(self, a: int, b: int, states: dict[int, State] | None = None) -> list[int] | None:
        """Follows the tables of the stations from a to b, as a message would do it."""
        states = self.states() if states is None else states
        way = [a]
        while way[-1] != b:
            state = states.get(way[-1])
            step = state.next.get(b) if state else None
            if not step or step in way or not self.is_on(step):
                return None  # no way, a circle or a dead station
            way.append(step)
        return way

    def groups(self) -> list[set[int]]:
        """Stations that could talk to each other when all ways were perfect."""
        left = {n for n in self.radio.positions if self.is_on(n)}
        groups = []
        while left:
            group, new = set(), {left.pop()}
            while new:
                here = new.pop()
                group.add(here)
                near = {n for n in left if self.radio.chances[here, n] >= GOOD}
                left -= near
                new |= near
            groups.append(group)
        return groups

    def is_healed(self) -> bool:
        """Has every station a working way to every other station of its group?"""
        states = self.states()
        return all(
            self.way(a, b, states)
            for group in self.groups()
            for a in group
            for b in group
            if a != b
        )

    def wait_until_healed(self, seconds: float = 30) -> float | None:
        start = time.monotonic()
        while time.monotonic() - start < seconds:
            if self.is_healed():
                return time.monotonic() - start
            time.sleep(0.05)
        return None
