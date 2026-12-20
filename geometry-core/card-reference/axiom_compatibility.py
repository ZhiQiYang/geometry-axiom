"""Closed J8 proof for the historical D64/I74/R60 clause pins.

This is an adoption-audit tool, not a package migration or a runtime parser.
It never edits sources or packages. The historical six-block D64 extractor is
deliberately retained: dropping its incidental I38/R33 coverage would weaken
the existing pins. Only the two exact, approved J8 replacements can bridge
that old coverage to the new source, while the actual three clause bodies
remain byte-identical. Every other source or approval delta fails closed.
The I8b adoption (approved 2026-12-20) adds the host-contract clause I8b and
replaces one I8a line and one D16a line; it touches none of D64/I74/R60
or the I38/R33 neighbours, so its exact source is reviewed with the same
two J8 replacements and produces the same hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

J8_SOURCE_SHA256 = '1ad22e43f20db11e1305c95f376151129e6323ba859320ebb3602b49884b1594'
I8B_SOURCE_SHA256 = 'b81124125ac4559bad4bb4ea12746d206a2e3c3437a89ce9e81aba6e2f9834c7'
_REVIEWED_SOURCES = frozenset({J8_SOURCE_SHA256, I8B_SOURCE_SHA256})
J8_CARD_CHANGES_SHA256 = '7efa349a80a4df29a8c32b4660af987cafce5a76eab01f5a36e7058063097dd3'
_FORMAL_HEADS = {
    'D64': ('**D64 網格卡片引用（GridCardReference）**：', '**D65 '),
    'I74': ('I74 完整、唯一且合法的整組來源：', 'I75 '),
    'R60': ('R60 整卡交易、求值及保存：', 'R61 '),
}
_APPROVAL_OWNERS = {'A29': ('R33 ', 'R34 '), 'A43': ('I38 ', 'I39 ')}


def _sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _bounded_block(text, start, stop):
    lines = text.splitlines(keepends=True)
    matches = [number for number, line in enumerate(lines) if line.startswith(start)]
    if len(matches) != 1:
        raise ValueError('CARD_COMPAT_CLAUSE_BOUNDARY: missing or duplicate ' + start)
    first = matches[0]
    ends = [number for number in range(first + 1, len(lines))
            if lines[number].startswith(stop) or lines[number].startswith('## ')]
    if not ends:
        raise ValueError('CARD_COMPAT_CLAUSE_BOUNDARY: missing end for ' + start)
    return ''.join(lines[first:ends[0]])


def _historical_blocks(text):
    """Preserve the original broad extractor exactly, including references."""
    start = re.compile(r'^(?:\*\*)?([DIR]\d+[a-z]?)[ \u3000（(：:*]')
    lines = text.split('\n')
    marks = []
    for number, line in enumerate(lines):
        found = start.match(line)
        if found:
            marks.append((number, found.group(1)))
        elif line.startswith('## '):
            marks.append((number, '##'))
    blocks = {clause: [] for clause in _FORMAL_HEADS}
    for index, (number, clause) in enumerate(marks):
        if clause in blocks:
            end = marks[index + 1][0] if index + 1 < len(marks) else len(lines)
            blocks[clause].append('\n'.join(lines[number:end]))
    return {clause: _sha('\n'.join(parts)) for clause, parts in blocks.items()}


def prove_compatibility(text, approved_delta):
    """Return only comparison hashes; no translated source can enter replay."""
    if type(text) is not str or type(approved_delta) is not dict:
        raise ValueError('CARD_COMPAT_INPUT: expected source text and approved delta')
    text = text.replace('\r\n', '\n')
    if _sha(text) not in _REVIEWED_SOURCES:
        raise ValueError('CARD_COMPAT_SOURCE: source is not the reviewed J8 or I8b adoption')
    rows = approved_delta.get('blocks')
    if approved_delta.get('schema') != 'j8-approved-delta/1' or type(rows) is not list:
        raise ValueError('CARD_COMPAT_APPROVAL: expected the recorded J8 delta')
    selected = []
    for row in rows:
        if type(row) is not dict:
            raise ValueError('CARD_COMPAT_APPROVAL: invalid delta record')
        if row.get('label') in _APPROVAL_OWNERS:
            fields = ('item', 'label', 'op', 'old', 'new')
            if any(key not in row for key in fields):
                raise ValueError('CARD_COMPAT_APPROVAL: incomplete approved replacement')
            selected.append({key: row[key] for key in fields})
    selected.sort(key=lambda row: row['label'])
    canonical = json.dumps(selected, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    if _sha(canonical) != J8_CARD_CHANGES_SHA256:
        raise ValueError('CARD_COMPAT_APPROVAL: only exact A29 and A43 replacements are approved')
    historical_comparison = text
    for row in selected:
        old, new = row['old'], row['new']
        owner = _bounded_block(text, *_APPROVAL_OWNERS[row['label']])
        if text.count('\n' + new + '\n') != 1 or owner.count('\n' + new + '\n') != 1:
            raise ValueError('CARD_COMPAT_APPROVAL: replacement is not unique in its actual clause')
        historical_comparison = historical_comparison.replace('\n' + new + '\n', '\n' + old + '\n', 1)
    formal = {clause: _sha(_bounded_block(text, *heads)) for clause, heads in _FORMAL_HEADS.items()}
    historical_formal = {clause: _sha(_bounded_block(historical_comparison, *heads))
                         for clause, heads in _FORMAL_HEADS.items()}
    if formal != historical_formal:
        raise ValueError('CARD_COMPAT_BODY: an approved neighbouring change affected the card contract')
    return {
        'schema': 'grid-card-axiom-compatibility-proof/1',
        'source_sha256': _sha(text),
        'change_ids': [row['label'] for row in selected],
        'affected_clauses': [_APPROVAL_OWNERS[row['label']][0].strip() for row in selected],
        'current_hashes': _historical_blocks(text),
        'legacy_hashes': _historical_blocks(historical_comparison),
        'formal_hashes': formal,
    }


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=root / '公理層.md')
    parser.add_argument('--approved-delta', type=Path, default=root / 'tests/fixtures/j8-approved-delta.json')
    args = parser.parse_args()
    proof = prove_compatibility(args.source.read_bytes().decode('utf-8'),
                                json.loads(args.approved_delta.read_bytes()))
    print(json.dumps(proof, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
