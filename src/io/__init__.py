"""Lapisan I/O & Side-Effects Module 10 (terpisah penuh dari src/pure)."""

from .cli_renderer import display_analytical_results, visualize_changes
from .json_loader import (
    DEFAULT_MODULE1_PATH,
    DEFAULT_MODULE2_PATH,
    PROJECT_ROOT,
    create_json_plugin_executor,
    create_json_session_provider,
    load_json_file,
    save_json_file,
)
from .platform_connector import (
    create_platform_plugin_executor,
    create_platform_session_provider,
    create_sqlite_plugin_executor,
    create_sqlite_session_provider,
    detect_platform_root,
    discover_platform_sessions,
    load_platform_spatial_results,
)
from .ui_server import create_server, handle_analyze_request, serve_ui

__all__ = [
    "DEFAULT_MODULE1_PATH",
    "DEFAULT_MODULE2_PATH",
    "PROJECT_ROOT",
    "create_json_plugin_executor",
    "create_json_session_provider",
    "create_platform_plugin_executor",
    "create_platform_session_provider",
    "create_server",
    "create_sqlite_plugin_executor",
    "create_sqlite_session_provider",
    "detect_platform_root",
    "discover_platform_sessions",
    "display_analytical_results",
    "handle_analyze_request",
    "load_json_file",
    "load_platform_spatial_results",
    "save_json_file",
    "serve_ui",
    "visualize_changes",
]
