"use strict";
const $ = (selector) => document.querySelector(selector);
const d = evidence;
const money = (x) => (x < 0 ? "−" : "") + "$" + Math.abs(x).toFixed(2);
const pct = (x) => (100 * x).toFixed(3) + "%";
const count = (n) => n.toLocaleString("en-US");
const repo = "https://github.com/ArinPaul/CausalIQ/blob/main/";
const source = (path, label) =>
  '<a href="' + repo + path + '">' + label + " ↗</a>";
const heading = (topic, title, summary) =>
  `<small>${topic}</small><h1>${title}</h1><p class="lead">${summary}</p>`;
const metrics = (rows) =>
  '<div class="metrics">' +
  rows.map(([k, v]) => `<div><span>${k}</span><b>${v}</b></div>`).join("") +
  "</div>";
const panel = (body) => '<section class="panel">' + body + "</section>";
const pages = [
  ["decision", "Decision", decision],
  ["experiment", "A/B test", experiment],
  ["uplift", "Uplift curves", uplift],
  ["value", "Business impact", value],
  ["methods", "Causal methods", methods],
];
const steps = [
  [
    "experiment",
    "Did sending the email cause more purchases? Compare assignment groups before discussing prediction.",
  ],
  [
    "uplift",
    "Find the 20% budget line. Explain why a likely buyer might buy without an email.",
  ],
  [
    "value",
    "Change the email cost. Why does net value change while the advantage over random selection stays fixed?",
  ],
  [
    "methods",
    "Compare observable imbalance with a hidden confounder. What can the model actually identify?",
  ],
  [
    "decision",
    "Switch the baseline to no email, then back to random targeting. Which comparison justifies personalization?",
  ],
];
let presenting = false;
function decision() {
  const [lo, hi] = d.policies.uplift.vs_random_ci;
  return (
    heading(
      "Retail · Randomized holdout · 20% contact budget",
      "Who should get the email?",
      "<strong>Defer personalized targeting.</strong> With " +
        count(d.contacts) +
        " emails to send, the model has no clear advantage over choosing recipients at random.",
    ) +
    metrics([
      ["Uplift vs random", money(d.vs_random)],
      ["Paired 95% interval", money(lo) + " to " + money(hi)],
      ["Purchases on holdout", d.purchases + " / " + count(d.n)],
    ]) +
    panel(`<div class="row"><h2>Value by targeting strategy</h2><div class="switch" role="group" aria-label="Compare against">
      <button data-mode="paired">Vs random</button><button data-mode="net">Vs no email</button></div></div>
      <p>Modeled USD per 1,000 eligible customers · $40 margin per purchase · $0.05 per email</p>
      <div id="intervals" aria-live="polite"></div>
      <p class="note">Dots show estimates. Lines show 95% bootstrap intervals. The dashed line marks zero advantage.</p>`) +
    "<p>The T-learner won on validation data. Purchase likelihood was an exploratory comparison. Choosing it after seeing the holdout would require a fresh evaluation.</p>" +
    "<p>In simulation, a shared trial emailing 50% of 210,000 fresh customers reached 80.7% power to detect a $20 advantage per 1,000 at a $40 margin. Both policies would still email 20% in deployment. Power depends on purchase rates within score groups.</p>" +
    source("README.md#4-size-the-next-experiment", "Review the trial design") +
    " · " +
    source("portfolio/targeting.json", "View targeting estimates")
  );
}
function compare(paired) {
  document
    .querySelectorAll("[data-mode]")
    .forEach((b) =>
      b.setAttribute(
        "aria-pressed",
        String((b.dataset.mode === "paired") === paired),
      ),
    );
  const pos = (x) => (x + 100) / 2.5;
  const rows = [
    ["uplift", "Predicted uplift", "var(--green)"],
    ["response", "Purchase likelihood", "var(--blue)"],
  ];
  if (!paired) rows.push(["random", "Random selection", "var(--muted)"]);
  $("#intervals").innerHTML =
    '<div class="plot">' +
    rows
      .map(([key, name, color], i) => {
        const p = d.policies[key],
          net = p.net - (paired ? d.policies.random.net : 0);
        const [lo, hi] = paired ? p.vs_random_ci : p.net_ci;
        return `<strong style="grid-row:${i * 2 + 1}" class="strategy">${name}</strong>
      <div class="track" style="color:${color}" aria-hidden="true">
      <div class="range" style="left:${pos(lo)}%;width:${pos(hi) - pos(lo)}%"></div>
      <div class="dot" style="left:${pos(net)}%"></div></div>
      <div class="num" style="grid-row:${i * 2 + 1}"><b>${money(net)}</b><span>${money(lo)} to ${money(hi)}</span></div>`;
      })
      .join("") +
    '<div class="ticks">' +
    ["−$100", "−$50", "$0", "$50", "$100", "$150"]
      .map((t, i) => '<span style="left:' + i * 20 + '%">' + t + "</span>")
      .join("") +
    "</div></div>";
}
function experiment() {
  const p = d.primary,
    pp = (x) => (100 * x).toFixed(3);
  return (
    heading(
      "Hillstrom · Development sample",
      "Does email increase purchases?",
      "Random assignment lets us compare 14-day conversion for everyone assigned the men’s merchandise email with everyone assigned no email, including non-openers.",
    ) +
    metrics([
      ["Absolute lift", pp(p.difference) + " pp"],
      ["95% interval", pp(p.low) + " to " + pp(p.high) + " pp"],
      ["Assignment balance p", d.allocation.toFixed(3)],
    ]) +
    panel(
      "<h2>Purchase conversion</h2><table><thead><tr><th>Group</th><th>Customers</th><th>Purchases</th><th>Rate</th></tr></thead><tbody>" +
        d.sizes
          .map(
            (n, i) =>
              `<tr><td>${i ? "Email" : "Control"}</td><td>${count(n)}</td><td>${d.events[i]}</td><td>${pct(d.events[i] / n)}</td></tr>`,
          )
          .join("") +
        "</tbody></table><p>Lift is the difference in conversion rates, measured in percentage points (pp). The Newcombe interval excludes zero. Unsubscribe data was unavailable.</p>",
    ) +
    "<h3>Planning the next test</h3><p>At 1% baseline conversion, detecting a 0.30 percentage point lift requires " +
    count(d.required) +
    " customers per arm at 80% power with a two-sided 5% significance level.</p>" +
    source("portfolio/campaign.json", "View experiment results")
  );
}
function uplift() {
  return (
    heading(
      "Held-out ranking · T-learner",
      "Who buys because of the email?",
      "Response ranks people by their purchase probability under email. Uplift ranks them by how much email is expected to change that probability.",
    ) +
    panel(
      '<h2>Incremental purchases per 1,000 eligible customers</h2><div id="curve"></div><p class="note">The dashed diagonal represents random selection. The vertical line marks the prespecified contact cap.</p>',
    ) +
    "<p>Qini measures the signed area between a policy curve and random selection. A positive estimate at the 20% cap can coexist with a negative Qini across all budgets. Other budgets are exploratory.</p>" +
    source("configs/protocols/uplift-plan.json", "Read the frozen evaluation plan")
  );
}
function draw() {
  const host = $("#curve");
  if (!host) return;
  const w = Math.max(240, host.clientWidth),
    x = (r) => 32 + (w - 58) * r,
    y = (g) => 202 - 28 * g;
  const path = (k) =>
    d.curves[k].reach
      .map((r, i) => x(r) + "," + y(d.curves[k].gain[i]))
      .join(" ");
  host.innerHTML = `<svg viewBox="0 0 ${w} 260" role="img" aria-label="Cumulative purchases from random, response and uplift rankings by fraction contacted" font-size="12" fill="#36525a">
  ${[0, 1, 2, 3, 4, 5, 6].map((v) => `<path d="M32 ${y(v)} H${w - 26}" stroke="#dfe8e5"/><text x="8" y="${y(v) + 4}">${v}</text>`).join("")}
  ${[0, 0.2, 0.4, 0.6, 0.8, 1].map((r) => `<text x="${x(r)}" y="230" text-anchor="middle">${r * 100}%</text>`).join("")}
  <text x="${w / 2}" y="253" text-anchor="middle">Customers contacted</text>
  <path d="M${x(0.2)} 30 V212 M32 202 L${x(1)} ${y(d.policies.all.gain)}" stroke="#657980" stroke-width="1.7" stroke-dasharray="5 4"/>
  <text x="${x(0.2)}" y="21" text-anchor="middle">20% cap</text>
  <polyline points="${path("response")}" fill="none" stroke="var(--blue)" stroke-width="2.5"/>
  <polyline points="${path("uplift")}" fill="none" stroke="var(--green)" stroke-width="2.5"/></svg>
  <div class="row"><b style="color:var(--green)">Uplift · Qini ${d.curves.uplift.qini.toFixed(2)}</b><b style="color:var(--blue)">Response · Qini ${d.curves.response.qini.toFixed(2)}</b></div>`;
}
function value() {
  const select = (id, label, options) =>
    `<label>${label}<select id="${id}">${options.map((v, i) => `<option value="${v}" ${i === 1 ? "selected" : ""}>${money(v)}</option>`).join("")}</select></label>`;
  return (
    heading(
      "Scenario analysis · 20% contact budget",
      "What would targeting be worth?",
      "Explore nine saved scenarios. All estimates use the same customers and ranking. Values are modeled USD per 1,000 eligible customers.",
    ) +
    panel(
      '<div class="row">' +
        select("margin", "Margin per purchase", [20, 40, 80]) +
        select("cost", "Cost per email", [0.01, 0.05, 0.2]) +
        '</div><div aria-live="polite" id="scenario"></div><p>At equal reach, both policies pay for the same number of emails. The cost cancels when we compare them.</p>',
    ) +
    "<p>These scenarios exclude model implementation costs, fatigue and unsubscribe harm. The interval on the decision page applies to the original $40 margin and $0.05 contact cost.</p>" +
    source("README.md#from-experiment-to-targeting-policy", "Read the business case")
  );
}
function scenario() {
  const s = d.sensitivity.find(
    (v) =>
      v.margin === Number($("#margin").value) &&
      v.cost === Number($("#cost").value),
  );
  $("#scenario").innerHTML = metrics([
    ["Uplift vs no email", money(s.net)],
    ["Random vs no email", money(s.net - s.vs_random)],
    ["Uplift vs random", money(s.vs_random)],
  ]);
}
function methods() {
  return (
    heading(
      "Beyond random assignment",
      "When do causal estimates fail?",
      "These three independent studies show why assumptions and diagnostics matter. Each uses a different population from the email campaign.",
    ) +
    panel(
      `<h2>Matching left two imbalances</h2><p>In the observational earnings study, ${d.pairs} of ${d.treated} trainees were matched. Marital status and lack of a degree remained imbalanced, weakening causal interpretation.</p>${source("portfolio/training.json", "Matching diagnostics")}`,
    ) +
    panel(
      `<h2>Employment trends diverged before treatment</h2><p>A placebo estimate of ${d.placebo.toFixed(4)} log points raises doubts about parallel trends. Few treated states per cohort prevented reliable clustered intervals.</p>${source("portfolio/policy.json", "View policy estimates")}`,
    ) +
    panel(
      `<h2>Double ML missed a hidden confounder</h2><p>In simulation, mean bias moved from ${d.observed.toFixed(3)} to ${d.hidden.toFixed(3)} outcome units when a common cause was hidden. Cross-fitting cannot recover missing information.</p>${source("portfolio/dml.json", "View simulation results")}`,
    )
  );
}
function render() {
  const i = Math.max(
    0,
    pages.findIndex(([id]) => id === location.hash.slice(1)),
  );
  const [key, title, body] = pages[i];
  const j = steps.findIndex(([id]) => id === key);
  document.title = title + " · CausalIQ";
  $("nav").innerHTML = pages
    .map(
      ([id, name]) =>
        `<a href="#${id}" ${id === key ? 'aria-current="page"' : ""}>${name}</a>`,
    )
    .join("");
  $("[aria-current]").scrollIntoView({ inline: "nearest", block: "nearest" });
  $("#tour").textContent = presenting
    ? "Exit walkthrough"
    : "Start walkthrough";
  $("#guide").hidden = !presenting;
  $("#guide").innerHTML =
    `<div><b>${j + 1} / 5</b> ${steps[j][1]}</div><button id="advance">${j === 4 ? "Finish" : "Next →"}</button>`;
  $("#advance").onclick = () => {
    if (j === 4) {
      presenting = false;
      render();
    } else location.hash = steps[j + 1][0];
  };
  $("article").innerHTML =
    body() +
    (presenting
      ? ""
      : `<div class="next"><a href="#${pages[(i + 1) % 5][0]}">${pages[(i + 1) % 5][1]} →</a></div>`);
  if (key === "decision") {
    document
      .querySelectorAll("[data-mode]")
      .forEach((b) => (b.onclick = () => compare(b.dataset.mode === "paired")));
    compare(true);
  }
  if (key === "value") {
    $("#cost").onchange = $("#margin").onchange = scenario;
    scenario();
  }
  draw();
  window.scrollTo(0, 0);
}
$("#tour").onclick = () => {
  presenting = !presenting;
  if (presenting) location.hash = "experiment";
  render();
};
window.addEventListener("hashchange", render);
window.addEventListener("resize", draw);
render();
