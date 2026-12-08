#!/usr/bin/env python3
"""Compare saved real-App observations with the independent F1 oracle.

Read-only: never calls the App, product core, or oracle generator; never repairs
inputs. Exit 0 = complete acceptance, 2 = capability/input blockers, 1 = product
or data differences, missing observations, or runner/evidence errors.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import csv
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EVIDENCE = ROOT / "evidence/f1-living-room-20261209"


def integer(value):
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"-?\d+", value):
        return int(value)
    raise ValueError(f"exact integer required, received {value!r}")


def vector(value):
    return [integer(v) for v in value]


def canonical_ring(ring):
    """Same geometric ring may start anywhere and run in either direction."""
    points = [tuple(vector(p)) for p in ring]
    if len(points) > 1 and points[0] == points[-1]:
        points.pop()
    if len(points) < 3:
        raise ValueError("ring has fewer than three vertices")
    variants = []
    for direction in (points, list(reversed(points))):
        variants.extend(tuple(direction[i:]+direction[:i]) for i in range(len(direction)))
    return min(variants)


def canonical_holes(holes):
    return sorted(canonical_ring(hole) for hole in holes)


def ring_area(ring):
    points = [vector(p) for p in ring]
    twice = abs(sum(x*points[(i+1) % len(points)][1]-y*points[(i+1) % len(points)][0]
                    for i,(x,y) in enumerate(points)))
    if twice % 2:
        raise ValueError("nonintegral orthogonal polygon area")
    return twice//2


def exactly_one(rows, predicate, label):
    matches = [row for row in rows if predicate(row)]
    if len(matches) != 1:
        raise ValueError(f"{label}: expected exactly one actual record, found {len(matches)}")
    return matches[0]


def scene_records(scene):
    if not isinstance(scene, str) or not scene.strip():
        raise ValueError("empty or missing actual scene dump")
    boundaries, beams, materials, fields = {}, {}, [], []
    beam_pattern = re.compile(r"^beam (\d+) along ([xy]) from (-?\d+) to (-?\d+) at (-?\d+) width (\d+) depth (\d+) top (-?\d+)$")
    for line in scene.splitlines():
        if line.startswith("boundary "):
            match = re.fullmatch(r"boundary (\d+) outline (.+)", line)
            if not match:
                raise ValueError("unsupported boundary dump representation")
            rings = [[vector(point.split(",")) for point in text.split()]
                     for text in match[2].split(" hole ")]
            boundaries[int(match[1])] = {"outline": rings[0], "holes": rings[1:]}
        elif line.startswith("beam "):
            match = beam_pattern.fullmatch(line)
            if not match:
                raise ValueError("unsupported beam dump representation")
            bid, axis = int(match[1]), match[2]
            low, high, center, width, depth, top = map(int, match.groups()[2:])
            lo, hi = center-width//2, center+(width-width//2)
            beams[f"b{bid}"] = {"xy": [low,lo,high,hi] if axis == "x" else [lo,low,hi,high],
                                "z": [top-depth,top]}
        elif line.startswith("engineering material "):
            materials.append(json.loads(base64.b64decode(line.split()[-1])))
        elif line.startswith("parameters field "):
            fields.append(json.loads(base64.b64decode(line.split()[-1])))
    return {"boundaries": boundaries, "beams": beams, "materials": materials, "fields": fields}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def add(rows, key, label, expected, actual, *, equal=None, blocked=False, note="", classification=None):
    same = expected == actual if equal is None else equal
    severity = "info" if same else "blocked" if blocked else "error"
    status = "MATCH" if same else "BLOCKED_MISMATCH" if blocked else "MISMATCH"
    rows.append({"key": key, "label": label, "status": status, "severity": severity,
                 "expected": expected, "actual": actual,
                 "classification": classification or ("VERIFIED_MATCH" if same else "PRODUCT_DEFECT_CANDIDATE"),
                 "note": note})


def blocked_row(rows, key, label, expected, actual, classification, note):
    rows.append({"key": key, "label": label, "status": "NOT_COMPARABLE", "severity": "blocked",
                 "expected": expected, "actual": actual, "classification": classification, "note": note})


def compare_framing_source_reads(path, rows, boundary, finish, scenario):
    """Check real HTTP read payloads against the same run's formal World/PF data.

    A known generator-scope refusal must never hide an inconsistent source read.
    source.holes is the returned integer count, not the returned list of rings.
    """
    network = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(network,list):
        raise ValueError("native-ui-responses must be a recorded response list")
    entries = [(index,row) for index,row in enumerate(network)
               if isinstance(row.get("url"),str) and row["url"].split("?",1)[0].endswith("/framing-template/read")]
    versions = [integer(row["response"]["generator"]["version"]) for _,row in entries]
    add(rows,"framing-read-versions","實際模板來源 read 版本集合",[1,2,7],sorted(set(versions)),
        classification="NATIVE_READ_EVIDENCE")
    expected_holes = len(scenario["geometry"]["holes"])
    formal_holes = {"scenario":expected_holes,"worldScene":len(boundary["holes"]),
                    "panelFillState":len(finish["derived"]["region"]["holes"])}
    add(rows,"framing-formal-hole-counts","scenario／正式 World／PF 的孔數一致",
        {key:expected_holes for key in formal_holes},formal_holes)
    summaries = []
    for index,entry in entries:
        response = entry["response"]
        request = json.loads(entry["request"]) if isinstance(entry["request"],str) else entry["request"]
        version = integer(response["generator"]["version"])
        source = response["source"]
        prefix = f"framing-read-{version}-record-{index}"
        label = f"flat-ceiling/{version}"
        add(rows,prefix+"-contract",label+" read HTTP／契約",
            [200,True,f"framing-template-read/{version}",f"framing-template-read-result/{version}"],
            [entry["status"],response.get("ok"),request.get("schema"),response.get("schema")],
            classification="NATIVE_READ_EVIDENCE")
        expected_boundary = integer(finish["boundaryId"])
        add(rows,prefix+"-boundary",label+" read 來源 boundaryId",
            [expected_boundary,expected_boundary],[integer(request["boundaryId"]),integer(source["boundaryId"])])
        add(rows,prefix+"-outer",label+" read 外環與正式 World／PF 一致",boundary["outline"],source["outer"],
            equal=canonical_ring(source["outer"]) == canonical_ring(boundary["outline"]) == canonical_ring(finish["derived"]["region"]["outline"]),
            note=f"原始 HTTP 回覆 native-ui-responses.json 第 {index} 筆（從 0 起算）。")
        actual_holes = integer(source["holes"])
        add(rows,prefix+"-holes",label+" read 孔數與正式 World／PF 一致",expected_holes,actual_holes,
            classification="PRODUCT_DEFECT_CANDIDATE",
            note=f"同次 scenario／World／PF 孔數為 {formal_holes}；原始 read source.holes={actual_holes}。根因未確認；bridge L118 讀 surface->hole_count，不是字面硬編 0。不能以已知 FT_READ_CONTRACT 阻擋遮蔽來源資料不一致。")
        invocations = integer(response["generatorInvocations"])
        add(rows,prefix+"-generator-invocations",label+" 尚未調用生成器",0,invocations,
            note="來源 read 的資料不符出現在生成之前；沒有 95 支 App 候選可供生成結果核對。")
        summaries.append({"networkRecordIndex":index,"version":version,"revision":response.get("revision"),
                          "boundaryId":integer(source["boundaryId"]),"sourceOuter":source["outer"],
                          "sourceHoleCount":actual_holes,"formalHoleCounts":formal_holes,
                          "generatorInvocations":invocations,"sourceHoleCountMatches":actual_holes == expected_holes})
    return {"input":{"file":str(path),"sha256":sha256(path)},"records":summaries,"rootCause":"未確認"}


def compare_width(folder, width, scenario, oracle):
    rows, panels, timbers = [], [], []
    result = {"width": width, "rows": rows, "panelDetails": panels, "timberDetails": timbers}
    path = folder / str(width) / "result.json"
    if not path.is_file():
        add(rows,"walk-file","實跑結果檔",str(path),None,classification="RUNNER_ERROR",note="沒有觀測，不能補造 App 結果。")
        return result
    result["input"] = {"file": str(path), "sha256": sha256(path)}
    try:
        walk = json.loads(path.read_text(encoding="utf-8"))
        result["walkStatus"] = walk.get("status")
        add(rows,"viewport","實跑寬度",width,integer(walk["viewport"]["width"]))
        if walk.get("status") == "runner-error":
            add(rows,"runner","走查執行器完成必要步驟","no runner error",walk.get("exception") or walk.get("reopenException"),classification="RUNNER_ERROR")
        elif walk.get("status") != "blocked-framing-and-missing-procurement-inputs":
            add(rows,"runner","走查執行器狀態","documented completed or blocked status",walk.get("status"),classification="RUNNER_ERROR")
        for index, check in enumerate(walk.get("checks", [])):
            add(rows,f"walk-check-{index}",check["name"],True,check.get("passed"),classification="WALK_ASSERTION")
        if walk.get("errors"):
            add(rows,"browser-errors","瀏覽器／網路錯誤",[],walk["errors"],classification="RUNNER_ERROR")
        observation = walk.get("observation") or walk.get("afterFinish")
        result["observationStage"] = "observation" if walk.get("observation") else "afterFinish"
        if not walk.get("observation"):
            add(rows,"final-observation","另存前最後觀測","observation",None,classification="RUNNER_ERROR",
                note="afterFinish 可提供局部比對，不能取代後續步驟與另存前觀測。")
        if not observation:
            raise ValueError("neither afterFinish nor final observation exists")
        records = scene_records(observation["scene"])
        panel_read = observation["panelFill"]
        if panel_read.get("ok") is not True or panel_read.get("schema") != "panel-fill-native/1":
            raise ValueError("unverified panel-fill-read response")
        state = panel_read["state"]
        finish = exactly_one(state["finishSurfaces"],lambda r: True,"F1 finish")
        fill = exactly_one(state["panelFills"],lambda r: r["definition"]["finishSurfaceId"] == finish["id"],"F1 fill")
        definition, derived = fill["definition"], fill["derived"]
        host = exactly_one(state["derivedPlacements"],lambda r: r["definition"]["fillId"] == definition["id"],"F1 derived host")
        boundary = records["boundaries"][integer(finish["boundaryId"])]
        g,p = scenario["geometry"],scenario["layout"]
        expected_panels = oracle["fixtureWithB1AtSourceHeight"]
        add(rows,"outer","F1 外環（循環／反向等價）",g["outer"],boundary["outline"],
            equal=canonical_ring(g["outer"]) == canonical_ring(boundary["outline"]))
        add(rows,"holes","柱孔（環次序／起點／方向不影響）",g["holes"],boundary["holes"],
            equal=canonical_holes(g["holes"]) == canonical_holes(boundary["holes"]))
        result["framingSourceReads"] = compare_framing_source_reads(path.parent/"native-ui-responses.json",rows,boundary,finish,scenario)
        area = ring_area(boundary["outline"])-sum(ring_area(h) for h in boundary["holes"])
        add(rows,"net-area","來源有效平面 mm²",oracle["geometry"]["netAreaMm2"],area)
        add(rows,"finish-height","完成高 mm",g["fixtureFinishHeightMm"],integer(finish["frame"]["origin"][2]))
        add(rows,"finish-frame","完成面框架／結構側",{"origin":[0,0,g["fixtureFinishHeightMm"]],"U":"+X","V":"+Y","N":"+Z","side":1},
            {**{k:v for k,v in finish["frame"].items() if k in ("U","V","N")},"origin":vector(finish["frame"]["origin"]),"side":finish["structureSide"]})
        beam_ref = g["beam"]["id"].lower()
        add(rows,"beam","B1 真實輸入的 XY／Z 區間",{"xy":g["beam"]["xy"],"z":g["beam"]["z"]},records["beams"].get(beam_ref))
        add(rows,"beam-selected","完成面明選 B1",[beam_ref],finish["obstacles"])
        actual_obstacle = exactly_one(derived["obstacles"],lambda r:r["ref"] == beam_ref,"B1 layer result")
        witness = oracle["beamHeightWitness"]
        add(rows,"beam-layers","B1 與兩層開區間相交",[witness["panelIntersects"],witness["timberIntersects"]],
            [actual_obstacle["panelLayer"],actual_obstacle["timberLayer"]])
        add(rows,"host-origin","衍生宿主起高 mm",witness["timberLayerZMm"][0],integer(host["derived"]["frame"]["origin"][2]))
        add(rows,"host-height","衍生宿主角材高 mm",p["timberSectionMm"][1],integer(host["derived"]["h"]))
        component = exactly_one(host["derived"]["components"],lambda r:True,"F1 host component")
        add(rows,"host-region","衍生宿主未暗扣樑／填柱孔",True,
            canonical_ring(component["outline"]) == canonical_ring(g["outer"]) and canonical_holes(component["holes"]) == canonical_holes(g["holes"]))
        material = exactly_one(records["materials"],lambda r:r["value"]["id"] == definition["panel"]["id"] and r["value"]["version"] == definition["panel"]["version"],"selected panel material")["value"]
        add(rows,"panel-material","面材寬／長／厚 mm",[p["widthMm"],p["lengthMm"],p["thicknessMm"]],
            [integer(material[k]) for k in ("width","length","thickness")])
        add(rows,"layout","鋪排方向／起點／縫寬／模式",{"lengthAlong":p["lengthAlong"],"origin":p["originMm"],"gap":p["gapMm"],"pattern":"straight"},
            {"lengthAlong":definition["lengthAlong"],"origin":vector(definition["origin"]),"gap":integer(definition["gap"]),"pattern":definition["pattern"]})
        threshold = exactly_one(records["fields"],lambda r:r["parameterId"] == definition["threshold"]["parameterId"] and r["id"] == definition["threshold"]["fieldId"],"X parameter")
        expression = threshold["expression"]
        if expression.get("op") != "literal" or expression.get("unit") != "mm":
            raise ValueError("this comparison supports the explicitly created literal mm threshold only")
        exact_x = Fraction(integer(expression["num"]),integer(expression["den"]))
        add(rows,"threshold","X 參數的精確值 mm",str(Fraction(p["bearingThresholdMm"])),str(exact_x))
        for field, expected_key in (("tileCount","sourcePanelCount"),("fragmentCount","fragmentCount"),("wholeCount","wholeCount"),("cutCount","cutCount")):
            add(rows,"panel-"+field,"面材 "+field,expected_panels[expected_key],integer(derived[field]))
        actual_tiles = {(integer(t["i"]),integer(t["j"])):t for t in derived["tiles"]}
        if len(actual_tiles) != len(derived["tiles"]):
            raise ValueError("duplicate actual signed source tile index")
        expected_tiles = {tuple(t["sourceIndex"]):t for t in expected_panels["panels"]}
        add(rows,"panel-indices","所有來源板 signed (i,j)",sorted(expected_tiles),sorted(actual_tiles))
        for key in sorted(expected_tiles.keys() | actual_tiles.keys()):
            e,a = expected_tiles.get(key),actual_tiles.get(key)
            actual = None
            if a is not None:
                fragments = a["fragments"]
                actual = {"sourceRectMm":vector(a["body"]),"whole":a["whole"],"fragmentCount":len(fragments),
                          "areaMm2":sum(integer(f["area"]) for f in fragments),
                          "fragmentAreasMm2":sorted(integer(f["area"]) for f in fragments)}
                tile_key_ok = vector(a["key"]) == [integer(definition["id"]),*key]
                fragment_keys_ok = all(vector(f["key"]) == [integer(definition["id"]),*key,i] for i,f in enumerate(fragments))
                fragment_geometry_ok = all(integer(f["area"]) == ring_area(f["outer"])-sum(ring_area(h) for h in f["holes"]) for f in fragments)
            else:
                tile_key_ok = fragment_keys_ok = fragment_geometry_ok = False
            expected = None if e is None else {"sourceRectMm":e["sourceRectMm"],"whole":e["kind"] == "whole","fragmentCount":e["fragmentCount"],
                        "areaMm2":e["areaMm2"],"fragmentAreasMm2":sorted(f["areaMm2"] for f in e["fragments"])}
            same = expected == actual and tile_key_ok and fragment_keys_ok and fragment_geometry_ok
            panels.append({"sourceIndex":list(key),"expected":expected,"actual":actual,"status":"MATCH" if same else "MISMATCH",
                           "tileKeyValid":tile_key_ok,"fragmentKeysValid":fragment_keys_ok,"fragmentAreasMatchActualRings":fragment_geometry_ok})
        add(rows,"per-panel","逐張 key／本體／whole／分片數／面積",len(expected_tiles),sum(r["status"] == "MATCH" for r in panels),
            equal=all(r["status"] == "MATCH" for r in panels) and len(panels) == len(expected_tiles))
        body_area = sum(integer(f["area"]) for tile in derived["tiles"] for f in tile["fragments"])
        add(rows,"panel-body-area","全部板本體 mm²",expected_panels["panelBodyAreaMm2"],body_area)
        add(rows,"panel-gap-area","有效面減板本體的縫面積 mm²",expected_panels["gapAreaMm2"],area-body_area)
        references = observation["references"]
        if references.get("ok") is not True or not isinstance(references.get("timbers"),list):
            raise ValueError("unverified references.timbers observation")
        # Expected pieces belong to the derived host, not a coincident source face.
        native_timbers = [t for t in references["timbers"] if integer(t["geometry"]["surface"]) == integer(host["id"])]
        other_hosts = [t["id"] for t in references["timbers"] if integer(t["geometry"]["surface"]) != integer(host["id"])]
        add(rows,"timber-hosts","沒有把其他宿主角材算入 F1",[],other_hosts,
            note="承接集合依衍生宿主身分判定；同平面或同尺寸不建立宿主關係。")
        actual_lengths = sorted(integer(t["geometry"]["length"]) for t in native_timbers)
        if len({t["id"] for t in native_timbers}) != len(native_timbers):
            raise ValueError("duplicate actual timber identity")
        framing = walk.get("framing",[])
        known_rejection = ({r.get("mode") for r in framing} == {"framing-fixed","framing","framing-beam"}
            and all(r.get("phase") == "rejected" and "FT_READ_CONTRACT" in r.get("reason","") and
                    r.get("previewDisabled") is True and r.get("confirmDisabled") is True for r in framing))
        result["framing"] = framing
        missing_framing = known_rejection and not native_timbers
        add(rows,"timber-count","政策候選角材支數",oracle["timbers"]["count"],len(native_timbers),blocked=missing_framing,
            classification="PRODUCT_CAPABILITY_GAP" if missing_framing else None,
            note="95 支是有兩段 R43 不足的政策構造；App 一般入口未生成此候選，0 支是阻擋不符。")
        add(rows,"timber-lengths","角材逐支長度 multiset mm",sorted(oracle["timbers"]["lengthsMm"]),actual_lengths,blocked=missing_framing,
            classification="PRODUCT_CAPABILITY_GAP" if missing_framing else None)
        add(rows,"timber-total","料單角材總長 mm",oracle["timbers"]["totalLengthMm"],sum(actual_lengths),blocked=missing_framing,
            classification="PRODUCT_CAPABILITY_GAP" if missing_framing else None)
        schedule = walk.get("schedule")
        if schedule is None:
            add(rows,"schedule","料單實際觀測","visible material schedule",None,classification="RUNNER_ERROR")
        else:
            add(rows,"schedule-consistency","可見料單支數與原生已放置件一致",len(native_timbers),schedule.get("rows"),
                note="顯示 0 支符合空 World；不等於已完成 F1 料單。")
        available_by_length = {}
        for native in native_timbers:
            available_by_length.setdefault(integer(native["geometry"]["length"]),[]).append(native["id"])
        for member in oracle["timbers"]["members"]:
            candidates = available_by_length.get(member["lengthMm"],[])
            app_id = candidates.pop(0) if candidates else None
            timbers.append({"oracleKey":member["key"],"rectMm":member["rectMm"],"role":member["role"],"priority":member["priority"],
                            "expectedLengthMm":member["lengthMm"],"actualTimberId":app_id,
                            "actualLengthMm":member["lengthMm"] if app_id is not None else None,
                            "status":"LENGTH_MULTISET_MATCH_ONLY" if app_id is not None else "BLOCKED_MISSING" if missing_framing else "MISSING",
                            "identityClaim":False})
        support = derived["support"]
        result["appSupport"] = {"segmentCount":len(support),"insufficientCount":sum(not r["supported"] for r in support),"rows":support}
        if not native_timbers:
            add(rows,"empty-support","空骨架的 R43 讀值",True,
                bool(support) and all(integer(r["left"]) == integer(r["right"]) == 0 and r["supported"] is False for r in support),
                note="只驗目前空角材集合的承接讀值；不能拿來比政策候選兩段不足。")
        blocked_row(rows,"policy-r43","政策 A 候選未達完整 R43 承接",oracle["bearing"]["insufficientSegments"],
                    {"appTimberCount":len(native_timbers),"appInsufficientSegmentCount":result["appSupport"]["insufficientCount"]},
                    "ORACLE_SUCCESS_ASSUMPTION_REJECTED","R43 條文明確：兩段不足；D44 允許合法紅燈試排保存。若把 95 支政策構造當成必然全承接合格解，是成功假設錯誤，本 oracle 已拒絕該假設而保留 95 支。這不是條文缺口或公理邏輯矛盾。App 未生成同一候選，兩種狀態不可直接比較。")
        cutting = walk.get("cutting")
        if isinstance(cutting,dict) and cutting.get("status") == "entry-blocked":
            add(rows,"cutting-entry","一般料單轉裁切入口","可用正式角材建立需求",cutting,blocked=missing_framing,
                classification="PRODUCT_CAPABILITY_GAP" if missing_framing else "UNEXPECTED_ENTRY_BLOCKER",
                note="實際原因是 SCOPE_EMPTY／沒有正式角材；尚未進入裁切設定或執行採購計算。")
        blocked_row(rows,"procurement","裁切與採購量",oracle["cutting"],cutting,"MISSING_USER_INPUT",
                    "oracle 缺 S、k、a、e、r_min、明示餘料六欄。App 本次先被空料單阻擋，未驗證 MISSING_SETTING；null 不是 0 或完整相符。")
        if "cutting" not in walk:
            add(rows,"cutting-observation","裁切入口實際觀測","observed cutting dialog or explicit entry blocker",None,classification="RUNNER_ERROR")
        archive = walk.get("archive")
        archived_scene = None
        if not archive:
            add(rows,"archive","另存 .gcanvas 交付","downloaded archive and matching world.scene",None,classification="RUNNER_ERROR")
        else:
            archive_path = path.parent / archive["file"]
            add(rows,"archive-exists",".gcanvas 檔案存在",True,archive_path.is_file(),classification="EVIDENCE_INTEGRITY")
            if archive_path.is_file():
                add(rows,"archive-sha256",".gcanvas 雜湊",archive["sha256"],sha256(archive_path),classification="EVIDENCE_INTEGRITY")
                with zipfile.ZipFile(archive_path) as package:
                    archived_scene = package.read("world.scene").decode("utf-8")
                add(rows,"archive-scene","另存 World 與最後 App 觀測逐字相同",True,archived_scene == observation["scene"],classification="SAVE_ROUNDTRIP")
                result["archive"] = archive
        reopen = walk.get("reopen")
        if not reopen:
            add(rows,"cold-reopen","新原生服務／新瀏覽器由檔案冷重開","complete reopen observations",None,classification="RUNNER_ERROR")
        else:
            add(rows,"cold-reopen-processes","冷重開使用全新服務／瀏覽器",[True,True],
                [reopen.get("freshNativeService"),reopen.get("freshBrowserProcess")],classification="REOPEN_EVIDENCE")
            initial = reopen.get("initialScene")
            initial_records = None if not isinstance(initial,str) else [line.strip() for line in initial.splitlines() if line.strip() and not line.lstrip().startswith("#")]
            add(rows,"cold-reopen-empty","開檔前新服務沒有場景定義",[],initial_records,classification="REOPEN_EVIDENCE")
            cold = reopen.get("observation")
            if not isinstance(cold,dict):
                raise ValueError("cold reopen observation is missing")
            before_session, cold_session = observation.get("session"), cold.get("session")
            session_changed = (isinstance(before_session,str) and bool(before_session) and
                               isinstance(cold_session,str) and bool(cold_session) and before_session != cold_session)
            add(rows,"cold-reopen-session","冷重開原生 session 與原建模服務不同",True,session_changed,classification="REOPEN_EVIDENCE")
            add(rows,"cold-reopen-session-receipt","sessionChanged 自述與 session 原值相符",session_changed,
                reopen.get("nativeSessionChanged"),classification="REOPEN_EVIDENCE")
            same_scene = cold.get("scene") == observation["scene"]
            cold_read = cold.get("panelFill",{})
            same_pf = cold_read.get("ok") is True and cold_read.get("schema") == "panel-fill-native/1" and cold_read.get("state") == state
            add(rows,"cold-reopen-scene","冷重開 World 與另存前逐字相同",True,same_scene,classification="SAVE_ROUNDTRIP")
            add(rows,"cold-reopen-file","冷重開 World 與 .gcanvas 內檔逐字相同",True,
                archived_scene is not None and cold.get("scene") == archived_scene,classification="SAVE_ROUNDTRIP")
            add(rows,"cold-reopen-pf","冷重開重新求值的完成面／鋪排／宿主／格網相同",True,same_pf,classification="SAVE_ROUNDTRIP")
            add(rows,"cold-reopen-receipt","重開自述布林與原文獨立比對一致",[same_scene,same_pf],
                [reopen.get("sceneMatch"),reopen.get("panelFillStateMatch")],classification="REOPEN_EVIDENCE")
            result["reopen"] = {"initialScene":initial,"independentSceneMatch":same_scene,"independentPanelFillStateMatch":same_pf,
                                "independentArchiveSceneMatch":archived_scene is not None and cold.get("scene") == archived_scene,
                                "independentNativeSessionChanged":session_changed}
        missing_shots = [s["screenshot"] for s in walk.get("steps",[]) if not (path.parent/s["screenshot"]).is_file()]
        add(rows,"screenshots","已記錄步驟截圖都存在",[],missing_shots,classification="EVIDENCE_INTEGRITY")
        result["screenshotCount"] = len(walk.get("steps",[]))
    except Exception as error:
        add(rows,"observation-error","觀測資料可讀且完整","supported complete observation schema",f"{type(error).__name__}: {error}",classification="OBSERVATION_SCHEMA_ERROR")
    return result


def cell(value):
    if value is None:
        return "未提供／未可比"
    if isinstance(value,(dict,list,tuple)):
        value = json.dumps(value,ensure_ascii=False,separators=(",",":"))
    return str(value).replace("|","\\|").replace("\n"," ")


def short(value):
    rendered = cell(value)
    return rendered if len(rendered) <= 145 else rendered[:142]+"…"


def markdown(report):
    text = ["# F1 客廳：App 與獨立 oracle 比對", "",
            f"整體狀態：**{report['status']}**；結束碼 **{report['exitCode']}**。", "",
            "相符只代表該項實際觀測與獨立期望一致；已知阻擋、不具同一條件的結果與缺值均不計通過。", "",
            "95 支是政策 A 的獨立構造，仍有兩段 R43 承接不足；這份比較不把它寫成完整模板已通過。", "",
            "完整原值、逐張板與逐支角材對照見 `comparison.json`；可篩選明細見 `panel-comparison.csv`、`timber-comparison.csv`。", ""]
    source_mismatches = [(viewport["width"],record) for viewport in report["viewports"]
                         for record in viewport.get("framingSourceReads",{}).get("records",[])
                         if not record["sourceHoleCountMatches"]]
    if source_mismatches:
        text += ["## 已發現的產品來源讀值不符", "",
                 "同次正式 `world.scene`、`panelFill.state` 與 scenario 都有 1 個柱孔，三個 `/framing-template/read` 回覆卻各自給出 `source.holes: 0`。兩個寬度均重現。外環六點相符，來源 boundaryId 也相同。", "",
                 "原始回覆：[1400 px](run/1400/native-ui-responses.json)、[390 px](run/390/native-ui-responses.json)。比較器直接讀取這兩份實跑記錄，沒有重寫回覆或調整 oracle。", "",
                 "這是 **PRODUCT_DEFECT_CANDIDATE／error**，使比較器以 **1／FAIL** 結束；不是走查執行器錯誤，也不是可用已知模板範圍阻擋略過的項目。", "",
                 "根因仍未確認。[framing_template_bridge.inc L118–119](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/framing_template_bridge.inc#L118-L119) 是讀取 `surface->hole_count` 輸出，不能推定為字面硬編 0。所有回覆的 `generatorInvocations` 仍為 0，證明尚未執行生成；這個資料不符和無法生成 F1 必須分列。", "",
                 "| 寬度 | 模板版本 | 正式 scenario／World／PF 孔數 | read 孔數 | generatorInvocations | 原始記錄索引 |", "|---:|---|---|---:|---:|---:|"]
        for width,record in source_mismatches:
            text.append(f"| {width} | flat-ceiling/{record['version']} | {cell(record['formalHoleCounts'])} | {record['sourceHoleCount']} | {record['generatorInvocations']} | {record['networkRecordIndex']} |")
        text.append("")
    names = {"MATCH":"相符","BLOCKED_MISMATCH":"不符／阻擋","MISMATCH":"不符／須查","NOT_COMPARABLE":"未可比／阻擋"}
    for viewport in report["viewports"]:
        text += [f"## {viewport['width']} px", "",f"走查狀態：`{viewport.get('walkStatus','未取得')}`；使用觀測：`{viewport.get('observationStage','無')}`。", "",
                 "| 項目 | oracle／必要條件 | App 實際值 | 判定 | 分類與理由 |",
                 "|---|---|---|---|---|"]
        for row in viewport["rows"]:
            text.append(f"| {cell(row['label'])} | {short(row['expected'])} | {short(row['actual'])} | {names[row['status']]} | {cell(row['classification'])}；{cell(row['note'])} |")
        if viewport["panelDetails"]:
            text += ["","### 逐張面材", "", "| signed (i,j) | oracle whole／分片／面積 mm² | App whole／分片／面積 mm² | key／分片幾何 | 判定 |", "|---|---|---|---|---|"]
            for row in viewport["panelDetails"]:
                def brief(v):
                    return "缺少" if v is None else f"{'whole' if v['whole'] else 'cut'}／{v['fragmentCount']}／{v['areaMm2']}"
                text.append(f"| {cell(row['sourceIndex'])} | {brief(row['expected'])} | {brief(row['actual'])} | {row['tileKeyValid']}／{row['fragmentKeysValid']}／{row['fragmentAreasMatchActualRings']} | {names[row['status']]} |")
        if viewport["timberDetails"]:
            counts = Counter(row["expectedLengthMm"] for row in viewport["timberDetails"])
            actual = Counter(row["actualLengthMm"] for row in viewport["timberDetails"] if row["actualLengthMm"] is not None)
            text += ["","### 角材長度分組", "", "| 完成長 L（mm） | oracle 支數 | App 可對應支數 |", "|---:|---:|---:|"]
            text += [f"| {length} | {count} | {actual[length]} |" for length,count in sorted(counts.items())]
            text += ["", "逐支足跡、角色、priority 與缺件狀態列在 `timber-comparison.csv`，沒有用空表取代 95 支期望。"]
        text.append("")
    text += ["## 判定界線", "",
             "- `PRODUCT_CAPABILITY_GAP`：一般入口確實拒絕 F1，無可確認候選；屬產品可用範圍缺口，不以修改 oracle 解決。",
             "- `ORACLE_SUCCESS_ASSUMPTION_REJECTED`：政策 A 的 95 支構造有兩段明確的 R43 不足。若假定政策構造必然全承接合格，是 oracle 的成功假設錯誤；本版保留 95 支與不足見證，拒絕該假設。條文並無缺口或邏輯矛盾，D44 也明確允許合法紅燈試排保存。後續可在既有規則內另驗排法或釐清預期，不能改 X 或新增豁免迎合結果。",
             "- `MISSING_USER_INPUT`：oracle 的採購六欄沒有來源。App 實際先因沒有正式角材而遇到 SCOPE_EMPTY，未進設定表，也未驗 MISSING_SETTING；這不是 0 購入量或產品採購算法錯誤的證據。",
             "- `PRODUCT_DEFECT_CANDIDATE`：固定來源幾何／排板的已計算期望與 App 實值不同，須逐項查產品或 oracle 假設；程式不調整期望迎合。",
             "- `RUNNER_ERROR`、`OBSERVATION_SCHEMA_ERROR`、`EVIDENCE_INTEGRITY`：執行器或證據不足，不能拿來判產品通過。",
             "", "本次是雲端實際 App 走查，不是使用者驗收；不能據此寫 L5。", ""]
    return "\n".join(text)


def csv_output(report, kind):
    stream = io.StringIO(newline="")
    if kind == "panelDetails":
        fields = ["width","i","j","expectedWhole","actualWhole","expectedFragments","actualFragments","expectedAreaMm2","actualAreaMm2","tileKeyValid","fragmentKeysValid","fragmentAreasMatchActualRings","status"]
    else:
        fields = ["width","oracleKey","rectMm","role","priority","expectedLengthMm","actualTimberId","actualLengthMm","status","identityClaim"]
    writer = csv.DictWriter(stream,fieldnames=fields,lineterminator="\n")
    writer.writeheader()
    for viewport in report["viewports"]:
        for row in viewport[kind]:
            if kind == "panelDetails":
                e,a = row["expected"] or {},row["actual"] or {}
                value = dict(width=viewport["width"],i=row["sourceIndex"][0],j=row["sourceIndex"][1],
                    expectedWhole=e.get("whole"),actualWhole=a.get("whole"),expectedFragments=e.get("fragmentCount"),actualFragments=a.get("fragmentCount"),
                    expectedAreaMm2=e.get("areaMm2"),actualAreaMm2=a.get("areaMm2"),
                    **{k:row[k] for k in ("tileKeyValid","fragmentKeysValid","fragmentAreasMatchActualRings","status")})
            else:
                value = {"width":viewport["width"],**row}
                value["rectMm"] = json.dumps(value["rectMm"],separators=(",",":"))
            writer.writerow(value)
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--walk-dir",type=Path,required=True)
    parser.add_argument("--oracle",type=Path,default=EVIDENCE/"oracle.json")
    parser.add_argument("--scenario",type=Path,default=HERE/"scenario.json")
    parser.add_argument("--out",type=Path,default=EVIDENCE)
    args = parser.parse_args()
    try:
        oracle = json.loads(args.oracle.read_text(encoding="utf-8"))
        scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
        results = [compare_width(args.walk_dir,width,scenario,oracle) for width in (1400,390)]
        severities = [row["severity"] for result in results for row in result["rows"]]
        code = 1 if "error" in severities else 2 if "blocked" in severities or oracle.get("status") != "COMPLETE" else 0
        report = {"schema":"f1-living-room-comparison/1","status":"FAIL" if code == 1 else "BLOCKED" if code == 2 else "PASS","exitCode":code,
                  "inputs":{"oracle":{"file":str(args.oracle),"sha256":sha256(args.oracle)},"scenario":{"file":str(args.scenario),"sha256":sha256(args.scenario)},
                            "comparatorSha256":sha256(Path(__file__))},
                  "realSiteVerified":scenario["realSiteVerified"],"userAcceptance":False,"viewports":results}
        args.out.mkdir(parents=True,exist_ok=True)
        (args.out/"comparison.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (args.out/"COMPARISON.md").write_text(markdown(report),encoding="utf-8")
        for kind,name in (("panelDetails","panel-comparison.csv"),("timberDetails","timber-comparison.csv")):
            (args.out/name).write_text(csv_output(report,kind),encoding="utf-8-sig")
        print(json.dumps({"status":report["status"],"exitCode":code,"widths":[{"width":v["width"],"checks":len(v["rows"]),"errors":sum(r["severity"] == "error" for r in v["rows"]),"blockers":sum(r["severity"] == "blocked" for r in v["rows"])} for v in results]},ensure_ascii=False))
        return code
    except Exception as error:
        print(json.dumps({"status":"FAIL","exitCode":1,"classification":"COMPARISON_INPUT_ERROR","error":f"{type(error).__name__}: {error}"},ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
