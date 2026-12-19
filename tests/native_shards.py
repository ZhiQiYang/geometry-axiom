"""依固定CI耗時配置確定性分片；每個套件恰好出現一次。"""
import argparse
import builtins
from collections import Counter
from itertools import chain, combinations
import hashlib
import json
import math
import os
from pathlib import Path
import re
import types
import native_registry
import native_shard_workspace

TIMINGS = Path(__file__).with_name('native_shard_timings.json')
ADDED_EVIDENCE = Path(__file__).with_name('native_shard_added_evidence.json')
ADDED_R14_EVIDENCE = Path(__file__).with_name('native_shard_added_evidence_r14.json')
ADDED_RECEIPTS = Path(__file__).with_name('native_shard_added_receipts.json')
ADDED_R17_EVIDENCE = Path(__file__).with_name('native_shard_added_evidence_r17.json')
ADDED_R12_RECEIPTS = Path(__file__).with_name('native_shard_added_receipts_r12.json')
ADDED_PF4A_EVIDENCE = Path(__file__).with_name('native_shard_added_evidence_pf4a.json')
ADDED_R03_EVIDENCE = Path(__file__).with_name('native_shard_added_evidence_r03.json')

# The one source for the CI native job count. integration-tests.yml repeats it
# in its matrix, job name, max-parallel, runner --shard and coverage --parts;
# NativeShardCoverage pins every one of those sites to this value. Each job
# keeps 35 minutes and every receipt stays strictly below 1200 s; the count is
# an implementation detail (決策佇列 🔒 2026-11-02). R378 used six shards;
# NSN went to nine and then twelve (stacked train plus #567 under the high
# cost assumption needs more than nine).
CI_SHARD_COUNT = 12
# Since R378 every CI plan uses the 20-minute envelope gate in _scenario_owners.
# Below six shards are the frozen three/four-shard replays, which keep their
# original plans unchanged.
ENVELOPE_GATE_MIN_SHARDS = 6

# Opt-in, cross-process cache of scenario plans. Only the coverage proof
# (native_sharding_mutation_check.py) sets PLAN_CACHE_DIR, for its children.
# The key binds the suite names in order, the count, every cost the planner
# reads, the sha256 of this file's bytes (CRLF->LF, so any on-disk edit such as
# a changed default misses), and the live code, default arguments and
# resolved builtins of every function reachable from _scenario_owners (so an
# in-memory withdrawal misses too); a withdrawn planner never reads an
# unwithdrawn plan. Anything that cannot be fingerprinted (e.g. a Mock)
# bypasses the cache. A stored plan is used only if it is a valid assignment of
# exactly these suites to exactly `count` parts whose recorded per-part loads
# and peak equal the loads recomputed from the costs; otherwise it is refused
# and recomputed. Residual risk: a forged file that is a valid, internally
# consistent but worse assignment is accepted (proving "not worse than a fresh
# plan" costs a fresh plan). Production CI never sets the directory.
PLAN_CACHE_DIR = None
PLAN_CACHE_STATS = {'hits': 0, 'misses': 0, 'bypass': 0, 'rejected': 0}
_PLANNER_SOURCE = Path(__file__)


def _legacy_added_suite_costs():
    return _added_evidence_costs(ADDED_EVIDENCE)


def added_r14_suite_costs():
    return _added_evidence_costs(ADDED_R14_EVIDENCE)


def added_r17_suite_costs():
    return _added_evidence_costs(ADDED_R17_EVIDENCE)


def added_r12_suite_costs():
    return _added_receipt_costs(ADDED_R12_RECEIPTS)


def added_pf4a_suite_costs():
    return _added_evidence_costs(ADDED_PF4A_EVIDENCE)


def added_r03_suite_costs():
    return native_shard_workspace.costs(ADDED_R03_EVIDENCE)


def added_suite_costs():
    legacy = _legacy_added_suite_costs()
    r14 = added_r14_suite_costs()
    receipts = added_receipt_costs()
    if legacy.keys() & r14.keys():
        raise ValueError('R379_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
    if (legacy.keys() | r14.keys()) & receipts.keys():
        raise ValueError('R396_ADDED_RECEIPT_DUPLICATE_LEGACY_SUITE')
    r17 = added_r17_suite_costs()
    if (legacy.keys() | r14.keys() | receipts.keys()) & r17.keys():
        raise ValueError('R17_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
    r12 = added_r12_suite_costs()
    if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys()) & r12.keys():
        raise ValueError('R12_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
    pf4a = added_pf4a_suite_costs()
    if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys()) & pf4a.keys():
        raise ValueError('PF4A_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
    r03 = added_r03_suite_costs()
    if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys() | pf4a.keys()) & r03.keys():
        raise ValueError('R03_CI_UNIQUE_ACROSS_SOURCES')
    historical = {**legacy, **r14, **receipts, **r17, **r12, **pf4a, **r03}
    root = Path(__file__).resolve().parents[1]
    if native_registry.active(root):
        added = native_registry.timing_profile(root)['added']
        if any(added.get(name) != ms for name, ms in historical.items()):
            raise ValueError('R386_NATIVE_RETAIN_HISTORICAL_ADDED_OBSERVATIONS')
        return added
    return historical


def _added_evidence_costs(path):
    """Keep later observed suites separate from retained immutable 315-suite runs.

    Each upper bound is a conservative planning weight, NOT a historical
    observed timing. The referenced CI job may have failed another suite; the
    named suite itself must have an explicitly passing receipt.
    """
    data = json.loads(path.read_text(encoding='utf-8'))
    if (set(data) != {'schema', 'source_run', 'source_head', 'source_checkout',
                      'note', 'observations'}
            or data['schema'] != 'native-shard-added-suite-evidence/1'
            or not re.fullmatch(r'https://github\.com/ZhiQiYang/geometry-axiom/actions/runs/[0-9]+',
                                data['source_run'])
            or not re.fullmatch(r'[a-f0-9]{40}', data['source_head'])
            or not re.fullmatch(r'[a-f0-9]{40}', data['source_checkout'])
            or type(data['note']) is not str or not data['note']
            or type(data['observations']) is not list or not data['observations']):
        raise ValueError('R379_NEW_SUITE_SOURCE_PROVENANCE')
    bounds = {}
    for row in data['observations']:
        if type(row) is not dict or set(row) != {
                'name', 'source_job', 'discovered', 'passed',
                'seconds_rounded', 'planning_upper_ms'}:
            raise ValueError('R379_NEW_SUITE_ROW_SHAPE')
        name = row['name']
        rounded = row['seconds_rounded']
        upper = row['planning_upper_ms']
        if (type(name) is not str or not name or name in bounds
                or not re.fullmatch(re.escape(data['source_run']) + r'/job/[0-9]+',
                                    row['source_job'])
                or type(row['discovered']) is not int or row['discovered'] < 1
                or type(row['passed']) is not int or row['passed'] != row['discovered']
                or type(rounded) not in (int, float) or not 0 < rounded < 1200
                or type(upper) is not int or not rounded * 1000 < upper < 1200000):
            raise ValueError('R379_NEW_SUITE_PROVEN_OBSERVATION_AND_MARGIN')
        bounds[name] = upper
    return bounds



def added_receipt_costs():
    return _added_receipt_costs(ADDED_RECEIPTS)


def _added_receipt_costs(path):
    """Use source-bound, passing child rows without relabeling a failed CI job.

    Keep exit-only rows as exit-only. Their passed=1 is the runner's success
    sentinel, not an independently discovered test. Bounds are planning costs.
    """
    def matches(pattern, value):
        return type(value) is str and re.fullmatch(pattern, value) is not None

    data = json.loads(path.read_text(encoding='utf-8'))
    if (type(data) is not dict or set(data) != {'schema', 'runs'}
            or data['schema'] != 'native-shard-added-receipts/1'
            or type(data['runs']) is not list or not data['runs']):
        raise ValueError('R396_ADDED_RECEIPT_SCHEMA')
    bounds, seen_runs = {}, set()
    for source in data['runs']:
        if (type(source) is not dict or set(source) != {
                'source_run', 'source_head', 'source_checkout', 'note', 'shards'}
                or not matches(r'https://github\.com/ZhiQiYang/geometry-axiom/actions/runs/[0-9]+',
                               source['source_run'])
                or source['source_run'] in seen_runs
                or not matches(r'[a-f0-9]{40}', source['source_head'])
                or not matches(r'[a-f0-9]{40}', source['source_checkout'])
                or type(source['note']) is not str or not source['note']
                or type(source['shards']) is not list or not source['shards']):
            raise ValueError('R396_ADDED_RECEIPT_SOURCE')
        seen_runs.add(source['source_run'])
        seen_shards = set()
        for shard in source['shards']:
            if (type(shard) is not dict or set(shard) != {
                    'source_job', 'shard', 'artifact_id', 'artifact_sha256',
                    'receipt_file', 'receipt_sha256', 'observations'}
                    or not matches(re.escape(source['source_run']) + r'/job/[0-9]+',
                                   shard['source_job'])
                    or type(shard['shard']) is not list or len(shard['shard']) != 2
                    or any(type(n) is not int for n in shard['shard'])
                    or not 1 <= shard['shard'][0] <= shard['shard'][1]
                    or tuple(shard['shard']) in seen_shards
                    or type(shard['artifact_id']) is not int or shard['artifact_id'] <= 0
                    or not matches(r'[a-f0-9]{64}', shard['artifact_sha256'])
                    or not matches(r'[a-f0-9]{64}', shard['receipt_sha256'])
                    or shard['receipt_file'] != 'shard-%s.json' % shard['shard'][0]
                    or type(shard['observations']) is not list or not shard['observations']):
                raise ValueError('R396_ADDED_RECEIPT_SHARD')
            seen_shards.add(tuple(shard['shard']))
            for entry in shard['observations']:
                if type(entry) is not dict or set(entry) != {'row', 'planning_upper_ms'}:
                    raise ValueError('R396_ADDED_RECEIPT_ENTRY')
                row, upper = entry['row'], entry['planning_upper_ms']
                if (type(row) is not dict or set(row) != {
                        'name', 'counted', 'total', 'passed', 'failed', 'skipped',
                        'seconds', 'ran', 'process_exit_code', 'allowed_skips',
                        'env_problem', 'crashed', 'expected_problem'}
                        or type(row['name']) is not str or not row['name']
                        or row['name'] in bounds
                        or any(type(row[key]) is not int or row[key] < 0 for key in
                               ('total', 'passed', 'failed', 'skipped', 'allowed_skips'))
                        or any(type(row[key]) is not bool for key in
                               ('counted', 'ran', 'env_problem', 'crashed'))
                        or type(row['process_exit_code']) is not int or row['process_exit_code'] != 0
                        or not row['ran'] or row['failed'] or row['skipped'] or row['allowed_skips']
                        or row['env_problem'] or row['crashed']
                        or type(row['expected_problem']) is not str
                        or type(row['seconds']) not in (int, float)
                        or not math.isfinite(row['seconds']) or not 0 < row['seconds'] < 1200
                        or type(upper) is not int or not row['seconds'] * 1000 < upper < 1200000):
                    raise ValueError('R396_ADDED_RECEIPT_PASS_AND_MARGIN')
                if row['counted']:
                    valid = row['total'] > 0 and row['passed'] == row['total']
                else:
                    valid = row['total'] == 0 and row['passed'] == 1
                if not valid:
                    raise ValueError('R396_ADDED_RECEIPT_COUNT_MODE')
                bounds[row['name']] = upper
    return bounds



def parse_shard(value):
    match = re.fullmatch(r'([1-9][0-9]*)/([1-9][0-9]*)', value)
    if not match or int(match[1]) > int(match[2]):
        raise argparse.ArgumentTypeError('分片必須是1起算的i/n，且1 <= i <= n')
    return int(match[1]), int(match[2])


def timing_weights():
    weights = json.loads(TIMINGS.read_text(encoding='utf-8'))['timings_ms']
    if any(not isinstance(value, int) or value <= 0 for value in weights.values()):
        raise ValueError('CI耗時權重必須是正整數毫秒')
    added = added_suite_costs()
    if weights.keys() & added.keys():
        raise ValueError('R379_NEW_SUITE_MUST_NOT_OVERWRITE_LEGACY_WEIGHT')
    return {**weights, **added}


def measured_profiles():
    """Keep complete CI observations separate; do not average away runner skew."""
    runs = json.loads(TIMINGS.read_text(encoding='utf-8'))['measured_runs']
    if len(runs) < 2:
        raise ValueError('分片規劃至少需要兩輪完整量測')
    profiles = []
    for run in runs:
        measured = {}
        for shard in run['shards']:
            values = shard['timings_ms']
            if measured.keys() & values.keys():
                raise ValueError('同輪分片量測包含重複套件')
            if any(not isinstance(name, str) or not name or type(ms) is not int or ms <= 0
                   for name, ms in values.items()):
                raise ValueError('分片量測必須是具名套件的正整數毫秒')
            measured.update(values)
        if (not measured or len(measured) != run['suite_count']
                or (profiles and measured.keys() != profiles[0].keys())):
            raise ValueError('各輪完整量測的套件集合／數量不相等')
        profiles.append(measured)
    added = added_suite_costs()
    for measured in profiles:
        if measured.keys() & added.keys():
            raise ValueError('R379_NEW_SUITE_MUST_NOT_REWRITE_HISTORICAL_RECEIPT')
        measured.update(added)
    return profiles


def _swap_scenarios(parts, loads, costs):
    """One bounded, deterministic swap sweep; retain every measured scenario."""
    def score(values):
        # Both call sites compare exactly two load vectors. C-level list
        # concatenation preserves every value/tie without a Python generator.
        return tuple(sorted(values[0] + values[1], reverse=True))

    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            # Unchanged shard loads are a common multiset on both sides.
            # Removing it preserves the descending lexicographic comparison.
            current = score((loads[i], loads[j]))
            for left in sorted(parts[i]):
                for right in sorted(parts[j]):
                    a_load, b_load = loads[i][:], loads[j][:]
                    rejected = False
                    for r, (a, b) in enumerate(zip(costs[left], costs[right])):
                        a_load[r] += b - a
                        b_load[r] -= b - a
                        # A strictly larger peak cannot improve a descending
                        # score. Equality must continue: later values can win.
                        if a_load[r] > current[0] or b_load[r] > current[0]:
                            rejected = True
                            break
                    if rejected:
                        continue
                    improved = score((a_load, b_load))
                    if improved < current:
                        candidate = [load[:] for load in loads]
                        candidate[i], candidate[j] = a_load, b_load
                        parts[i].remove(left)
                        parts[i].add(right)
                        parts[j].remove(right)
                        parts[j].add(left)
                        loads[:] = candidate
                        current = improved
                        break


def _exchange_scenarios(parts, loads, costs):
    """One deterministic two-for-one exchange among 16 costly suites per part.

    Pair swaps keep the number of suites in each part fixed and can stop at a
    local minimum. This bounded search can change those counts while retaining
    every suite and every scenario. The objective is the same complete vector
    of descending loads used by the original swap sweep.
    """
    def score(values):
        return tuple(sorted(chain.from_iterable(values), reverse=True))

    candidates = [sorted(part, key=lambda name: (-max(costs[name]), name))[:16]
                  for part in parts]
    current, best = score(loads), None
    for i in range(len(parts)):
        for j in range(len(parts)):
            if i == j:
                continue
            pair_score = score((loads[i], loads[j]))
            for left, middle in combinations(candidates[i], 2):
                combined = [a + b for a, b in zip(costs[left], costs[middle])]
                for right in candidates[j]:
                    a_load, b_load = loads[i][:], loads[j][:]
                    rejected = False
                    for r, (a, b) in enumerate(zip(combined, costs[right])):
                        a_load[r] += b - a
                        b_load[r] += a - b
                        # The unchanged shards are a common multiset. A pair
                        # with a larger peak cannot improve the global score.
                        if a_load[r] > pair_score[0] or b_load[r] > pair_score[0]:
                            rejected = True
                            break
                    if rejected or score((a_load, b_load)) >= pair_score:
                        continue
                    # Promising trials still compare the complete vector with
                    # the best trial, which may involve different shard pairs.
                    candidate = [load[:] for load in loads]
                    candidate[i], candidate[j] = a_load, b_load
                    improved = score(candidate)
                    if improved < current:
                        current = improved
                        best = i, j, left, middle, right, candidate
    if best is not None:
        i, j, left, middle, right, candidate = best
        parts[i].difference_update((left, middle))
        parts[i].add(right)
        parts[j].remove(right)
        parts[j].update((left, middle))
        loads[:] = candidate


def _improve_scenarios(parts, loads, costs):
    # A large suite may need to share a part with a complementary scenario
    # vector. Pair/two-for-one swaps cannot always replace many small suites.
    # Screen the original start and eight fixed co-location starts cheaply;
    # only the best screened start receives the more expensive exchanges.
    order = sorted(costs, key=lambda name: (-max(costs[name]), name))
    candidates = [(parts, loads)]
    candidates.extend(_greedy_scenarios(costs, len(parts), (order[0], partner))
                      for partner in order[1:9])
    best_score, best_parts, best_loads = None, None, None
    for candidate_parts, candidate_loads in candidates:
        for _ in range(2):
            _swap_scenarios(candidate_parts, candidate_loads, costs)
        score = tuple(sorted((ms for load in candidate_loads for ms in load), reverse=True))
        if best_score is None or score < best_score:
            best_score, best_parts, best_loads = score, candidate_parts, candidate_loads
    parts[:], loads[:] = best_parts, best_loads
    # Fixed work: four exchanges among 16 candidates per part, never convergence.
    # No random seed, suite-name or budget special case.
    for _ in range(4):
        _exchange_scenarios(parts, loads, costs)
        _swap_scenarios(parts, loads, costs)


def _greedy_scenarios(costs, count, colocated=()):
    parts = [set() for _ in range(count)]
    loads = [[0] * len(next(iter(costs.values()))) for _ in range(count)]
    for name in colocated:
        parts[0].add(name)
        loads[0] = [a + b for a, b in zip(loads[0], costs[name])]
    for name in sorted(costs, key=lambda n: (-max(costs[n]), n)):
        if name in parts[0]:
            continue
        candidates = [[a + b for a, b in zip(load, costs[name])] for load in loads]
        index = min(range(count), key=lambda i: (max(candidates[i]), sum(candidates[i]), i))
        parts[index].add(name)
        loads[index] = candidates[index]
    return parts, loads


def _code_names(code, h, names):
    h.update(code.co_code)
    h.update(repr(code.co_names).encode())
    names.update(code.co_names)
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            _code_names(const, h, names)
        elif isinstance(const, frozenset):
            # A set literal's repr follows the per-process hash seed.
            h.update(repr(sorted(const, key=repr)).encode())
        else:
            h.update(repr(const).encode())


def _planner_source_digest():
    """sha256 of the planner module's bytes on disk, CRLF normalized to LF."""
    return hashlib.sha256(_PLANNER_SOURCE.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def _plan_fingerprint(root):
    """Digest of root's code, defaults and every global or builtin it can reach; None if opaque."""
    module, builtin = globals(), vars(builtins)
    h, seen, pending = hashlib.sha256(), set(), [('_scenario_owners', root)]
    while pending:
        name, value = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        h.update(b'\0' + name.encode() + b'\0')
        if isinstance(value, types.FunctionType):
            names = set()
            _code_names(value.__code__, h, names)
            for i, cell in enumerate(value.__closure__ or ()):
                pending.append(('%s<cell%d>' % (name, i), cell.cell_contents))
            # Default arguments are not part of the code object.
            for i, default in enumerate(value.__defaults__ or ()):
                pending.append(('%s<default%d>' % (name, i), default))
            for key, default in sorted((value.__kwdefaults__ or {}).items()):
                pending.append(('%s<kwdefault:%s>' % (name, key), default))
            pending.extend((n, module[n]) for n in sorted(names)
                           if n in module and not n.startswith('PLAN_CACHE'))
            # A name that is not a module global resolves to a builtin; a
            # patched builtin is fingerprinted (or bypasses) like any value.
            pending.extend(('<builtin>' + n, builtin[n]) for n in sorted(names)
                           if n not in module and n in builtin)
        elif isinstance(value, (types.ModuleType, type, types.BuiltinFunctionType)):
            h.update(repr(value).encode())
        elif callable(value):
            return None
        elif isinstance(value, (int, float, str, bytes, bool, type(None), tuple, frozenset, Path)):
            h.update(repr(value).encode())
        else:
            return None
    return h.hexdigest()


def _plan_cache_key(costs, count):
    if PLAN_CACHE_DIR is None:
        return None
    fingerprint = _plan_fingerprint(globals()['_scenario_owners'])
    if fingerprint is None:
        PLAN_CACHE_STATS['bypass'] += 1
        return None
    payload = json.dumps([_planner_source_digest(), fingerprint, count, list(costs.items())],
                         separators=(',', ':'))
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def _plan_loads(owners, costs, count):
    loads = [[0] * len(next(iter(costs.values()))) for _ in range(count)]
    for name, index in owners.items():
        loads[index] = [a + b for a, b in zip(loads[index], costs[name])]
    return loads


def _unique_pairs(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError('duplicate key: ' + key)
        data[key] = value
    return data


def _plan_cache_valid(stored, costs, count):
    """A stored plan must be a valid assignment of exactly these suites to count parts."""
    if type(stored) is not dict or sorted(stored) != ['count', 'loads', 'owners', 'peak']:
        return False
    owners = stored['owners']
    if stored['count'] != count or type(stored['count']) is not int:
        return False
    if type(owners) is not dict or owners.keys() != costs.keys():
        return False
    if any(type(i) is not int or not 0 <= i < count for i in owners.values()):
        return False
    # Each part's recorded load must equal the sum of its members' costs in
    # every scenario, and the recorded peak must be the maximum of those loads.
    loads = _plan_loads(owners, costs, count)
    return stored['loads'] == loads and stored['peak'] == max(max(load) for load in loads)


def _plan_cache_read(key, costs, count):
    path = Path(PLAN_CACHE_DIR) / (key + '.json')
    try:
        # A repeated suite name is refused, not silently collapsed.
        stored = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=_unique_pairs)
    except FileNotFoundError:
        PLAN_CACHE_STATS['misses'] += 1
        return None
    except (OSError, ValueError):
        PLAN_CACHE_STATS['rejected'] += 1
        return None
    if not _plan_cache_valid(stored, costs, count):
        PLAN_CACHE_STATS['rejected'] += 1
        return None
    PLAN_CACHE_STATS['hits'] += 1
    return stored['owners']


def _plan_cache_write(key, owners, costs, count):
    loads = _plan_loads(owners, costs, count)
    stored = dict(count=count, owners=owners, loads=loads, peak=max(max(load) for load in loads))
    directory = Path(PLAN_CACHE_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    temp = directory / ('%s.%d.tmp' % (key, os.getpid()))
    temp.write_text(json.dumps(stored, sort_keys=True), encoding='utf-8')
    os.replace(temp, directory / (key + '.json'))


def _scenario_owners(suites, count, profiles):
    missing = sorted({s.name for s in suites if any(s.name not in p for p in profiles)})
    if missing:
        raise ValueError('R386_NATIVE_NO_UNMEASURED_COST: ' + ', '.join(missing))
    costs = {s.name: [p[s.name] for p in profiles] for s in suites}
    cache_key = _plan_cache_key(costs, count)
    if cache_key is not None:
        cached = _plan_cache_read(cache_key, costs, count)
        if cached is not None:
            return cached
    parts, loads = _greedy_scenarios(costs, count)
    _improve_scenarios(parts, loads, costs)
    if count >= ENVELOPE_GATE_MIN_SHARDS:
        # Each CI shard allows 20 minutes, including 120 s overhead and 30 s margin.
        # Keep the measured plan when it also fits the per-suite worst-case gate.
        usable_ms = (20 * 60 - 120 - 30) * 1000
        envelope = {name: max(observations) for name, observations in costs.items()}
        if any(sum(envelope[name] for name in part) >= usable_ms for part in parts):
            # Every measured scenario is bounded by this sum. Accept a new
            # partition only when it satisfies the same strict envelope gate.
            candidate, peaks = _greedy_scenarios({name: [ms] for name, ms in envelope.items()}, count)
            if all(peak[0] < usable_ms for peak in peaks):
                parts = candidate
    owners = {name: i for i, part in enumerate(parts) for name in part}
    if cache_key is not None:
        _plan_cache_write(cache_key, owners, costs, count)
    return owners


def validate_partition(suites, partitions):
    wanted = Counter(s.name for s in suites)
    actual = Counter(s.name for part in partitions for s in part)
    if any(count != 1 for count in wanted.values()):
        raise ValueError('完整套件清單本身有重複名稱')
    if wanted != actual:
        missing, extra = wanted - actual, actual - wanted
        raise ValueError('分片聯集不相等或重疊：missing=%s extra=%s' % (dict(missing), dict(extra)))


def partition_suites(suites, count, weights=None):
    suites = list(suites)
    if count < 1 or count > len(suites):
        raise ValueError('分片數必須介於1與完整套件數之間')
    if weights is None:
        owners = _scenario_owners(suites, count, measured_profiles())
    else:
        # Historical scalar replay only: its original 224-entry table and
        # default remain frozen for the old budget regressions. The production
        # CI scenario route above never invents a missing suite's cost.
        costs = {s.name: weights.get(s.name, 1000) for s in suites}
        loads, owners = [0] * count, {}
        for suite in sorted(suites, key=lambda s: (-costs[s.name], s.name)):
            index = min(range(count), key=lambda i: (loads[i], i))
            owners[suite.name] = index
            loads[index] += costs[suite.name]
    # 片內保留原完整runner的順序；不依機器速度、hash randomization或cache狀態。
    parts = [[s for s in suites if owners[s.name] == i] for i in range(count)]
    validate_partition(suites, parts)
    return parts


def profile_digest():
    legacy = TIMINGS.read_bytes().replace(b'\r\n', b'\n')
    addition = ADDED_EVIDENCE.read_bytes().replace(b'\r\n', b'\n')
    r14 = ADDED_R14_EVIDENCE.read_bytes().replace(b'\r\n', b'\n')
    receipts = ADDED_RECEIPTS.read_bytes().replace(b'\r\n', b'\n')
    r17 = ADDED_R17_EVIDENCE.read_bytes().replace(b'\r\n', b'\n')
    r12 = ADDED_R12_RECEIPTS.read_bytes().replace(b'\r\n', b'\n')
    pf4a = ADDED_PF4A_EVIDENCE.read_bytes().replace(b'\r\n', b'\n')
    r03 = native_shard_workspace.material(ADDED_R03_EVIDENCE)
    raw = b'\0'.join((legacy, addition, r14, receipts, r17, r12, pf4a, r03))
    root = Path(__file__).resolve().parents[1]
    if native_registry.active(root):
        raw += b'\0' + native_registry.source_digest(root).encode('ascii')
    return hashlib.sha256(raw).hexdigest()
