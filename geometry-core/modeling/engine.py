"""Compatibility entry point for the explicitly assembled host/K/W runtime."""
from . import _host
from geometry_app.bootstrap import default_provider
from geometry_app.model_runtime import ModelingRuntime
from geometry_app.model_geometry import prefix as _prefix

# Keep the public executor capability tuple while the policy lives in W.
CAPABILITIES = default_provider().capabilities


def evaluate(definitions, request, *, capabilities=None, max_cells=200000,
             base_executable=None, space_panel_fill=False):
    from .base import load_candidate
    provider = default_provider()
    loader = load_candidate
    if space_panel_fill:
        from geometry_woodworking.model_policy import SpacePanelFillModelProvider
        provider = SpacePanelFillModelProvider()
        loader = lambda scene, executable=None: load_candidate(scene, executable, provider=provider)
    runtime = ModelingRuntime(provider=provider, native_loader=loader,
                              source_graph=True, native_box_mesh=space_panel_fill)
    return runtime.evaluate(definitions, request, capabilities=capabilities,
                            max_cells=max_cells, base_executable=base_executable)
