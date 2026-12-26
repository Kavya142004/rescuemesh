"""How much does the self-healing help? Real station programs in random towns, with and without it.

    python -m bench.benchmark

Every town has 16 stations. When all ways are known, four stations lose their power, and in the next ten
seconds 30 messages are written. The same town runs a second time with ways that never change.
"""

import json
import random
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.core.config import Settings
from app.network.mesh import Mesh

OUT = Path(__file__).parent.parent / "app/network/benchmark.json"
PROGRAM = Settings.model_fields["station_program"].default
TOWNS, STATIONS, LOST, MESSAGES = 24, 16, 4, 30
START, WRITING, WAITING = 24, 10, 30  # seconds. "fixed" stations stop learning after 20 seconds


def make_town(luck: random.Random) -> dict[int, tuple[float, float]]:
    places = []
    while len(places) < STATIONS:
        place = luck.uniform(0, 1500), luck.uniform(0, 1000)
        if all((place[0] - x) ** 2 + (place[1] - y) ** 2 > 180**2 for x, y in places):
            places.append(place)
    return dict(enumerate(places, 1))


def choose_lost(mesh: Mesh, luck: random.Random) -> list[int] | None:
    """Stations whose loss leaves one connected group. Without a way nobody can deliver a message."""
    for _ in range(50):
        lost = luck.sample(range(1, STATIONS + 1), LOST)
        for number in lost:
            mesh.radio.forget(number)
        left = set(range(1, STATIONS + 1)) - set(lost)
        group, new = set(), {min(left)}
        while new:
            group |= new
            new = {b for b in left - group if any(mesh.radio.chances[a, b] >= 0.7 for a in new)}
        if group == left:
            return lost
    return None


def run(seed: int, fixed: bool) -> dict | None:
    luck = random.Random(seed)
    times: dict[int, float] = {}
    written: dict[int, float] = {}

    def on_event(what, number, *_):
        if what == "D":
            times.setdefault(number, time.monotonic() - written[number])

    mesh = Mesh(PROGRAM, make_town(luck), on_event, fixed, seed)
    try:
        lost = choose_lost(mesh, luck)
        if lost is None:
            return None
        for number in mesh.radio.positions:
            mesh.switch_on(number)
        time.sleep(START)
        for number in lost:
            mesh.switch_off(number)
        cut = time.monotonic()
        left = [n for n in mesh.radio.positions if n not in lost]
        healed = None
        for number in range(1, MESSAGES + 1):
            written[number] = time.monotonic()
            mesh.write(number, *luck.sample(left, 2), 2, "Benchmark message")
            while time.monotonic() - cut < number * WRITING / MESSAGES:
                if healed is None and mesh.is_healed():
                    healed = time.monotonic() - cut
                time.sleep(0.05)
        while healed is None and time.monotonic() - cut < WRITING + WAITING:
            healed = time.monotonic() - cut if mesh.is_healed() else None
            time.sleep(0.05)
        time.sleep(max(0, cut + WRITING + WAITING - time.monotonic()))
        return {"times": list(times.values()), "healed": healed}
    finally:
        mesh.close()


def summary(runs: list[dict]) -> dict:
    times = sorted(t for r in runs for t in r["times"])
    healed = [r["healed"] for r in runs if r["healed"] is not None]
    return {
        "delivered": round(len(times) / (len(runs) * MESSAGES), 4),
        "median_seconds": round(statistics.median(times), 2),
        "slowest_5_percent": round(times[int(0.95 * len(times))], 2),
        "networks_repaired": len(healed),
        "median_repair": round(statistics.median(healed), 1) if healed else None,
        "slowest_repair": round(max(healed), 1) if healed else None,
    }


def main():
    jobs = [(seed, fixed) for seed in range(TOWNS) for fixed in (False, True)]
    with ThreadPoolExecutor(6) as pool:
        results = dict(zip(jobs, pool.map(lambda job: run(*job), jobs), strict=True))
    towns = [seed for seed in range(TOWNS) if results[seed, False] and results[seed, True]]
    result = {
        "towns": len(towns),
        "stations": STATIONS,
        "lost": LOST,
        "messages": len(towns) * MESSAGES,
        "healing": summary([results[seed, False] for seed in towns]),
        "fixed": summary([results[seed, True] for seed in towns]),
    }
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
