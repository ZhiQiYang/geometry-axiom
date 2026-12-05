# PR 560 repository evidence checkout comparison

Both hosted jobs checked out commit `6543ef7d6458cc362780e0c3a4b83285eed87929` at `product`, tree `a6c01683525e82b6c12dcafa12f0075829fb5981`. Its parents are `16f64b652bf9100c8db1d563dbba5b1c7f42a459` and `1383e576def68bcab87d021375a9c2827de654ef`. [Actions run 47483648064](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47483648064).

The full job used the original checkout settings at depth 2. The sparse job used the original PR 546 depth-2 blobless non-cone checkout, with patterns `/*` and `!/evidence/`. Each job enumerated the complete Git tree before materialization. It also checked the presence or absence of each root evidence file and hashed every retained file as read from its working tree.

Compared 31,030 retained files (1,886,153,321 bytes), including 13,993 files in tests/evidence and 7,741 files in .github/evidence. The root evidence directory contains 20,524 tracked files.

A third hosted runner read the same 31,030 retained paths from two fresh checkouts side-by-side and compared every byte directly. Its per-file SHA-256 also matched each independent job's manifest. [Literal comparison](literal-comparison.json).

All 152 selected records, including 3 frozen seed records, are covered. The original materialized ledger is 14,795,349 bytes, SHA-256 `f8a49d005c8f853fafd60618c0cb7edbf32247188f4ef4b8633a90eed56e47d3`. Compare the original plan, complete original strict table, fixed-path CLI streams, executable check scripts at the pinned revision, and every selected record's CAS and provenance in the two archives. The original evaluator's binary byte re-verification flag was `False`.

The architecture input key is `88bf44d74d6228f0565e683e48a5d818b9ad6dd696ac1456fde22ea441b078c1`. There are 374 owned sources and 314 exclusions. The original existing bundles, context, inventory, and selection are retained. The existing input and original receipt checks did not regenerate executions.

The original immutable candidate guard compared 1497 main candidates and 1880 PR-head candidates to 1880 candidates in the synthetic merge. The two parent trees and the integrated candidate manifest are included in each archive.

The comparison job inspected 340 independent payload members. Raw byte equality for every payload: `True`. The only eligible normalization replaces the checkout root in three CLI streams. See [comparison-index.json](comparison-index.json) for every original stream digest and [report.json](report.json) for all command exits. Checkout settings and raw command receipts are preserved separately.

| Original ZIP | GitHub artifact | Bytes | SHA-256 |
|---|---:|---:|---|
| [comparison.zip](comparison.zip) | 15917805829 | 20260 | `a4ae4999b674f32d6b54f9ea307778488e6a023eecd651c77a486e029098f62c` |
| [full.zip](full.zip) | 15916694406 | 16714630 | `0c5dc4719868caf65cc3a50f1474d1443dc3839936fe30850cc8c31d0c273cba` |
| [sparse.zip](sparse.zip) | 15917178743 | 16714646 | `2ef6a57c1f6acca5770a7cafe078a8b2ebec4af9bd4d9a3f7598a2184fdecd1a` |
