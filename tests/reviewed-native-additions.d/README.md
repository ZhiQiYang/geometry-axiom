# Reviewed native additions (R396)

One UTF-8 LF JSON file per explicitly reviewed suite, named
`<native_registry.key(name)>.json`. Its only fields are `name`, `order`
(the exact `new/<key>` order), and `planning_upper_ms` (positive integer).
There are initially no new declarations. Existing PF6 and R443 declarations
and their named tests remain in test_unittest_runner.py.

This directory is an independent review allowlist for historical accounting,
not a suite registry, cost source, receipt, or way to pass pending census.
After the actual CI measurement has been imported and verified by the normal
native_registry tools, the PR author proposes exactly one declaration per new
suite, copied from its actual registered name/order and verified planning upper
bound. The independent reviewer must check the scope, test/census, original
source-bound CI measurement, exact value and new file before accepting the PR.
No tool may populate this directory merely by enumerating new/ rows or costs.
The author can edit a declaration; its presence is not cryptographic proof of
review approval. Admission remains a reviewed repository change.

The historical replay checks exact names, registration multiplicity, order
and measured cost. Unknown costs fail the original
R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS gate before new assertions.
All current suites still participate in the complete live registry/cost and
six-shard coverage/budget tests. Do not append future suites to the seven
historical source groups (including the R379 provenance assertion), or change
the 315/317/318/321/324/328 historical universes, budgets or existing evidence.
Different suite keys add different paths; concurrent changes to the same key
require review, not automatic conflict resolution. If a verified cost later
changes, update only that suite's reviewed declaration after fresh evidence and
review. Count changes still require their existing admission/amendment rules.
