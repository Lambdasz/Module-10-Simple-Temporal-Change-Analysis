"""Backward-compatible shim ke src.pure.module_contracts."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.pure.module_contracts import (
        DEFAULT_PLUGINS,
        Module1Session,
        PluginSessionResult,
        SessionImage,
        build_module3_layer_payload,
        build_module11_summary_payload,
        execute_plugins_per_session,
        normalize_module1_session,
        normalize_module2_session_result,
        request_sessions_from_module1,
    )
else:
    from .pure.module_contracts import (
        DEFAULT_PLUGINS,
        Module1Session,
        PluginSessionResult,
        SessionImage,
        build_module3_layer_payload,
        build_module11_summary_payload,
        execute_plugins_per_session,
        normalize_module1_session,
        normalize_module2_session_result,
        request_sessions_from_module1,
    )

__all__ = [
    "DEFAULT_PLUGINS",
    "Module1Session",
    "PluginSessionResult",
    "SessionImage",
    "build_module3_layer_payload",
    "build_module11_summary_payload",
    "execute_plugins_per_session",
    "normalize_module1_session",
    "normalize_module2_session_result",
    "request_sessions_from_module1",
]
