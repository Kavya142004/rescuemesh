"""Records the real network of the demo town for the start page: python -m bench.record_demo"""

import json
import time
from pathlib import Path

from app.core.config import Settings
from app.network.mesh import Mesh
from app.seed import STATIONS

OUT = Path(__file__).parents[2] / "frontend/public/recording.json"
FROM, TO = 18, 1  # the quarry calls the rescue center
STEP, LENGTH = 0.2, 36


def main():
    mesh = Mesh(
        Settings.model_fields["station_program"].default, {n: (x, y) for n, _, x, y in STATIONS}
    )
    names = {n: name for n, name, _, _ in STATIONS}
    for number in names:
        mesh.switch_on(number)
    mesh.wait_until_healed()
    time.sleep(12)

    start, frames, cut, last_links = time.time(), [], None, None
    text = "The quarry calls the rescue center"
    while (now := time.time() - start) < LENGTH:
        step = len(frames)
        if step % 8 == 0:  # a message every 1.6 seconds
            mesh.write(step + 1, FROM, TO, 1, "Send help")
        way = mesh.way(FROM, TO)
        if step in (30, 75) and way:
            lost = way[len(way) // 2]
            mesh.switch_off(lost)
            cut, text = now, f"{names[lost]} loses its power"
        elif step == 130:
            for number in names:
                mesh.switch_on(number)
            text = "The power is back"
        elif cut and way and now - cut > 0.3:
            text, cut = f"New way found after {now - cut:.1f} seconds", None
        states = mesh.states()
        links = sorted(
            [a, b, c]
            for a, s in states.items()
            for b, c in s.links.items()
            if a < b and b in states and a in states[b].links
        )
        frame = {"on": sorted(n for n in names if mesh.is_on(n)), "way": way, "text": text}
        frame["hops"] = [
            [h.a, h.b, int(h.receipt)]
            for h in list(mesh.radio.hops)
            if start + now - STEP < h.at <= start + now
        ]
        if links != last_links:
            frame["links"] = last_links = links
        frames.append(frame)
        time.sleep(max(0, start + len(frames) * STEP - time.time()))
    mesh.close()
    stations = [
        {"id": n, "name": name, "x": x, "y": y, "is_center": n == 1} for n, name, x, y in STATIONS
    ]
    OUT.write_text(
        json.dumps({"step": STEP, "stations": stations, "frames": frames}, separators=(",", ":"))
    )
    texts = [f["text"] for f in frames]
    print(OUT.stat().st_size, [(i, t) for i, t in enumerate(texts) if i == 0 or t != texts[i - 1]])


if __name__ == "__main__":
    main()
