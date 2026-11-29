"""Independent composition checker; no generator or legacy imports.

The exact G geometry audit is retained below, then strengthened by input-derived
seams, true RC spans, source obligations and R43 two-panel geometry.
"""
from __future__ import annotations
from collections import defaultdict
from copy import deepcopy
from fractions import Fraction
from itertools import combinations, product
from .contract import validate
from .checker_geometry import (
    _f,
    _rect,
    _point_in_rect,
    _point_in_union,
    _point_in_polygon,
    _partition,
    _mid,
    _intersection,
    _normalize,
    _difference,
    _has_area_outside_polygon,
    _material,
    _same_union,
    _edges,
    _edge_box,
    _edge_obstacle,
    _edge_parts,
    _support_ids,
    _bearing_at,
    _bearing_runs_match,
    _uncovered_bands_match,
    _panel_components,
    _edge_gaps,
    _source_matches,
    _light_boundary_contacts,
    _full_end_contacts,
    _domain_outer_edges,
    _on_outer_fixed_edge,
    _whole_end_on_outer,
    _partial_boundary_end,
    _short_bridge_box,
    _spacing_failures,
    _four_faces,
    _canonical_faces
)

def _geometry_check(case, result):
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
                if _f(edge.get('bearing_width')) != X:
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


def _legacy_case(case):
    """Scalar/schema adaptation only; never reads a candidate's self-report."""
    length = 0 if case['layout']['lengthAlong'] == 'u' else 1
    starts = case['layout']['corner'].split('-')
    p = dict(case['parameters'])
    p['X'] = Fraction(case['threshold']['num'], case['threshold']['den'])
    return dict(outer=case['room']['outer'], obstacles=case['obstacles'],
                ceiling_z=case['ceiling_z'], params=p,
                layout=dict(A='xy'[1 - length], a_start=starts[1 - length],
                            b_start=starts[length]))


def _active_columns(case):
    p, z = case['params'], case['ceiling_z']
    panel, wood = [z, z + p['t']], [z + p['t'], z + p['t'] + p['h']]
    return [o for o in case['obstacles'] if o['type'] == 'column'
            and max(panel[0], o['bottom_z']) < min(panel[1], o['top_z'])
            and max(wood[0], o['bottom_z']) < min(wood[1], o['top_z'])]


def _ring_from_edges(edges):
    """Recover one connected external RC ring from independently traced edges."""
    if not edges:
        raise ValueError('Z2_RC_DOMAIN_EMPTY')
    points = [list(edges[0][0])]
    for first, last in edges:
        if list(first) != points[-1]:
            raise ValueError('Z2_RC_DOMAIN_MULTIPLE_COMPONENTS_UNSUPPORTED')
        points.append(list(last))
    if points[-1] != points[0]:
        raise ValueError('Z2_RC_DOMAIN_OPEN')
    return points[:-1]


def _line_ranges(polygon, cuts, axis, coordinate):
    along = 1 - axis
    points = {p[along] for p in polygon}
    points.update(v for r in cuts for v in (r[along], r[along + 2]))
    points = sorted(points)
    ranges = []
    for lo, hi in zip(points, points[1:]):
        point = [coordinate, coordinate]
        point[along] = Fraction(lo + hi, 2)
        if _point_in_polygon(polygon, *point) and not _point_in_union(cuts, *point):
            ranges.append([lo, hi])
    return _normalize(ranges)


def _band_ranges(polygon, cuts, axis, interval):
    lo, hi = interval
    coordinates = {lo, hi}
    coordinates.update(p[axis] for p in polygon if lo < p[axis] < hi)
    coordinates.update(v for r in cuts for v in (r[axis], r[axis + 2]) if lo < v < hi)
    coordinates = sorted(coordinates)
    spans = [[min(p[1 - axis] for p in polygon), max(p[1 - axis] for p in polygon)]]
    for x, y in zip(coordinates, coordinates[1:]):
        section = _line_ranges(polygon, cuts, axis, Fraction(x + y, 2))
        spans = _normalize([[max(a, c), min(b, d)] for a, b in spans for c, d in section
                            if max(a, c) < min(b, d)])
    return spans


def _walls(polygon, columns, width, external_only=False):
    box = [min(p[0] for p in polygon), min(p[1] for p in polygon),
           max(p[0] for p in polygon), max(p[1] for p in polygon)]
    edges = _edges(_material(box, polygon, [o['rect'] for o in columns]))
    external = _domain_outer_edges(polygon, columns)
    answer = []
    for edge in edges:
        axis, sign, at = edge['axis'], edge['sign'], edge['at']
        is_outer = any(p[axis] == q[axis] == at
                       and min(p[1-axis], q[1-axis]) <= edge['span'][0]
                       and edge['span'][1] <= max(p[1-axis], q[1-axis])
                       for p, q in external)
        if external_only and not is_outer:
            continue
        answer.append(dict(normal=axis, at=at, span=edge['span'], inward=-sign,
                           rect=_edge_box(edge, width), outer=is_outer))
    return answer


def _input_seams(case, policies, columns):
    """Independent finite center set; no constructor, Region or legacy check."""
    p, layout = case['params'], case['layout']
    ring = _ring_from_edges(_domain_outer_edges(case['outer'], columns))
    a = 0 if layout['A'] == 'x' else 1
    b = 1 - a
    box = [min(v[0] for v in ring), min(v[1] for v in ring),
           max(v[0] for v in ring), max(v[1] for v in ring)]
    walls = _walls(case['outer'], columns, p['w'])

    def local_depth(axis, distance, start):
        low, high = box[axis], box[axis + 2]
        coordinate = low + distance - Fraction(1, 2) if start == 'min' else high - distance + Fraction(1, 2)
        points = sorted({v[1-axis] for v in ring})
        depths = []
        for lo, hi in zip(points, points[1:]):
            for begin, end in _line_ranges(ring, [], 1-axis, Fraction(lo+hi, 2)):
                if begin < coordinate < end:
                    depths.append(end-low if start == 'min' else high-begin)
        return min(depths, default=high-low)

    def settle(axis, distance, previous, start):
        seen = set()
        while distance not in seen:
            seen.add(distance)
            depth = local_depth(axis, distance, start)
            inward = (2*depth - 3*p['w']) // 2
            if 2*distance <= 2*depth - 3*p['w'] or previous is not None and inward <= previous:
                break
            distance = inward
        return distance

    seams, original = {}, {}
    for axis, size, start in ((a, p['P'], layout['a_start']), (b, p['L'], layout['b_start'])):
        period = size+p['gap']
        half_gap = p['gap']//2 if start == 'min' else (p['gap']+1)//2
        distances = [size+half_gap+k*period for k in range((box[axis+2]-box[axis]-1)//period)]
        original[axis] = [box[axis]+d if start == 'min' else box[axis+2]-d for d in distances]
        if distances and policies['seam_retreat'] == 'ft02':
            distances[-1] = settle(axis, distances[-1], distances[-2] if len(distances)>1 else None, start)
        seams[axis] = [box[axis]+d if start == 'min' else box[axis+2]-d for d in distances]

    g7_seams = deepcopy(seams)
    if policies['seam_retreat'] == 'ft02':
        short_faces = []
        outer_walls = [w for w in walls if w['outer']]
        for wall in outer_walls:
            if wall['normal'] != a:
                continue
            low, high = wall['span']
            remaining, reflex = [low, high], []
            for endpoint, direction, index in ((low, 1, 0), (high, -1, 1)):
                cross = sorted([wall['at'], wall['at']+wall['inward']*p['w']])
                convex = any(other['normal'] == b and other['at'] == endpoint
                    and other['inward'] == direction and other['span'][0] <= cross[0]
                    and cross[1] <= other['span'][1] for other in outer_walls)
                if convex:
                    remaining[index] += direction*p['w']
                else:
                    reflex.append(endpoint)
            if 0 < remaining[1]-remaining[0] < p['min_piece']:
                short_faces.append((remaining, reflex))
        start = layout['b_start']
        seen = set()
        while seams[b] and seams[b][-1] not in seen:
            last = seams[b][-1]
            seen.add(last)
            bearing = [[last-p['gap']//2-p['X'], last-p['gap']//2],
                       [last+(p['gap']+1)//2, last+(p['gap']+1)//2+p['X']]]
            hits = [(span, ends) for span, ends in short_faces
                    if any(max(lo,span[0]) < min(hi,span[1]) for lo,hi in bearing)]
            if not hits:
                break
            span, ends = hits[0]
            ends = [end for end in ends if end <= span[0]] if start == 'min' else [end for end in ends if end >= span[1]]
            if not ends:
                break
            endpoint = max(ends) if start == 'min' else min(ends)
            distance = (2*(endpoint-box[b] if start=='min' else box[b+2]-endpoint)-3*p['w'])//2
            old = last-box[b] if start=='min' else box[b+2]-last
            previous = None if len(seams[b])<2 else (seams[b][-2]-box[b] if start=='min' else box[b+2]-seams[b][-2])
            if distance >= old or previous is not None and distance <= previous:
                break
            distance = settle(b, distance, previous, start)
            seams[b][-1] = box[b]+distance if start=='min' else box[b+2]-distance

    permitted = [list(seams[a])]
    if seams[a] and policies['seam_retreat'] == 'ft02':
        start = layout['a_start']
        initial = seams[a][-1]-box[a] if start=='min' else box[a+2]-seams[a][-1]
        previous = None if len(seams[a])<2 else (seams[a][-2]-box[a] if start=='min' else box[a+2]-seams[a][-2])
        todo, seen = [initial], {initial}
        half = (p['w']+1)//2
        while todo:
            distance = todo.pop()
            center = box[a]+distance if start=='min' else box[a+2]-distance
            for wall in walls:
                if wall['normal'] != a or max(wall['rect'][a],center-half) >= min(wall['rect'][a+2],center+half):
                    continue
                wall_d = wall['at']-box[a] if start=='min' else box[a+2]-wall['at']
                inward = (2*wall_d-3*p['w'])//2
                if inward < distance and (previous is None or inward>previous) and inward not in seen:
                    seen.add(inward)
                    todo.append(inward)
        permitted = [seams[a][:-1]+[box[a]+d if start=='min' else box[a+2]-d] for d in sorted(seen,reverse=True)]
    return dict(a=a, b=b, bbox=box, outer=ring, walls=walls,
                seams_a=seams[a], seams_b=seams[b], original_a=original[a],
                original_b=original[b], g7_a=g7_seams[a], g7_b=g7_seams[b],
                permitted_a=permitted)


def _jig(case, derived):
    p, b = case['params'], derived['b']
    bounds = [(derived['bbox'][b], 'rc')]+[(s, 'seam') for s in sorted(derived['seams_b'])]+[(derived['bbox'][b+2], 'rc')]
    marks, common = [], True
    for (low, lk), (high, hk) in zip(bounds, bounds[1:]):
        forward = case['layout']['b_start']=='min' if lk==hk else lk=='seam'
        anchor, direction = (low, 1) if forward else (high, -1)
        distance = high-low
        n = max(1, (distance+p['M']-1)//p['M'])
        positions = [p['M']*k for k in range(1,n)]
        even = [(distance+n-1)//n*k for k in range(1,n)]
        if positions:
            last = anchor+direction*positions[-1]
            end, kind = (high,hk) if forward else (low,lk)
            band = [end-p['w']//2,end+(p['w']+1)//2] if kind=='seam' else ([end-p['w'],end] if forward else [end,end+p['w']])
            if min(last+(p['w']+1)//2,band[1]) > max(last-p['w']//2,band[0]):
                remainder = distance-p['M']*(n-1)
                positions[-1] = p['M']*(n-2)+(p['M']+remainder+1)//2
        common = common and positions==even
        marks.extend(anchor+direction*d for d in positions)
    return sorted(marks), common


def _main_spans(case, columns, derived, cross):
    a, b, w = derived['a'], derived['b'], case['params']['w']
    spans = _band_ranges(case['outer'], [o['rect'] for o in columns], a, cross)
    answer = []
    for low, high in spans:
        offsets, valid = [], True
        for at, inward in ((low,1),(high,-1)):
            fixed = [wall for wall in derived['walls'] if wall['normal']==b and wall['outer']
                     and wall['at']==at and wall['inward']==inward
                     and wall['span'][0]<=cross[0] and cross[1]<=wall['span'][1]]
            column = [o for o in columns if o['rect'][b+(2 if inward==1 else 0)]==at
                      and o['rect'][a]<=cross[0] and cross[1]<=o['rect'][a+2]]
            if fixed:
                offsets.append(w)
            elif column:
                offsets.append(0)
            else:
                valid=False
                break
        if valid and low+offsets[0] < high-offsets[1]:
            answer.append([low+offsets[0], high-offsets[1]])
    return answer


def _true_parallel(member, walls, a, w):
    rect=member['rect']
    if rect[a+2]-rect[a] != w:
        return False
    return any(wall['normal']==a and wall['rect'][a]==rect[a]
               and wall['rect'][a+2]==rect[a+2]
               and max(wall['span'][0],rect[1-a])<min(wall['span'][1],rect[3-a])
               for wall in walls)


def _doubling_source(member, members, case, derived):
    """A non-RC parallel filler needs a real shifted main bearing deficit."""
    p,a,b=case['params'],derived['a'],derived['b']
    r=member['rect']
    if (member['role'],member['priority'],member['axis'])!=('custom',3,'xy'[b]):
        return False
    for main in members:
        if main['kind']!='main' or main.get('seam') not in derived['seams_a']:
            continue
        q=main['rect']; seam=main['seam']
        if max(r[b],q[b])>=min(r[b+2],q[b+2]) or not (r[a+2]==q[a] or r[a]==q[a+2]):
            continue
        bands=[[seam-p['gap']//2-p['X'],seam-p['gap']//2],
               [seam+(p['gap']+1)//2,seam+(p['gap']+1)//2+p['X']]]
        if any(max(lo,r[a])<min(hi,r[a+2]) for band in bands
               for lo,hi in _difference(band,[[q[a],q[a+2]]])):
            return True
    return False


def _member_sources(case, result, derived, columns, policies):
    failures=[]
    def fail(code, **details): failures.append(dict(code=code, **details))
    p,a,b=case['params'],derived['a'],derived['b']
    members=result['members']
    marks,common=_jig(case,derived)
    if policies['mark_mode']=='legacy_common' and not common:
        fail('Z2_LEGACY_COMMON_POLICY_CONFLICT')
    valid_main=set()
    fixed_parts=[]
    outer_edges=_domain_outer_edges(case['outer'],columns)
    for m in members:
        rect=m['rect']
        if m['kind']=='main':
            expected=_main_spans(case,columns,derived,[rect[a],rect[a+2]])
            if [rect[b],rect[b+2]] not in expected:
                fail('Z2_MAIN_TRUE_RC_SPAN',member=m['id'],actual=[rect[b],rect[b+2]],expected=expected)
            else:
                valid_main.add(m['id'])
            seam=m.get('seam')
            if seam not in derived['seams_a']:
                fail('Z2_MAIN_SOURCE_SEAM',member=m['id'],seam=seam)
            elif m.get('shift') != rect[a]+p['w']//2-seam:
                fail('Z2_MAIN_SHIFT_REPORT',member=m['id'])
            if seam in derived['seams_a']:
                center=rect[a]+p['w']//2
                if (abs(center-seam)>2*p['w'] or
                        abs(center-seam)!=min(abs(center-s) for s in derived['seams_a'])):
                    fail('Z2_MAIN_POSITION_POLICY',member=m['id'],seam=seam,center=center)
        elif m['kind']=='rc_parallel':
            if 'mark_role' in m:
                fail('Z2_MEMBER_SOURCE_KIND',member=m['id'],kind=m['kind'])
            if m.get('doubling'):
                if not _doubling_source(m,members,case,derived):
                    fail('Z2_DOUBLING_WITHOUT_BEARING_DEFICIT',member=m['id'])
            elif not _true_parallel(m,derived['walls'],a,p['w']):
                fail('Z2_RC_PARALLEL_TRUE_SOURCE',member=m['id'])
        elif m['kind']=='secondary':
            tag=m.get('mark_role')
            if tag=='mark':
                if m.get('at') not in marks or rect[b]!=m.get('at',0)-p['w']//2:
                    fail('Z2_MARK_NOT_ON_INPUT_JIG',member=m['id'],at=m.get('at'),allowed=marks)
            elif tag=='seam':
                if m.get('at') not in derived['seams_b']:
                    fail('Z2_SECONDARY_SOURCE_SEAM',member=m['id'],at=m.get('at'))
                else:
                    seam=m['at']
                    bearing=[[seam-p['gap']//2-p['X'],seam-p['gap']//2],
                             [seam+(p['gap']+1)//2,seam+(p['gap']+1)//2+p['X']]]
                    intersects=any(max(lo,rect[b])<min(hi,rect[b+2]) for lo,hi in bearing)
                    end_forced=any(q['id']!=m['id'] and q['kind']=='boundary'
                        and q['rect'][a]<=rect[a] and rect[a+2]<=q['rect'][a+2]
                        and q['rect'][b]<=seam<=q['rect'][b+2]
                        and (q['rect'][b+2]==rect[b] or q['rect'][b]==rect[b+2])
                        for q in members)
                    if not intersects and not end_forced:
                        fail('Z2_SECONDARY_SOURCE_SEAM',member=m['id'],at=seam,
                             actual_band=[rect[b],rect[b+2]])
            elif tag=='fill':
                if m.get('at')!=rect[b]+p['w']//2:
                    fail('Z2_FILL_CENTER_REPORT',member=m['id'])
                contacts=[q for q in members if q['id']!=m['id']
                          and q['kind'] not in ('secondary','opening_header','opening_trimmer')
                          and q['rect'][a]<=rect[a] and rect[a+2]<=q['rect'][a+2]
                          and (q['rect'][b+2]==rect[b] or q['rect'][b]==rect[b+2])]
                if not contacts or not any(abs(mark-face)<p['w'] for mark in marks
                    for q in contacts for face in (q['rect'][b],q['rect'][b+2])):
                    fail('Z2_FILL_WITHOUT_BLOCKED_JIG_SOURCE',member=m['id'])
            else:
                fail('Z2_SECONDARY_UNKNOWN_SOURCE',member=m['id'],mark_role=tag)
        elif m['kind'] not in ('boundary','opening_header','opening_trimmer'):
            fail('Z2_MEMBER_SOURCE_KIND',member=m['id'],kind=m['kind'])
        if m['kind']=='boundary':
            fixed=False
            for wall in derived['walls']:
                if wall['normal']==b and wall['rect'][b]==rect[b] and wall['rect'][b+2]==rect[b+2]:
                    hit=_intersection(rect,wall['rect'])
                    if hit:
                        fixed=True
                        fixed_parts.append(hit)
            if not fixed or 'mark_role' in m or m['axis']!='xy'[a]:
                fail('Z2_MEMBER_SOURCE_KIND',member=m['id'],kind=m['kind'])
            elif ((m['role'],m['priority'])==('boundary',1)
                    and rect[b+2]-rect[b]==p['w']
                    and _on_outer_fixed_edge(m,case['outer'],outer_edges)):
                # G3 seam coverage includes the whole footprint of a genuinely
                # RC-fixed boundary, including its supported extension. This
                # does not change _main_spans: a main's own full-width end must
                # still reach a true fixed RC face, never that extension (I22).
                fixed_parts.append(rect)
    # Obligations come from input centers even after every main is retyped.
    for seam in derived['seams_a']:
        line=Fraction(2*seam+1,2)
        required=_line_ranges(case['outer'],[o['rect'] for o in columns],a,line)
        cuts=sorted({v for interval in required for v in interval}
                    | {v for m in members for v in (m['rect'][b],m['rect'][b+2])})
        missing=[]
        for low,high in zip(cuts,cuts[1:]):
            along=Fraction(low+high,2)
            if not any(lo<along<hi for lo,hi in required): continue
            point=[line,along] if a==0 else [along,line]
            if _point_in_union(fixed_parts,*point): continue
            eligible=[m for m in members if m['rect'][b]<along<m['rect'][b+2]
                      and (m['id'] in valid_main
                           or m.get('doubling') and _doubling_source(m,members,case,derived)
                           or m['kind']=='rc_parallel' and _true_parallel(m,derived['walls'],a,p['w']))]
            bands=_normalize([[m['rect'][a],m['rect'][a+2]] for m in eligible])
            if not any(lo<=line<=hi and any(m['id'] in valid_main and lo<=m['rect'][a]
                    and m['rect'][a+2]<=hi for m in eligible) for lo,hi in bands):
                # A true RC parallel band itself can occupy the seam's line.
                if not any(m['kind']=='rc_parallel' and not m.get('doubling')
                           and m['rect'][a]<=line<=m['rect'][a+2] for m in eligible):
                    missing.append([low,high])
        for lo,hi in _normalize(missing):
            box=[seam,lo,seam+1,hi] if a==0 else [lo,seam,hi,seam+1]
            if not _short_bridge_box(box,members,b,p['min_piece']):
                fail('Z2_REQUIRED_MAIN_FROM_INPUT',seam=seam,span=[lo,hi])
    return failures


def _r_butt_obligations(case, result, derived, columns, policies):
    """A suggested move must work for the whole seam, not one local segment."""
    p,a,b=case['params'],derived['a'],derived['b']
    members=result['members']; failures=[]
    half_low,half_high=p['w']//2,(p['w']+1)//2
    allow={-1:half_high-(p['gap']+1)//2-p['X'],
            1:half_low-p['gap']//2-p['X']}
    for seam in derived['seams_a']:
        rows=[m for m in members if m['kind']=='main' and m.get('seam')==seam]
        if not rows:
            continue
        shifts={m['rect'][a]-(seam-half_low) for m in rows}
        if len(shifts)!=1:
            failures.append(dict(code='Z2_MAIN_POSITION_POLICY',seam=seam,
                                 detail='Segments of one source seam use different translations.'))
            continue
        current=[seam-half_low,seam+half_high]
        spans=_main_spans(case,columns,derived,current)
        actual=sorted([m['rect'][b],m['rect'][b+2]] for m in rows)
        if spans!=actual:
            continue
        parallel=[m for m in members if m['kind']=='rc_parallel'
                  and _true_parallel(m,derived['walls'],a,p['w'])]
        near={}
        original_rects=[[current[0],low,current[1],high] if a==0
                        else [low,current[0],high,current[1]] for low,high in spans]
        if any(_intersection(r,m['rect']) for r in original_rects for m in parallel):
            # Necessary collision avoidance is distinct from optional R-butt.
            continue
        for other in parallel:
            rect=other['rect']
            if not any(max(low,rect[b])<min(high,rect[b+2]) for low,high in spans):
                continue
            if rect[a+2]<=current[0]:
                near[-1]=min(near.get(-1,current[0]-rect[a+2]),current[0]-rect[a+2])
            elif rect[a]>=current[1]:
                near[1]=min(near.get(1,rect[a]-current[1]),rect[a]-current[1])
        expected_shift=0
        candidates=[] if not policies['r_butt'] or 0 in near.values() else sorted(
            (d,s) for s,d in near.items() if 0<d<=allow[s])
        for distance,direction in candidates:
            shifted=[v+direction*distance for v in current]
            # Moving into a different RC span is never a permitted local fix.
            if _main_spans(case,columns,derived,shifted)!=spans:
                continue
            candidates=[[shifted[0],low,shifted[1],high] if a==0
                        else [low,shifted[0],high,shifted[1]] for low,high in spans]
            if any(_intersection(candidate,other['rect']) for candidate in candidates
                   for other in members if other not in rows
                   and other['axis']=='xy'[b]):
                continue
            expected_shift=direction*distance
            break
        actual_shift=next(iter(shifts))
        if actual_shift!=expected_shift:
            failures.append(dict(code='Z2_MAIN_POSITION_POLICY',seam=seam,
                                 expected_shift=expected_shift,actual_shift=actual_shift,
                                 r_butt=policies['r_butt']))
            if actual_shift==0 and expected_shift:
                failures.append(dict(code='Z2_RBUTT_REQUIRED',seam=seam,
                                     available_shift=expected_shift,spans=spans))
    return failures


def _role_policy(case, result, derived, columns):
    """Roles come from true RC/fill/trim contacts, never arbitrary priority."""
    members=result['members']; a,b=derived['a'],derived['b']; p=case['params']
    holes={o['id']:o for o in case['obstacles'] if o['type']=='hole'}
    cols=[o['rect'] for o in columns]
    custom3=set()
    fixed_outer=set()
    for member in members:
        rect=member['rect']
        if member['kind']=='boundary' and any(wall['normal']==b and wall['outer']
                and wall['rect'][b]==rect[b] and wall['rect'][b+2]==rect[b+2]
                and _intersection(rect,wall['rect']) for wall in derived['walls']):
            fixed_outer.add(member['id'])
        if member['kind']!='rc_parallel':
            continue
        if member.get('doubling') and _doubling_source(member,members,case,derived):
            custom3.add(member['id'])
            continue
        for wall in derived['walls']:
            if (wall['normal']!=a or not wall['outer'] or wall['rect'][a]!=rect[a]
                    or wall['rect'][a+2]!=rect[a+2]
                    or max(wall['span'][0],rect[b])>=min(wall['span'][1],rect[b+2])):
                continue
            for endpoint,direction in ((wall['span'][0],-1),(wall['span'][1],1)):
                point=[Fraction(wall['at']*2+wall['inward'],2),
                       Fraction(endpoint*2+direction,2)]
                if a==1: point.reverse()
                if _point_in_polygon(case['outer'],*point) and not _point_in_union(cols,*point):
                    custom3.add(member['id'])
        # A parallel column member can also end on a real boundary extension.
        for at,contacts,_ in _full_end_contacts(member,members,columns):
            for lo,hi,owner in contacts:
                q=owner['rect']
                if owner['kind']!='boundary' or lo>rect[a] or hi<rect[a+2]:
                    continue
                wall_fixed=any(wall['normal']==b and wall['outer']
                    and wall['rect'][b]==q[b] and wall['rect'][b+2]==q[b+2]
                    and wall['span'][0]<=rect[a] and rect[a+2]<=wall['span'][1]
                    for wall in derived['walls'])
                if not wall_fixed and owner['role']=='boundary':
                    custom3.add(member['id'])
    failures=[]
    for member in members:
        kind=member['kind']; expected=None
        if kind=='main': expected=('primary',2)
        elif kind=='rc_parallel': expected=('custom',3) if member['id'] in custom3 else ('primary',2)
        elif kind=='opening_header': expected=('secondary',3)
        elif kind=='opening_trimmer': expected=('custom',4)
        elif kind=='boundary' and member['id'] in fixed_outer: expected=('boundary',1)
        elif kind in ('secondary','boundary'):
            expected=('secondary',3)
            across=1-('xy'.index(member['axis']))
            rect=member['rect']
            full=[]
            for at,contacts,_ in _full_end_contacts(member,members,columns):
                full.extend(owner for lo,hi,owner in contacts if lo<=rect[across] and hi>=rect[across+2])
            if any(owner['id'] in custom3 for owner in full):
                expected=('custom',4)
            opening=holes.get(member.get('opening_trim'))
            if kind=='secondary' and opening and opening['subtype']!='light_recessed' and any(
                    owner['kind']=='opening_trimmer' and owner.get('source_opening')==opening['id']
                    for owner in full):
                expected=('custom',5)
        if expected is not None and (member['role'],member['priority'])!=expected:
            failures.append(dict(code='Z2_ROLE_POLICY',member=member['id'],
                                 expected=list(expected),actual=[member['role'],member['priority']]))
    return failures


def _r43(case, result, derived):
    """True two-panel segments, exact continuous depth; no all-edge exception."""
    p=case['params']; polygon=case['outer']; z=case['ceiling_z']
    cutouts=[o['rect'] for o in case['obstacles'] if o['type']=='hole'
             or max(z,o['bottom_z'])<min(z+p['t'],o['top_z'])]
    ranges={}
    for axis,seams in ((derived['a'],derived['seams_a']),(derived['b'],derived['seams_b'])):
        starts=derived['bbox'][axis]; ranges[axis]=[]
        for seam in sorted(seams):
            ranges[axis].append([starts,seam-p['gap']//2]); starts=seam+(p['gap']+1)//2
        ranges[axis].append([starts,derived['bbox'][axis+2]])
    panels=[]
    for x,y in product(ranges[0],ranges[1]):
        if x[0]>=x[1] or y[0]>=y[1]: continue
        nominal=[x[0],y[0],x[1],y[1]]
        material=_material(nominal,polygon,cutouts)
        if material: panels.append((nominal,material,_edges(material)))
    failures=[]
    for axis,seams in ((derived['a'],derived['seams_a']),(derived['b'],derived['seams_b'])):
        along=1-axis
        for seam in seams:
            left_at,right_at=seam-p['gap']//2,seam+(p['gap']+1)//2
            left=[(cells,e) for nominal,cells,edges in panels if nominal[axis+2]==left_at
                  for e in edges if (e['axis'],e['sign'],e['at'])==(axis,1,left_at)]
            right=[(cells,e) for nominal,cells,edges in panels if nominal[axis]==right_at
                   for e in edges if (e['axis'],e['sign'],e['at'])==(axis,-1,right_at)]
            for lc,le in left:
                for rc,re in right:
                    low,high=max(le['span'][0],re['span'][0]),min(le['span'][1],re['span'][1])
                    if low>=high: continue
                    cuts=sorted({low,high}|{v for r in lc+rc+[m['rect'] for m in result['members']]
                        for v in (r[along],r[along+2]) if low<v<high})
                    runs=[]
                    for begin,end in zip(cuts,cuts[1:]):
                        tangent=Fraction(begin+end,2)
                        dl,li=_bearing_at(le,lc,result['members'],tangent)
                        dr,ri=_bearing_at(re,rc,result['members'],tangent)
                        if runs and runs[-1]['depths']==[dl,dr] and runs[-1]['span'][1]==begin:
                            runs[-1]['span'][1]=end
                        else: runs.append(dict(span=[begin,end],depths=[dl,dr],support_ids=[li,ri]))
                    for row in runs:
                        if min(row['depths'])<p['X']:
                            failures.append(dict(code='Z2_R43_BEARING',scope='R43_geometry_single_declared_host',
                                axis=axis,seam=seam,required=str(p['X']),**row))
    return failures


def _json_safe(value):
    if isinstance(value,Fraction): return value.numerator if value.denominator==1 else str(value)
    if isinstance(value,dict): return {key:_json_safe(v) for key,v in value.items()}
    if isinstance(value,(list,tuple)): return [_json_safe(v) for v in value]
    return value


def _moved_expected(source, derived, name):
    axis=derived[name]
    original,g7,current=(derived[key+'_'+name] for key in ('original','g7','seams'))
    if current==original and g7==original:
        return None
    if not original or not g7 or not current:
        return None
    start=source['layout'][name+'_start']
    low,high=derived['bbox'][axis],derived['bbox'][axis+2]
    distance=lambda c: c-low if start=='min' else high-c
    if current==g7:
        return [distance(original[-1]),distance(current[-1])]
    return [distance(original[-1]) if g7!=original else g7[-1],current[-1]]


def _panel_keys(source, result, derived):
    p=source['params']; spans={}
    for axis,seams in ((derived['a'],derived['seams_a']),(derived['b'],derived['seams_b'])):
        low=derived['bbox'][axis]; spans[axis]=[]
        for seam in sorted(seams):
            spans[axis].append([low,seam-p['gap']//2]); low=seam+(p['gap']+1)//2
        spans[axis].append([low,derived['bbox'][axis+2]])
    expected={tuple([x[0],y[0],x[1],y[1]]):[ix,iy]
              for ix,x in enumerate(spans[0]) for iy,y in enumerate(spans[1])
              if x[0]<x[1] and y[0]<y[1]}
    failures=[]
    for panel in result['panels']:
        nominal=panel.get('nominal'); key=panel.get('key')
        if (not isinstance(nominal,list) or not _rect(nominal)
                or not isinstance(key,list) or len(key)!=2 or any(type(v) is not int for v in key)
                or key!=expected.get(tuple(nominal))):
            failures.append(dict(code='Z2_PANEL_KEY',key=key,nominal=nominal,
                                 expected=expected.get(tuple(nominal)) if _rect(nominal) else None))
    return failures


def check(case, result):
    """Return deterministic named violations; candidate claims never set duties."""
    try:
        case=validate(case)
        source=_legacy_case(case)
        members,panels=result['members'],result['panels']
        policies=case['policies']; limits=case['limits']
        if not isinstance(members,list) or not isinstance(panels,list):
            raise ValueError('members/panels must be arrays')
        if any(not isinstance(panel,dict) or not isinstance(panel.get('components'),list) for panel in panels):
            return [dict(code='Z2_CHECK_OUTPUT_SCHEMA',detail='Every panel is an object with a component array.')]
        integers=('id','priority','length','z0','z1','at','seam','shift','rc_line','source_member')
        for member in members:
            if (not isinstance(member,dict)
                    or any(key not in member for key in ('id','kind','axis','role','priority','rect','length','z0','z1'))
                    or any(key in member and type(member[key]) is not int for key in integers)
                    or not _rect(member.get('rect'))
                    or member.get('id',-1)<0):
                return [dict(code='Z2_MEMBER_SCHEMA',detail='Member ids, dimensions and geometry metadata are exact integers; bool/float are invalid.')]
        columns=_active_columns(source)
        derived=_input_seams(source,policies,columns)
    except (KeyError,TypeError,ValueError,ZeroDivisionError,IndexError) as exc:
        return [dict(code='Z2_CHECK_SCHEMA',detail=str(exc))]
    failures=[]
    def fail(code,**details): failures.append(dict(code=code,**details))
    for label,value,limit in (('MEMBERS',len(members),limits['members']),
        ('PANELS',sum(len(p.get('components',[])) for p in panels),limits['panels'])):
        if value>limit: fail('Z2_CAPACITY_'+label,count=value,limit=limit)
    for name in ('a','b'):
        got=result.get('seams_'+name)
        if not isinstance(got,list) or any(type(v) is not int for v in got):
            fail('Z2_SEAM_SCHEMA',axis=name)
            got=[]
        if len(got)>limits['seams_per_axis']:
            fail('Z2_CAPACITY_SEAMS',axis=name,count=len(got),limit=limits['seams_per_axis'])
        allowed=derived['permitted_a'] if name=='a' else [derived['seams_b']]
        if got not in allowed:
            fail('Z2_SEAM_ORIGIN',axis=name,allowed=allowed,got=got)
        elif name=='a':
            if got!=derived['seams_a']:
                fail('Z2_P182_PREFERENCE_UNVERIFIED',category='unsupported',
                     detail='Candidate belongs to the independently derived set; earlier candidate feasibility remains unproved.')
            derived['seams_a']=list(got)
        if policies['seam_retreat']=='none' and (got!=derived['original_'+name] or result.get('moved_'+name) is not None):
            fail('Z2_RETREAT_DISABLED',axis=name)
        expected_move=_moved_expected(source,derived,name)
        got_move=result.get('moved_'+name)
        if (got_move!=expected_move or got_move is not None and
                (not isinstance(got_move,(list,tuple)) or len(got_move)!=2
                 or any(type(v) is not int for v in got_move))):
            fail('Z2_MOVED_REPORT',axis=name,expected=expected_move,got=got_move)
    if policies['mark_mode']=='legacy_common' and (columns or len(derived['outer'])!=4 or source['obstacles']):
        fail('Z2_LEGACY_COMMON_SCOPE_UNSUPPORTED',category='unsupported')
    if policies['seam_retreat']=='none':
        enabled=_input_seams(source,dict(policies,seam_retreat='ft02'),columns)
        required=[name for name in ('a','b') if enabled['seams_'+name]!=derived['original_'+name]]
        if required:
            fail('Z2_RETREAT_POLICY_REQUIRED',axes=required,
                 detail='The explicit no-retreat scope refuses an input requiring FT02; an unchanged center alone is insufficient.')
    holes=[o for o in source['obstacles'] if o['type']=='hole']
    if holes and policies['opening_rule']=='reject':
        fail('Z2_OPENING_POLICY_DISABLED',obstacles=[o['id'] for o in holes],category='unsupported')
    if any(o.get('subtype')=='loaded_equipment' for o in holes):
        fail('Z2_EQUIPMENT_CAPABILITY_UNSUPPORTED',category='unsupported')
    # Copy only to feed source-derived centers to the inherited exact audit.
    # The candidate's original reports remain untouched and were checked above.
    view=dict(result,seams_a=derived['seams_a'],seams_b=derived['seams_b'],moved_a=None,moved_b=None)
    # Its old FT01 guard applies only when there is no valid source-derived move.
    for name in ('a','b'):
        if derived['seams_'+name]!=derived['original_'+name]: view['moved_'+name]='input-derived'
    try:
        failures.extend(_panel_keys(source,view,derived))
        for row in _geometry_check(source,view):
            if row['code']=='G_PANEL_EDGE_SUPPORT':
                obstacles=_edge_obstacle(row['edge'],[o for o in source['obstacles'] if o['type']=='hole'])
                row=dict(row,scope='G_opening_research' if obstacles else 'policy_A_all_edges')
            failures.append(row)
        if not any(row['code'] in ('G_MEMBER_SCHEMA','G_MEMBER_RECT_AXIS') for row in failures):
            failures.extend(_member_sources(source,view,derived,columns,policies))
            failures.extend(_r_butt_obligations(source,view,derived,columns,policies))
            failures.extend(_role_policy(source,view,derived,columns))
            failures.extend(_r43(source,view,derived))
    except (KeyError,TypeError,ValueError,ZeroDivisionError,IndexError,StopIteration,AttributeError) as exc:
        fail('Z2_CHECK_OUTPUT_SCHEMA',detail=str(exc))
    return _json_safe(failures)
