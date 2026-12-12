# Robotarium experiment

**Official simulator verified. Physical runs pending.** All three standalone condition scripts completed 18 jobs each with the Georgia Tech [Python simulator](https://github.com/robotarium/robotarium_python_simulator/tree/2b1b6136a242c164e53081b794ebf10d904cbaae). Its final checks reported no errors or warnings. The [pose replay](../output/robotarium.html) uses three separate simulator runs. No hardware observation is included.

## Task and conditions

Three robots start at nominal x = −0.30 m, facing +x in lanes y = −0.48, 0 and 0.48 m. Template endpoints are x = −0.06, 0.06 and 0.18 m. Each robot advances, reverses and returns to the start. The template assigned to robot i in batch t is (i + t) modulo 3. Six batches give two visits to every pair and minimum cut six. One lane is assigned to each robot throughout the run. The templates share nominal distances across lanes. This design cannot test shared physical congestion or distinguish a lane effect from a robot effect within one run.

| Condition | Instruction | Standalone controller ticks | Separate pose frames | Min. pair distance |
|---|---|---:|---:|---:|
| baseline | No imposed delay | 1,684 | 1,675 | 0.457 m |
| robot_hold | Robot 0 waits in all batches | 1,761 | 1,763 | 0.465 m |
| route_hold | Template 0 starts late in all batches | 1,679 | 1,687 | 0.474 m |

A hold requests zero nominal motion for 45 control ticks, or 1.485 s at the simulator step of 33 ms. The barrier may modify the command. Each hold condition commands 270 wait ticks across jobs. These are deliberate interventions. They must never be labeled natural slowdowns. A hold on a shorter job can be absorbed by the batch makespan. Initialization varies across runs, so a difference of two batch clocks does not estimate hold duration.

## Rebuild without network access

From the repository root, the following commands check the archived evidence, reconstruct the pose viewer and create the standalone scripts in `work/robotarium/prepared/`. The playback command verifies script and log checksums. It uses six decimals for display and preserves full precision in the compressed archives.

```sh
python3 robotarium/prepare.py
python3 robotarium/playback.py
python3 robotarium/substitutions.py
python3 -m unittest -v test_telemetry test_official
python3 test_poses.py
```

The last check needs Node.js. For each job the pose tests locate the first outbound threshold crossing and first return and compare them with the log. See the [standalone manifest](../results/robotarium/simulator.json) and [separate log and pose files](../results/robotarium/). Filenames ending in `-checked.txt` are standalone runs. The `-capture.txt` logs match the pose archives. Pose samples begin after initialization, immediately before each controller step.

## Repeat the official simulator runs

The verified environment used Python 3.12.13, NumPy 2.5.5, Matplotlib 3.11.2 and CVXOPT 1.3.3. The simulator code is external. Its revision and the Git object IDs of its runtime files are in [upstream.json](upstream.json). The verifier checks the source checkout and executes the three single-file controllers against that checkout. Use an isolated Python environment.

```sh
mkdir -p work
git clone https://github.com/robotarium/robotarium_python_simulator.git work/rps
git -C work/rps checkout 2b1b6136a242c164e53081b794ebf10d904cbaae
python3 -m pip install numpy matplotlib cvxopt
python3 robotarium/prepare.py --simulator work/rps
python3 robotarium/capture.py --simulator work/rps
```

Use a fresh path in place of `work/rps` if a checkout already exists there. The verification run preserves stdout, stderr, script digests and version information under `work/robotarium/checked/`. The optional [recorder](capture.py) delegates every command to the simulator, retaining a copy of each pre-step pose under `work/robotarium/capture/`. Review the new logs before using `python3 robotarium/playback.py --preserve`, which replaces the archived simulation evidence. If results change, regenerate the paper tables and check the accompanying prose.

The smaller [kinematic harness](dry_run.py) uses exact starts, an identity substitute for the barrier and an explicit stalled-run test. Run it with NumPy installed using `mkdir -p work` and `python3 robotarium/dry_run.py`. The resulting `local_*.log` files test software only.

## Interpret records

Each CF line gives mode, zero-based batch, robot, template, elapsed ticks, imposed ticks, batch steps and abort flag. Unfinished jobs have elapsed ticks −1. The [parser](analyze.py) retains timeout, abort, missing-job counts, consumed batch time and requested wait ticks separately. It returns no fit on a partial or failed run. A complete run gets a raw fit and a second fit after removing the requested waits. A remaining residual can include lane geometry, tracking, initialization and barrier effects.

```sh
python3 robotarium/analyze.py results/robotarium/robot_hold-checked.txt --source official-simulator --radius 10
```

Ten ticks is an illustrative allowance, with no hardware calibration implied. For the [offline exercise](../results/offline_substitutions.csv), match standalone jobs to the standalone baseline and subtract baseline ticks. Make one copy per record and add 120 ticks only at that position. Index −1 is a comparison with no edit. Each of five assumed uncertainty radii is tested. At radii 10, 15 and 20 all 36 single-edit copies recovered the altered index and the commanded cause. At radius 5, 32 were rejected. This is a sensitivity study on the same logs. The simulator and hardware never receive synthetic record edits.

## Approved hardware protocol

1. Use an administrator-approved [Georgia Tech account](https://www.robotarium.gatech.edu/). Check current portal runtime, duration, dependencies and submission rules. Run the exact file intended for submission with the corresponding official simulator. Keep initialization, the boundary barrier and final diagnostics enabled. The lane controller permits at most 2,526 steps in addition to initialization. Inspect the actual initialization time and reserve shutdown time.
2. Start with the standalone baseline. Use the files verified in `work/robotarium/checked/`, checking the SHA-256 against the run manifest. Never submit the recorder or the deterministic harness. Stop on a timeout, barrier warning, unexpected motion, or a separation, actuator or boundary violation. Keep the complete log of any such trial.
3. Retain portal run ID, submitted script digest, mode, physical identities when available, poses, timestamps and diagnostics in private storage. Verify first passage and returns against recorded states. Preserve clock and threshold uncertainty if console lines are unavailable. Hardware ingestion requires `--source hardware --run-id ID --script-sha256 DIGEST` and an independent radius. The operator supplies these identifiers. They cannot authenticate the origin alone. Do not publish raw telemetry without separate authorization.
4. Use independent baseline repetitions to set error bounds. Counterbalance the two hold conditions and rotate robot identities across lanes where possible. Analyze commanded waits as interventions and report residual behavior separately. A natural-fault attribution requires independent replication and calibration.
