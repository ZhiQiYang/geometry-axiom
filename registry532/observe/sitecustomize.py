"""Timing only. The diagnostics run the normal unittest methods and report output."""
import functools
import json
import os
import sys
import time
import unittest

def instrument():
    if not sys.argv[0].endswith("native_registry_contract_check.py"):
        return
    log = os.environ["R532_TIMELINE"]
    def event(phase, label):
        with open(log, "a") as stream:
            stream.write(json.dumps({"at": time.time(), "phase": phase, "name": label}) + "\n")
    def wrap(fn, label):
        @functools.wraps(fn)
        def timed(*args, **kwargs):
            event("start", label)
            try:
                return fn(*args, **kwargs)
            finally:
                event("stop", label)
        return timed
    real_run = unittest.TextTestRunner.run
    def run(runner, suite):
        test = sys.modules["__main__"].NativeRegistryContract
        for label in ["setUpClass", "tearDownClass"]:
            setattr(test, label, classmethod(wrap(test.__dict__[label].__func__, label)))
        for label in ["setUp"] + unittest.defaultTestLoader.getTestCaseNames(test):
            setattr(test, label, wrap(getattr(test, label), label))
        registry = sys.modules["native_registry"]
        for label in ["migrate", "_legacy_base_sources", "legacy_execution_from_git", "_legacy_export", "verify_ci_sources"]:
            setattr(registry, label, wrap(getattr(registry, label), label))
        event("start", "22 tests")
        try:
            return real_run(runner, suite)
        finally:
            event("stop", "22 tests")
    unittest.TextTestRunner.run = run
instrument()
