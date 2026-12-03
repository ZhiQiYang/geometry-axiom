"""L6 producer traversal equivalence, workload and changed-content controls."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "geometry-web"))
import model_update as update


def original_hash():
    """Frozen base 43d7e01 _producer_hash, with globals bound to the test root."""
    paths = {Path(update.__file__).resolve(), update.ROOT / "geometry-web" / "space_modeling.py", update.ROOT / "current_geometry.c"}
    paths.update(path for _, path in update.source_closure.source_paths(update.ROOT))
    for directory in (update.ROOT / "geometry-core", update.ROOT / "geometry-web"):
        paths.update(path for path in directory.rglob("*") if path.suffix in (".c", ".h", ".inc") and "vendor" not in path.parts)
    paths.update(update.ROOT.glob("*.h"))
    paths.update(update.ROOT.glob("*.inc"))
    try:
        return update.digest([[path.relative_to(update.ROOT).as_posix(), hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()]
                              for path in sorted(paths)])
    except OSError:
        update._fail("UPDATE_RUNTIME", "來源更新 producer 的完整來源無法核對。", status="UNSUPPORTED", clause="I32")


_SCANDIR_SINKS = {}


def _audit(event, args):
    if event == "os.scandir":
        for sink in tuple(_SCANDIR_SINKS.values()):
            sink.append(args[0])


sys.addaudithook(_audit)


@contextmanager
def scans():
    token, values = object(), []
    _SCANDIR_SINKS[token] = values
    try:
        yield values
    finally:
        del _SCANDIR_SINKS[token]


def in_vendor(values):
    return [value for value in values if isinstance(value, (str, bytes, os.PathLike))
            and "vendor" in Path(os.fsdecode(value)).parts]


class ProducerWalkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="l6-producer-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.python_files = []
        for name in ("geometry-web/model_update.py", "geometry-web/space_modeling.py", "current_geometry.c",
                     "geometry-core/a.h", "geometry-web/b.inc", "root.h", "root.inc", "geometry-web/z.py"):
            self.put(name, b"payload\r\n")
        self.python_files.append(self.root / "geometry-web/z.py")
        for name, value in (("ROOT", self.root), ("__file__", str(self.root / "geometry-web/model_update.py"))):
            patch = mock.patch.object(update, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.object(update.source_closure, "source_paths", side_effect=lambda root: [("python", path) for path in self.python_files])
        patch.start()
        self.addCleanup(patch.stop)

    def put(self, name, data=b"bytes\n"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def compare(self):
        expected, actual = original_hash(), update._producer_hash()
        self.assertEqual(actual, expected, "L6_PRODUCER_EXACT_INPUT_SET_ORDER_AND_BYTES")
        return actual

    def test_01_same_set_order_and_lf(self):
        before = self.compare()
        for path in self.root.rglob("*"):
            if path.is_file():
                path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
        self.assertEqual(self.compare(), before, "L6_PRODUCER_CRLF_EQUIVALENCE")

    def test_02_vendor_traversal_is_avoided(self):
        for index in range(128):
            self.put("geometry-web/vendor/p%d/deep/ignored.h" % index)
        with scans() as before:
            expected = original_hash()
        with scans() as after:
            actual = update._producer_hash()
        self.assertEqual(actual, expected)
        self.assertGreater(len(in_vendor(before)), 128)
        self.assertEqual(in_vendor(after), [], "L6_PRODUCER_SKIP_VENDOR_TRAVERSAL")

    def test_03_same_size_same_mtime_changes_hash(self):
        path = self.root / "geometry-core/a.h"
        info, before = path.stat(), self.compare()
        path.write_bytes(path.read_bytes().replace(b"payload", b"changed"))
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
        self.assertEqual(path.stat().st_size, info.st_size)
        self.assertEqual(path.stat().st_mtime_ns, info.st_mtime_ns)
        self.assertNotEqual(self.compare(), before, "L6_PRODUCER_CONTENT_CHANGED_WITH_SAME_STAT")

    def test_04_add_remove_rename_and_python_closure(self):
        before = self.compare()
        path = self.put("geometry-core/new.c")
        added = self.compare()
        self.assertNotEqual(added, before)
        path.rename(path.with_name("renamed.c"))
        renamed = self.compare()
        self.assertNotEqual(added, renamed)
        path.with_name("renamed.c").unlink()
        self.assertEqual(self.compare(), before)
        extra = self.put("geometry-web/new.py")
        self.python_files.append(extra)
        self.assertNotEqual(self.compare(), before, "L6_PRODUCER_CLOSURE_ADDITION_OBSERVED")
        self.python_files.remove(extra)
        self.assertEqual(self.compare(), before)

    def test_05_symlink_file_hashed_directory_not_descended(self):
        before = self.compare()
        target = self.put("outside/target.txt")
        link = self.root / "geometry-web/linked.c"
        link.symlink_to(target)
        self.assertNotEqual(self.compare(), before)
        link.unlink()
        (self.root / "geometry-web/linked-dir").symlink_to(self.root / "outside", target_is_directory=True)
        self.put("outside/ignored.c")
        self.assertEqual(self.compare(), before, "L6_PRODUCER_NO_DIRECTORY_SYMLINK_FOLLOW")

    def test_06_native_suffix_directory_and_broken_link_still_refused(self):
        path = self.root / "geometry-core/not-a-file.h"
        for kind in ("directory", "broken-link"):
            with self.subTest(kind=kind):
                path.mkdir() if kind == "directory" else path.symlink_to(self.root / "absent")
                for function in (original_hash, update._producer_hash):
                    with self.assertRaises(update.ModelError) as caught:
                        function()
                    self.assertEqual(caught.exception.code, "UPDATE_RUNTIME", "L6_PRODUCER_UNREADABLE_SOURCE_REJECTED")
                path.rmdir() if kind == "directory" else path.unlink()

    def test_07_vendor_in_ancestor_keeps_original_path_rule(self):
        other = self.root / "vendor/project"
        for name in ("geometry-web/model_update.py", "geometry-web/space_modeling.py", "current_geometry.c", "geometry-core/ignored.h"):
            self.put("vendor/project/" + name)
        with mock.patch.object(update, "ROOT", other), mock.patch.object(update, "__file__", str(other / "geometry-web/model_update.py")), mock.patch.object(update.source_closure, "source_paths", return_value=[]):
            self.assertEqual(update._producer_hash(), original_hash(), "L6_PRODUCER_ANCESTOR_VENDOR_RULE")

    def test_08_audit_collector_nested_and_exception_safe(self):
        with scans() as outer:
            with scans() as inner:
                list(os.scandir(self.root))
            self.assertEqual(outer, inner)
            list(os.scandir(self.root))
        self.assertEqual(len(outer), 2)
        self.assertEqual(len(inner), 1)
        try:
            with scans():
                raise RuntimeError("fixture")
        except RuntimeError:
            pass
        self.assertFalse(_SCANDIR_SINKS, "L6_AUDIT_SCOPE_CLEANUP")


def benchmark():
    case = ProducerWalkTests()
    case.setUp()
    try:
        for index in range(128):
            case.put("geometry-web/vendor/p%d/deep/ignored.h" % index)
        output = {"kind": "synthetic traversal; not runner wall estimate", "python": sys.version, "samples": 7}
        for name, function in (("base", original_hash), ("candidate", update._producer_hash)):
            values = []
            for _ in range(7):
                start = time.perf_counter()
                with scans() as events:
                    digest = function()
                values.append(time.perf_counter() - start)
            output[name] = {"seconds": values, "median_seconds": statistics.median(values), "scandir": len(events),
                            "vendor_scandir": len(in_vendor(events)), "digest": digest}
        print(json.dumps(output, indent=2))
    finally:
        case.doCleanups()


if __name__ == "__main__":
    if sys.argv[1:] == ["--benchmark"]:
        benchmark()
    elif sys.argv[1:] == ["--withdraw", "vendor-traversal"]:
        with mock.patch.object(update, "_producer_hash", original_hash):
            unittest.main(argv=[sys.argv[0]])
    else:
        unittest.main()
