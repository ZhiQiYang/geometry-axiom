"""Explicit W7 measured fixtures. These numbers are not product defaults."""
from copy import deepcopy


def base_case():
    return dict(schema="r03-composition/2", beam_policy="single-through-explicit-finish",
                room={"outer": [[0, 0], [3740, 0], [3740, 3301], [0, 3301]]},
                obstacles=[], ceiling_z=2500,
                parameters=dict(P=915, L=1830, gap=2, w=27, h=33, t=6, M=367, min_piece=27),
                threshold={"num": 8, "den": 1}, layout={"corner": "min-min", "lengthAlong": "v"},
                policies=dict(seam_retreat="none", r_butt=False, mark_mode="fixed_jig", opening_rule="reject"),
                limits=dict(members=512, panels=4225, seams_per_axis=64))


def beam_case(bottom=2400, top=2700, lower=1600, width=100, transpose=False):
    c = base_case()
    c["obstacles"] = [dict(id="b20", type="beam", rect=[0, lower, 3740, lower+width], bottom_z=bottom, top_z=top)]
    if transpose:
        c["room"]["outer"] = [[y, x] for x, y in c["room"]["outer"]]
        c["obstacles"][0]["rect"] = [lower, 0, lower+width, 3740]
        c["layout"]["lengthAlong"] = "u"
    return c


def named_cases():
    rows = [dict(id="no-beam", input=base_case()),
            dict(id="split-x", input=beam_case()),
            dict(id="split-y", input=beam_case(transpose=True)),
            dict(id="above-touch", input=beam_case(bottom=2539, top=2800)),
            dict(id="below-touch", input=beam_case(bottom=2300, top=2500)),
            dict(id="wood-only-1mm", input=beam_case(bottom=2538, top=2800)),
            dict(id="board-only", input=beam_case(bottom=2499, top=2506)),
            dict(id="mark-edge-exact", input=beam_case(lower=1464)),
            dict(id="mark-edge-plus-1", input=beam_case(lower=1465)),
            dict(id="seam-edge-exact", input=beam_case(lower=1831)),
            dict(id="seam-edge-plus-1", input=beam_case(lower=1832))]
    nonthrough = beam_case(); nonthrough["obstacles"][0]["rect"][0] = 1
    rows.append(dict(id="not-through", input=nonthrough))
    two = beam_case(); second = deepcopy(two["obstacles"][0]); second.update(id="b21", rect=[0, 800, 3740, 900]); two["obstacles"].append(second)
    rows.append(dict(id="two-beams", input=two))
    cross = beam_case(); cross["obstacles"].append(dict(id="b21", type="beam", rect=[1600, 0, 1700, 3301], bottom_z=2400, top_z=2700))
    rows.append(dict(id="cross-beams", input=cross))
    column = beam_case(); column["obstacles"].append(dict(id="c21", type="column", rect=[100, 100, 200, 200], bottom_z=0, top_z=3000))
    rows.append(dict(id="beam-column", input=column))
    hole = beam_case(); hole["obstacles"].append(dict(id="h0", type="hole", subtype="large_opening", rect=[100, 100, 200, 200], classification_source="explicit test opening"))
    rows.append(dict(id="beam-hole", input=hole))
    low = beam_case(); low["ceiling_z"] = 2361
    rows.append(dict(id="explicit-low-finish", input=low))
    return rows


def scan_cases():
    rows = named_cases()
    for transpose in (False, True):
        for bottom in range(2499, 2542):
            rows.append(dict(id=f"height-{int(transpose)}-{bottom}", input=beam_case(bottom=bottom, top=2800, transpose=transpose)))
        for width in range(95, 106):
            rows.append(dict(id=f"odd-width-{int(transpose)}-{width}", input=beam_case(lower=1650-width//2, width=width, transpose=transpose)))
        for reference in (1464, 1831):
            for delta in range(-2, 3):
                rows.append(dict(id=f"edge-{int(transpose)}-{reference}-{delta:+d}", input=beam_case(lower=reference+delta, transpose=transpose)))
    return rows
