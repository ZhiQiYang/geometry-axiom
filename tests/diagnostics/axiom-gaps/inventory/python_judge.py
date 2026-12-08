"""Run an existing unittest file, preserving raw output and structured failures."""
import importlib.util
import json
from pathlib import Path
import sys
import unittest

path, receipt = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(path.parent))
spec = importlib.util.spec_from_file_location(path.stem, path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

class Result(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.events = []
    def addFailure(self, test, err):
        self.events.append({'name':test.id(),'type':'failure','exception':err[0].__name__,'message':str(err[1])})
        super().addFailure(test, err)
    def addError(self, test, err):
        self.events.append({'name':test.id(),'type':'error','exception':err[0].__name__,'message':str(err[1])})
        super().addError(test, err)
    def addSubTest(self, test, subtest, err):
        if err:
            self.events.append({'name':subtest.id(),'type':'failure' if issubclass(err[0],AssertionError) else 'error',
                                'exception':err[0].__name__,'message':str(err[1])})
        super().addSubTest(test, subtest, err)

suite = unittest.defaultTestLoader.loadTestsFromModule(module)
if len(sys.argv) > 3:
    suite = unittest.defaultTestLoader.loadTestsFromNames(sys.argv[3:], module)
result = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(suite)
receipt.write_text(json.dumps({'run':result.testsRun,'failures':len(result.failures),
  'errors':len(result.errors),'skips':len(result.skipped),'events':result.events},ensure_ascii=False,indent=2)+'\n')
raise SystemExit(0 if result.wasSuccessful() else 1)
