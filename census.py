"""Report all original-judge decisions for the immutable #560 receipt collision.

Run from a clean Linux product checkout:
    python3 -B /path/to/census.py /outside/product/census.json
The JSON is diagnostic. It does not select receipts or authorize materialization.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys


MAIN = "16f64b652bf9100c8db1d563dbba5b1c7f42a459"
ORIGINAL = {
    ".github/scripts/evidence_records.py": "77d150ce0f1f1a80ae3cb1f5469e1f9db041f583",
    "tests/mutate.py": "6125ffafbdf34049da9ac24c8d4496293133d160",
}
# These are identities of actual original supervisor outputs, not freshness rules.
ORIGINS = {
    "552": {
        "origin_summary_sha256":"73f987be54b49e2904485a8ac736c93a461c21db9b42e0df41c2fb40ac0f9bd3",
        "origin_ledger_sha256":"eccf1e4bc9140f1334b8d07f18f04072bbae0f881c38a021a80b88580490ed3b",
        "execution_head":"2cbbb3d2221369173896e8ccfe7527e18f7225a7",
        "run_id":"46934480808", "run_attempt":"1",
    },
    "A": {
        "origin_summary_sha256":"5ee822805e37c2a267d0afc06593c040ebb1e08eb4b928b6ecc44d2081a47ba3",
        "origin_ledger_sha256":"6d24572c4fb476b4535fc57a068ec786d9085fe09ac81d86d7527ffe4e88e4ac",
        "execution_head":"5c55551972d8c40314c3f0d4f5168f21b3f0f4a0",
        "run_id":"46929750930", "run_attempt":"1",
    },
}


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", str(root), *args])


def state(root):
    return {
        "head":git(root,"rev-parse","HEAD").decode().strip(),
        "tree":git(root,"rev-parse","HEAD^{tree}").decode().strip(),
        "dirty":git(root,"status","--porcelain=v1","--untracked-files=all").decode(),
    }


def blob_id(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def source_label(trace):
    for label,identity in ORIGINS.items():
        if all(str(trace.get(key))==value for key,value in identity.items()):
            return label
    return "frozen-seed" if trace.get("kind")=="frozen-seed" else "other"


def enumerate_candidates(reader, root):
    judge = reader._judge(root)
    store = reader._store(root, None)
    choices, versions = reader._inventory(root, store, judge)
    # _select(...,evaluate=True) uses _inventory iteration order. Its sorted
    # directory walks already fix candidate order. Each depth is a full batch,
    # including legacy/seed choices at depth zero.
    needs = choices
    batches = []
    depth = max((len(items) for items in needs.values()),default=0)
    for index in range(depth):
        batch = {rid:items[index]["record"] for rid,items in needs.items() if index<len(items)}
        outcome = judge.evaluate(batch)
        for rid in batch:
            needs[rid][index]["effective"] = outcome["table"].get(rid)
        batches.append({"index":index,"ordered_ids":list(batch),
                        "counts":outcome["counts"],"strict_exit":outcome["exit_code"]})
    ids = sorted(choices)
    classes = {key:[] for key in ("ambiguous","no_fresh","retired","other")}
    rows = {}
    anomalies = []
    if set(ids)!=set(judge.ids):
        anomalies.append("Current definition IDs differ from the store inventory")
    for rid in ids:
        items = choices[rid]
        version = versions.get(rid)
        # Same applicability, bad-candidate, and full-record equality rules as _select.
        fresh = [x for x in items if x["effective"] is not None and x["effective"].get("verdict") in reader.GOOD]
        bad = [x for x in items if x["effective"] is not None and x["effective"].get("verdict") not in reader.GOOD|{"stale"}]
        distinct = bool(fresh and any(x["record"]!=fresh[0]["record"] for x in fresh))
        observed = []
        for index,x in enumerate(items):
            v=x["effective"]
            observed.append({
                **x["trace"],"batch":index,"source":source_label(x["trace"]),
                "record_sha256":x["record"]["record_sha256"],
                "verdict":"unrun" if v is None else v.get("verdict","invalid"),
                "reason":None if v is None else v.get("stale_why") or v.get("why"),
            })
        if version==2 and distinct:
            kind="ambiguous"
            p=[x for x in observed if x["verdict"] in reader.GOOD]
            if (len(p)!=2 or {x["source"] for x in p}!={"552","A"}
                    or len({x["input_key"] for x in p})!=1
                    or len({x["record_sha256"] for x in p})!=2
                    or len({x["object_sha256"] for x in p})!=2):
                anomalies.append(f"{rid}: fresh candidates differ from the stated pair")
        elif version==2 and not fresh:
            kind="no_fresh"
            if any(x["verdict"]!="stale" for x in observed):
                anomalies.append(f"{rid}: at least one no-fresh candidate did not have verdict stale")
        elif version!=2 and len(items)==1 and observed[0]["verdict"]=="retired":
            kind="retired"
        else:
            kind="other"
        if version==2 and bad:
            anomalies.append(f"{rid}: applicable bad candidate")
        classes[kind].append(rid)
        rows[rid]={"version":version,"classification":kind,"fresh_count":len(fresh),
                   "distinct_fresh_original_records":distinct,"candidates":observed}
    counts={k:len(v) for k,v in classes.items()}
    # Only verify the requested observation AFTER recording every actual verdict.
    if counts!={"ambiguous":71,"no_fresh":78,"retired":3,"other":0}:
        anomalies.append("Observed counts differ from the proposed 71/78/3 partition")
    if classes["retired"]!=["M35","M51","M55"]:
        anomalies.append("Retired ID identities differ")
    return {
        "judge_ids":list(judge.ids),"judge_tool_sha256":judge.tool_sha256,
        "versions":dict(Counter(str(versions.get(rid,"frozen-seed")) for rid in ids)),
        "counts":counts,"groups":classes,"batches":batches,"rows":rows,"anomalies":anomalies,
    }


def main(output):
    sys.dont_write_bytecode=True
    root=Path.cwd().resolve()
    if root!=Path(git(root,"rev-parse","--show-toplevel").decode().strip()).resolve():
        raise ValueError("Run from the product Git checkout root")
    output=Path(output).resolve()
    if output.is_relative_to(root):
        raise ValueError("The diagnostic output must be outside the product tree")
    before=state(root)
    if before["dirty"]:
        raise ValueError("The diagnostic requires a clean source checkout")
    for relative,expected in ORIGINAL.items():
        actual=blob_id((root/relative).read_bytes())
        if actual!=expected or git(root,"rev-parse","HEAD:"+relative).decode().strip()!=expected:
            raise ValueError(f"Original evaluator bytes changed: {relative}: {actual}")
    spec=importlib.util.spec_from_file_location("pinned_evidence_records",root/".github/scripts/evidence_records.py")
    reader=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    report=enumerate_candidates(reader,root)
    after=state(root)
    if after!=before:
        report["anomalies"].append("The Git checkout changed during census")
    report.update(schema="geometry-mutation-ambiguity-census/1",checkout_before=before,
                  checkout_after=after,original_main=MAIN,original_git_blobs=ORIGINAL,
                  source_identities=ORIGINS,binary_bytes_reverified=False,
                  selection_performed=False,measured_acceptance=False)
    output.parent.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    output.write_bytes(raw)
    print(json.dumps({"counts":report["counts"],"anomalies":report["anomalies"],
                      "sha256":hashlib.sha256(raw).hexdigest(),"output":str(output)}))
    return int(bool(report["anomalies"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    raise SystemExit(main(parser.parse_args().output))

