"""R09b S2: replayable persistent carrier records; no live host authority.

The constructor returns data, owns no World or confirmation token, and never
moves a history cursor. Opening evidence does not execute old authorization.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib
from pathlib import Path
import re
import model_carrier_edit as edit
import model_update
import source_reassociation as reassociation
from modeling import ModelError, canonical_bytes

SCHEMA = "geometry-saved-space-model/1"
IDENTITY_SCHEMA = "model-source-identity/2"
DECISION_SCHEMA = "manual-carrier-decision/1"
CAPABILITIES = ("model-carrier-edit/1", "source-reassociation/1")
MAX_HISTORY = 64
MAX_RECORD_BYTES = 8 * 1024 * 1024
MAX_SCENE_BYTES = 1024 * 1024
MAX_CARRIERS = 16
MAX_HIGH_WATER = 9007199254740991
MODULE_PATH = Path(__file__).resolve()
LOADED_SHA = hashlib.sha256(MODULE_PATH.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
KEY = re.compile(r"c:([1-9][0-9]*)\Z")
HASH = re.compile(r"[a-f0-9]{64}\Z")
MODEL_KEYS = ("id", "name", "created_at", "source", "input", "result")
FORMAL_KEYS = (*MODEL_KEYS, "schema", "sourceIdentity", "carrierIdHighWater")
ENTRY_KEYS = ("schema", "before", "beforeSha256", "recordProjectId", "projectId",
              "sourceScene", "carrierIds", "selection", "comparison", "after")


def _fail(code, message, *, status="INVALID"):
    raise ModelError(status, "CARRIER_STORE_" + code, "I77", message)


def _keys(value, required, optional=()):
    if type(value) is not dict or set(required) - set(value) or set(value) - set(required) - set(optional):
        _fail("SHAPE", "保存欄位須完整明示；未知欄位不得忽略。")


def _bound(value):
    encoded = canonical_bytes(value)
    if len(encoded) > MAX_RECORD_BYTES:
        _fail("CAPACITY", "完整模型與足跡超過 8 MiB；不能裁掉沿革。", status="UNSUPPORTED")
    return encoded


def _scope(value):
    reassociation._text(value, "projectId")


def _key(value, high):
    match = KEY.fullmatch(value) if type(value) is str else None
    return match is not None and int(match[1]) <= high


def allocate_carriers(current_ids, selected_ids, high_water, *, legacy=False):
    """Allocate only in returned data; failures never consume a number."""
    if (type(legacy) is not bool or type(high_water) is not int or not 0 <= high_water <= MAX_HIGH_WATER or
            type(current_ids) is not list or type(selected_ids) is not list or
            not 1 <= len(current_ids) <= MAX_CARRIERS or not 1 <= len(selected_ids) <= MAX_CARRIERS or
            any(type(item) is not str for item in [*current_ids, *selected_ids]) or
            len(set(current_ids)) != len(current_ids) or len(set(selected_ids)) != len(selected_ids)):
        _fail("ALLOCATION", "配號需要有界、唯一且完整的舊鍵與明選標籤。")
    if legacy:
        if high_water != 0 or current_ids != ["legacy:" + str(i) for i in range(len(current_ids))]:
            _fail("ALLOCATION", "舊模型暫態標籤必須逐列對應，且尚未配正式號碼。")
    elif not all(_key(label, high_water) for label in current_ids):
        _fail("ALLOCATION", "現行正式鍵不得高於高水位或以非正式標籤替代。")
    result, next_id = [], high_water
    for label in selected_ids:
        if label not in current_ids:
            if not label.startswith("new:") or len(label) <= 4 or "\0" in label or len(label.encode("utf-8")) > 128:
                _fail("ALLOCATION", "新增列須明示 new: 標籤；不得重用已刪正式鍵。")
        if label in current_ids and not legacy:
            result.append(label)
        else:
            next_id += 1
            if next_id > MAX_HIGH_WATER:
                _fail("HIGH_WATER", "載體配號已耗盡安全整數容量。", status="UNSUPPORTED")
            result.append("c:" + str(next_id))
    return {"carrierIds": result, "carrierIdHighWater": next_id}


def geometry_record(record):
    """Project metadata never enters the geometry producer's input."""
    if record.get("schema") != SCHEMA:
        return deepcopy(record)
    result = {name: deepcopy(record[name]) for name in MODEL_KEYS}
    result["input"]["uses"] = [{name: row[name] for name in ("placement_id", "orientation", "purpose")}
                                 for row in record["input"]["uses"]]
    roots = record["sourceIdentity"]["roots"]
    if all(root["pin"]["incarnation"] is not None for root in roots):
        result["sourceIdentity"] = {"schema": "model-source-identity/1", "roots": [
            {"role": "use", "kind": "placement", "id": root["pin"]["id"], "incarnation": root["pin"]["incarnation"]}
            for root in roots]}
    return result


def _bare(record):
    return {key: deepcopy(value) for key, value in record.items() if key != "carrierHistory"}


def _without_name(record):
    return {key: value for key, value in record.items() if key != "name"}


def _bare_shape(record, *, formal):
    if not formal:
        _keys(record, MODEL_KEYS, ("sourceIdentity",))
        model_update._record(record)
        return
    _keys(record, FORMAL_KEYS)
    if record["schema"] != SCHEMA:
        _fail("VERSION", "正式載體模型版本未知。")
    high = record["carrierIdHighWater"]
    if type(high) is not int or not 1 <= high <= MAX_HIGH_WATER:
        _fail("HIGH_WATER", "正式載體高水位不是安全整數。")
    inputs = record["input"]
    _keys(inputs, ("mode", "base_scene", "uses", "obstacles"))
    if inputs["mode"] != "faces" or inputs["obstacles"] != [] or type(inputs["uses"]) is not list or not 1 <= len(inputs["uses"]) <= MAX_CARRIERS:
        _fail("SCOPE", "S2 僅保存 1 至 16 列、無障礙物的普通 faces 模型。", status="UNSUPPORTED")
    labels, targets = [], []
    for row in inputs["uses"]:
        edit._use(row, selected=True)
        if not _key(row["carrierId"], high):
            _fail("ALLOCATION", "正式使用清單含非正式鍵或超過高水位。")
        labels.append(row["carrierId"])
        targets.append(row["placement_id"])
    if len(set(labels)) != len(labels) or len(set(targets)) != len(targets):
        _fail("INJECTION", "正式使用清單須有唯一列鍵與唯一目標。")
    identity = record["sourceIdentity"]
    _keys(identity, ("schema", "projectId", "roots"))
    if identity["schema"] != IDENTITY_SCHEMA:
        _fail("VERSION", "來源引用版本未知。")
    _scope(identity["projectId"])
    if type(identity["roots"]) is not list or len(identity["roots"]) != len(labels):
        _fail("ROOTS", "來源根必須與唯一正式使用清單逐列對應。")
    for use, root in zip(inputs["uses"], identity["roots"]):
        _keys(root, ("carrierId", "pin", "unknownReason"))
        pin = root["pin"]
        _keys(pin, ("projectId", "kind", "id", "incarnation"))
        if (root["carrierId"] != use["carrierId"] or pin["projectId"] != identity["projectId"] or
                pin["kind"] != "placement" or type(pin["id"]) is not int or pin["id"] != use["placement_id"] or
                (pin["incarnation"] is None and root["unknownReason"] != "ledger-inactive") or
                (pin["incarnation"] is not None and (not reassociation._valid_mark(pin["incarnation"]) or root["unknownReason"] is not None))):
            _fail("ROOTS", "來源引用與載體、專案或未知原因不一致。")
    known = sum(root["pin"]["incarnation"] is not None for root in identity["roots"])
    if known not in (0, len(labels)):
        _fail("ROOTS", "同一完整普通來源不能混用已啟用與未啟用的身分帳。")
    model_update._record(geometry_record(record))


def validate_shape(record, *, project_id=None):
    """Structural admission only. Formal readers must also call verify_record."""
    _bound(record)
    _keys(record, (*FORMAL_KEYS, "carrierHistory"))
    _bare_shape(_bare(record), formal=True)
    owner = record["sourceIdentity"]["projectId"]
    if project_id is not None and owner != project_id:
        _fail("PROJECT", "不能把外案正式載體紀錄當成本案延續。")
    history = record["carrierHistory"]
    if type(history) is not list or not 1 <= len(history) <= MAX_HISTORY:
        _fail("HISTORY_CAPACITY", "正式模型須保存完整 1 至 64 步足跡。", status="UNSUPPORTED")
    previous = None
    for index, entry in enumerate(history):
        _keys(entry, ENTRY_KEYS)
        if entry["schema"] != DECISION_SCHEMA or entry["projectId"] != owner:
            _fail("HISTORY_KIND", "沿革關係版本或專案不一致。")
        before, after = entry["before"], entry["after"]
        _bare_shape(before, formal=index > 0)
        _bare_shape(after, formal=True)
        if after["sourceIdentity"]["projectId"] != owner or (index and before["sourceIdentity"]["projectId"] != owner):
            _fail("PROJECT", "沿革前後像不能跨案或失去正式所屬。")
        if entry["recordProjectId"] != owner and not (index == 0 and entry["recordProjectId"] is None):
            _fail("PROJECT", "只有首步舊模型可缺少已知專案；正式前像不得降回未知。")
        if previous is not None and canonical_bytes(_without_name(previous)) != canonical_bytes(_without_name(before)):
            _fail("CHAIN", "沿革前後像中斷；僅顯示名稱可另行修改。")
        source = entry["sourceScene"]
        if type(source) is not str or "\0" in source or len(source.encode("utf-8")) > MAX_SCENE_BYTES:
            _fail("SCENE_CAPACITY", "足跡須保留完整有界來源場景。", status="UNSUPPORTED")
        labels = [row["carrierId"] for row in before["input"]["uses"]] if index else ["legacy:" + str(i) for i in range(len(before["input"]["uses"]))]
        if entry["carrierIds"] != labels:
            _fail("LABELS", "沿革必須明示全部舊列標籤。")
        edit.plan_selection(labels, geometry_record(before)["input"]["uses"], entry["selection"])
        if (type(entry["comparison"]) is not list or len(entry["comparison"]) != len(labels) or
                any(type(row) is not dict or row.get("carrierId") != label for label, row in zip(labels, entry["comparison"]))):
            _fail("COMPARISON", "舊比較必須保留被刪列，且不可重排或補造。")
        full_before = deepcopy(before)
        if index:
            full_before["carrierHistory"] = deepcopy(history[:index])
        if (type(entry["beforeSha256"]) is not str or not HASH.fullmatch(entry["beforeSha256"]) or
                hashlib.sha256(canonical_bytes(full_before)).hexdigest() != entry["beforeSha256"]):
            _fail("BEFORE_HASH", "完整前像含先前足跡的 SHA-256 不相符。")
        previous = after
    if canonical_bytes(_without_name(previous)) != canonical_bytes(_without_name(_bare(record))):
        _fail("CURRENT", "現行模型必須等於最後完整後像；僅名稱可不同。")
    return True


def _build(record, source_scene, selection, *, project_id, record_project_id, native):
    formal = record.get("schema") == SCHEMA
    if formal and record_project_id != record["sourceIdentity"]["projectId"]:
        _fail("PROJECT", "正式紀錄必須明示既有所屬專案。")
    old = geometry_record(record)
    labels = [row["carrierId"] for row in record["input"]["uses"]] if formal else ["legacy:" + str(i) for i in range(len(old["input"]["uses"]))]
    edit.plan_selection(labels, old["input"]["uses"], selection)
    allocated = allocate_carriers(labels, [row["carrierId"] for row in selection], record["carrierIdHighWater"] if formal else 0, legacy=not formal)
    draft = edit.prepare_candidate(canonical_bytes(old), source_scene, selection, project_id=project_id,
        record_project_id=record_project_id, carrier_ids=labels, **native)
    old_geometry = {key: value for key, value in old.items() if key != "sourceIdentity"}
    same_geometry = canonical_bytes(old_geometry) == canonical_bytes(draft["geometryRecord"])
    if formal:
        same_refs = canonical_bytes(record["sourceIdentity"]["roots"]) == canonical_bytes(draft["currentReferences"])
    elif record_project_id == project_id:
        roots = {root["id"]: root for root in old.get("sourceIdentity", {}).get("roots", [])}
        same_refs = all(root["pin"]["incarnation"] == roots.get(root["pin"]["id"], {}).get("incarnation") for root in draft["currentReferences"])
    else:
        # Unknown provenance alone is not a migration. An explicit selection
        # may establish witnessed new references without rewriting old facts.
        same_refs = all(root["pin"]["incarnation"] is None for root in draft["currentReferences"])
    if same_geometry and not draft["impact"]["carrierListChanged"] and same_refs:
        return deepcopy(record)
    history = record.get("carrierHistory", [])
    if len(history) >= MAX_HISTORY:
        _fail("HISTORY_CAPACITY", "足跡已滿；不能刪去舊見證以接受新變更。", status="UNSUPPORTED")
    after = deepcopy(draft["geometryRecord"])
    after.update(schema=SCHEMA, carrierIdHighWater=allocated["carrierIdHighWater"])
    for row, carrier_id in zip(after["input"]["uses"], allocated["carrierIds"]):
        row["carrierId"] = carrier_id
    references = deepcopy(draft["currentReferences"])
    for root, carrier_id in zip(references, allocated["carrierIds"]):
        root["carrierId"] = carrier_id
    after["sourceIdentity"] = {"schema": IDENTITY_SCHEMA, "projectId": project_id, "roots": references}
    entry = {"schema": DECISION_SCHEMA, "before": _bare(record),
             "beforeSha256": hashlib.sha256(canonical_bytes(record)).hexdigest(),
             "recordProjectId": record_project_id, "projectId": project_id,
             "sourceScene": source_scene, "carrierIds": labels, "selection": deepcopy(selection),
             "comparison": deepcopy(draft["comparison"]), "after": deepcopy(after)}
    after["carrierHistory"] = [*deepcopy(history), entry]
    _bound(after)
    return after


def _runtime(native):
    base = model_update._program(native.get("base_executable"), base=True)[0]
    bridge = model_update._program(native.get("bridge_executable"))[0]
    current = hashlib.sha256(MODULE_PATH.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if current != LOADED_SHA:
        _fail("RUNTIME", "保存驗證模組已變更，須重載程序。", status="UNSUPPORTED")
    return {**edit._runtime(base, bridge), "carrier_store_sha256": current}


def verify_record(record, *, project_id=None, base_executable=None, bridge_executable=None):
    """Replay each complete witness with D1/D2 and real native producers."""
    validate_shape(record, project_id=project_id)
    native = {"base_executable": base_executable, "bridge_executable": bridge_executable}
    runtime = _runtime(native)
    history = record["carrierHistory"]
    for index, entry in enumerate(history):
        before = deepcopy(entry["before"])
        if index:
            before["carrierHistory"] = deepcopy(history[:index])
        actual = _build(before, entry["sourceScene"], entry["selection"], project_id=entry["projectId"],
                        record_project_id=entry["recordProjectId"], native=native)
        if (actual.get("schema") != SCHEMA or len(actual.get("carrierHistory", [])) != index + 1 or
                canonical_bytes(actual["carrierHistory"][-1]) != canonical_bytes(entry)):
            _fail("REPLAY", "完整足跡與原生來源、R57、選擇、配號或後像重播不一致。")
    if runtime != _runtime(native):
        _fail("RUNTIME", "重播期間執行閉包改變。", status="UNSUPPORTED")
    return True


def materialize(record_raw, source_scene, selection, *, project_id, record_project_id=None,
                base_executable=None, bridge_executable=None):
    """Return complete candidate data, without publication or authorization."""
    record = reassociation._raw(record_raw)
    _scope(project_id)
    native = {"base_executable": base_executable, "bridge_executable": bridge_executable}
    if "schema" in record:
        verify_record(record, project_id=project_id, **native)
    else:
        _bare_shape(record, formal=False)
    runtime = _runtime(native)
    result = _build(record, source_scene, selection, project_id=project_id,
                    record_project_id=record_project_id, native=native)
    if result.get("schema") == SCHEMA:
        validate_shape(result, project_id=project_id)
    if runtime != _runtime(native):
        _fail("RUNTIME", "產生保存候選期間執行閉包改變。", status="UNSUPPORTED")
    return result
