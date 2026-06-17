"""
Fetches the next G trains at Bedford-Nostrand Avs (G33) from the public MTAPI
service and pushes their arrival times (as UTC epoch seconds) to an Adafruit
IO feed. Designed to run on a schedule in GitHub Actions, so no hardware or
always-on computer is needed.

The board reads the feed and computes "minutes away" itself using its own
clock, so even though this runs only every few minutes the on-screen countdown
stays smooth between updates.

Reads two environment variables (set as GitHub Actions repo secrets):
    AIO_USERNAME, AIO_KEY
"""

import os
import json
import urllib.request
from datetime import datetime, timezone

STOP_ID = "G33"        # Bedford-Nostrand Avs
LINE = "G"
FEED_KEY = "g-train"   # must match the feed name in Adafruit IO and on the board
MAX_TRAINS = 4

API_URL = "https://api.wheresthefuckingtrain.com/by-id/" + STOP_ID

AIO_USER = os.environ["AIO_USERNAME"]
AIO_KEY = os.environ["AIO_KEY"]


def http_json(url, headers=None, body=None):
    request = urllib.request.Request(
        url,
        headers=headers or {},
        data=body,
        method="POST" if body else "GET",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode())


def collect(entries, now_epoch):
    """Return up to MAX_TRAINS upcoming arrival times as UTC epoch seconds."""
    out = []
    for entry in entries:
        if entry.get("route") != LINE:
            continue
        ts = int(datetime.fromisoformat(entry["time"]).timestamp())
        if ts >= now_epoch:
            out.append(ts)
    return sorted(out)[:MAX_TRAINS]


def main():
    now_epoch = int(datetime.now(timezone.utc).timestamp())
    station = http_json(API_URL)["data"][0]

    north = collect(station.get("N", []), now_epoch)  # toward Court Sq
    south = collect(station.get("S", []), now_epoch)  # toward Church Av
    value = ",".join(map(str, north)) + ";" + ",".join(map(str, south))

    push_url = "https://io.adafruit.com/api/v2/{}/feeds/{}/data".format(AIO_USER, FEED_KEY)
    http_json(
        push_url,
        headers={"X-AIO-Key": AIO_KEY, "Content-Type": "application/json"},
        body=json.dumps({"value": value}).encode(),
    )
    print("pushed:", value)


if __name__ == "__main__":
    main()
