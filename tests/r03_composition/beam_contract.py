"""W7's explicit /2 research input; /1 semantics remain immutable.

Each evaluation concerns one explicitly selected horizontal finish. A beam is
an obstacle with measured endpoints, never a request to invent another finish.
Only this scalar contract is shared by constructor and independent checker.
"""
from copy import deepcopy

from .contract import validate as validate_v1

SCHEMA = "r03-composition/2"
BEAM_POLICY = "single-through-explicit-finish"


def validate(value):
    if not isinstance(value, dict) or value.get("schema") != SCHEMA:
        raise ValueError("W7_SCHEMA")
    if value.get("beam_policy") != BEAM_POLICY:
        raise ValueError("W7_EXPLICIT_BEAM_POLICY")
    old = deepcopy(value)
    del old["beam_policy"]
    old["schema"] = "r03-composition/1"
    validate_v1(old)
    return deepcopy(value)
