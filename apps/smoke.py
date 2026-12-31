"""Check the packaged API and dashboard over loopback using only the standard library."""

import json
import os
from urllib.request import urlopen


def check() -> None:
    api = "http://127.0.0.1:" + os.getenv("API_PORT", "18000")
    dashboard = "http://127.0.0.1:" + os.getenv("DASHBOARD_PORT", "18501")
    with urlopen(dashboard + "/_stcore/health", timeout=10) as response:
        assert response.read() == b"ok"
    with urlopen(api + "/v1/runs/demo", timeout=10) as response:
        assert json.load(response)["metrics"]["control"] == [104, 768]
    with urlopen(api + "/v1/runs/targeting", timeout=10) as response:
        assert json.load(response)["metrics"]["decision"] == "Defer"
    print("Dashboard, synthetic A/A and targeting decision verified")


if __name__ == "__main__":
    check()
