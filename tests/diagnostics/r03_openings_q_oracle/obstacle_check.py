#!/usr/bin/env python3
"""Independent exact geometry audit for the R03 typed-obstacle design witness.

This module imports no builder, historical oracle, or product geometry helpers.
It verifies geometry, not structural capacity or product/native acceptance.
FT02/P182 policy choice remains a separate pinned-reference/C7 obligation.
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from itertools import combinations, product


def _f(value):
    return Fraction(str(value))


def _rect(value):
    return (isinstance(value, (list, tuple)) and len(value) == 4
            and all(type(x) is int for x in value)
            and value[0] < value[2] and value[1] < value[3])


def _point_in_rect(r, x, y):
    return r[0] < x < r[2] and r[1] < y < r[3]


def _point_in_union(rectangles, x, y):
    return any(_point_in_rect(r, x, y) for r in rectangles)


def _point_in_polygon(polygon, x, y):
    """Exact ray parity, called only at arrangement-cell interior points."""
    crossed = 0
    for p, q in zip(polygon, polygon[1:] + polygon[:1]):
        if p[0] == q[0] and min(p[1], q[1]) < y < max(p[1], q[1]) and p[0] > x:
            crossed += 1
    return bool(crossed % 2)


def _partition(box, rectangles=(), polygon=()):
    xs = {box[0], box[2]}
    ys = {box[1], box[3]}
    for r in rectangles:
        xs.update(v for v in (r[0], r[2]) if box[0] < v < box[2])
        ys.update(v for v in (r[1], r[3]) if box[1] < v < box[3])
    xs.update(p[0] for p in polygon if box[0] < p[0] < box[2])
    ys.update(p[1] for p in polygon if box[1] < p[1] < box[3])
    xs, ys = sorted(xs), sorted(ys)
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(ys, ys[1:]):
            yield (x0, y0, x1, y1)


def _mid(r):
    return Fraction(r[0] + r[2], 2), Fraction(r[1] + r[3], 2)


def _intersection(a, b):
    r = [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]
    return r if r[0] < r[2] and r[1] < r[3] else None


def _normalize(intervals):
    merged = []
    for lo, hi in sorted((lo, hi) for lo, hi in intervals if lo < hi):
        if merged and lo <= merged[-1][1]:
            merged[-1][1] = max(hi, merged[-1][1])
        else:
            merged.append([lo, hi])
    return merged


def _difference(interval, coverings):
    at, end = interval
    out = []
    for lo, hi in _normalize(coverings):
        if hi <= at:
            continue
        if lo >= end:
            break
        if lo > at:
            out.append([at, min(lo, end)])
        at = max(at, hi)
        if at >= end:
            return out
    if at < end:
        out.append([at, end])
    return out


def _has_area_outside_polygon(rect, polygon):
    return any(not _point_in_polygon(polygon, *_mid(cell))
               for cell in _partition(rect, polygon=polygon))


def _material(box, polygon, cuts):
    return [list(r) for r in _partition(box, cuts, polygon)
            if _point_in_polygon(polygon, *_mid(r))
            and not _point_in_union(cuts, *_mid(r))]


def _same_union(a, b, box):
    return all(_point_in_union(a, *_mid(r)) == _point_in_union(b, *_mid(r))
               for r in _partition(box, a + b))


def _edges(rectangles):
    """Union boundary only; rectangle-decomposition seams cancel exactly."""
    events = defaultdict(lambda: ([], []))
    for x0, y0, x1, y1 in rectangles:
        for axis, sign, at, span in ((0, -1, x0, [y0, y1]), (0, 1, x1, [y0, y1]),
                                     (1, -1, y0, [x0, x1]), (1, 1, y1, [x0, x1])):
            events[(axis, at)][sign == 1].append(span)
    answer = []
    for (axis, at), (negative, positive) in sorted(events.items()):
        for sign, mine, theirs in ((-1, negative, positive), (1, positive, negative)):
            for span in _normalize(mine):
                for leftover in _difference(span, theirs):
                    answer.append(dict(axis=axis, sign=sign, at=at, span=leftover))
    return answer


def _edge_box(edge, width):
    axis, sign, at = edge['axis'], edge['sign'], edge['at']
    inward = [at, at + width] if sign == -1 else [at - width, at]
    along = edge['span']
    return [inward[0], along[0], inward[1], along[1]] if axis == 0 else [along[0], inward[0], along[1], inward[1]]


def _edge_obstacle(edge, obstacles):
    axis, sign, at = edge['axis'], edge['sign'], edge['at']
    midpoint = Fraction(sum(edge['span']), 2)
    found = []
    for obstacle in obstacles:
        rect = obstacle['rect']
        # The missing-material side of a panel edge points into its obstacle.
        wall = rect[axis + 2] if sign == -1 else rect[axis]
        if wall == at and rect[1 - axis] < midpoint < rect[3 - axis]:
            found.append(obstacle)
    return found


def _edge_parts(edge, obstacles):
    cuts = {edge['span'][0], edge['span'][1]}
    for o in obstacles:
        for value in (o['rect'][1 - edge['axis']], o['rect'][3 - edge['axis']]):
            if edge['span'][0] < value < edge['span'][1]:
                cuts.add(value)
    cuts = sorted(cuts)
    return [dict(edge, span=[lo, hi]) for lo, hi in zip(cuts, cuts[1:])]


def _support_ids(edge, cells, members, width):
    band = _edge_box(edge, width)
    material = [hit for cell in cells if (hit := _intersection(band, cell))]
    return sorted(m['id'] for m in members
                  if any(_intersection(part, m['rect']) for part in material))


def _bearing_at(edge, cells, members, tangent):
    """Measure uncapped bearing by walking exact inward arrangement cells.

    This is independent of the builder's connected-band reach algorithm. A
    missing panel cell or a missing timber cell stops the continuous depth;
    material islands beyond that gap cannot add depth or support owners.
    """
    axis, along, at, sign = edge['axis'], 1 - edge['axis'], edge['at'], edge['sign']
    local_cells = [r for r in cells if r[along] < tangent < r[along + 2]]
    local_members = [m for m in members if m['rect'][along] < tangent < m['rect'][along + 2]]
    coordinates = {at}
    for r in local_cells + [m['rect'] for m in local_members]:
        coordinates.update(v for v in (r[axis], r[axis + 2]) if (v - at) * sign < 0)
    coordinates = sorted(coordinates, reverse=sign == 1)
    end, owners = at, set()
    for low, high in zip(coordinates, coordinates[1:]):
        normal = Fraction(low + high, 2)
        in_panel = any(r[axis] < normal < r[axis + 2] for r in local_cells)
        wood = [m for m in local_members if m['rect'][axis] < normal < m['rect'][axis + 2]]
        if not in_panel or not wood:
            break
        end = high
        owners.update(m['id'] for m in wood)
    return abs(end - at), sorted(owners)


def _bearing_runs_match(edge, cells, members):
    """Check every real/reported tangential event, allowing equal subdivisions."""
    runs = edge.get('bearing_runs')
    if not isinstance(runs, list) or not runs:
        return False
    cursor, finish = edge['span']
    along = 1 - edge['axis']
    cuts = {cursor, finish}
    for run in runs:
        if not isinstance(run, dict):
            return False
        span = run.get('span')
        owners = run.get('support_ids')
        if (not isinstance(span, list) or len(span) != 2
                or not all(type(v) is int for v in span)
                or span[0] != cursor or not cursor < span[1] <= finish
                or type(run.get('depth')) is not int or run['depth'] < 0
                or not isinstance(owners, list) or not all(type(v) is int for v in owners)
                or owners != sorted(set(owners))):
            return False
        cursor = span[1]
        cuts.update(span)
    if cursor != finish:
        return False
    for r in cells + [m['rect'] for m in members]:
        cuts.update(v for v in (r[along], r[along + 2]) if edge['span'][0] < v < finish)
    cuts = sorted(cuts)
    for low, high in zip(cuts, cuts[1:]):
        tangent = Fraction(low + high, 2)
        actual = _bearing_at(edge, cells, members, tangent)
        claimed = next(run for run in runs if run['span'][0] < tangent < run['span'][1])
        if actual != (claimed['depth'], claimed['support_ids']):
            return False
    return True


def _uncovered_bands_match(edge, cells, members, width):
    band = _edge_box(edge, width)
    material = [hit for cell in cells if (hit := _intersection(band, cell))]
    timber = [hit for m in members if (hit := _intersection(band, m['rect']))]
    missing = [list(piece) for part in material for piece in _partition(part, timber)
               if not _point_in_union(timber, *_mid(piece))]
    claimed = edge.get('uncovered_bands')
    return (isinstance(claimed, list) and all(_rect(r) and _intersection(r, band) == r for r in claimed)
            and _same_union(missing, claimed, band))


def _panel_components(cells, edges):
    """Rebuild material components; a point contact cannot join two pieces.

    Connectivity uses shared positive-length cell sides. Edge ownership is
    then derived independently from each component's union boundary, rather
    than taking a constructor-supplied component or edge index on trust.
    """
    parents = list(range(len(cells)))

    def root(i):
        while parents[i] != i:
            i = parents[i]
        return i

    for i, a in enumerate(cells):
        for j in range(i + 1, len(cells)):
            b = cells[j]
            vertical = (a[0] == b[2] or a[2] == b[0]) and max(a[1], b[1]) < min(a[3], b[3])
            horizontal = (a[1] == b[3] or a[3] == b[1]) and max(a[0], b[0]) < min(a[2], b[2])
            if vertical or horizontal:
                left, right = root(i), root(j)
                parents[max(left, right)] = min(left, right)
    grouped = defaultdict(list)
    for i in range(len(cells)):
        grouped[root(i)].append(i)
    answer = []
    for index, indices in enumerate(sorted(grouped.values(), key=lambda values: values[0])):
        boundary = _edges([cells[i] for i in indices])
        owned = []
        for edge_index, edge in enumerate(edges):
            if any((edge['axis'], edge['sign'], edge['at']) == (side['axis'], side['sign'], side['at'])
                   and max(edge['span'][0], side['span'][0]) < min(edge['span'][1], side['span'][1])
                   for side in boundary):
                owned.append(edge_index)
        answer.append(dict(index=index, cell_indices=indices, edge_indices=owned))
    return answer


def _edge_gaps(edge, cells, members, width, min_piece):
    """Return uncovered material bands, allowing only two-flank short bridges.

    A missing interval is joined before its length is tested, so arbitrary
    arrangement split points cannot turn a long unsupported edge into slivers.
    """
    axis, along = edge['axis'], 1 - edge['axis']
    band = _edge_box(edge, width)
    normal = {band[axis], band[axis + 2]}
    rects = [m['rect'] for m in members]
    for rect in cells + rects:
        normal.update(v for v in (rect[axis], rect[axis + 2]) if band[axis] < v < band[axis + 2])
    normal = sorted(normal)
    bad = []
    for n0, n1 in zip(normal, normal[1:]):
        n = Fraction(n0 + n1, 2)
        coverings = [[r[along], r[along + 2]] for r in rects if r[axis] < n < r[axis + 2]]
        # Width must exist in the actual panel as well as in the timber.
        panel_ranges = [[r[along], r[along + 2]] for r in cells if r[axis] < n < r[axis + 2]]
        both = []
        for p in panel_ranges:
            for t in coverings:
                lo, hi = max(p[0], t[0]), min(p[1], t[1])
                if lo < hi:
                    both.append([lo, hi])
        for gap in _difference(edge['span'], both):
            lo, hi = gap
            left = any(a < lo <= b for a, b in coverings)
            right = any(a <= hi < b for a, b in coverings)
            panel_across = not _difference(gap, panel_ranges)
            bridge = hi - lo < min_piece and left and right and panel_across
            if not bridge:
                bad.append(dict(normal=[str(n0), str(n1)], span=[str(lo), str(hi)]))
    return bad


def _source_matches(edge, reported, obstacles):
    found = _edge_obstacle(edge, obstacles)
    valid = {'panel'} if not found else {
        ('opening:' if o['type'] == 'hole' else o['type'] + ':') + o['id'] for o in found}
    return reported in valid


def _light_boundary_contacts(hole, polygon, panel_obstacles):
    """A light aperture exception applies only to a true interior cut.

    Closed contacts include corner-only contact. No positive clearance or
    engineering distance is introduced: any strictly positive gap suffices.
    """
    rect = hole['rect']
    sources = []
    for i, (p, q) in enumerate(zip(polygon, polygon[1:] + polygon[:1])):
        axis = 0 if p[0] == q[0] else 1
        along = 1 - axis
        if (rect[axis] <= p[axis] <= rect[axis + 2]
                and max(rect[along], min(p[along], q[along]))
                <= min(rect[along + 2], max(p[along], q[along]))):
            sources.append('outer:' + str(i))
    for obstacle in panel_obstacles:
        if obstacle['id'] == hole['id']:
            continue
        other = obstacle['rect']
        if all(max(rect[axis], other[axis]) <= min(rect[axis + 2], other[axis + 2])
               for axis in (0, 1)):
            sources.append(('opening:' if obstacle['type'] == 'hole' else obstacle['type'] + ':')
                           + obstacle['id'])
    return sources


def _full_end_contacts(member, members, columns):
    axis = 0 if member['axis'] == 'x' else 1
    other = 1 - axis
    own = member['rect']
    results = []
    for end in (0, 1):
        at = own[axis + 2 * end]
        contacts = []
        for candidate in members:
            if candidate['id'] == member['id']:
                continue
            rect = candidate['rect']
            face = rect[axis + (2 if end == 0 else 0)]
            if face != at:
                continue
            lo, hi = max(rect[other], own[other]), min(rect[other + 2], own[other + 2])
            if lo < hi:
                contacts.append((lo, hi, candidate))
        rc = []
        for column in columns:
            rect = column['rect']
            face = rect[axis + (2 if end == 0 else 0)]
            if face == at:
                lo, hi = max(rect[other], own[other]), min(rect[other + 2], own[other + 2])
                if lo < hi:
                    rc.append([lo, hi])
        results.append((at, contacts, rc))
    return results


def _domain_outer_edges(polygon, columns):
    """Rebuild outer boundaries of F minus RC, excluding interior hole rings."""
    box = [min(p[0] for p in polygon), min(p[1] for p in polygon),
           max(p[0] for p in polygon), max(p[1] for p in polygon)]
    cells = _material(box, polygon, [c['rect'] for c in columns])
    oriented = []
    for edge in _edges(cells):
        a, b = edge['span']
        at, axis, sign = edge['at'], edge['axis'], edge['sign']
        if axis == 0:
            p, q = (at, a), (at, b)
            if sign == -1:
                p, q = q, p
        else:
            p, q = (a, at), (b, at)
            if sign == 1:
                p, q = q, p
        oriented.append((p, q))
    # Split collinear edges at every endpoint before tracing; this handles
    # unrelated rectangle decomposition events without introducing fake edges.
    endpoints = {p for e in oriented for p in e}
    segments = []
    for p, q in oriented:
        axis = 0 if p[1] == q[1] else 1
        cross = 1 - axis
        points = sorted((r for r in endpoints if r[cross] == p[cross]
                         and min(p[axis], q[axis]) <= r[axis] <= max(p[axis], q[axis])),
                        key=lambda r: r[axis], reverse=p[axis] > q[axis])
        segments.extend(zip(points, points[1:]))
    onward = defaultdict(list)
    for p, q in segments:
        onward[p].append(q)
    left = set(segments)
    outer = []
    while left:
        start, end = min(left)
        ring, p, q = [start], start, end
        for _ in range(len(segments) + 1):
            if (p, q) not in left:
                raise ValueError('G_RC_DOMAIN_NON_MANIFOLD')
            left.remove((p, q))
            ring.append(q)
            if q == start:
                break
            candidates = [n for n in onward[q] if (q, n) in left]
            if len(candidates) != 1:
                raise ValueError('G_RC_DOMAIN_NON_MANIFOLD')
            p, q = q, candidates[0]
        else:
            raise ValueError('G_RC_DOMAIN_OPEN_RING')
        twice_area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, ring[1:]))
        if twice_area > 0:
            # Restore maximal straight faces, matching R41 fixed-edge geometry.
            points = ring[:-1]
            changed = True
            while changed and len(points) > 3:
                changed = False
                for i, point in enumerate(points):
                    previous, following = points[i - 1], points[(i + 1) % len(points)]
                    if previous[0] == point[0] == following[0] or previous[1] == point[1] == following[1]:
                        points.pop(i)
                        changed = True
                        break
            outer.extend(zip(points, points[1:] + points[:1]))
    return outer


def _on_outer_fixed_edge(member, polygon, boundary_edges=None):
    """Boundary qualifies only on a real outer edge with whole fixed coverage."""
    axis = 0 if member['axis'] == 'x' else 1
    across = 1 - axis
    rect = member['rect']
    found = []
    for p, q in boundary_edges if boundary_edges is not None else zip(polygon, polygon[1:] + polygon[:1]):
        if p[across] != q[across]:
            continue
        if p[across] not in (rect[across], rect[across + 2]):
            continue
        lo, hi = sorted((p[axis], q[axis]))
        if rect[axis] <= lo < hi <= rect[axis + 2]:
            found.append([lo, hi, p[across]])
    return found


def _whole_end_on_outer(member, at, polygon, columns):
    axis = 0 if member['axis'] == 'x' else 1
    other = 1 - axis
    rect = member['rect']
    direction = -1 if at == rect[axis] else 1
    cuts = sorted({rect[other], rect[other + 2]} | {
        p[other] for p in polygon if rect[other] < p[other] < rect[other + 2]} | {
        v for c in columns for v in (c['rect'][other], c['rect'][other + 2])
        if rect[other] < v < rect[other + 2]})
    for lo, hi in zip(cuts, cuts[1:]):
        a, b = Fraction(at * 2 + direction, 2), Fraction(lo + hi, 2)
        point = [a, b] if axis == 0 else [b, a]
        if _point_in_polygon(polygon, *point) and not any(_point_in_rect(c['rect'], *point) for c in columns):
            return False
    return True


def _partial_boundary_end(member, at, contacts, members, columns, polygon, width, boundary_edges):
    """I19 exception III: positive wood contact and no lineable bare RC face.

    The bare-RC length is measured along the full continuous physical face,
    before clipping to the member's end, as the adopted clause requires.
    """
    if not contacts or member['role'] != 'boundary':
        return False
    if not any(at in edge[:2] for edge in _on_outer_fixed_edge(member, polygon, boundary_edges)):
        return False
    axis = 0 if member['axis'] == 'x' else 1
    other = 1 - axis
    r = member['rect']
    outward = -1 if at == r[axis] else 1
    raw_faces = []
    for p, q in boundary_edges:
        if p[axis] == q[axis] == at:
            lo, hi = sorted((p[other], q[other]))
            mid = Fraction(lo + hi, 2)
            point = [Fraction(2 * at + outward, 2), mid]
            if axis == 1:
                point.reverse()
            if not _point_in_polygon(polygon, *point) or any(_point_in_rect(c['rect'], *point) for c in columns):
                raw_faces.append([lo, hi])
    for column in columns:
        c = column['rect']
        if c[axis + (2 if outward == -1 else 0)] == at:
            raw_faces.append([c[other], c[other + 2]])
    lining = []
    for candidate in members:
        if candidate['id'] == member['id']:
            continue
        c = candidate['rect']
        if c[axis] == at or c[axis + 2] == at:
            lining.append([c[other], c[other + 2]])
    for wall in _normalize(raw_faces):
        for lo, hi in _difference(wall, lining):
            if max(lo, r[other]) < min(hi, r[other + 2]) and hi - lo >= width:
                return False
    return True


def _short_bridge_box(box, members, axis, min_piece):
    """Can the material box bridge a narrow gap along axis between two timbers?"""
    if box[axis + 2] - box[axis] >= min_piece:
        return False
    other = 1 - axis
    for side in (0, 1):
        at = box[axis + 2 * side]
        covers = []
        for m in members:
            r = m['rect']
            face = r[axis + (2 if side == 0 else 0)]
            if face == at:
                covers.append([r[other], r[other + 2]])
        if _difference([box[other], box[other + 2]], covers):
            return False
    return True


def _spacing_failures(polygon, panel_obstacles, members, main_axis, max_gap, min_piece):
    """Measure uninterrupted gaps, merging across unrelated polygon cut points."""
    cross = 1 - main_axis
    across_points = {p[cross] for p in polygon}
    along_points = {p[main_axis] for p in polygon}
    for o in panel_obstacles:
        across_points.update((o['rect'][cross], o['rect'][cross + 2]))
        along_points.update((o['rect'][main_axis], o['rect'][main_axis + 2]))
    for m in members:
        across_points.update((m['rect'][cross], m['rect'][cross + 2]))
    a = sorted(across_points)
    b = sorted(along_points)
    bad = []
    for x0, x1 in zip(a, a[1:]):
        x = Fraction(x0 + x1, 2)
        regions = []
        for y0, y1 in zip(b, b[1:]):
            y = Fraction(y0 + y1, 2)
            point = [x, y] if cross == 0 else [y, x]
            if _point_in_polygon(polygon, *point) and not any(
                    _point_in_rect(o['rect'], *point) for o in panel_obstacles):
                regions.append([y0, y1])
        coverings = [[m['rect'][main_axis], m['rect'][main_axis + 2]] for m in members
                     if m['rect'][cross] < x < m['rect'][cross + 2]]
        for region in _normalize(regions):
            for lo, hi in _difference(region, coverings):
                box = [x0, lo, x1, hi] if cross == 0 else [lo, x0, hi, x1]
                if hi - lo > max_gap and not _short_bridge_box(box, members, cross, min_piece):
                    bad.append(dict(at=str(x), interval=[lo, hi], limit=max_gap))
    return bad


def _four_faces(member, members, polygon, columns):
    result = []
    rect = member['rect']
    own_axis = 0 if member['axis'] == 'x' else 1
    for axis, sign in ((0, -1), (0, 1), (1, -1), (1, 1)):
        at, other = rect[axis + (2 if sign == 1 else 0)], 1 - axis
        span = [rect[other], rect[other + 2]]
        wood, rc = [], []
        for m in members:
            if m['id'] == member['id']:
                continue
            r = m['rect']
            if r[axis + (0 if sign == 1 else 2)] != at:
                continue
            low, high = max(span[0], r[other]), min(span[1], r[other + 2])
            if low < high:
                wood.append(dict(id=m['id'], span=[low, high], priority=m['priority']))
        for i, (p, q) in enumerate(zip(polygon, polygon[1:] + polygon[:1])):
            if p[axis] == q[axis] == at:
                low, high = max(span[0], min(p[other], q[other])), min(span[1], max(p[other], q[other]))
                if low < high:
                    rc.append(dict(source='outer:' + str(i), span=[low, high]))
        for column in columns:
            r = column['rect']
            if r[axis + (0 if sign == 1 else 2)] != at:
                continue
            low, high = max(span[0], r[other]), min(span[1], r[other + 2])
            if low < high:
                rc.append(dict(source='column:' + column['id'], span=[low, high]))
        result.append(dict(axis=axis, sign=sign, at=at, span=span, is_end=axis == own_axis,
                           wood_contacts=sorted(wood, key=lambda x: (x['id'], x['span'])),
                           rc_contacts=sorted(rc, key=lambda x: (x['source'], x['span']))))
    return result


def _canonical_faces(faces):
    return sorted([dict(axis=f['axis'], sign=f['sign'], at=f['at'], span=f['span'], is_end=f['is_end'],
                        wood_contacts=sorted(f['wood_contacts'], key=lambda x: (x['id'], x['span'])),
                        rc_contacts=sorted(f['rc_contacts'], key=lambda x: (x['source'], x['span'])))
                   for f in faces], key=lambda x: (x['axis'], x['sign']))


def check(case, result):
    """Recompute geometry obligations, returning named violations without mutation.

    Builder conflicts are not silently accepted here: the driver separately
    checks typed rejection diagnostics and invokes this on candidate geometry.
    """
    failures = []

    def fail(code, **detail):
        failures.append(dict(code=code, **detail))

    try:
        polygon = case['outer']
        params = case['params']
        w, h, t = params['w'], params['h'], params['t']
        X, min_piece, M = _f(params['X']), params['min_piece'], params['M']
        ceiling = case['ceiling_z']
        wood_z = [ceiling + t, ceiling + t + h]
        panel_z = [ceiling, ceiling + t]
        members, panels = result['members'], result['panels']
        obstacles = case['obstacles']
        main_axis = 'y' if case['layout']['A'] == 'x' else 'x'
        main_index = 1 if main_axis == 'y' else 0
        room_box = [min(p[0] for p in polygon), min(p[1] for p in polygon),
                    max(p[0] for p in polygon), max(p[1] for p in polygon)]
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return [dict(code='G_CHECK_SCHEMA', detail=str(exc))]
    if X <= 0 or min(w, h, t, min_piece, M) <= 0:
        return [dict(code='G_CHECK_PARAMETERS')]
    if len({str(o.get('id')) for o in obstacles}) != len(obstacles):
        fail('G_OBSTACLE_ID_DUPLICATE')
    if any(not _rect(o.get('rect')) for o in obstacles):
        return failures + [dict(code='G_OBSTACLE_RECT')]
    holes = [o for o in obstacles if o['type'] == 'hole']

    def active(o, band):
        return o['type'] == 'hole' or max(o['bottom_z'], band[0]) < min(o['top_z'], band[1])

    wood_obstacles = [o for o in obstacles if active(o, wood_z)]
    panel_obstacles = [o for o in obstacles if active(o, panel_z)]
    expected_observations = []
    for o in sorted((o for o in obstacles if o['type'] != 'hole'), key=lambda o: o['id']):
        in_room = any(_point_in_polygon(polygon, *_mid(r))
                      for r in _partition(o['rect'], polygon=polygon))
        expected_observations.append(dict(id=o['id'], type=o['type'], plan_positive_area=in_room,
                                          board_intersection=in_room and active(o, panel_z),
                                          frame_intersection=in_room and active(o, wood_z)))
    observations = result.get('layer_observations')
    if (not isinstance(observations, list) or any(not isinstance(o, dict) for o in observations)
            or sorted(observations, key=lambda o: str(o.get('id'))) != expected_observations):
        fail('G_OBSTACLE_LAYER_REPORT')
    columns = [o for o in wood_obstacles if o['type'] == 'column']
    try:
        boundary_edges = _domain_outer_edges(polygon, columns)
    except ValueError as exc:
        return failures + [dict(code=str(exc))]
    if len({m.get('id') for m in members}) != len(members):
        fail('G_MEMBER_ID_DUPLICATE')
    if any(any(key not in m for key in ('id', 'kind', 'role', 'priority', 'z0', 'z1')) for m in members):
        return failures + [dict(code='G_MEMBER_SCHEMA')]
    if any(not _rect(m.get('rect')) or m.get('axis') not in ('x', 'y') for m in members):
        return failures + [dict(code='G_MEMBER_RECT_AXIS')]
    ids = {m['id'] for m in members}
    for m in members:
        r = m['rect']
        ax = 0 if m['axis'] == 'x' else 1
        if [m.get('z0'), m.get('z1')] != wood_z:
            fail('G_MEMBER_Z', member=m['id'], expected=wood_z)
        if r[3 - ax] - r[1 - ax] != w:
            fail('G_MEMBER_WIDTH', member=m['id'])
        if r[ax + 2] - r[ax] < min_piece:
            fail('G_MEMBER_MIN_LENGTH', member=m['id'])
        if m.get('length') != r[ax + 2] - r[ax]:
            fail('G_MEMBER_LENGTH', member=m['id'])
        if _has_area_outside_polygon(r, polygon):
            fail('G_MEMBER_OUTSIDE', member=m['id'])
        for o in wood_obstacles:
            if _intersection(r, o['rect']):
                fail('G_MEMBER_OBSTACLE', member=m['id'], obstacle=o['id'])
        expected_priority = {'boundary': 1, 'primary': 2, 'secondary': 3}.get(m['role'])
        if expected_priority is not None and m['priority'] != expected_priority:
            fail('G_ROLE_PRIORITY', member=m['id'])
        if m['role'] not in ('boundary', 'primary', 'secondary', 'custom'):
            fail('G_ROLE_UNKNOWN', member=m['id'])
        if m['role'] == 'custom' and (type(m['priority']) is not int or m['priority'] not in (3, 4, 5)):
            fail('G_ROLE_PRIORITY', member=m['id'])
        if m['role'] == 'primary' and m['axis'] != main_axis:
            fail('G_PRIMARY_AXIS', member=m['id'])
        if m['role'] in ('boundary', 'secondary') and m['axis'] == main_axis:
            fail('G_SECONDARY_AXIS', member=m['id'])
        if m['role'] == 'boundary' and not _on_outer_fixed_edge(m, polygon, boundary_edges):
            fail('G_BOUNDARY_OUTER_FIXED', member=m['id'])
        if m['kind'] == 'main' and (m['role'], m['priority']) != ('primary', 2):
            fail('G_MAIN_ROLE', member=m['id'])
        if m['kind'] == 'opening_header' and (m['role'], m['priority'], m['axis']) != ('secondary', 3, 'x' if main_axis == 'y' else 'y'):
            fail('G_HEADER_ROLE', member=m['id'])
        if m['kind'] == 'opening_trimmer' and (m['role'], m['priority'], m['axis']) != ('custom', 4, main_axis):
            fail('G_TRIMMER_ROLE', member=m['id'])
        try:
            if _canonical_faces(m['four_faces']) != _four_faces(m, members, polygon, columns):
                fail('G_MEMBER_CONTACT_REPORT', member=m['id'])
        except (KeyError, TypeError, ValueError):
            fail('G_MEMBER_CONTACT_REPORT', member=m['id'])
    for a, b in combinations(members, 2):
        if _intersection(a['rect'], b['rect']):
            fail('G_MEMBER_OVERLAP', members=[a['id'], b['id']])

    # Every ordinary end needs a full real contact. The only explicit RC
    # exception here is a policy-A main ending on a selected real column.
    for member in members:
        axis = 0 if member['axis'] == 'x' else 1
        own = member['rect']
        width = [own[1 - axis], own[3 - axis]]
        for at, contacts, rc in _full_end_contacts(member, members, columns):
            full = [c for lo, hi, c in contacts if lo <= width[0] and hi >= width[1]]
            # A real boundary endpoint on a convex exterior can terminate at
            # the outer fixed edge; no other role obtains that permission.
            boundary_outer = member['role'] == 'boundary' and _whole_end_on_outer(member, at, polygon, columns)
            column_main = member['kind'] == 'main' and not _difference(width, rc)
            partial_boundary = _partial_boundary_end(member, at, contacts, members, columns, polygon, w, boundary_edges)
            if not full and not boundary_outer and not column_main and not partial_boundary:
                fail('G_END_UNSUPPORTED', member=member['id'], at=at)
            if member['kind'] == 'main' and not (column_main or any(c['role'] == 'boundary' for c in full)):
                fail('G_MAIN_INDOOR_CUT', member=member['id'], at=at)
            if member['role'] != 'boundary':
                if full and not any(c['priority'] < member['priority'] for c in full):
                    fail('G_END_PRIORITY', member=member['id'], at=at)

    for violation in _spacing_failures(polygon, panel_obstacles, members, main_index, M - w, min_piece):
        fail('G_SECONDARY_SPACING', **violation)

    # Full seam coverage is checked in the actual material domain. Typed holes
    # do not create a legitimate place to cut a primary into interior pieces.
    across = 1 - main_index
    for seam in result.get('seams_a', []):
        points = {room_box[main_index], room_box[main_index + 2]}
        points.update(p[main_index] for p in polygon)
        points.update(v for o in columns for v in (o['rect'][main_index], o['rect'][main_index + 2]))
        points.update(v for m in members for v in (m['rect'][main_index], m['rect'][main_index + 2]))
        points = sorted(points)
        misses = []
        for low, high in zip(points, points[1:]):
            at = Fraction(low + high, 2)
            point = [seam, at] if across == 0 else [at, seam]
            if not _point_in_polygon(polygon, *point):
                continue
            if any(_point_in_rect(o['rect'], *point) for o in columns):
                continue
            covered = any(m['kind'] in ('main', 'rc_parallel', 'boundary')
                          and m['rect'][across] <= seam <= m['rect'][across + 2]
                          and m['rect'][main_index] <= low and high <= m['rect'][main_index + 2]
                          for m in members)
            if not covered:
                misses.append([low, high])
        for lo, hi in _normalize(misses):
            box = [seam, lo, seam + 1, hi] if main_index == 1 else [lo, seam, hi, seam + 1]
            if not _short_bridge_box(box, members, main_index, min_piece):
                fail('G_MAIN_SEAM_GAP', seam=seam, span=[lo, hi])

    # Reconstruct every nominal panel and its exact material set independently.
    a_seams = sorted(result.get('seams_a', []))
    b_seams = sorted(result.get('seams_b', []))
    gap = params['gap']
    for label, index, size, start, got in (
            ('a', across, params['P'], case['layout']['a_start'], result.get('seams_a', [])),
            ('b', main_index, params['L'], case['layout']['b_start'], result.get('seams_b', []))):
        # An explicit FT02/P182 move is checked by the separately pinned C7.
        # Without a move marker, FT01's original periodic centers are exact.
        if result.get('moved_' + label) is not None:
            continue
        low, high = room_box[index], room_box[index + 2]
        period = size + gap
        distances = [size + (gap // 2 if start == 'min' else gap - gap // 2) + k * period
                     for k in range((high - low - 1) // period)]
        expected = [low + distance if start == 'min' else high - distance for distance in distances]
        if list(got) != expected:
            fail('G_SEAM_ORIGIN', axis=label, expected=expected, got=got)

    def cuts(low, high, seams):
        answer, start = [], low
        for c in seams:
            if c - gap // 2 <= start:
                fail('G_SEAM_ORDER')
            answer.append([start, c - gap // 2])
            start = c + gap - gap // 2
        answer.append([start, high])
        return [r for r in answer if r[0] < r[1]]

    xs = cuts(room_box[0], room_box[2], a_seams if case['layout']['A'] == 'x' else b_seams)
    ys = cuts(room_box[1], room_box[3], b_seams if case['layout']['A'] == 'x' else a_seams)
    expected_nominals = {}
    cut_rects = [o['rect'] for o in panel_obstacles]
    for xr, yr in product(xs, ys):
        box = [xr[0], yr[0], xr[1], yr[1]]
        material = _material(box, polygon, cut_rects)
        if material:
            expected_nominals[tuple(box)] = material
    reported_nominals = [tuple(p.get('nominal', ())) for p in panels]
    if len(set(reported_nominals)) != len(reported_nominals):
        fail('G_PANEL_DUPLICATE')
    if set(reported_nominals) != set(expected_nominals):
        fail('G_PANEL_INVENTORY', missing=[list(r) for r in sorted(set(expected_nominals) - set(reported_nominals))],
             extra=[list(r) for r in sorted(set(reported_nominals) - set(expected_nominals))])
    for panel in panels:
        nominal = panel.get('nominal')
        if not _rect(nominal) or tuple(nominal) not in expected_nominals:
            continue
        expected = expected_nominals[tuple(nominal)]
        cells = panel.get('cells', [])
        if not all(_rect(c) for c in cells):
            fail('G_PANEL_CELL_RECT', key=panel.get('key'))
            continue
        if not _same_union(cells, expected, nominal) or any(_intersection(c, nominal) != list(c) for c in cells):
            fail('G_PANEL_MATERIAL', key=panel.get('key'))
        if any(_intersection(c, d) for c, d in combinations(cells, 2)):
            fail('G_PANEL_CELL_OVERLAP', key=panel.get('key'))
        try:
            components = panel.get('components')
            valid_components = (isinstance(components, list)
                                and all(isinstance(c, dict) and type(c.get('index')) is int
                                        and isinstance(c.get('cell_indices'), list)
                                        and all(type(i) is int for i in c['cell_indices'])
                                        and isinstance(c.get('edge_indices'), list)
                                        and all(type(i) is int for i in c['edge_indices'])
                                        for c in components))
            if not valid_components or components != _panel_components(cells, panel.get('edges', [])):
                fail('G_PANEL_COMPONENTS', key=panel.get('key'))
        except (KeyError, TypeError, ValueError, IndexError):
            fail('G_PANEL_COMPONENTS', key=panel.get('key'))
        expected_edges = [part for edge in _edges(expected) for part in _edge_parts(edge, panel_obstacles)]
        expected_by_line = defaultdict(list)
        reported_by_line = defaultdict(list)
        for edge in expected_edges:
            expected_by_line[(edge['axis'], edge['sign'], edge['at'])].append(edge['span'])
            lights = [o for o in _edge_obstacle(edge, panel_obstacles)
                      if o['type'] == 'hole' and o['subtype'] == 'light_recessed']
            if not lights:
                gaps = _edge_gaps(edge, expected, members, X, min_piece)
                if gaps:
                    fail('G_PANEL_EDGE_SUPPORT', key=panel.get('key'), edge=edge, gaps=gaps)
        for edge in panel.get('edges', []):
            try:
                axis, sign, at, span = edge['axis'], edge['sign'], edge['at'], edge['span']
                if axis not in (0, 1) or sign not in (-1, 1) or span[0] >= span[1]:
                    raise ValueError('edge')
                reported_by_line[(axis, sign, at)].append(span)
                claimed_ids = edge.get('support_ids', [])
                if sorted(claimed_ids) != _support_ids(edge, expected, members, X) or any(i not in ids for i in claimed_ids):
                    fail('G_PANEL_SUPPORT_IDS', key=panel.get('key'), edge=edge)
                if edge.get('bearing_width') != X:
                    fail('G_PANEL_BEARING_REPORT', key=panel.get('key'), field='bearing_width')
                if not _bearing_runs_match(edge, expected, members):
                    fail('G_PANEL_BEARING_REPORT', key=panel.get('key'), field='bearing_runs')
                if not _uncovered_bands_match(edge, expected, members, X):
                    fail('G_PANEL_BEARING_REPORT', key=panel.get('key'), field='uncovered_bands')
                for part in _edge_parts(edge, panel_obstacles):
                    if not _source_matches(part, edge.get('source'), panel_obstacles):
                        fail('G_PANEL_EDGE_SOURCE', key=panel.get('key'), edge=edge)
                    expected_light = any(o['type'] == 'hole' and o['subtype'] == 'light_recessed'
                                         for o in _edge_obstacle(part, panel_obstacles))
                    if bool(edge.get('unframed_light')) != expected_light:
                        fail('G_PANEL_LIGHT_EXEMPTION', key=panel.get('key'), edge=edge)
            except (KeyError, TypeError, ValueError, IndexError):
                fail('G_PANEL_EDGE_SCHEMA', key=panel.get('key'))
        try:
            directions = {d: [i for i, edge in enumerate(panel.get('edges', []))
                              if 'xy'[edge['axis']] + ('+' if edge['sign'] == 1 else '-') == d]
                          for d in ('x-', 'x+', 'y-', 'y+')}
            if panel.get('four_directions') != directions:
                fail('G_PANEL_FOUR_DIRECTIONS', key=panel.get('key'))
        except (KeyError, TypeError, ValueError, IndexError):
            fail('G_PANEL_FOUR_DIRECTIONS', key=panel.get('key'))
        if ({k: _normalize(v) for k, v in expected_by_line.items()}
                != {k: _normalize(v) for k, v in reported_by_line.items()}):
            fail('G_PANEL_EDGE_INVENTORY', key=panel.get('key'))

    # Hole-specific obligations cannot be discharged by relabelling an RC cut.
    for hole in holes:
        rect, oid = hole['rect'], hole['id']
        frames = [m for m in members if m.get('source_opening') == oid]
        if not hole.get('classification_source'):
            fail('G_OPENING_CLASSIFICATION', obstacle=oid)
        if hole['subtype'] == 'light_recessed':
            owners = [p for p in panels if p['nominal'][0] < rect[0] < rect[2] < p['nominal'][2]
                      and p['nominal'][1] < rect[1] < rect[3] < p['nominal'][3]]
            if len(owners) != 1 or _has_area_outside_polygon(rect, polygon):
                fail('G_LIGHT_SINGLE_PANEL', obstacle=oid)
            boundary_contacts = _light_boundary_contacts(hole, polygon, panel_obstacles)
            if boundary_contacts:
                fail('G_LIGHT_BOUNDARY_CLEARANCE', obstacle=oid, sources=boundary_contacts)
            if frames:
                fail('G_LIGHT_NO_FRAME', obstacle=oid)
        elif hole['subtype'] in ('loaded_equipment', 'large_opening'):
            if len([m for m in frames if m['kind'] == 'opening_header']) != 2 or len(
                    [m for m in frames if m['kind'] == 'opening_trimmer']) != 2:
                fail('G_OPENING_FRAME_INVENTORY', obstacle=oid)
        else:
            fail('G_HOLE_SUBTYPE', obstacle=oid)
        if hole['subtype'] == 'loaded_equipment':
            suspension = hole.get('suspension', {})
            anchors = suspension.get('anchors', [])
            if (not suspension.get('source') or not anchors
                    or any(not a.get('id') or not a.get('source')
                           or ('rect' in a and not _rect(a['rect'])) for a in anchors)
                    or len({a.get('id') for a in anchors}) != len(anchors)):
                fail('G_EQUIPMENT_INDEPENDENT_SUSPENSION', obstacle=oid)
            claims = [r for r in result.get('requirements', [])
                      if r.get('kind') == 'independent_suspension' and r.get('obstacle') == oid]
            declared = bool(suspension.get('source') and anchors)
            if (len(claims) != 1 or claims[0].get('declaration_present') != declared
                    or claims[0].get('structural_verified') is not False
                    or claims[0].get('details') != suspension):
                fail('G_EQUIPMENT_DECLARATION_REPORT', obstacle=oid)
    # The first beam slice has a flat-through policy, not automatic boxing.
    for o in obstacles:
        if o['type'] != 'beam':
            continue
        in_room = any(_point_in_polygon(polygon, *_mid(r)) for r in _partition(o['rect'], polygon=polygon))
        if in_room and (active(o, panel_z) or active(o, wood_z)):
            fail('G_BEAM_FLAT_CLEARANCE', obstacle=o['id'], maximum_ceiling_z=o['bottom_z'] - t - h)
    return failures


def self_test():
    """Independent arithmetic probes, deliberately not builder comparisons."""
    assert _edges([[0, 0, 4, 5], [4, 0, 7, 5]]) == [
        {'axis': 0, 'sign': -1, 'at': 0, 'span': [0, 5]},
        {'axis': 0, 'sign': 1, 'at': 7, 'span': [0, 5]},
        {'axis': 1, 'sign': -1, 'at': 0, 'span': [0, 7]},
        {'axis': 1, 'sign': 1, 'at': 5, 'span': [0, 7]}]
    assert _difference([0, 100], [[0, 20], [40, 60], [60, 100]]) == [[20, 40]]
    polygon = [[0, 0], [10, 0], [10, 4], [4, 4], [4, 10], [0, 10]]
    assert _has_area_outside_polygon([2, 2, 8, 8], polygon)
    assert not _has_area_outside_polygon([0, 0, 4, 10], polygon)
    edge = dict(axis=1, sign=-1, at=0, span=[0, 100])
    cells = [[0, 0, 100, 8]]
    members = [dict(id=1, rect=[0, 0, 37, 8]), dict(id=2, rect=[63, 0, 100, 8])]
    assert not _edge_gaps(edge, cells, members, 8, 27)
    members[1]['rect'][0] = 64
    assert _edge_gaps(edge, cells, members, 8, 27)
    depth_edge = dict(axis=0, sign=-1, at=0, span=[0, 100])
    depth_cells = [[0, 0, 100, 100]]
    depth_members = [dict(id=1, rect=[0, 0, 20, 100]), dict(id=2, rect=[20, 0, 40, 100])]
    assert _bearing_at(depth_edge, depth_cells, depth_members, 50) == (40, [1, 2])
    depth_members[1]['rect'][0] = 21
    assert _bearing_at(depth_edge, depth_cells, depth_members, 50) == (20, [1])
    assert _support_ids(depth_edge, [[0, 0, 3, 100]], [dict(id=1, rect=[4, 0, 8, 100])], 8) == []
    component_cells = [[0, 0, 2, 2], [2, 0, 4, 2], [4, 2, 6, 4], [6, 2, 8, 4]]
    assert _panel_components(component_cells, []) == [
        dict(index=0, cell_indices=[0, 1], edge_indices=[]),
        dict(index=1, cell_indices=[2, 3], edge_indices=[])]
    component_edges = [dict(axis=1, sign=-1, at=0, span=[0, 4]),
                       dict(axis=1, sign=-1, at=2, span=[4, 8])]
    assert _panel_components(component_cells, component_edges) == [
        dict(index=0, cell_indices=[0, 1], edge_indices=[0]),
        dict(index=1, cell_indices=[2, 3], edge_indices=[1])]
    light = dict(id='light', type='hole', rect=[2, 2, 4, 4])
    assert _light_boundary_contacts(light, polygon, [light]) == ['outer:2', 'outer:3']
    light['rect'] = [2, 2, 3, 3]
    assert not _light_boundary_contacts(light, polygon, [light])
    column = dict(id='column', type='column', rect=[3, 3, 4, 4])
    assert _light_boundary_contacts(light, polygon, [light, column]) == ['column:column']
    return dict(assertions=14, passed=14)


if __name__ == '__main__':
    import json
    print(json.dumps(self_test(), sort_keys=True))
