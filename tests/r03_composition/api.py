"""One checked research pipeline. Candidate output alone is never acceptance."""
from .contract import validate
from .generator import construct
from .checker import check


def evaluate(case):
    if isinstance(case, dict) and case.get("schema") == "r03-composition/2":
        from .beam_api import evaluate as evaluate_beam
        return evaluate_beam(case)
    try:
        data = validate(case)
        result = construct(data)
    except ValueError as exc:
        return {"schema": "r03-composition-result/1", "status": "rejected",
                "scope": "research_only", "diagnostics": [{"code": str(exc)}],
                "independent_failures": [], "members": [], "panels": []}
    constructed = isinstance(result.get("raw_reference"), dict)
    failures = check(data, result) if constructed else []
    result["independent_check_status"] = "checked" if constructed else "not_constructed"
    result["construction_status"] = result.get("status")
    result["independent_failures"] = failures
    result["scope"] = "research_only"
    result["status"] = ("geometry_ok" if constructed and result.get("status") == "candidate"
                        and not result.get("diagnostics") and not failures else "rejected")
    result["product_authorized"] = False
    result["native_world_validation"] = "not_run"
    result["structural_validation"] = "outside_scope"
    return result
