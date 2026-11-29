#!/usr/bin/env python3
"""Independent exact geometry audit for the R03 typed-obstacle design witness.

This module imports no builder, historical oracle, or product geometry helpers.
It verifies geometry, not structural capacity or product/native acceptance.
Geometry primitives preserved from the independent G checker. The composition
checker adds input-derived seam, member-origin and exact R43 obligations.
Provenance: retired PR488 delivery T patch SHA-256
ebbc6bb2dd6976c1afd33b4ca6e0050effad6b322109523dee9cd6358870d33a;
the source files and hashes are pinned in the delivery source manifest.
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
    try:
        claimed = [[_f(v) for v in rect] for rect in claimed]
    except (TypeError, ValueError, ZeroDivisionError):
        return False
    return (isinstance(claimed, list) and all(len(r) == 4 and r[0] < r[2] and r[1] < r[3] and _intersection(r, band) == r for r in claimed)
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
