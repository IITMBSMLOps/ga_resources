"""Send traffic to the IRIS API so your charts have something to show (Task 3).

Run the three phases one after another, a few minutes each:

    python scripts/traffic.py --url http://<EXTERNAL_IP> --phase normal  --n 300
    python scripts/traffic.py --url http://<EXTERNAL_IP> --phase shifted --n 300
    python scripts/traffic.py --url http://<EXTERNAL_IP> --phase invalid --n 100

What each phase should do to your charts:
    normal   average petal length about 3.8 cm, all three species predicted
    shifted  average petal length jumps by about 2 cm, more "virginica" answers
    invalid  rejected requests rise; the other two charts stay flat
"""

import argparse
import random
import time

import requests
from sklearn.datasets import load_iris

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
SAMPLES = load_iris().data.tolist()


def normal_payload() -> dict:
    """A real IRIS flower from the dataset."""
    row = random.choice(SAMPLES)
    return {f: round(v, 2) for f, v in zip(FEATURES, row)}


def shifted_payload() -> dict:
    """The same flowers with 2 cm added to petal length: data the model was not trained on."""
    payload = normal_payload()
    payload["petal_length"] = round(payload["petal_length"] + 2, 2)
    return payload


def invalid_payload() -> dict:
    """A request the API must reject: either a missing field or text instead of a number."""
    payload = normal_payload()
    if random.random() < 0.5:
        del payload["petal_length"]
    else:
        payload["petal_length"] = "abc"
    return payload


PHASES = {"normal": normal_payload, "shifted": shifted_payload, "invalid": invalid_payload}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="e.g. http://34.120.1.2")
    ap.add_argument("--phase", choices=PHASES, default="normal")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--rps", type=float, default=5, help="requests per second")
    a = ap.parse_args()

    codes: dict[int, int] = {}
    for _ in range(a.n):
        r = requests.post(f"{a.url.rstrip('/')}/predict", json=PHASES[a.phase](), timeout=10)
        codes[r.status_code] = codes.get(r.status_code, 0) + 1
        time.sleep(1 / a.rps)
    print(f"{a.phase}: sent {a.n} requests, status codes {codes}")


if __name__ == "__main__":
    main()
