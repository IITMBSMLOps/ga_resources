"""Send traffic to the IRIS API so the telemetry has something to show (Task 5).

    python scripts/traffic.py --url http://<EXTERNAL_IP> --phase normal  --n 300
    python scripts/traffic.py --url http://<EXTERNAL_IP> --phase shifted --n 300
    python scripts/traffic.py --url http://<EXTERNAL_IP> --phase invalid --n 50
"""

import argparse
import random
import time

import requests
from sklearn.datasets import load_iris

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
SAMPLES = load_iris().data.tolist()


def normal_payload() -> dict:
    """A real IRIS flower with a little measurement noise."""
    row = random.choice(SAMPLES)
    return {f: round(v + random.gauss(0, 0.1), 2) for f, v in zip(FEATURES, row)}


def shifted_payload() -> dict:
    """TODO (Task 5): simulate drifted production data, e.g. petal_length + 2 cm."""
    raise NotImplementedError


def invalid_payload() -> dict:
    """TODO (Task 5): bad input your API should reject and count by reason
    (a missing field, a negative value, ...)."""
    raise NotImplementedError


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
