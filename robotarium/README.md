# Three-lane crossover protocol

**Status** — Controller exercised only in a local deterministic unicycle harness. No official simulator verification, submission, physical observations or account approval was available. Use only an approved account after the checks below.

## Task and conditions

Robots start facing +x at x = -0.30 m in separate lanes y = -0.48, 0 and 0.48 m. Route templates end at x = -0.06, 0.06 and 0.18 m and return to start. Each of six batches rotates templates one place. The schedule gives two measurements per pair and minimum cut six. The three local copies of a route have common nominal length. Lane and robot are confounded within a run. A common task delay can be studied here. Shared physical aisle congestion requires a separate experiment.

Run each condition separately. In crossover.py the default MODE is baseline with no requested wait. The other conditions are robot_hold and route_hold. These impose 45 control ticks of nominal zero motion on robot 0 or template 0. This is an intervention, even when the hardware runs it. A barrier can modify the nominal motion. Never treat the commanded wait as natural behavior. Do not inject sensor changes or interfere with other users. A synthetic bad record, if studied, belongs only in a separately marked offline copy.

## Verification before hardware

1. Use the [official Python simulator](https://github.com/robotarium/robotarium_python_simulator) in a separate environment. Record the upstream commit and package versions. Install from that checkout with the project's documented installation procedure. Keep the boundary barrier, default initialization and final debug call intact. The controller targets the API with Robotarium.get_poses, set_velocities, step and debug.
2. For each mode use exactly the file intended for the [Georgia Tech portal](https://www.robotarium.gatech.edu/). Run it locally with the official simulator and preserve stdout and diagnostics. Require six complete rounds, no timeouts, no barrier solver warnings, no actuator, separation or boundary violations and no unexpected movements. Check the submitted version against the current portal's simulator and duration rules. Allow for initialization and shutdown in addition to at most 2,526 control steps. If a run stalls the code commands zero and terminates. A failed batch logs -1 for unfinished jobs. Preserve and count failures before excluding their timings.
3. After simulator verification and account approval, start with baseline. Preserve run ID, script digest, source, mode, trajectory and controller diagnostics per run. Verify hardware pose data against stdout and actual timestamps. Use a counterbalanced condition order on repetitions and rotate physical robot identities across lanes where the platform permits. Calibrate error bounds using separate baseline runs. A single baseline cannot identify the cause of a natural slowdown.
4. Parse captured CF lines with analyze.py. Each line gives mode, zero-based batch, robot, template, elapsed ticks, requested hold ticks, batch steps and abort flag. Check availability of console logs before running. If only poses are provided, reconstruct first passage and return against the script thresholds and preserve uncertainty separately. Do not relabel a local log as hardware. The source argument is supplied by the operator and is not proof of hardware origin.

## Local controller checks

From the project directory, with NumPy installed, run the following commands.

```sh
mkdir -p work
python3 robotarium/dry_run.py
python3 robotarium/analyze.py robotarium/local_robot_hold.log --source local-kinematics --radius 5
```

The harness uses 33 ms steps, exact starting poses and an identity substitute for the official barrier. Five ticks is a local test tolerance only. In the harness the 18 baseline timings include a three-tick initial transient. The parser fits total and hold-removed ticks separately. Robot contrasts are anchored at robot 0. Compare template effects to baseline because their nominal lengths differ. Measure time to completion from batch steps, retain incomplete jobs in the failure ledger and keep harness, official simulator and hardware results separate.
