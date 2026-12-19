"""Historical import seam for the native process owner in geometry_app."""
from contextlib import contextmanager
from contextvars import ContextVar
import os
from . import _host
from geometry_app import model_native as _native
from geometry_app.model_native import (
    _adapter_command, _build_adapter, startup_base_transport, subprocess, sys,
)

_SPACE_SOURCE_SESSION = ContextVar("space_source_session", default=None)


@contextmanager
def space_source_session():
    """One preview may reuse one complete, immutable native source candidate."""
    token = _SPACE_SOURCE_SESSION.set({})
    try:
        yield
    finally:
        _SPACE_SOURCE_SESSION.reset(token)


def load_base(scene_text: str, executable=None) -> dict:
    # Keep explicit historical patch points; process and protocol code live in H.
    return _native.load_base(scene_text, executable, builder=_build_adapter,
                             command_builder=_adapter_command)


def load_candidate(scene_text: str, executable=None, *, provider=None):
    """Use complete typed sources while retaining the historical transport seams."""
    from geometry_woodworking.model_policy import SpacePanelFillModelProvider
    session = _SPACE_SOURCE_SESSION.get()
    cacheable = session is not None and type(provider) is SpacePanelFillModelProvider
    if cacheable:
        program = executable or os.environ.get("GEOMETRY_MODEL_BASE") or _build_adapter()
        distro = (os.environ.get("GEOMETRY_MODEL_BASE_WSL_DISTRO")
                  if sys.platform == "win32" and executable is None else None)
        key = (scene_text, str(program), distro, provider.identity, provider.source_capabilities)
        if session.get("key") == key:
            current = _native._execution_identity(program, wsl_distro=distro)
            if session["candidate"].execution_identity == current:
                return session["candidate"]
        # Bounded to one entry. A new source or runtime always invokes C and
        # all strict graph/face checks; no stale candidate survives a miss.
        session.clear()
    candidate = _native.load_candidate(scene_text, executable, builder=_build_adapter,
                                       command_builder=_adapter_command, provider=provider)
    if cacheable:
        session.update(key=key, candidate=candidate)
    return candidate


def load_space_base(scene_text: str, executable=None):
    """D63 producer admission; retain ordinary source replay byte-for-byte."""
    from .common import PANEL_FILL_CAPABILITY, scene_required_capabilities
    if PANEL_FILL_CAPABILITY not in scene_required_capabilities(scene_text):
        return load_base(scene_text, executable)
    from geometry_woodworking.model_policy import SpacePanelFillModelProvider
    # This first normalization has a distinct original input hash. Keep it
    # outside the package session, whose key is the full canonical scene.
    return _native.load_candidate(scene_text, executable, builder=_build_adapter,
        command_builder=_adapter_command, provider=SpacePanelFillModelProvider()).legacy_snapshot
