"""Stable test-only import facade; implementation is reference_adapter.py."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    'x5_g_reference_adapter', Path(__file__).with_name('reference_adapter.py'))
_adapter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_adapter)

evaluate = _adapter.evaluate
frozen_cases = _adapter.frozen_cases
geometry_members = _adapter.geometry_members
verify_sources = _adapter.verify_sources
