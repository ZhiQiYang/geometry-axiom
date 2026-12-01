#!/usr/bin/env python3
"""W7 real native source withdrawals in an isolated, byte-restored overlay.

Every leg launches the target unittest in a real OS subprocess. Compiler,
timeout, import, launcher and unrelated assertion errors never count as a kill.
The original executable is reused only after the exact source bytes are restored.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, cwd, prefix, *, env=None, timeout=240):
    stamp = dt.datetime.now(dt.timezone.utc).isoformat()
    try:
        result = subprocess.run(command, cwd=cwd, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=timeout)
        status, code, out, err = "completed", result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as exc:
        status, code = "timeout", None
        out = exc.stdout or ""; err = exc.stderr or ""
        if isinstance(out, bytes): out = out.decode("utf-8", "replace")
        if isinstance(err, bytes): err = err.decode("utf-8", "replace")
    prefix.with_suffix(".stdout.txt").write_text(out)
    prefix.with_suffix(".stderr.txt").write_text(err)
    return dict(command=command, cwd=str(cwd), startedAt=stamp, status=status,
                exit=code, stdout=str(prefix.with_suffix(".stdout.txt")),
                stderr=str(prefix.with_suffix(".stderr.txt")), output=out+err)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--cc", default=os.environ.get("CC", "gcc"))
    a = p.parse_args(); repo = a.repo.resolve(); out = a.out.resolve()
    if out.exists(): raise SystemExit("output must be a new directory")
    out.mkdir(parents=True)
    overlay = out/"source"; overlay.mkdir()
    inc = Path("geometry-web/framing_template_bridge.inc")
    header = Path("geometry-templates/woodworking/native/flat_ceiling_beam.h")
    files = [Path("geometry-web/web_bridge.c"), inc, header,
             header.with_name("flat_ceiling.h"), header.with_name("flat_ceiling_jig.h")]
    originals = {}
    for path in files:
        source = repo/path; dest = overlay/path; dest.parent.mkdir(parents=True, exist_ok=True)
        originals[path] = source.read_bytes(); dest.write_bytes(originals[path])
    records = dict(schema="geometry-w7-native-withdrawal/1", repo=str(repo),
                   isolation="copied bridge and W headers; immutable dependency includes resolve from repository",
                   originalSources={str(path): sha(overlay/path) for path in files},
                   targetTestSha256=sha(repo/"tests/test_r03_beam_native.py"), cases=[])
    compiler = [a.cc, "-std=c11", "-O1", "-I", str(repo/"geometry-web"),
                str(overlay/"geometry-web/web_bridge.c"), "-lm", "-o"]
    original_binary = out/"original-bridge"
    original_build = run(compiler+[str(original_binary)], repo, out/"original-build")
    records["originalBuild"] = {k:v for k,v in original_build.items() if k != "output"}
    if original_build["exit"] != 0 or original_build["status"] != "completed":
        records["valid"] = False
        (out/"receipt.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
        print(json.dumps(dict(valid=False, reason="original compile failed", receipt=str(out/"receipt.json"))))
        return 2
    records["originalBinarySha256"] = sha(original_binary)
    mutations = [
        dict(id="W7_NATIVE_STRICT_POSITIVE_TIMBER_LAYER", source=inc,
             old="c->beam_timber=c->beam_q[0]<t+c->parameters.depth&&c->beam_q[1]>t;",
             new="c->beam_timber=c->beam_q[0]<=t+c->parameters.depth&&c->beam_q[1]>t;",
             target="BeamNative.test_N09_explicit_low_finish_uses_its_real_height",
             expected="W7_NATIVE_COMPLETE_CANDIDATE", detail="touch-only beam at timber top must remain clear"),
        dict(id="W7_NATIVE_FORMAL_BEAM_SOURCE", source=inc,
             old='char obstacles[32]="";if(c->beam_selected)snprintf(obstacles,sizeof obstacles,"\\\"b%u\\\"",c->beam_id);',
             new='char obstacles[32]="";if(false&&c->beam_selected)snprintf(obstacles,sizeof obstacles,"\\\"b%u\\\"",c->beam_id);',
             target="BeamNative.test_N08_confirm_once_undo_redo_and_native_cold_load",
             expected="W7_NATIVE_COMPLETE_CANDIDATE", detail="selected bN must reach native D41 and R41"),
        dict(id="W7_NATIVE_BOTH_R41_COMPONENTS", source=inc,
             old="c->component_count=host->component_count;",
             new="c->component_count=1;",
             target="BeamNative.test_N02_split_both_axes_and_four_corners_every_member",
             expected="W7_NATIVE_COMPLETE_CANDIDATE", detail="consume both actual R41 components, not only first"),
        dict(id="W7_NATIVE_IMMUTABLE_GLOBAL_JIG", source=header,
             old="p->marks[kept]=p->marks[k];p->mark_anchor[kept]=p->mark_anchor[k];",
             new="p->marks[kept]=p->marks[k]+1;p->mark_anchor[kept]=p->mark_anchor[k];",
             target="BeamNative.test_N02_split_both_axes_and_four_corners_every_member",
             expected="W7_NATIVE_COMPLETE_CANDIDATE", detail="one millimetre phase movement invalidates complete native plan"),
        dict(id="W7_NATIVE_UNSELECTED_RC_SCOPE", source=inc,
             old="if(view.relation==FS_INTERIOR&&view.q[0]<t+c->parameters.depth&&view.q[1]>0){",
             new="if(false&&view.relation==FS_INTERIOR&&view.q[0]<t+c->parameters.depth&&view.q[1]>0){",
             target="BeamNative.test_N11_unselected_rc_crossing_a_layer_is_refused_whole_face",
             expected="W7_UNSELECTED_RC_REFUSED", detail="unselected RC crossing a layer must refuse the whole face, never be penetrated"),
        dict(id="W7_NATIVE_EXPLICIT_TEMPLATE_DISPATCH", source=inc,
             old="if(!strcmp(id,p->id)&&version==p->version)return framing_template_word(j,tpl,\"policyFingerprint\",p->policy)?p:NULL;",
             new="if(version==p->version)return framing_template_word(j,tpl,\"policyFingerprint\",p->policy)?p:NULL;",
             target="BeamNative.test_N12_unshipped_template_pairs_are_refused_by_name",
             expected="W7_NATIVE_TEMPLATE_DISPATCH", detail="a version-only lookup lets flat-ceiling-rbutt/1 reach the flat-ceiling/1 generator"),
        dict(id="W7_NATIVE_NO_BEAM_V2_EXACT_WIRE", source=inc,
             old="(long long)w->wood.timbers[i].length,(long long)w->wood.timbers[i].size_a",
             new="(long long)(w->wood.timbers[i].length+(c->profile->beam&&!c->beam_selected&&k==0)),(long long)w->wood.timbers[i].size_a",
             target="BeamNative.test_N03_no_beam_is_exact_v2_wire_and_clear_beam_is_exact_v2_geometry",
             expected="W7_NO_BEAM_V2_MEMBERS_EXACT", detail="v7 no-beam wire length shifted by 1 mm must differ from the same v2 request"),
        dict(id="W7_NATIVE_HOLE_MESSAGE_MATCHES_SELECTION", source=inc,
             old=('if(c->profile->beam&&b->hole_count){\n'
                  '        if(c->beam_selected){c->failure_code="BEAM_COMBINATION";return eng_fail("本片不接受樑與孔的組合");}\n'
                  '        return eng_fail("無樑路徑只接受無孔矩形");\n'
                  '    }'),
             new='if(c->profile->beam&&b->hole_count){c->failure_code="BEAM_COMBINATION";return eng_fail("本片不接受樑與孔的組合");}',
             target="BeamNative.test_N05a_hole_without_selected_beam_is_named_scope_zero_write",
             expected="W7_HOLE_WITHOUT_BEAM_SCOPE_MESSAGE", detail="removing the selection split must not relabel an empty obstacle set as beam plus hole"),
        dict(id="W7_NATIVE_UNSELECTED_RC_PLATE_LAYER_ONLY", source=inc, old="if(view.relation==FS_INTERIOR&&view.q[0]<t+c->parameters.depth&&view.q[1]>0){",
             new="if(view.relation==FS_INTERIOR&&view.q[0]<t&&view.q[1]>0){",
             target="BeamNative.test_N11a_unselected_rc_layer_and_touch_boundaries", expected="W7_UNSELECTED_RC_TIMBER_ONLY", detail="judging the board layer alone lets an RC that only crosses the timber layer through"),
        dict(id="W7_NATIVE_UNSELECTED_RC_TIMBER_LAYER_ONLY", source=inc, old="if(view.relation==FS_INTERIOR&&view.q[0]<t+c->parameters.depth&&view.q[1]>0){",
             new="if(view.relation==FS_INTERIOR&&view.q[0]<t+c->parameters.depth&&view.q[1]>t){",
             target="BeamNative.test_N11a_unselected_rc_layer_and_touch_boundaries", expected="W7_UNSELECTED_RC_PLATE_ONLY", detail="judging the timber layer alone lets an RC that only crosses the board layer through"),
        dict(id="W7_NATIVE_UNSELECTED_RC_NORMAL_TOUCH_IS_NOT_CROSSING", source=inc, old="if(view.relation==FS_INTERIOR&&view.q[0]<t+c->parameters.depth&&view.q[1]>0){",
             new="if(view.relation==FS_INTERIOR&&view.q[0]<=t+c->parameters.depth&&view.q[1]>=0){",
             target="BeamNative.test_N11a_unselected_rc_layer_and_touch_boundaries", expected="W7_UNSELECTED_RC_NORMAL_TOUCH_ACCEPTED", detail="closed intervals would refuse an RC that only touches the finish or the timber top"),
        dict(id="W7_NATIVE_UNSELECTED_RC_PLAN_TOUCH_IS_NOT_CROSSING", source=inc, old="if(view.relation==FS_INTERIOR&&view.q[0]<t+c->parameters.depth&&view.q[1]>0){",
             new="if(view.relation!=FS_SEPARATE&&view.q[0]<t+c->parameters.depth&&view.q[1]>0){",
             target="BeamNative.test_N11a_unselected_rc_layer_and_touch_boundaries", expected="W7_UNSELECTED_RC_PLAN_TOUCH_ACCEPTED", detail="edge or corner contact with F has zero area and must not refuse"),
        dict(id="W7_NATIVE_UNSELECTED_RC_SEPARATE_FIRST_REMOVED", source=inc, old="if(pn[0]>t+c->parameters.depth||pn[1]<0||pu[0]>face[2]||pu[1]<face[0]||pv[0]>face[3]||pv[1]<face[1])continue;",
             new="if(0)continue;",
             target="BeamNative.test_N11b_far_unselected_rc_is_separate_not_a_source_error", expected="W7_UNSELECTED_RC_FAR_SEPARATE_ACCEPTED", detail="without the exact separation test a far, legal RC is reported as an unusable source"),
        dict(id="W7_NATIVE_UNSELECTED_RC_SEPARATE_FIRST_TOO_WIDE", source=inc, old="if(pn[0]>t+c->parameters.depth||pn[1]<0||pu[0]>face[2]||pu[1]<face[0]||pv[0]>face[3]||pv[1]<face[1])continue;",
             new="if(pn[0]>t+c->parameters.depth||pn[1]<0||pu[0]>face[0]||pu[1]<face[0]||pv[0]>face[3]||pv[1]<face[1])continue;",
             target="BeamNative.test_N11b_far_unselected_rc_is_separate_not_a_source_error", expected="W7_UNSELECTED_RC_NEAR_STILL_REFUSED", detail="the separation test must not skip an RC that reaches into F"),
    ]
    blocked = ("ImportError", "ModuleNotFoundError", "SyntaxError", "FAILED (errors=", "ERROR:")
    for number, mutation in enumerate(mutations, 1):
        folder = out/f"{number:02d}-{mutation['id']}"; folder.mkdir()
        path = overlay/mutation["source"]; original = originals[mutation["source"]]
        before = mutation["old"].encode(); after = mutation["new"].encode()
        if original.count(before) != 1: raise RuntimeError("mutation must have exactly one source anchor: "+mutation["id"])
        command = [sys.executable, "-B", "tests/test_r03_beam_native.py", mutation["target"]]
        def target(binary, phase):
            environment = os.environ.copy(); environment["GEOMETRY_TEST_BRIDGE"] = str(binary)
            environment.pop("GEOMETRY_FRAMING_RECEIPTS", None)
            return run(command, repo, folder/phase, env=environment, timeout=90)
        baseline = target(original_binary, "before")
        path.write_bytes(original.replace(before, after)); mutated_hash = sha(path)
        mutant_binary = folder/"mutant-bridge"
        build = run(compiler+[str(mutant_binary)], repo, folder/"build")
        failed = target(mutant_binary, "mutant") if build["exit"] == 0 and build["status"] == "completed" else None
        path.write_bytes(original)
        restored_hash = sha(path)
        restored = target(original_binary, "restored")
        killed = (baseline["exit"] == 0 and restored["exit"] == 0 and
                  build["exit"] == 0 and failed is not None and failed["exit"] == 1 and
                  failed["status"] == "completed" and mutation["expected"] in failed["output"] and
                  "FAIL:" in failed["output"] and all(s not in failed["output"] for s in blocked) and
                  restored_hash == records["originalSources"][str(mutation["source"])])
        entry = {**mutation, "source":str(mutation["source"]), "originalSourceSha256":records["originalSources"][str(mutation["source"])],
                 "mutantSourceSha256":mutated_hash, "restoredSourceSha256":restored_hash,
                 "originalBinarySha256":sha(original_binary), "mutantBinarySha256":sha(mutant_binary) if mutant_binary.exists() else None,
                 "result": "killed" if killed else "not-killed", "before":baseline, "build":build, "mutant":failed, "restored":restored}
        for phase in ("before", "build", "mutant", "restored"):
            if entry[phase] is not None: entry[phase] = {k:v for k,v in entry[phase].items() if k != "output"}
        records["cases"].append(entry)
        records["valid"] = all(row["result"] == "killed" for row in records["cases"])
        (out/"receipt.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
        print(json.dumps(dict(id=mutation["id"], result=entry["result"],
                              exits=[baseline["exit"], failed["exit"] if failed else None, restored["exit"]]), ensure_ascii=False), flush=True)
    records["valid"] = records["valid"] and len(records["cases"]) == len(mutations) == 14
    records["liveSourcesUnchanged"] = all((repo/path).read_bytes() == content for path,content in originals.items())
    records["targetTestsUnchanged"] = sha(repo/"tests/test_r03_beam_native.py") == records["targetTestSha256"]
    records["valid"] = records["valid"] and records["liveSourcesUnchanged"] and records["targetTestsUnchanged"]
    (out/"receipt.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
    print(json.dumps(dict(valid=records["valid"], receipt=str(out/"receipt.json"))), flush=True)
    return 0 if records["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
