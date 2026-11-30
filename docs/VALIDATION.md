# Validation for version 1.0.0

- All six methods agreed with the exhaustive oracle on 523 small network and
  demand pairs, including parallel links, directed and undirected cases,
  overlapping cuts, disconnected terminals, and demands above maximum flow.
  The binary cut lists were checked against enumeration by edge removal.
  The maximum-flow routine was checked against all source-side partitions
  on sampled capacity states.
- Fourteen published reference cases passed. The 1993 bridge reproduced its
  complete published vector set. The 2016 example reproduced its 19 vectors
  by count, with every returned vector verified independently by maximum
  flow and successor tests. Other small published examples were compared to
  complete exhaustive output sets and published counts.
- The timed runner completed 288 trials on 48 cases across the four families
  (all published and structured cases, low-capacity SNDlib cases, and sparse
  low-capacity random cases at replication zero). All six methods agreed
  on every case. This run checked integration and output agreement.
- Two repetitions of the smoke suite passed with complete output vectors
  saved. A forced timeout test confirmed that unsuccessful trials stay
  recorded on resume and produce no performance-profile entries.
- All four all-demand benchmarks agreed with exhaustive capacity-state
  enumeration on 245 small networks at 566 demands.
- In the archived studies, all completed methods on a common case agreed on
  boundary count and sorted-vector digest, including at each demand in the
  all-demand study. All 460 jobs in the follow-up repeats completed and
  matched the archived boundaries.

The original validation used Python 3.12 on Linux. The fixed-demand study, all-demand study,
and timing repeats used the same benchmark workstation. It had an Intel Core
i5-12500 processor (3.00 GHz, 12 logical processors) and 32 GB of RAM. It ran
64-bit Windows 11 Pro (build 26300) and Python 3.14.6 from Anaconda.
