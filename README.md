# The d-Minimal-Cut Problem in Multistate Flow Networks

Reproducibility materials for *The d-Minimal-Cut Problem in Multistate Flow Networks: A Critical Review of Exact Algorithms*, by **Majid Forghani-elahabad** (Federal University of ABC).

This is version 1.1.1 of the reproducibility archive.

The benchmarks compare exact methods for enumerating maximal capacity vectors that fail to meet a required demand. For integer capacities, the boundary for required demand `d` is the set of `(d−1)`-MCs under the flow-level convention.

| Experiment | Design | Archived data |
|---|---|---|
| Fixed demand | Six methods on 721 network–demand pairs. One run per method and case, with a 60-second worker limit. | [Fixed-demand results](results/study_60s_20261126.zip) |
| All demands | Two all-level methods and two repeated fixed-demand baselines on 74 networks. One sweep per method and instance, with a 120-second worker limit. | [All-demand results](results/all_study_20261127.zip) |
| Timing stability | Five repeats per method on 10 fixed-demand cases and eight all-demand instances selected using the archived timings. | [Timing repeats](results/repeat_results_20261128.zip) |

## Repository contents

- [dmcbench/](dmcbench/) contains the Python implementations, shared cut and flow routines, instance generators, fixed-demand inputs, and validation oracles.
- [protocol/](protocol/) contains the frozen timing-repeat instances, expected boundary digests, and case-selection script.
- [results/](results/) contains the exact inputs, run settings, per-trial records, completion results, timing summaries, and boundary counts and digests. The public copies omit the local Python executable path from each run's metadata. [Archive provenance](results/archive_provenance.json) records the original and public ZIP hashes.
- [literature/](literature/) documents both search rounds and contains the review bibliography.
- [figures/](figures/) contains the performance profiles and conceptual figures. [supplement/](supplement/) contains the analysis and regeneration scripts and the study-level taxonomy data.
- [Methods](docs/METHODS.md), [all-demand design](docs/ALL_DEMAND.md), and [validation](docs/VALIDATION.md) describe the benchmarks and implementation decisions.

The cases include published examples, structured controls, generated networks, and cases based on three [SNDlib layouts](https://sndlib.put.poznan.pl/networks.overview.action) with synthetic capacity maxima. The measured task is explicit boundary enumeration. The archives record deterministic digests of sorted vectors so results can be compared without storing every vector in the timed studies.

## Verify the archived results

From the repository root, run the commands below with Python 3.10 or later. The two performance-profile scripts and the conceptual figure script use Matplotlib and NumPy.

```sh
python -m pip install -r requirements-analysis.txt
python supplement/benchmark_analysis.py results/study_60s_20261126.zip --figure runs/dmc_profiles.pdf
python supplement/all_demand_analysis.py results/all_study_20261127.zip --figure runs/dmc_all_demand_profile.pdf
python supplement/audit_timing_repeats.py
python supplement/reconcile_searches.py
```

The repeat audit checks the published archives, solver hashes, frozen inputs, and all 460 timings and boundary signatures. The search script reconstructs the retrieval index from the bibliographic rows. To regenerate the taxonomy, timeline, and worked-example figures, run `python supplement/make_review_figures.py`. It writes the three PDFs in `figures/` and verifies the worked example.

To reproduce the frozen case selection from the public archives, run:

```sh
python protocol/freeze_cases.py results/study_60s_20261126.zip results/all_study_20261127.zip --public-provenance results/archive_provenance.json --output runs/recreated_cases.json
```

The regenerated manifest matches `protocol/cases.json`.

## Run the experiments

The solvers use the Python standard library. These commands validate the implementations and exercise the experiment runners on small cases.

```sh
python -m dmcbench validate
python -m dmcbench.all_run validate
python -m dmcbench run --suite smoke --timeout 60 --out runs/fixed_smoke
python -m dmcbench.all_run run --suite smoke --timeout 120 --out runs/all_smoke
python repeat_benchmarks.py --smoke --out runs/repeat_smoke
```

The full studies run sequentially. The two main benchmarks can take several hours. New runs write to separate output folders and can be resumed by repeating the same command with the same settings. Timing and completion within the worker limit depend on the machine.

```sh
python -m dmcbench run --suite study --timeout 60 --repeats 1 --out runs/fixed_study
python -m dmcbench.all_run run --suite study --timeout 120 --repeats 1 --out runs/all_study
python repeat_benchmarks.py --out runs/timing_repeats
```

## Literature search record

| Search round | Scopus | Web of Science Core Collection | IEEE Xplore | Exported rows |
|---|---:|---:|---:|---:|
| 19 November 2026 | 52 | 221 | 9 | 282 |
| 27 November 2026 | 495 | 477 | 123 | 1,095 |
| Both rounds | 547 | 698 | 132 | 1,377 |

[Retrieved rows](literature/retrieved_rows.csv) retains the title, DOI when supplied, year, and export provenance for every hit, including overlaps. [Export counts](literature/export_counts.csv) reports row totals for all 22 individual exports. The [retrieval index](literature/retrieval_index.csv) links the resulting 718 record groups to their source exports. The [query documentation](literature/search_queries.md) explains the search fields and the settings visible for the first round. The public search files report bibliographic facts and retrieval provenance. Publisher-supplied abstracts and full database exports are outside the public archive.

The [literature index](literature/literature_index.csv) links all 80 cited works to their bibliography keys and review roles. For core algorithm papers it also records the basis of technical assessment.
