"""Named permission withdrawals in private copies; local Git/fake apt/API only."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PRODUCT = ".github/scripts/l5_continuation.py"
TEST = ".github/scripts/test_l5_permissions_hardening.py"
WORKFLOW = ".github/workflows/l5-continuation.yml"
DOCKER = ".github/scripts/l5-preparation.Dockerfile"
SOURCES = ".github/scripts/l5-preparation.sources"
INSTALL = ".github/scripts/l5-install-packages.sh"
FILES = [PRODUCT, TEST, WORKFLOW, DOCKER, SOURCES, INSTALL,
         ".github/scripts/l5-preparation-releases.sha256",
         ".github/scripts/evidence_train.py", ".github/scripts/evidence_records.py",
         ".github/scripts/evidence_architecture.py", ".github/scripts/test_evidence_train.py",
         ".github/scripts/test_l5_continuation.py", ".github/scripts/test_l5_object_replay.py"]
CASES = [
    ("image-digest", DOCKER, "test_container_base_is_immutable_and_not_build_arg_overrideable", "L5H_IMAGE_DIGEST",
     "@sha256:9a04f13b3f80ef056361e30868593b1cfd2279fe19e4081cb93a90bf56819d6a", "", None),
    ("fixed-snapshot", SOURCES, "test_apt_has_only_one_fixed_snapshot_with_archive_signature_check", "L5H_APT_SNAPSHOT_REQUIRED",
     "http://snapshot.ubuntu.com/ubuntu/20261120T000000Z/", "http://archive.ubuntu.com/ubuntu/", None),
    ("archive-signature", SOURCES, "test_apt_has_only_one_fixed_snapshot_with_archive_signature_check", "L5H_APT_SIGNATURE",
     "Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg\n", "", None),
    ("snapshot-release-hash", INSTALL, "test_changed_release_bytes_stop_before_package_resolution", "L5H_APT_RELEASE_HASH_REQUIRED",
     '(cd "$index_dir" && sha256sum --check --strict "$release_lock")\n', "", None),
    ("exact-apt-version", INSTALL, "test_exact_versions_are_taken_from_fixed_indexes_and_saved", "L5H_APT_EXACT_PACKAGE_VERSIONS",
     'set -- "$@" "$package=$version"', 'set -- "$@" "$package"', None),
    ("missing-apt-version", INSTALL, "test_absent_version_and_package_install_failure_stop_build", "L5H_APT_NO_VERSION_NO_BUILD",
     'if [ -z "$version" ] || [ "$version" = \'(none)\' ]; then', 'if false; then', None),
    ("apt-install-failure", INSTALL, "test_absent_version_and_package_install_failure_stop_build", "L5H_APT_FAILURE_NO_BUILD",
     'DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "$@"\n',
     'DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "$@" || true\n', None),
    ("prepare-event", WORKFLOW, "test_prepare_and_publish_gate_every_identity_before_runner_allocation", "L5H_JOB_IDENTITY",
     "      github.event_name == 'workflow_dispatch' &&\n", "", "prepare"),
    ("prepare-workflow", WORKFLOW, "test_prepare_and_publish_gate_every_identity_before_runner_allocation", "L5H_JOB_IDENTITY",
     "github.workflow_ref == 'ZhiQiYang/geometry-axiom/.github/workflows/l5-continuation.yml@refs/heads/main'",
     "github.repository == 'ZhiQiYang/geometry-axiom'", "prepare"),
    ("publish-event", WORKFLOW, "test_prepare_and_publish_gate_every_identity_before_runner_allocation", "L5H_JOB_IDENTITY",
     "      github.event_name == 'workflow_dispatch' &&\n", "", "publish"),
    ("publish-workflow", WORKFLOW, "test_prepare_and_publish_gate_every_identity_before_runner_allocation", "L5H_JOB_IDENTITY",
     "github.workflow_ref == 'ZhiQiYang/geometry-axiom/.github/workflows/l5-continuation.yml@refs/heads/main'",
     "github.repository == 'ZhiQiYang/geometry-axiom'", "publish"),
    ("publish-actor", WORKFLOW, "test_prepare_and_publish_gate_every_identity_before_runner_allocation", "L5H_JOB_IDENTITY",
     "github.actor == 'ZhiQiYang'", "github.repository == 'ZhiQiYang/geometry-axiom'", "publish"),
    ("publish-report-only-gate", WORKFLOW, "test_publish_stays_off_until_repository_variable_explicitly_approves",
     "L5H_PUBLISH_REPORT_ONLY", "      vars.L5_PUBLISH_APPROVED == 'true' &&\n", "", "publish"),
    ("prepare-report-only-gate", WORKFLOW, "test_resume_and_train_prepare_stay_off_until_publish_is_approved",
     "L5H_PREPARE_REPORT_ONLY", "      (inputs.mode == 'report' || vars.L5_PUBLISH_APPROVED == 'true') &&\n", "", "prepare"),
    ("atomic-before-oid", PRODUCT, "test_raced_ref_is_rejected_even_when_update_would_be_fast_forward", "L5H_EXPECTED_OLD_ATOMIC",
     '"beforeOid": package["old"], ', "", None),
    ("atomic-before-oid-e2e", PRODUCT, "test_prepare_replay_object_upload_and_final_race_control_end_to_end", "L5H_E2E_EXPECTED_OLD",
     '"beforeOid": package["old"], ', "", None),
    ("atomic-response-binding", PRODUCT, "test_graphql_errors_or_unbound_response_are_unknown_and_never_retried", "L5H_CAS_UNCONFIRMED_IS_UNKNOWN",
     'updated.get("clientMutationId") == mutation_id', "True", None),
    ("atomic-error-response", PRODUCT, "test_graphql_response_with_success_and_errors_is_still_unknown", "L5H_CAS_ERRORS_NEVER_SUCCESS",
     'and not result.get("errors")', 'and True', None),
    ("atomic-zero-old", PRODUCT, "test_missing_or_noncommit_old_is_refused_before_any_api_call", "L5H_CAS_OLD_REQUIRED",
     'and package["old"] != "0" * 40', 'and True', None),
    ("graphql-endpoint", PRODUCT, "test_atomic_request_uses_graphql_endpoint", "L5H_CAS_ENDPOINT",
     '"https://api.github.com/graphql" if path == "/graphql" else ', '', None),
]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def mutation(source, old, new, region):
    if region:
        before, after = source.split("\n  publish:\n", 1)
        selected = before if region == "prepare" else after
        require(selected.count(old) == 1, "withdrawal anchor drift: " + old)
        selected = selected.replace(old, new)
        return (selected + "\n  publish:\n" + after if region == "prepare"
                else before + "\n  publish:\n" + selected)
    require(source.count(old) == 1, "withdrawal anchor drift: " + old)
    return source.replace(old, new)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    original = {name: (ROOT / name).read_bytes() for name in FILES}
    report = {"schema": "geometry-l5-permission-withdrawal/1", "complete": False,
              "scope": "local Git and fake apt/HTTP; not a GitHub or Docker isolation claim",
              "sources": {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in original.items()},
              "withdrawals": []}
    with tempfile.TemporaryDirectory(prefix="l5-permissions-withdrawal-") as folder:
        root = Path(folder)
        for name, raw in original.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        for name, file, test, marker, old, new, region in CASES:
            withdrawn = mutation(original[file].decode(), old, new, region).encode()
            entry = {"name": name, "file": file, "test": test, "marker": marker,
                     "withdrawn_sha256": sha(withdrawn), "states": []}
            report["withdrawals"].append(entry)
            for state, raw in (("green", original[file]), ("red", withdrawn), ("restored", original[file])):
                (root / file).write_bytes(raw)
                command = [sys.executable, "-B", str(root / TEST), "PermissionHardeningTests." + test]
                result = subprocess.run(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
                log = result.stdout + result.stderr
                filename = name + "-" + state + ".log"
                (args.output / filename).write_bytes(log)
                entry["states"].append({"state": state, "exit": result.returncode, "command": command,
                                         "log": filename, "bytes": len(log), "sha256": sha(log)})
                (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
                if state == "red":
                    require(result.returncode == 1, name + ": withdrawal did not fail")
                    require(b"ERROR:" not in log and b"errors=" not in log and b"skipped=" not in log,
                            name + ": setup errors/skips are not regression evidence")
                    require(b"AssertionError:" in log and marker.encode() in log, name + ": wrong named failure")
                else:
                    require(result.returncode == 0 and log.rstrip().endswith(b"OK"), name + ": green/restored failed")
            (root / file).write_bytes(original[file])
    require(all((ROOT / name).read_bytes() == raw for name, raw in original.items()), "real sources changed")
    report["complete"] = True
    (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"ok": True, "withdrawals": len(report["withdrawals"]),
                      "exits": [[s["exit"] for s in row["states"]] for row in report["withdrawals"]]}))


if __name__ == "__main__":
    main()
