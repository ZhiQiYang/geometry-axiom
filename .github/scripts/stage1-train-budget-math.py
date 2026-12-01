import json
import sys
sys.path.insert(0, 'tests')
import native_shards as ns
import run_all
suites = run_all.build_suites()
profiles = ns.measured_profiles()
names = [s.name for s in suites]
envelope = {n:max(p[n] for p in profiles) for n in names}
def totals(parts):
    return [sum(envelope[s.name] for s in part) for part in parts]
parts = ns.partition_suites(suites, 6)
candidate = ns._scenario_owners(suites, 6, [*profiles, envelope])
new = [[s for s in suites if candidate[s.name] == i] for i in range(6)]
print(json.dumps(dict(count=len(names),sum_envelope=sum(envelope.values()),six_usable=6*1049999,profiles=len(profiles),current=totals(parts),with_envelope=totals(new),scenario_totals=[[sum(p[s.name] for s in part) for part in parts] for p in profiles],all_work_bound={n:envelope[n] for n in names}), sort_keys=True))
