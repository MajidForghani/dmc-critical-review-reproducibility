# Methods and benchmark design

## Why these six algorithms

The panel spans changes in candidate generation, verification, and duplicate
handling. Each method solves the fixed-demand scalar-flow problem with
consecutive integer capacity states and a given binary minimal-cut list.
We use k = d − 1 for the flow level represented by an upper boundary at
required demand d.

| Implementation | Primary source and role |
|---|---|
| jly | Jane, Lin, and Yuan (1993), Sec. 3. Foundational cut-by-cut bounded allocation and tight-cut verification. [DOI](https://doi.org/10.1109/24.257817) |
| fm2016 | Forghani-elahabad and Mahdavi-Amiri (2016), Algorithms 1–2. Lexicographic pivot generation, live singleton lower bounds, and residual-network verification. [DOI](https://doi.org/10.1016/j.apm.2015.10.004) |
| ngl2017 | Niu, Gao, and Lam (2017), Sec. 4. Singleton lower bounds and structural detection of a verified vector produced by an earlier cut. [DOI](https://doi.org/10.1016/j.ress.2017.05.032) |
| nx2020 | Niu and Xu (2020), Sec. IV. Capacity grouping, verification by one-component increments, and sorting within each group. [DOI](https://doi.org/10.1109/TR.2019.2935630) |
| kozyra2022 | Kozyra (2022), Sec. IV. Enumeration by distinct unsaturated supports, using the lowest original capacity among cuts containing the support. [DOI](https://doi.org/10.1109/TR.2021.3075577) |
| xu2026 | Xu et al. (2026), Secs. 3–4. Prevents duplicate generation with constraints on differences of equal-capacity cuts and restricts verification to relevant competitors. [DOI](https://doi.org/10.1016/j.ress.2025.111707) |

The 2017 and 2020 variants let us compare earlier-cut checks with group-local
sorting. Yeh (2020) specifies verification on an existing candidate pool.
The all-demand recurrences return boundaries across levels. This experiment
measures complete independent calls at selected single demands.

## Implementation decisions

All solvers return integer tuples with the same coordinate order. The shared
binary cut routine tests source-side partitions and retains only cutsets for
which restoring any deleted link reconnects the terminals. The cost is
exponential in node count and timed separately. Methods calling max flow use
the same integral Edmonds–Karp routine, including threshold termination when
only a decision is required. Methods that leave the integer enumerator
unspecified use a common implicit bounded-sum routine.

- **JLY** uses the general verification branch on all inputs. It tests whether
  another cut is cheaper or a tight cut excludes an unsaturated link. The
  paper's optional series-parallel shortcut is not used in this implementation.
  An exact tuple set implements the union of verified vectors across cuts.
- **FM 2016** uses right-to-left refill and a lexicographic pivot. Live lower
  bounds take effect as the enumerator advances. Accepted vectors are encoded
  with fixed-width decimal fields. Residual augmentation tests reuse the
  flow computed for the candidate. Example 1 reproduces 20 candidates, 19
  accepted vectors, and one candidate requiring explicit verification.
- **NGL 2017** finds singletons first and verifies each surviving candidate
  before its structural duplicate test. A capacity mismatch in Step 9 rules
  out the current earlier cut. The search continues through the remaining
  earlier cuts so none with a potentially matching capacity is skipped.
- **NX 2020** retains group-local sorting after verification. Lexicographic
  tuple comparison implements the equality relation of the logarithmic-prime
  key using exact arithmetic. The sort order of distinct vectors and the cost of forming keys can differ.
- **Kozyra 2022** removes supports previously assigned to earlier cuts via
  cut intersections and builds containing-cut lists via edge incidence.
  The timed enumeration includes the auxiliary index on every independent
  trial. Its separately reported time can inform estimates of reuse.
- **Xu 2026** keeps inclusion-minimal cut differences. Singleton differences
  tighten an upper bound, and larger differences require an unsaturated
  member during enumeration. The owner cut is tight by construction.
  A competing cut disjoint from the unsaturated support stays at its maximum
  capacity. A competing cut D with W(D) > W(C) + k is also safe to skip for a
  candidate from C, since its state capacity is at least W(D) − W(C) + k.
  The printed competing-cut set uses inconsistent symbols in Sec. 3.1.
  The reconstruction uses the explicit original-capacity and disjointness
  screens and the tight-cut test. Tie ownership follows the shared cut order.

These are independently implemented versions of the published methods.
For demand above maximum flow a common endpoint convention returns the
single maximal failing state W. Every timed solver retains the complete
explicit upper boundary. Probabilities are unnecessary for this comparison.

## Why these test problems

| Family | Contribution |
|---|---|
| Published examples | Thirteen timed cases from Jane et al. (Fig. 1, Example 1), Forghani-elahabad and Mahdavi-Amiri (Fig. 2, Example 1), and Xu et al. (Fig. 1, Table 6). Validation also checks the Niu–Xu Fig. 1 example at k = 9. These cases anchor the implementations in reported outputs. |
| Structured controls | Eight parallel arcs isolate bounded allocations within a single cut. Five serial stages of four parallel arcs yield disjoint cuts of equal original capacities. A directed 4 by 4 grid introduces overlapping cuts. |
| Stratified random graphs | Cross 8, 12, and 16 nodes with sparse and denser arc budgets of ceil(1.5n) and ceil(2.5n), acyclic and cyclic directed graphs, and capacities in 1–3 or 4–8. A randomly relabelled source–sink chain supplies a connected base. Extra arcs are sampled without replacement. The cyclic stratum has a forced backward internal arc. Paired capacity regimes share the same topology. |
| SNDlib topology cases | Abilene (12 nodes, 15 links), Polska (12, 18), and Nobel-US (14, 21) supply real network layouts. Two terminal pairs are chosen by topology alone. The adjacent pair maximizes the smaller endpoint degree, and the other pair maximizes unweighted shortest-path distance. Ties use canonical node order. Undirected physical links receive controlled synthetic integer capacities. |

For each generated network we test the ceiling of 25%, 50%, and 75% of its
maximum flow under its maximum capacity vector. Collapsed demands are tested
once, and all target fractions are recorded. Pilot random replication IDs
are 0–1 and study IDs are 2–11. Both suites include the same published,
structured, and SNDlib cases. The random networks are samples from the stated connected-backbone design.
The design preserves hard instances irrespective of which solver completes.

The topology-only extracts come from the FOCS-AI/optrix public mirror
previously used in the companion benchmark. Their sizes match the SNDlib
catalog. These inputs preserve adjacency and use synthetic capacities
throughout, so the results concern solver behavior on these layouts.
The topology source is S. Orlowski, R. Wessäly, M. Pióro, and A. Tomaszewski,
*SNDlib 1.0—Survivable Network Design Library*, Networks 55(3), 276–286 (2010).
[Paper](https://doi.org/10.1002/net.20371) ·
[Official catalog](https://sndlib.put.poznan.pl/networks.overview.action) ·
[Mirror](https://github.com/FOCS-AI/optrix)

## Measures and analysis

The candidates counter counts complete vector occurrences yielded by each
method, plus singleton outputs constructed by a shortcut. A rejected branch
that never yields a vector is absent from this count. Verified counts
occurrences entering explicit verification. Structural accepts counts
shortcut acceptances. Cut evaluations counts explicit candidate capacity
sums and excludes precomputed original cut capacities. Max-flow calls,
residual searches, duplicate cut checks, supports, and duplicate removals
measure separate activities. Their exact definitions can differ from
published counter definitions.

The runner rotates algorithm order across cases and repetitions after a
fixed shuffle. Profiles use median timings for methods completing all
scheduled repeats. For a fully attempted case with an eligible method, an
incomplete method receives an infinite ratio. Cases with no eligible method,
an output mismatch, or incomplete scheduling are excluded from the profile
denominator. These cases remain visible in the run's status tables. The completion tables and the profile denominator describe these different sets of cases.

E. D. Dolan and J. J. Moré (2002), *Benchmarking optimization software with
performance profiles*, Mathematical Programming 91, 201–213.
[DOI](https://doi.org/10.1007/s101070100263)
