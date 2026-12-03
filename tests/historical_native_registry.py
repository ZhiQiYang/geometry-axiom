"""Derive frozen native replay cohorts without a growing exclusion allowlist.

The two immutable catalogs already existed at main 43d7e01f98515d894cbd3a539391efcb0cc51e7c.
Their exact bytes anchor identity; this module does not generate counts, costs,
receipts, or amendments. Current declarations and every cost still go through
native_registry's original validators before a new suite leaves a replay.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import native_registry


CATALOG_PINS = {
    native_registry.LEGACY: (
        'c2e6889d990a730b5e892b5ccfe4f96c0a0a50e72fba272184603c34563e54fc',
        'L4_NATIVE_HISTORY_CATALOG_PIN'),
    native_registry.EXECUTION_CATALOG: (
        '6364ba099ddb4da1fac116ca5ed79d677f7c2441dce7441929cd8e6f86c7f54c',
        'L4_NATIVE_EXECUTION_CATALOG_PIN'),
}


def _pinned_catalog(root, path):
    """A self-consistent rewrite cannot redefine what counted as history."""
    expected, marker = CATALOG_PINS[path]
    raw = (Path(root) / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(marker + ': ' + path.as_posix())
    return json.loads(raw)


def source_cohort(root, source_path):
    """Exact suite identities from one already sealed historical source."""
    catalog = _pinned_catalog(root, native_registry.LEGACY)
    matches = [source for source in catalog['sources'] if source['path'] == source_path]
    if len(matches) != 1:
        raise ValueError('L4_NATIVE_HISTORY_SOURCE_REQUIRED: ' + source_path)
    return frozenset(matches[0]['suites'])


def classify(root, rows, added):
    """Return frozen/current cohorts only after full current receipt validation.

    ``rows`` and ``added`` are the replay's actual inputs. Re-reading the original
    timing_profile is intentional: two matching in-memory dictionaries do not
    prove that an independent source-bound receipt exists.
    """
    catalog = _pinned_catalog(root, native_registry.LEGACY)
    execution = _pinned_catalog(root, native_registry.EXECUTION_CATALOG)['suites']
    historical = {name for source in catalog['sources'] for name in source['suites']}
    historical_added = {name for source in catalog['sources']
                        if source['kind'] != 'historical-timings' for name in source['suites']}
    names = {row['name'] for row in rows}
    if historical != set(execution) or not historical <= names:
        raise ValueError('L4_NATIVE_HISTORY_IDENTITY_REQUIRED')
    if len(names) != len(rows):
        raise ValueError('L4_NATIVE_REGISTERED_ONCE')
    new = names - historical
    if any(not row['order'].startswith('new/') for row in rows if row['name'] in new):
        raise ValueError('L4_NATIVE_NEW_FRAGMENT_REQUIRED')
    verified = native_registry.timing_profile(root)['added']
    if verified != added:
        raise ValueError('L4_NATIVE_COSTS_MATCH_VERIFIED_REGISTRY')
    if set(added) != historical_added | new:
        raise ValueError('L4_NATIVE_EXACT_ADDED_ACCOUNTING')
    return {'historical': frozenset(historical), 'historical_added': frozenset(historical_added),
            'new': frozenset(new), 'verified_added': verified}
