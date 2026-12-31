"""Render each page against saved aggregates without contacting an external service."""

import json
from pathlib import Path
from unittest.mock import patch

import httpx
from streamlit.testing.v1 import AppTest

from apps.catalog import demo


def test_walkthrough() -> None:
    studies = {p.stem: json.loads(p.read_text()) for p in Path("portfolio").glob("*.json")}
    studies["demo"] = demo().model_dump(mode="json")
    m = studies["campaign"]["metrics"]

    def get(url: str, timeout: int) -> httpx.Response:
        req = httpx.Request("GET", url)
        path = req.url.path
        if path == "/v1/design":
            assert float(req.url.params["baseline"]) == m["baseline_assumed"]
            body = {"per_arm": m["required_per_arm"], "mde": m["detectable_lift"]}
        elif path == "/v1/runs":
            return httpx.Response(200, json=list(studies.values()), request=req)
        else:
            body = studies[path.split("/")[-1]]
        return httpx.Response(200, json=body, request=req)

    with patch("httpx.get", get):
        app = AppTest.from_file("../dashboard.py", default_timeout=20).run()
        assert not app.exception
        assert len(app.sidebar.radio[0].options) == 7
        for section in app.sidebar.radio[0].options:
            app.sidebar.radio[0].set_value(section).run()
            assert not app.exception and not app.error
            if section == "Experiment Designer":
                assert app.metric[0].value == "19,744"
            if section == "A/B Testing Lab":
                assert app.metric[0].value == "+0.722 pp"
                assert app.metric[3].value == "0.850"
                assert app.metric[4].value == "0.027"
                assert app.warning[0].value == m["guardrail"]
            if section == "Causal Inference Lab":
                for slug in ["policy", "dml"]:
                    app.main.radio[0].set_value(slug).run()
                    assert not app.exception


def test_policy_comparisons() -> None:
    """The comparator determines both the point estimate and bootstrap interval."""
    run = json.loads(Path("portfolio/targeting.json").read_text())
    campaign = json.loads(Path("portfolio/campaign.json").read_text())
    m = run["metrics"]

    def get(url: str, timeout: int) -> httpx.Response:
        return httpx.Response(
            200,
            json=run if url.endswith("targeting") else campaign,
            request=httpx.Request("GET", url),
        )

    with patch("httpx.get", get), patch("streamlit.plotly_chart") as chart:
        app = AppTest.from_file("../dashboard.py", default_timeout=20).run()
        assert app.segmented_control[0].value == "Random targeting"
        for baseline, field, count in [
            ("Random targeting", "vs_random_ci", 2),
            ("No email", "net_ci", 3),
        ]:
            app.segmented_control[0].set_value(baseline).run()
            assert not app.exception
            fig = chart.call_args.args[0]
            assert len(fig.data) == count
            assert fig.layout.xaxis.automargin and fig.layout.yaxis.automargin
            trace = fig.data[-1]
            point = trace.x[0]
            assert (
                abs(point - (m["vs_random"] if count == 2 else m["policies"]["uplift"]["net"]))
                < 1e-9
            )
            lo, hi = m["policies"]["uplift"][field]
            assert abs(point - trace.error_x.arrayminus[0] - lo) < 1e-9
            assert abs(point + trace.error_x.array[0] - hi) < 1e-9
