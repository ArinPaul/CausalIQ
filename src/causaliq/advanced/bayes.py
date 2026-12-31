"""Beta-binomial conversion sensitivity analysis."""

import numpy as np
from scipy.integrate import quad
from scipy.special import betainc, betaincc
from scipy.stats import beta


def posterior(events: int, total: int, prior: tuple[float, float]) -> tuple[float, float]:
    """Update successes and failures separately."""
    a, b = prior
    if not 0 <= events <= total or total <= 0 or min(a, b) <= 0 or not np.isfinite(prior).all():
        raise ValueError("invalid counts or prior")
    return a + events, b + total - events


def compare(
    control: tuple[int, int],
    email: tuple[int, int],
    prior: tuple[float, float],
    rng: np.random.Generator,
    draws: int,
) -> dict[str, float | tuple[float, float]]:
    """Return credible limits and positive-part regret per 1,000 assignments."""
    c, t = posterior(*control, prior), posterior(*email, prior)
    delta = rng.beta(*t, size=draws) - rng.beta(*c, size=draws)
    low, high = np.quantile(delta, [0.025, 0.975])
    # Resolve rare losses below Monte Carlo resolution by integrating beta tails.
    points = sorted({a / (a + b) for a, b in (c, t)})
    harm = quad(lambda x: beta.pdf(x, *c) * betainc(*t, x), 0, 1, points=points, epsabs=1e-17)[
        0
    ]
    loss = quad(lambda x: betaincc(*c, x) * betainc(*t, x), 0, 1, points=points, epsabs=1e-18)[
        0
    ]
    mean = t[0] / sum(t) - c[0] / sum(c)
    return {
        "control": c,
        "email": t,
        "mean": mean,
        "sample_mean": float(delta.mean()),
        "low": float(low),
        "high": float(high),
        "probability_positive": 1 - harm,
        "probability_harm": harm,
        "mean_mcse": float(delta.std(ddof=1) / np.sqrt(draws)),
        "loss_control": 1000 * (mean + loss),
        "loss_email": 1000 * loss,
    }
