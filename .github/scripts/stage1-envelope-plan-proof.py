from collections import Counter
import json, sys
sys.path.insert(0, 'tests')
import native_shards as native
import run_all
suites = run_all.build_suites()
parts = native.partition_suites(suites, 6)
native.validate_partition(suites,parts)
profiles = native.measured_profiles()
names = [s.name for s in suites]
bound = {name:max(p[name] for p in profiles) for name in names}
loads = [sum(bound[s.name] for s in part) for part in parts]
tested = Counter(s.name for part in parts for s in part)
assert tested == Counter(names) and all(c == 1 for c in tested.values())
assert max(loads) + 120000 + 30000 < 1200000
print(json.dumps(dict(suite_count=len(names),parts=[len(part) for part in parts],overlap=0,profiles=len(profiles),observed_worlds=[[sum(p[s.name] for s in part) for part in parts] for p in profiles],envelope=loads,strict_total_with_reserve=max(loads)+150000),sort_keys=True))
