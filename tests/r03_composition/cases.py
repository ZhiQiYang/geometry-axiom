"""Finite research vectors, with declared factors; never product defaults."""
from copy import deepcopy
from itertools import product

PARAMETERS = dict(P=915, L=1830, gap=2, w=27, h=33, t=6, M=367, min_piece=27)
DIMENSIONS = ((3700, 3301), (3740, 3301))
SHAPES = ("rectangle", "L", "U")
CORNERS = ("min-min", "max-min", "min-max", "max-max")
ORIENTATIONS = ("u", "v")
OPENINGS = (("none", "none"),) + tuple(product(
    ("light_recessed", "large_opening", "loaded_equipment"),
    ("clear", "wall", "reflex")))


def base_case(width=3740, height=3301):
    """Numbers are the pinned G research fixture, explicitly copied as input."""
    return {"schema": "r03-composition/1",
            "room": {"outer": [[0, 0], [width, 0], [width, height], [0, height]]},
            "obstacles": [], "ceiling_z": 2500, "parameters": deepcopy(PARAMETERS),
            "threshold": {"num": 8, "den": 1},
            "layout": {"corner": "min-min", "lengthAlong": "v"},
            "policies": {"seam_retreat": "ft02", "r_butt": True,
                         "mark_mode": "fixed_jig", "opening_rule": "g_research"},
            "limits": {"members": 512, "panels": 4225, "seams_per_axis": 64}}


def hole(kind="light_recessed", rect=None, name="hole-1"):
    return {"id": name, "type": "hole", "subtype": kind,
            "rect": list(rect if rect is not None else [200, 500, 280, 580]),
            "classification_source": "explicit research fixture; not a rated installation"}


def column(rect=None, name="column-1"):
    return {"id": name, "type": "column", "rect": list(rect or [1200, 600, 1650, 1050]),
            "bottom_z": 0, "top_z": 3000}


def room(shape, width, height):
    if shape == "rectangle":
        return [[0, 0], [width, 0], [width, height], [0, height]]
    if shape == "L":
        return [[0, 0], [width, 0], [width, 2000], [2500, 2000], [2500, height], [0, height]]
    if shape == "U":
        return [[0, 0], [width, 0], [width, height], [1900, height],
                [1900, height-300], [1500, height-300], [1500, height], [0, height]]
    raise ValueError("unknown scan shape")


def factor_cases():
    """Complete Cartesian product: 3*10*2*2*2*4*2*2 = 3840 cases."""
    factors = product(SHAPES, OPENINGS, (False, True), ("none", "ft02"),
                      (False, True), CORNERS, ORIENTATIONS, DIMENSIONS)
    for index, (shape, opening, has_column, retreat, butt, corner, along, dims) in enumerate(factors):
        kind, position = opening
        c = base_case(*dims)
        c["room"]["outer"] = room(shape, *dims)
        c["layout"] = dict(corner=corner, lengthAlong=along)
        c["policies"].update(seam_retreat=retreat, r_butt=butt)
        if kind != "none":
            rectangles = ({"clear": [200, 500, 280, 580], "wall": [0, 500, 80, 580],
                           "reflex": [2440, 2200, 2500, 2260]} if kind == "light_recessed" else
                          {"clear": [200, 500, 500, 900], "wall": [1, 500, 301, 900],
                           "reflex": [2400, 1600, 2700, 2000]})
            c["obstacles"].append(hole(kind, rectangles[position]))
        if has_column:
            c["obstacles"].append(column())
        tags = dict(shape=shape, hole=kind, position=position, column=has_column,
                    seam_retreat=retreat, r_butt=butt, corner=corner,
                    lengthAlong=along, dimensions=list(dims))
        yield {"name": "matrix-%04d" % index, "factors": tags, "case": c}


def targeted_cases():
    """One-millimetre boundaries and capability distinctions beyond the matrix."""
    rows = []
    def put(name, case, **tags):
        rows.append({"name": name, "factors": {"target": name, **tags}, "case": case})
    for y in range(374, 381):
        c = base_case(); c["obstacles"] = [hole("large_opening", [200, y, 500, y+400])]
        put("opening-gap-y%d" % y, c, one_mm_family="secondary_spacing", coordinate=y)
    for width in range(3697, 3722):
        for retreat in ("none", "ft02"):
            c = base_case(width, 2000); c["policies"]["seam_retreat"] = retreat
            put("last-seam-%d-%s" % (width, retreat), c,
                one_mm_family="retreat_and_bearing", coordinate=width)
    for bottom in (2505, 2506, 2538, 2539, 2540):
        c = base_case(); c["obstacles"] = [dict(id="beam-1", type="beam",
            rect=[0, 1000, 3740, 1300], bottom_z=bottom, top_z=2800)]
        put("beam-layer-%d" % bottom, c, one_mm_family="layer_intersection", coordinate=bottom)
    for name, rect, z0, z1 in (
            ("column-cuts-main", [800,600,1200,1050], 0, 3000),
            ("column-wall-step", [0,0,500,13], 0, 3000),
            ("column-board-only", [930,500,1100,600], 2500, 2506),
            ("column-wood-only", [930,500,1100,600], 2506, 2539),
            ("column-outside", [5000,500,5100,600], 0, 3000)):
        c = base_case(); col = column(rect); col.update(bottom_z=z0, top_z=z1)
        c["obstacles"] = [col]; put(name, c)
    for threshold in (dict(num=40, den=4), dict(num=41, den=4)):
        c = base_case(3713, 2000); c["parameters"]["gap"] = 3; c["threshold"] = threshold
        put("rational-X-%d-%d" % (threshold["num"], threshold["den"]), c)
    for width, height, numerator in product(range(958,961), range(1871,1874), (40,41)):
        c = base_case(width,height); c["parameters"]["gap"] = 3
        c["threshold"] = {"num":numerator,"den":4}
        put("minimal-r43-%d-%d-%d" % (width,height,numerator), c,
            one_mm_family="short_bridge_is_not_R43", width=width,height=height,numerator=numerator)
    c = base_case(); c["obstacles"] = [hole()]; c["policies"]["opening_rule"] = "reject"
    put("pending-opening-rule", c)
    c = base_case(); c["policies"]["mark_mode"] = "legacy_common"
    put("legacy-common-refusal", c)
    c = base_case(18300, 18300); put("member-capacity-512", c)
    c = base_case(); c["limits"]["members"] = 52; put("member-budget-52", c)
    c = base_case(); c["obstacles"] = [hole("large_opening", [800,500,1100,900])]
    put("ordinary-opening-must-not-cut-main", c)
    # Historical main selftest witnesses: P182, whole-main contact and multiple
    # RC faces. The source is pinned main/oracle/selftest.py, not a product PR.
    complex_rooms = (
        ("S45COL", [[0,0],[4100,0],[4100,3655],[2600,3655],[2600,3700],[0,3700]],
         [1000,3440,1400,3640]),
        ("T9COL344", [[0,0],[4100,0],[4100,3656],[2600,3656],[2600,4000],[0,4000]],
         [1000,3708,1400,3900]),
        ("TRIPLE", [[0,0],[4100,0],[4100,3650],[2600,3650],[2600,3655],[1500,3655],[1500,3700],[0,3700]], None),
        ("C11-whole-main", [[0,0],[4100,0],[4100,3669],[2600,3669],[2600,3700],[0,3700]],
         [1000,3444,1400,3644]),
    )
    for (name, outer, rect), corner, along, retreat, butt in product(
            complex_rooms, ("min-min","max-max"), ORIENTATIONS, ("none","ft02"), (False,True)):
        c=base_case(); c["room"]["outer"]=deepcopy(outer)
        if rect: c["obstacles"]=[column(rect)]
        c["layout"]={"corner":corner,"lengthAlong":along}
        c["policies"].update(seam_retreat=retreat,r_butt=butt)
        put("%s-%s-%s-%s-%s" % (name,corner,along,retreat,int(butt)),c,
            legacy_policy_witness=name,corner=corner,lengthAlong=along,seam_retreat=retreat,r_butt=butt)
    return rows


def scan_cases(profile="full"):
    matrix = list(factor_cases())
    if profile == "full":
        return matrix + targeted_cases()
    if profile == "ci":
        selected = [r for r in matrix if r["factors"]["dimensions"] == [3740, 3301]
                    and r["factors"]["seam_retreat"] == "ft02"
                    and r["factors"]["r_butt"] and r["factors"]["position"] in ("none", "clear")
                    and r["factors"]["corner"] == "min-min"]
        return selected
    raise ValueError("unknown scan profile")
