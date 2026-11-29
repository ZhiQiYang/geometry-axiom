"""Independent integer-mm oracle for the first explicit beam-soffit slice."""
from __future__ import annotations

def classify(bounds, projected, normal, panel_thickness, timber_depth):
    if panel_thickness <= 0 or timber_depth <= 0 or normal[0] >= normal[1]:
        return "BEAM_LOW_SOURCE"
    if tuple(bounds) != tuple(projected):
        return "BEAM_LOW_PLAN"
    top = panel_thickness + timber_depth
    if normal[0] < top:
        return "BEAM_LOW_OVERLAP"
    if normal[0] > top:
        return "BEAM_LOW_CONTACT"
    return "OK"
