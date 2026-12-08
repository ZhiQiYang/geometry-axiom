#!/usr/bin/env python3
"""Review exact inspector differences without changing the exact comparator.

Only SELECT value leaves with coherent selected values/labels may be attributed
here to generated identity. A single mapping must be bijective and consistent
across every comparable string in the whole trace file. Raw differences remain.
This is an analysis report, never an acceptance or test-passing override.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess

UUID = re.compile(r'\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b')
FIELD_VALUE = re.compile(r'^\$\.(before|after)\.panes\[(\d+)\]\.fields\[(\d+)\]\.(value|selected\[\d+\]\.value)$')
COMPARABLE = ['before', 'after', 'renderer', 'reason', 'rendererPane', 'expectedCoverage', 'identity', 'operation']


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def all_strings(value, at=()):
    if isinstance(value, str):
        yield at, value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from all_strings(child, at + (key,))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from all_strings(child, at + (index,))


def comparable_strings(index):
    return {(key, path): value for key, trace in index.items()
            for path, value in all_strings({name: trace.get(name) for name in COMPARABLE})}


def display_path(path):
    return '$' + ''.join('[' + str(part) + ']' if isinstance(part, int)
                         else '.' + part for part in path)


def global_uuid_review(left, right, candidates):
    """Constrain every UUID, including fixed tokens outside SELECT anchors."""
    old_strings, new_strings = comparable_strings(left), comparable_strings(right)
    old_tokens = {token for value in old_strings.values() for token in UUID.findall(value)}
    new_tokens = {token for value in new_strings.values() for token in UUID.findall(value)}
    candidate_domain = set(candidates)
    candidate_range = {token for values in candidates.values() for token in values}
    fixed = (old_tokens - candidate_domain) | (new_tokens - candidate_range)
    old_to_new, new_to_old = defaultdict(set), defaultdict(set)
    for old, values in candidates.items():
        for new in values:
            old_to_new[old].add(new)
            new_to_old[new].add(old)
    for token in fixed:
        old_to_new[token].add(token)
        new_to_old[token].add(token)
    conflicts = [{'kind': 'one-to-many', 'before': key, 'after': sorted(values)}
                 for key, values in old_to_new.items() if len(values) != 1]
    conflicts += [{'kind': 'many-to-one', 'before': sorted(values), 'after': key}
                  for key, values in new_to_old.items() if len(values) != 1]
    full = {key: next(iter(values)) for key, values in old_to_new.items() if len(values) == 1}
    inverse = {key: next(iter(values)) for key, values in new_to_old.items() if len(values) == 1}
    mapped_tokens = {full[token] for token in old_tokens if token in full}
    coverage = {'beforeTokens': sorted(old_tokens), 'afterTokens': sorted(new_tokens),
                'unmappedBeforeTokens': sorted(old_tokens - set(full)),
                'unmappedAfterTokens': sorted(new_tokens - mapped_tokens),
                'mappedTokensMissingAfter': sorted(mapped_tokens - new_tokens)}
    if any(coverage[key] for key in ['unmappedBeforeTokens', 'unmappedAfterTokens', 'mappedTokensMissingAfter']):
        conflicts.append({'kind': 'uuid-universe-not-bijective', **coverage})
    occurrences = 0
    # Use the union of paths, including extra keys, list elements, and traces.
    # A paired-string zip would silently omit an unmatched fixed identity.
    for location in sorted(set(old_strings) | set(new_strings), key=repr):
        a, b = old_strings.get(location), new_strings.get(location)
        if not (UUID.search(a or '') or UUID.search(b or '')):
            continue
        occurrences += 1
        key, path = location
        if a is None or b is None:
            conflicts.append({'kind': 'unpaired-uuid-occurrence', 'trace': key,
                              'path': display_path(path), 'before': a, 'after': b})
            continue
        mapped = UUID.sub(lambda match: full.get(match.group(), match.group()), a)
        restored = UUID.sub(lambda match: inverse.get(match.group(), match.group()), b)
        if mapped != b or restored != a:
            conflicts.append({'kind': 'global-occurrence-inconsistent', 'trace': key,
                              'path': display_path(path), 'before': a, 'after': b,
                              'mappedExpected': mapped, 'inverseExpected': restored})
    constraints = [{'token': token,
                    'beforeOccurrences': sum(UUID.findall(value).count(token) for value in old_strings.values()),
                    'afterOccurrences': sum(UUID.findall(value).count(token) for value in new_strings.values())}
                   for token in sorted(fixed)]
    return conflicts, occurrences, constraints, coverage


def token_pairs(left, right):
    old, new = UUID.findall(left), UUID.findall(right)
    if not old and not new:
        return []
    if len(old) != len(new) or UUID.sub('<UUID>', left) != UUID.sub('<UUID>', right):
        return None
    return list(zip(old, new))


def trace_index(document):
    result = {}
    for trace in document['traces']:
        if trace['key'] in result:
            raise ValueError('Duplicate trace key: ' + trace['key'])
        result[trace['key']] = trace
    return result


def field_pair(left, right, phase, pane_index, field_index):
    try:
        lp, rp = left[phase]['panes'][pane_index], right[phase]['panes'][pane_index]
        lf, rf = lp['fields'][field_index], rp['fields'][field_index]
    except (IndexError, KeyError):
        return None
    if lp['key'] != rp['key'] or any(lf.get(key) != rf.get(key) for key in ['key','path','tag','type','name']):
        return None
    return lp, rp, lf, rf


def coherence(lf, rf):
    if lf.get('tag') != 'SELECT' or rf.get('tag') != 'SELECT':
        return 'Only SELECT identity values are eligible.'
    ls, rs = lf.get('selected'), rf.get('selected')
    if not isinstance(ls, list) or not isinstance(rs, list) or len(ls) != len(rs):
        return 'Selected option list shape changed.'
    if [v['label'] for v in ls] != [v['label'] for v in rs]:
        return 'Selected labels changed; they are not identity-normalized.'
    if not ls or lf['value'] != ls[0]['value'] or rf['value'] != rs[0]['value']:
        return 'Field value is not coherent with its first selected option.'
    for old, new in [(lf['value'],rf['value']), *[(a['value'],b['value'])for a,b in zip(ls,rs)]]:
        if token_pairs(old, new) is None:
            return 'Non-UUID value text, prefix, version or syntax changed.'
    return None


def classify(before_file, after_file, out):
    before, after = read(before_file), read(after_file)
    left, right = trace_index(before), trace_index(after)
    helper = after_file.with_name('inspector_scoped_characterization.source.cjs')
    if not helper.exists():
        raise FileNotFoundError('Need the exact archived comparator: ' + str(helper))
    process = subprocess.run(['node',str(helper),str(before_file),str(after_file)],text=True,capture_output=True)
    if process.returncode not in [0,1]:
        raise RuntimeError(process.stderr or process.stdout)
    exact = json.loads(process.stdout)
    out.mkdir(parents=True,exist_ok=True)
    (out/'exact-comparator.json').write_text(process.stdout)
    old_to_new, anchors = defaultdict(set), defaultdict(list)
    eligible = set()
    rejected_fields = []
    for key in [key for key in left if key in right]:
        for phase in ['before','after']:
            for pi, (lp,rp) in enumerate(zip(left[key][phase]['panes'],right[key][phase]['panes'])):
                for fi, (lf,rf) in enumerate(zip(lp['fields'],rp['fields'])):
                    if not (UUID.search(str(lf.get('value',''))) or UUID.search(str(rf.get('value','')))):
                        continue
                    if field_pair(left[key],right[key],phase,pi,fi) is None:
                        rejected_fields.append({'key':key,'phase':phase,'paneIndex':pi,'fieldIndex':fi,'reason':'Field identity/structure changed.'})
                        continue
                    reason = coherence(lf,rf)
                    if reason:
                        rejected_fields.append({'key':key,'phase':phase,'pane':lp['key'],'field':lf['key'],'reason':reason})
                        continue
                    eligible.add((key,phase,pi,fi))
                    pairs = []
                    for a,b in [(lf['value'],rf['value']), *[(a['value'],b['value'])for a,b in zip(lf['selected'],rf['selected'])]]:
                        pairs.extend(token_pairs(a,b))
                    for old,new in sorted(set(pairs)):
                        old_to_new[old].add(new)
                        anchors[old].append({'trace':key,'phase':phase,'pane':lp['key'],'field':lf['key'],
                            'fieldPath':lf['path'],'beforeRawValue':lf['value'],'afterRawValue':rf['value'],
                            'selectedLabels':[option['label']for option in lf['selected']]})
    conflicts, global_occurrences, fixed_constraints, token_coverage = global_uuid_review(left, right, old_to_new)
    mapping = {key:next(iter(values))for key,values in old_to_new.items()if len(values)==1}
    helper_matches=before.get('sourceSHA256')==after.get('sourceSHA256')==sha(helper)
    if not helper_matches:
        conflicts.append({'kind':'helper-source-mismatch','before':before.get('sourceSHA256'),
            'after':after.get('sourceSHA256'),'archivedAfter':sha(helper)})
    identity, residual = [], []
    for entry in exact['changes']:
        key=entry['key']
        for diff in entry['differences']:
            row={'trace':key,**diff}
            match=FIELD_VALUE.match(diff['path'])
            accepted=False
            if match and not conflicts:
                phase,pi,fi=match[1],int(match[2]),int(match[3])
                if (key,phase,pi,fi) in eligible and isinstance(diff.get('before'),str) and isinstance(diff.get('after'),str):
                    tokens=UUID.findall(diff['before'])
                    mapped=UUID.sub(lambda m:mapping.get(m.group(),m.group()),diff['before'])
                    if tokens and all(token in mapping for token in tokens) and mapped==diff['after']:
                        lp,_,lf,_=field_pair(left[key],right[key],phase,pi,fi)
                        row.update({'classification':'generated-select-identity-bijection','pane':lp['key'],
                            'field':lf['key'],'selectedLabels':[o['label']for o in lf['selected']],
                            'mappingPairs':[[token,mapping[token]]for token in tokens]})
                        accepted=True
            (identity if accepted else residual).append(row)
    result={'schema':'geometry-inspector-identity-review/2','before':str(before_file),'after':str(after_file),
        'beforeSHA256':sha(before_file),'afterSHA256':sha(after_file),'exactComparatorExit':process.returncode,
        'helperMatches':helper_matches,'mappingValid':not conflicts,'mappingConflicts':conflicts,
        'mapping':[{'before':old,'after':new,'anchors':anchors[old]}for old,new in sorted(mapping.items())],
        'fixedIdentityConstraints':fixed_constraints,'uuidTokenCoverage':token_coverage,
        'globalComparableStringOccurrencesChecked':global_occurrences,'rejectedIdentityFields':rejected_fields,
        'exactDifferenceCount':len(identity)+len(residual),'identityDifferenceCount':len(identity),
        'residualDifferenceCount':len(residual),'identityDifferences':identity,'residualDifferences':residual,
        'acceptance':False,'interpretation':'Analysis only. Exact comparator output remains unchanged; every residual requires review.'}
    (out/'identity-review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return {key:result[key]for key in ['exactComparatorExit','helperMatches','mappingValid','exactDifferenceCount','identityDifferenceCount','residualDifferenceCount']}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('before',type=Path);parser.add_argument('after',type=Path);parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args();print(json.dumps(classify(args.before.resolve(),args.after.resolve(),args.out.resolve()),ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
