# Coded Fleet

A fleet can repeat the same jobs forever and still be unable to tell a slow robot from a slow route. Coded Fleet chooses **which robot does each required job** so that a bounded number of corrupted timings cannot hide that distinction.

![Nine timings, including a 100-second reading on robot 1 and route 2 that decodes to 8 seconds.](docs/decoded.svg)

[Paper](output/pdf/Coded-Fleet.pdf) · [LaTeX bundle](output/Coded-Fleet-source.tar.gz) · [Theorems](theory.md) · [Service replay](output/replay.html) · [Robotarium pose replay](output/robotarium.html)

## Replay a corrupted timing

Run these commands from the repository root with Python 3.10 or newer. The decoder, simulator and results checks use the standard library.

```sh
python3 demo.py
python3 diagnose.py examples/corrupt.json --explain
python3 diagnose.py examples/ambiguous.json
python3 diagnose.py examples/noisy.json
python3 diagnose.py examples/inconsistent.json
```

The first example has minimum cut 3, exactly enough for one bad record. The decoder recovers robot effects `[0,2,4]`, route effects `[0,3,6]` and a +92 error at index 5. The second has cut 2. It includes a witness showing why a uniform guarantee would be impossible.

To replay a noisy window from the benchmark, use the recorded times and independently known offsets. The reader does not use the hidden cause or injected errors.

```sh
python3 diagnose.py --trace results/traces.jsonl.gz --seed 1000 --round 4
python3 diagnose.py --trace results/traces.jsonl.gz --seed 1000 --round 4 --policy passive
```

Coded dispatch identifies robot 2 and flags R0 on T1 in round 4. Passive dispatch has three disconnected pairs. Open the downloaded [service replay](output/replay.html) locally. Step from round 4 to round 13 to see a stale diagnosis after the cause changes. Hide simulated causes to inspect decoder exclusions on their own. Switch the scenario to Pair interaction at round 4 to see rejection. The service map interpolates simulated phases. The [pose replay](output/robotarium.html) instead shows recorded simulator coordinates.

## Supply your own records

Use the [JSON example](examples/corrupt.json). Each triple is a zero-based robot ID, a zero-based route ID and the remaining time after subtracting known work, travel, interruptions and queueing. Include unobserved vertices in the counts. Keep repeated timings as separate records. Supply an optional nonnegative `radius` per record or one common bound. Decimals are parsed exactly. Fractions can be given as strings such as `"1/3"`. Output fractions retain exact values.

* `identifiable` asks whether the **assignment graph** guarantees uniform correction for exact data at this error budget. The minimum cut must be at least `2 * budget + 1`. A connected graph alone only suffices at budget zero.
* `ok` means a consistent fit. Robot 0 fixes the additive gauge. At positive radius the returned point is one possible fit. Bounds are marginal extrema. Only unavoidable exclusions appear in `bad`.
* `insufficient` means the graph fails the uniform test. The two-world witness concerns the graph. A particular input can still have a unique explanation.
* `reject` means no fit satisfies the joint assumptions despite enough graph redundancy. An interaction, a jump, a wrong queue correction or too many bad records can all produce this outcome.

### Which readings could be wrong?

Try this one-robot, one-route example. Each reading allows one second of uncertainty. At most one reading can fall outside that allowance.

```sh
python3 diagnose.py examples/gapped.json --explain
```

![Three one-second uncertainty bands overlap at 1 s and 3 s. Two seconds lies only in the middle band and would require discarding two readings.](docs/gapped.svg)

| Candidate time | Readings it fits | Excluded indices | Within budget |
| ---: | --- | --- | --- |
| 1 s | 0 and 2 | 2 | Yes |
| 2 s | 2 only | 0 and 2 | No |
| 3 s | 2 and 4 | 0 | Yes |

The original `route_bounds` field gives the two extrema. **Only 1 and 3 are feasible.** The new `support.route_ranges` gives both singleton intervals. The selected fit is 3 s, so `support.selected_bad` contains index 0. The equally possible 1 s fit instead misses index 2. This explains why `bad` is empty even though every fit must miss a reading.

For bounded files, `--explain` adds a `support` object on success. Each record includes its observed and fitted times, tolerance radius, feasible prediction intervals and a classification. `always_fits` means every fit stays inside the tolerance, `conditional` means some stay inside and some fall outside, and `excluded` means no fit stays inside. The number of feasible deletion sets is a count, not a probability. Robot, route and record intervals are **marginal**. Different endpoints need not be jointly attainable. [How the intervals are derived](theory.md#which-times-are-possible).

For a saved service window, add `--explain` to the trace command. It separately reconstructs the decimal timing differences and age-dependent radii. It refuses to attach ranges if exclusion decisions disagree with the original floating-point calculation. This diagnostic leaves dispatch, allocation and the recorded study unchanged. Exact input files retain the edge-disjoint votes.

[paths.py](paths.py) computes an edge cut and decodes by majority along disjoint paths. [codec.py](codec.py) checks bounded-noise fits by deletion and shortest paths. The latter scales combinatorially with the corruption budget. In `codec.design`, provide a list of allowed matchings for each round, a whole-plan cost and any prior edges. It returns a minimum-cost feasible plan or `None`. [fleet.py](fleet.py) instantiates the design over four rounds with switching and shared-aisle costs. Optimality applies to that frozen forecast and menu.

For three robots and three routes, [horizon.shortest](horizon.py) constructs a shortest correcting plan for any fixed menu of perfect matchings, or reports infeasibility. With one forbidden pair and one record error, the minimum is four rounds. [The drift example](crossover_bound.py) constructs two matching transcripts and computes the minimum diagnostic charge given menus and transition prices known in advance. Run `python3 crossover_bound.py` to see why the two causes can still agree after round five.

The cut condition and path voting have a direct precedent in [Jiang, Tan and Easwaran](https://arxiv.org/abs/2006.15832). The paper develops the eligibility, intervention cost and service results in this setting.

## What the simulator found

Each of 24 new layouts faces 48 combinations of change time and corruption phase in both directions. There are 4,608 episodes per policy. Two consecutive correct diagnoses resolve an episode. Timing includes the entire episode when unresolved. Wrong calls are divided by all decisions.

| Policy | Resolved | Capped seconds | Wrong | Jobs/min | Cost/run |
|---|---:|---:|---:|---:|---:|
| Passive | 0% | 126.82 | 0% | 16.07 | 891.08 |
| Adaptive | 6.01% | 129.28 | 0.07% | 14.53 | 957.53 |
| Periodic | 100% | 68.68 | 1.84% | 14.08 | 983.86 |
| Random | 61.98% | 103.39 | 1.00% | 13.90 | 994.11 |
| Coded | 100% | 67.40 | 1.61% | 14.24 | 975.54 |
| Cause oracle | Given | 0 | 0% | 16.14 | 890.18 |

Passive service always abstained. Both periodic and optimized schedules met the cut requirement. Coded cost less on average than periodic, but more than passive. Of 21,769 coded labels, 888 were wrong, all in windows spanning a change. Withholding scheduled timings on the same coded jobs reduced resolution to 95 of 4,608 episodes. That contrast includes changes in record count and timing. It keeps every physical charge fixed.

In two exploratory [closed-loop comparisons](results/feedback_means.csv), dropping the cut requirement reduced cost by 35.64 units and resolved 149 episodes. Withholding scheduled observations from the controller raised cost by 28.79 units and resolved 49. These policies recompute routes as they run. The [paired comparisons](results/feedback_paired.csv) and [paper](output/pdf/Coded-Fleet.pdf) distinguish these effects from one-step rerouting and from readout masking.

See [aggregate and worst service](results/factorial_means.csv), [paired intervals](results/factorial_paired.csv), [timing cells](results/factorial_cells.csv) and [per-case data](results/factorial.csv.gz). The independent unit for resampling is a layout. The [original study](protocol.md), [order comparisons](results/orders.csv), [equal-volume masks](results/masks.csv), [model checks](results/controls.csv) and [earlier timing study](validation-plan.md) remain available. The two [primary](results/traces.jsonl.gz) and [supplemental](results/additional.jsonl.gz) archives preserve the original 2,640 synthetic service traces.

## Reproduce

```sh
python3 -m unittest -v
python3 test_replay.py
python3 test_poses.py
```

The last two commands need Node.js. To regenerate the stored experiments, run the following in order. These commands replace generated files. The archives were built with Python 3.14. Compressed bytes and floating-point details can vary by platform.

```sh
python3 benchmark.py
python3 sensitivity.py
python3 masks.py
python3 validation.py
python3 factorial.py --workers 4
python3 feedback.py --workers 4
python3 replay.py
python3 robotarium/playback.py
python3 robotarium/substitutions.py
```

For a single fresh case call `factorial.simulate(3000, 8, 0, "robot-first", "coded")`. Each job includes elapsed time and a separate, possibly corrupted record. Travel already includes detours. Every run charges setup interruptions, queue delays, actual robot time, batch makespan and an eight-unit fee per missed deadline. A failed job finishes and earns no throughput credit.

## Robotarium

The [protocol](robotarium/README.md) documents three standalone scripts verified against the pinned official Python simulator. All 54 jobs completed without simulator warnings or errors. Three separate runs supplied 5,125 pose frames. The baseline requests no delay. The two interventions each command six 45-tick waits. An [offline sensitivity exercise](results/offline_substitutions.csv) alters separate copies of the logs. There are no physical observations or claims about naturally occurring delays.

## Paper

The [source archive](output/Coded-Fleet-source.tar.gz) contains only `main.tex` and `evidence.tex`. All references and vector figures are embedded. With pdfLaTeX installed, use these commands from the repository root.

```sh
python3 paper/evidence.py --check
python3 paper/build.py --check
```

The second command compiles an isolated extraction of the archive three times and checks the final log. To update the tables and repack after changing the study, run both commands without `--check`. The paper is unbranded and has no assigned author list.
