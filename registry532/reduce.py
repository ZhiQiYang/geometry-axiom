"""Publish Git timings and command names only, keeping Git credentials out of receipts."""
import collections
import datetime
import json
import os
import pathlib
p = pathlib.Path(os.environ["R532_OUT"])
events = [json.loads(x) for x in (p/"trace").read_text().splitlines()]
summary = {}
for x in events:
    if x["event"] not in {"cmd_name", "exit", "start"}:
        continue
    sid=x["sid"]
    row=summary.setdefault(sid,{})
    stamp=datetime.datetime.fromisoformat(x["time"].replace("Z","+00:00")).timestamp()
    if x["event"] == "start":
        row["start"]=stamp
        args=x.get("argv",[])
        row["path_count"]=sum(arg.startswith("tests/") or arg.startswith("geometry-") for arg in args)
    elif x["event"] == "cmd_name":
        row["command"]=x["name"]
    else:
        row.update(stop=stamp,elapsed=x.get("t_abs"),code=x.get("code"))
by=collections.defaultdict(list)
for v in summary.values():
    by[v.get("command","unknown")].append(v.get("elapsed") or 0)
print(json.dumps({k:[len(a), round(sum(a),3),round(max(a),3)] for k,a in sorted(by.items())}))
with (p/"git-timings.json").open("w") as f:
    json.dump(sorted(summary.values(),key=lambda v:v.get("start",0)), f)
timeline=p/"test-timings.jsonl"
if timeline.exists():
    stack={}
    for line in timeline.read_text().splitlines():
        v=json.loads(line); n=v["name"]
        if v["phase"]=="start": stack[n]=v["at"]
        elif n in stack:
            elapsed=round(v["at"]-stack.pop(n),3)
            if n.startswith("test_") or elapsed>=1: print(n,elapsed)
    print("Unfinished",stack)
