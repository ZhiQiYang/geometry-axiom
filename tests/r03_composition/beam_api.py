"""Explicit /2 dispatch; legacy /1 continues through its unchanged pipeline."""
from .beam_oracle import construct
from .beam_checker import check


def evaluate(case):
    try:
        result = construct(case)
    except ValueError as error:
        return dict(schema="r03-composition-result/2", status="rejected", scope="research_only",
                    product_authorized=False, diagnostics=[{"code": str(error)}],
                    independent_failures=[], independent_check_status="not_constructed", members=[])
    result["construction_status"] = result["status"]
    if result["status"] != "candidate":
        result.update(independent_failures=[], independent_check_status="not_constructed")
        return result
    failures = check(case, result)
    result.update(independent_failures=failures, independent_check_status="checked",
                  status="rejected" if failures else "geometry_ok")
    return result
