"""Learns from real measurements how far a LoRa radio reaches in a city.

    python ml/fit_radio.py <folder of github.com/emanueleg/lora-rssi>

Data: Goldoni et al., "Experimental data set analysis of RSSI-based indoor and outdoor localization in
LoRa networks" (CC BY-SA 4.0). One sender in the city, eleven receivers at known places, and eight
fixed sensors in a field for the noise. The usual formula is: signal = start - 10 * n * log10(distance).
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent.parent / "app/network/radio.json"
WEAKEST = -123  # dBm, what a SX1276 chip can still read (data sheet, SF7, 125 kHz)


def main():
    folder = Path(sys.argv[1])
    city = folder / "localization-2018_data/localization_data"
    sender = np.loadtxt(city / "outdoor_target_coords.txt")
    receivers = np.loadtxt(city / "outdoor_anchors_coords.txt")
    signal = np.loadtxt(city / "outdoor_avg_rssi.txt")[
        :, :10
    ]  # ten settings, 0 means nothing arrived
    signal = np.array([row[row < 0].mean() if (row < 0).any() else np.nan for row in signal])
    distance = np.hypot(*(receivers - sender).T)
    heard = ~np.isnan(signal)

    x = np.log10(distance[heard])
    slope, start = np.polyfit(x, signal[heard], 1)
    walls = np.std(
        signal[heard] - (start + slope * x), ddof=2
    )  # some streets are better than others

    field = pd.read_csv(folder / "vineyard-2021_data/sensors_data.csv", sep=";")
    # The signal of a sensor that does not move still changes from packet to packet
    noise = field.groupby("nodeid").gtw_rssi.apply(lambda s: s.diff().std() / np.sqrt(2)).median()

    half = 10 ** ((WEAKEST - start) / slope)
    result = {
        "start": round(start, 2),
        "n": round(-slope / 10, 3),
        "walls": round(float(walls), 2),
        "noise": round(float(noise), 2),
        "weakest": WEAKEST,
        "half_distance": round(half),
        "receivers": int(heard.sum()),
        "measured": [
            [round(float(d)), round(float(s), 1)]
            for d, s in zip(distance[heard], signal[heard], strict=True)
        ],
    }
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))


main()
