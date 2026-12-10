# When a capacity rung is trustworthy, and when it is a coin flip

The subscription suite reports a capacity: the largest item count whose
`progress_fraction_min` reaches 0.99. A rung whose `progress_fraction_min`
lands between about 0.95 and 0.999 can change verdict between repeats, so the
reported capacity for such a rung is a coin flip. The published history does
not contradict this, because it contains fewer real measurements than it
appears to.

## The published history is not five measurements

The five standard subscription entries before 2026-12-09 report the identical
capacity for every implementation. That is not reproducibility. Only one of
them measured anything:

| run | date | subscription job |
|---|---|---|
| 38127102208 | 10-11 | 147.7 min, success |
| 42466341568 | 11-08 | 1.3 min, **failure** |
| 43700179856 | 11-15 | 1.4 min, **failure** |
| 45010040271 | 11-22 | 1.4 min, **failure** |
| 46253631472 | 11-29 | 1.4 min, **failure** |

In each failing run the `Build workers` step failed and `Run subscription` was
skipped. But `Build report and summary` and the artifact upload are
`if: always()`, and the self-hosted runner kept the `bench.db` of the previous
run, so the report was built from saved observations and `publish` added them
to the history as a fresh entry. The four November entries are the 10-11
measurement, republished. Their `failures` count of 51 against 9 is the visible
symptom.

Clearing the database before a run (commit `d2806d9`) stops this: with no saved
observations, a failed build produces no results and `bench.ci merge` fails
loudly instead of republishing.

So the history holds one real pre-affinity measurement, not five, and nothing
in it establishes run-to-run reproducibility.

## A marginal rung flips

The reported capacity is a quantized value. It stays identical while the
underlying metric stays on one side of the bar. Two independent observations
show that a rung sitting close to the bar does not:

1. Plain `node-opcua` at 11264 items, server observer, same code and runner,
   two runs three hours apart on 2026-12-10: `progress_fraction_min` 0.9500
   (run 48563237759) and 0.9980 (run 48609245540). The search path to that rung
   was identical. Reported capacity 10240, then 11264.
2. `node-opcua-fronts-2` at 18432 items, inside run 48609245540: 0.9780 on the
   server observer at minute 118, and 0.9910 on the client observer at minute
   146. The client value is the higher one. A client cannot be handed more
   values than the server produced, so this is one quantity straddling the bar,
   not two quantities.

The real measurements of 2026-12-09 and the morning of 2026-12-10 both report
10240 for the plain arm, so a rung is not always unstable. The current
`node-opcua-fronts` rungs are marginal, and they — their boundary rungs
report 0.9890 to 0.9920.

## What this means for a result

- A difference of several rungs is a result. The fronts arms reach 16384 on the
  server observer, against 10240-11264 for the plain arm, in both runs of
  2026-12-10. That direction is not in doubt.
- A difference of one rung is not a result, if either rung reports below 0.999.
- An optimisation that is expected to move capacity by one rung cannot be
  demonstrated by this suite. Use a fixed-N measurement with repeats, or a
  per-thread CPU profile.

## Proposed change: repeat only the marginal rung

Re-measure the final candidate rung 3 times and require every repeat to pass,
**but only when its `progress_fraction_min` is below 0.999**. An unambiguous
rung keeps its single measurement and its current value, so the four weeks of
history stay comparable; only the rungs that were coin flips change. The cost
is about two minutes per repeat, for one rung per case.

## Unrelated caveat: the 2026-12-09 break has a cause

Run 48293160493 (2026-12-09) reports large shifts for implementations that had
been stable for seven weeks: open62541 40960 to 45056, asyncua 544 to 1152,
node-opcua 8704 to 10240, ua-dotnet 448 to 22528.

Two commits in that range explain it, and both are deliberate:

- `1eaaef4` ("Subscription suite: the server gets every CPU but the client's
  core") changed the CPU affinity. Every observation now records it, and on the
  4-core runner it reads `{"server": [0, 1, 2], "client": [3]}`. Giving the
  server more cores raises the capacity of every server, which is what the
  across-the-board shift shows.
- `a0e3619` updated UA-.NETStandard to 2.0.1 and moved ua-dotnet to
  `AsyncCustomNodeManager`. That accounts for its 50-fold change on its own.

So the figures before and after that date measure different configurations.
Compare within an era, not across this date. The trend lines are not corrupted;
they have a documented break.
