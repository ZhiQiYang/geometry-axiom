"""核對使用兩個可見匯出鈕下載的兩份 CSV，以六支原材、十五支成品逐筆互驗。"""
import csv
import hashlib
import json
import os
from pathlib import Path

root = Path(os.environ["OUT"])


def rows(name):
    with (root / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


timber = rows("timber.csv")
plan = rows("purchase.csv")
parts = [row for row in plan if row["row_kind"] == "piece"]
ends = [row for row in plan if row["row_kind"] == "end"]
wanted = {row["timber_id"]: row for row in timber}
assert len(wanted) == len(timber) == len(parts) == 15
assert {part["timber_id"] for part in parts} == set(wanted)
for part in parts:
    item = wanted[part["timber_id"]]
    assert part["surface_id"] == item["surface_id"]
    assert part["cut_length_mm"] == part["finished_length_mm"] == item["finished_length_mm"]
    assert part["section_mm"] == item["A_mm"] + "x" + item["B_mm"]

def stock(row):
    return row["stock_type_key"], row["stock_label"]

assert len(ends) == len({stock(end) for end in ends}) == 6
assert {stock(part) for part in parts} == {stock(end) for end in ends}
for end in ends:
    cursor = int(end["head_trim_mm"])
    own = sorted((part for part in parts if stock(part) == stock(end)),key=lambda p:int(p["seq"]))
    for index, part in enumerate(own):
        cursor += int(part["kerf_mm"]) if index else 0
        assert cursor == int(part["start_mm"])
        cursor += int(part["cut_length_mm"])
        assert cursor == int(part["end_mm"])
    assert cursor + int(end["tail_consumed_mm"]) + int(end["leftover_mm"]) == int(end["stock_length_mm"]) == 3000
print(json.dumps({"timbers":len(timber),"purchased":len(ends),"all_lengths_and_stock_balances":True,
                  "sha256":{name:hashlib.sha256((root/name).read_bytes()).hexdigest()
                            for name in ["timber.csv","purchase.csv"]}}, indent=2))
