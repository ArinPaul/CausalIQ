// Only ship files and aggregate fields used by the public walkthrough.
import { readFileSync, writeFileSync, copyFileSync, mkdirSync } from "node:fs";
import assert from "node:assert/strict";

const metrics = (name) =>
  JSON.parse(readFileSync("portfolio/" + name + ".json", "utf8")).metrics;
const { primary, events, control_and_email_n, allocation_p, required_per_arm } =
  metrics("campaign");
const {
  policies,
  curves,
  contacts,
  n,
  sensitivity,
  vs_random,
  decision,
  winner,
  events: purchases,
} = metrics("targeting");
const { pairs, treated, flags } = metrics("training");
const dml = metrics("dml");
const { placebo } = metrics("policy");
const near = (a, b) => assert(Math.abs(a - b) < 1e-8, a + " differs from " + b);
near(
  primary.difference,
  events[1] / control_and_email_n[1] - events[0] / control_and_email_n[0],
);
near(vs_random, policies.uplift.net - policies.random.net);
assert.equal(Math.floor(n * 0.2), contacts);
assert.equal(decision, "Defer");
assert.equal(winner, "T");
assert.equal(sensitivity.length, 9);
for (const { margin, cost, net, vs_random: delta } of sensitivity) {
  near(net, policies.uplift.gain * margin - ((1000 * contacts) / n) * cost);
  near(delta, (policies.uplift.gain - policies.random.gain) * margin);
}
for (const { gain, reach } of Object.values(curves)) {
  assert.equal(gain.length, reach.length);
  near(gain.at(-1), policies.all.gain);
}
const data = {
  primary,
  events,
  sizes: control_and_email_n,
  allocation: allocation_p.development,
  required: required_per_arm,
  policies,
  curves,
  contacts,
  n,
  sensitivity,
  vs_random,
  decision,
  purchases,
  pairs,
  treated,
  flags,
  placebo,
  hidden: dml["hidden-full"].dml.bias,
  observed: dml["observed-full"].dml.bias,
};
mkdirSync("dist/site", { recursive: true });
for (const f of ["index.html", "theme.css", "demo.js"])
  copyFileSync("web/" + f, "dist/site/" + f);
writeFileSync(
  "dist/site/evidence.js",
  "const evidence = " + JSON.stringify(data) + ";\n",
);
