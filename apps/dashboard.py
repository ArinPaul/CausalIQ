"""Local evidence browser. Only the summary API can access PostgreSQL."""

import os
from typing import Any

import httpx
import plotly.graph_objects as go  # type: ignore[import-untyped]
import streamlit as st

type Data = dict[str, Any]
TEAL = "#007a70"
BLUE = "#476ca4"
URL = os.getenv("API_URL", "http://127.0.0.1:18000")
st.set_page_config(page_title="CausalIQ · Decision lab", layout="wide")


def fetch(path: str) -> Any:
    """Stop rendering on incomplete evidence instead of falling back to stale values."""
    try:
        response = httpx.get(URL + path, timeout=5)
        if response.status_code == 422:
            st.warning(
                "Choose a feasible lift and sample size. Total conversion must be below 100%."
            )
            st.stop()
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError:
        st.error("Study service unavailable. Check API health and reload.")
        st.stop()


def study(slug: str) -> Data:
    run: Data = fetch("/v1/runs/" + slug)
    return run


def stats(*pairs: tuple[str, str]) -> None:
    for col, (label, value) in zip(st.columns(len(pairs)), pairs, strict=True):
        col.metric(label, value, border=True)


def chart(fig: go.Figure, x: str, y: str = "") -> None:
    fig.update_layout(
        height=360 if y else 280,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#244555", size=14),
        xaxis=dict(gridcolor="#dfe8eb", zeroline=False, automargin=True),
        yaxis=dict(gridcolor="#e7edef", zeroline=False, automargin=True),
        margin=dict(l=65 if y else 155, r=35, t=40 if y else 15, b=60),
        xaxis_title=x,
        yaxis_title=y,
        legend=dict(orientation="h", y=1.15),
        hovermode="closest",
    )
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False})


def signed_usd(value: float) -> str:
    """Format modeled dollar differences without assuming their direction."""
    sign = "−" if value < 0 else "+" if value > 0 else ""
    return f"{sign}${abs(value):.2f}"


def decision(m: Data) -> None:
    lo, hi = m["policies"]["uplift"]["vs_random_ci"]
    stats(
        ("Uplift vs random", signed_usd(m["vs_random"])),
        ("Paired 95% interval", f"{signed_usd(lo)} to {signed_usd(hi)}"),
        ("Purchases", f"{m['events']} / {m['n']:,}"),
    )
    st.caption(
        "Modeled USD per 1,000 eligible customers · Assumed margin USD 40 · Email cost USD 0.05"
    )


def overview() -> None:
    m = study("targeting")["metrics"]
    st.caption("HILLSTROM    /    RANDOMIZED HOLDOUT    /    20% CONTACT BUDGET")
    st.title("Should we personalize the mailing?")
    st.markdown(
        f"**:orange-background[{m['decision']} the pilot]**  "
        f"With {m['contacts']:,} emails, predicted uplift could lose or earn money "
        "relative to random selection."
    )
    decision(m)
    with st.container(border=True):
        left, right = st.columns([3, 2])
        left.subheader("Value by targeting strategy")
        baseline = right.segmented_control(
            "Compare against",
            ["Random targeting", "No email"],
            default="Random targeting",
            selection_mode="single",
            required=True,
        )
        paired = baseline == "Random targeting"
        fig = go.Figure()
        policies = m["policies"]
        offset = policies["random"]["net"] if paired else 0
        for key, label, color in [
            ("random", "Random", BLUE),
            ("response", "Purchase likelihood", BLUE),
            ("uplift", "Predicted uplift", TEAL),
        ]:
            if paired and key == "random":
                continue
            row = policies[key]
            low, high = row["vs_random_ci" if paired else "net_ci"]
            net = row["net"] - offset
            fig.add_scatter(
                x=[net],
                y=[label],
                mode="markers+text",
                showlegend=False,
                text=[f"${net:.2f}"],
                textposition="top center",
                cliponaxis=False,
                textfont=dict(color=color, size=15),
                marker=dict(color=color, size=14),
                error_x=dict(
                    type="data",
                    array=[high - net],
                    arrayminus=[net - low],
                    color=color,
                    thickness=3,
                    width=8,
                ),
                hovertemplate="%{y} · $%{x:.2f}<br>"
                + f"95% interval [{low:.2f}, {high:.2f}] USD<extra></extra>",
            )
        fig.add_vline(x=0, line_dash="dot", line_color="#687888")
        fig.update_yaxes(showgrid=False, range=[-0.5, len(fig.data) - 0.5])
        fig.update_xaxes(tickprefix="$")
        chart(fig, "USD per 1,000 vs " + baseline.lower())
        st.caption(
            "Lines show 95% bootstrap intervals. Zero means no advantage. "
            "Purchase likelihood was an exploratory comparison."
        )
    with st.expander("Why can email work while targeting remains uncertain?"):
        p = study("campaign")["metrics"]["primary"]
        st.write(
            f"Email increased average conversion by {100 * p['difference']:.3f} "
            "percentage points in the development sample. Picking who benefits most "
            "is harder. The separate holdout contains few purchases, so the paired "
            "interval includes both losses and gains."
        )


def designer() -> None:
    st.title("Experiment Designer")
    st.write(
        "Plan a fixed-horizon conversion test with equal allocation, 80% power "
        "and a two-sided 5% significance level."
    )
    a, b, c = st.columns(3)
    rate = a.number_input("Control conversion (%)", 0.01, 99.99, 1.0, 0.1)
    lift = b.number_input("Absolute lift (percentage points)", 0.01, 99.99, 0.30, 0.05)
    n = c.number_input("Available per arm", 10, 100000000, 17055)
    plan = fetch(f"/v1/design?baseline={rate / 100}&lift={lift / 100}&available={n}")
    required = int(plan["per_arm"])
    stats(
        ("Required per arm", f"{required:,}"),
        ("Total required", f"{2 * required:,}"),
        ("Detectable lift", f"{100 * plan['mde']:.3f} pp"),
    )
    if n < required:
        st.warning(
            f"Allow {required - n:,} more independent customers per arm for this target."
        )
    else:
        st.success("Planned capacity covers this target.")
    st.caption(
        "A change from 1% to 1.3% is 0.3 percentage points. Freeze the sample "
        "size before looking at outcomes."
    )


def effect(p: Data) -> None:
    stats(
        ("Conversion difference", f"{100 * p['difference']:+.3f} pp"),
        ("95% interval", f"{100 * p['low']:.3f} to {100 * p['high']:.3f} pp"),
        ("Two-sided p", f"{p['p']:.3g}"),
    )


def experiment() -> None:
    run = study("campaign")
    m = run["metrics"]
    st.title("A/B Testing Lab")
    st.subheader("Experiment Analyzer")
    st.caption("Hillstrom · randomized development cohort · two-week purchase conversion")
    effect(m["primary"])
    st.table(
        [
            {"Assignment": label, "Customers": n, "Purchases": k, "Conversion": f"{k / n:.3%}"}
            for label, n, k in zip(
                ["Control", "Email"], m["control_and_email_n"], m["events"], strict=True
            )
        ]
    )
    st.subheader("Experiment Health")
    stats(
        ("Allocation p", f"{m['allocation_p']['development']:.3f}"),
        ("Max absolute standardized difference", f"{max(m['absolute_smd'].values()):.3f}"),
        ("Diagnostic issues", str(len(m["issues"]))),
    )
    if any(m["missing_by_arm"]):
        st.warning("Missing fields detected by assignment")
        st.json(m["missing_by_arm"])
    else:
        st.caption("No missing fields reported in either arm.")
    st.warning(m["guardrail"])
    if m["issues"]:
        st.write(m["issues"])
    with st.expander("What happens if we repeatedly check significance?"):
        null = study("advanced")["metrics"]["monitoring"]["null"]
        st.write("Simulated false positives when there is no effect")
        st.table(
            [
                {
                    "Rule": k,
                    "Rejection rate": f"{v['rejection']['mean']:.1%}",
                    "Simulation SE": f"{v['rejection']['mcse']:.2%}",
                }
                for k, v in null.items()
            ]
        )
    with st.expander("Synthetic A/A check · seed 802"):
        demo = study("demo")
        effect(demo["metrics"]["primary"])
        st.caption(demo["warning"])


def causal() -> None:
    st.title("Causal Inference Lab")
    labels = {"training": "Matching", "policy": "Difference-in-differences", "dml": "Double ML"}
    key = st.radio("Approach", list(labels), format_func=labels.__getitem__, horizontal=True)
    run = study(key)
    m = run["metrics"]
    st.subheader(run["title"])
    st.warning(run["warning"])
    if key == "training":
        st.write(f"{m['pairs']} matched pairs · flagged covariates: " + ", ".join(m["flags"]))
        st.table(
            [
                {"Covariate": k, "Before": round(v["before"], 3), "After": round(v["after"], 3)}
                for k, v in m["balance"].items()
            ]
        )
        st.caption(
            "Signed standardized differences. Residual imbalance can bias the "
            "matched earnings comparison even when treatment scores are close."
        )
    elif key == "policy":
        stats(
            ("First year · log points", f"{m['events']['0']['did']:.4f}"),
            ("Placebo · log points", f"{m['placebo']:.4f}"),
        )
        st.write(
            "A gap before treatment calls parallel trends into question. "
            "Too few states per cohort support reliable cluster intervals."
        )
    else:
        scenario = st.selectbox("Simulation", sorted(m), index=sorted(m).index("observed-full"))
        st.table(
            [
                {
                    "Estimator": k,
                    **{
                        stat: f"{m[scenario][k][stat]:.4f}" if stat in m[scenario][k] else "—"
                        for stat in ("bias", "rmse", "coverage", "coverage_mcse")
                    },
                }
                for k in ("crude", "regression", "ipw", "dml")
            ]
        )
        st.caption(
            "Bias and RMSE use outcome units. Coverage is the fraction of 95% "
            "intervals containing the truth. MCSE measures simulation uncertainty. "
            "A dash means no interval was estimated."
        )


def uplift() -> None:
    m = study("targeting")["metrics"]
    st.title("Uplift Explorer")
    st.write(
        "Response ranks likely buyers. Uplift ranks predicted changes in purchase "
        "probability caused by email."
    )
    fig = go.Figure()
    for key, color in [("uplift", TEAL), ("response", BLUE)]:
        line = m["curves"][key]
        fig.add_scatter(
            x=line["reach"],
            y=line["gain"],
            mode="lines",
            line_color=color,
            name=f"{key.title()} · Qini {line['qini']:.2f}",
        )
    fig.add_scatter(
        x=[0, 1],
        y=[0, m["policies"]["all"]["gain"]],
        mode="lines",
        line=dict(color="#697f89", dash="dash"),
        name="Random targeting",
    )
    fig.add_vline(x=0.2, line_dash="dot", annotation_text="20% cap")
    fig.update_xaxes(tickformat=".0%")
    chart(fig, "Share contacted", "Extra purchases per 1,000")
    st.caption(
        "Qini measures area above random targeting. Curves are descriptive. "
        "The budget and model were locked before scoring."
    )
    decision(m)
    st.warning("The holdout has been evaluated once. Testing another cap requires fresh data.")


def business() -> None:
    m = study("targeting")["metrics"]
    st.title("Business Impact")
    decision(m)
    st.subheader("How sensitive is value to unit economics?")
    margin = st.radio(
        "Assumed margin per purchase (USD)",
        sorted({r["margin"] for r in m["sensitivity"]}),
        index=1,
        horizontal=True,
    )
    st.table(
        [
            {
                "Cost per email": f"${r['cost']:.2f}",
                "Net vs no email": f"${r['net']:.2f}",
                "Net vs random": f"${r['vs_random']:.2f}",
            }
            for r in m["sensitivity"]
            if r["margin"] == margin
        ]
    )
    st.caption(
        "Scenario estimates per 1,000 eligible customers. Contact costs cancel "
        "at equal reach. The interval above applies only to the original assumptions."
    )
    st.warning("Modeled contribution excludes implementation costs and unsubscribe harm.")


def registry() -> None:
    st.title("Experiment Registry")
    options = {r["id"]: r["title"] for r in fetch("/v1/runs")}
    key = st.selectbox("Published study", list(options), format_func=options.__getitem__)
    run = study(key)
    st.subheader(run["kind"] + " · " + run["title"])
    st.warning(run["warning"])
    st.caption("Source and SHA-256 · synthetic demo hashes the generated development sample")
    st.code(run["source"] + "\n" + run["digest"], wrap_lines=True)
    st.json(run["metrics"], expanded=False)


pages = {
    "Executive Overview": overview,
    "Experiment Designer": designer,
    "A/B Testing Lab": experiment,
    "Causal Inference Lab": causal,
    "Uplift Explorer": uplift,
    "Business Impact": business,
    "Experiment Registry": registry,
}
with st.sidebar:
    st.title("Causal:green[IQ]")
    st.caption("EXPERIMENTATION & CAUSAL INFERENCE")
    st.divider()
    page = st.radio("Workspace", list(pages), label_visibility="collapsed")
    st.divider()
    st.caption("Local portfolio · Read-only evidence")
pages[page]()
