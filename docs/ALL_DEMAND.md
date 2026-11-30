# All-demand benchmark

The archived study includes 74 network instances and 296 workers. Each worker had a 120-second limit for the entire demand sweep. See the [reproduction commands](../README.md#run-the-experiments) for validation, smoke tests, and the full study.

## Compared methods

- **Zhou et al. (2026)**, improved addition, Sec. IV, DOI 10.1109/TR.2026.3755238. Start from zero-flow vectors, extend within each generating cut, suppress cross-cut duplicates in capacity groups and sort within each cut before verification. Group traversal follows increasing original cut capacity. The cut capacity inequality in the printed verification-set definition is resolved in favor of smaller original capacities, as used in Step 0, and the group index is advanced explicitly. The verifier uses the equivalent tight-cut and unsaturated-support test, scoring each relevant cut once per candidate.
- **Niu et al. (2026)**, subtraction, Sec. IV, DOI 10.1109/TR.2026.3660783. Start from the maximum state, use direct decrements in tight cuts and continue through intermediate states for other decrements, restricting them to cuts containing the current support. The direct shortcut tests membership in a tight cut of the starting boundary vector. For the remaining candidates, a tight generating cut and the smaller-capacity competitors provide the maximality test. Within each predecessor and decrement depth, identical intermediate vectors are coalesced. Verified vectors are sorted and deduplicated by exact tuples. The printed loop stops at flow level 1. The benchmark also returns the zero-flow boundary by zeroing each binary minimal cut.
- **FM16 and X26** use the fixed-demand benchmark implementations from `METHODS.md`, called at every feasible positive demand. Cut generation is shared and their remaining setup is charged on each independent call.

These are Python reconstructions. Both all-level methods use exact tuple ordering in place of floating-point associated values. The reported times characterize these implementations. The package does not include an implementation of the original Hao et al. method.

## Cases and measurement

| Family | Instances | Design |
|---|---:|---|
| Published | 5 | Zhou and Niu worked examples plus three networks from the fixed-demand benchmark |
| Structured | 9 | Parallel arcs, equal-capacity serial stages and overlapping grid cuts, each with uniform arc maxima 1, 2 and 3 |
| Random | 48 | 24 freshly seeded directed topologies crossing 8 or 12 nodes, sparse or dense, and acyclic or cyclic. Each topology uses a base capacity vector in 1–3 and a doubled version. |
| SNDlib | 12 | Abilene, Polska and Nobel-US layouts, with two terminal pairs and two synthetic capacity regimes per layout |

The shared binary minimal cut list is prepared once per network–capacity instance and reused by all trials. `cut_seconds` is shared setup time and should be counted only once per instance. `enumeration_seconds` includes each method's setup and production of explicit vectors at every demand. Each worker consumes the sets one level at a time and computes the exact count and a deterministic digest. Enumeration timings exclude digest computation and process startup. The worker limit includes both. For a feasible maximum flow of K, every method returns the upper boundaries for required demands 1 through K, corresponding to flow levels 0 through K−1. The initial maximum state used in subtraction at flow K is outside the timed comparison's output range.

- `results.csv` reports complete sweeps, timeouts, errors, wall times and peak process memory.
- `levels.csv` reports counts, SHA-256 digests and time to emit each level for successful sweeps. Per-level times include any work performed since the prior output, so compare total times as the primary measure.
- `agreement.csv` checks every level across completed sweeps.
- `profiles.csv` reports Dolan–Moré profile points for enumeration time. A failed or incomplete series of repeats receives an infinite ratio. Instances with no eligible series or a boundary disagreement are omitted from the profile denominator and remain in the status tables.
- `run.json`, `instances.json` and `trials/` retain the settings, exact inputs and per-trial checkpoints.
