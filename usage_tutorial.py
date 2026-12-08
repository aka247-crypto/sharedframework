from __future__ import annotations

from typing import Any, Dict, List

from .api import SharedFrameworkAPI
from .implementation_guide import ImplementationGuide
from .observable import ObservableDict, ObservableList


class SharedFrameworkTutorial:
    """Reference tutorial for using the shared framework.

    This module is intended to give developers a direct, practical entry point for using
    the framework without reading every low-level implementation file.
    """

    @staticmethod
    def quick_start() -> str:
        return """
from shared_framework import SharedFrameworkAPI

api = SharedFrameworkAPI("C:/development/shared_framework")

# 1) Register a runtime object with a path
api.register_object("config", {"theme": "dark"}, kind="config", path="config", tags={"config", "runtime"})

# 2) Register a tag and classification
api.tag("config", "config_runtime", source="tutorial", weight=1.0, purpose="runtime settings")

# 3) Subscribe to path-based updates
api.subscribe("config", lambda event: print(event.name, event.payload), event_name="config_changed")

# 4) Emit an event
api.emit("config_changed", {"theme": "light"}, path="config", source="tutorial")

# 5) Resolve nested state path
print(api.resolve_state({"config": {"theme": "dark"}}, "config.theme"))

# 6) Observe framework state changes
listener = api.on_state(lambda event: print(event.type, event.path), event_type="set", bubbles=True)

# 7) Use transaction and batched state updates
with api.state_transaction("quick-start"):
    with api.pause_state_events(batch=True):
        api.set_state_root("runtime_status", "starting")
        api["runtime_status"] = "ready"

api.off_state(listener)

# 8) Create standalone observable containers
payload = api.create_observable_dict({"values": api.create_observable_list([1, 2])})
payload["values"].append(3)
print(payload.to_plain())
"""

    @staticmethod
    def framework_overview() -> Dict[str, List[str]]:
        return {
            "core_building_blocks": [
                "PathEngine: canonical path identity and traversal",
                "MetaTagEngine: tags and conceptual metadata",
                "EventBus: path-aware event routing and bubbling",
                "ObservableStateMixin: nested change listeners",
                "ConfigManager: defaults + merge + persistence",
                "RuntimeRegistry: graph relationships and searchability",
            ],
            "common_workflows": [
                "State-driven UIs and observable nested settings",
                "Workspace metadata + file indexing + tag lookup",
                "Config-driven tools and user preference preservation",
                "Runtime graph introspection for debugging and feature discovery",
            ],
        }

    @staticmethod
    def use_cases() -> Dict[str, str]:
        return {
            "workspace_meta_model": "Use the framework to represent state, paths, documents, and runtime entities as a unified graph.",
            "config_runtime": "Use config defaults and persistent metadata so user preferences survive application sessions.",
            "reactive_state": "Use observable state and events to drive UIs, watchers, or tool state changes reactively.",
            "project_exploration": "Use tags + graph edges to search for conceptual patterns across project modules and runtime artifacts.",
            "workspace_project_integration": "Register each project folder and Python module as graph nodes so a multi-project workspace can be queried by config, state, tags, and runtime relationships.",
            "future_project_bootstrap": "Bootstrap new projects with pre-wired runtime, config, event, registry, and dashboard entry points so shared capabilities are available from day one.",
            "regex_synthesis": "Generate regex patterns from one or many examples for lightweight token extraction and input validation tooling.",
            "json_shape_analysis": "Summarize JSON structure from files or folders to inspect schema quickly and detect schema drift across datasets.",
            "event_driven_logging": "Capture structured logs through the framework event/state model with profiles, redaction, and sinks.",
        }

    @staticmethod
    def command_reference() -> Dict[str, str]:
        return {
            "normalize_path": "Convert a nested object or file path to a canonical tuple representation.",
            "resolve_state": "Traverse nested state and return the value at a path.",
            "tag": "Attach tags and metadata to an object, path, or runtime node.",
            "subscribe": "Register a callback for event delivery on a path and optional event name.",
            "emit": "Deliver a structured event to subscribers.",
            "register_object": "Add a runtime object to the graph with metadata and path information.",
            "connect": "Link two graph nodes with a relationship.",
            "load_config": "Load configuration with defaults and user overrides merged in.",
            "search": "Query runtime search index content.",
            "get_state": "Return the live observable root state container.",
            "get_state_plain": "Return a plain deep copy-friendly representation of observable state.",
            "set_state_root": "Set a top-level framework state key and trigger observable notifications.",
            "on_state": "Attach a listener for framework observable state events.",
            "off_state": "Detach an observable listener by handle or callback.",
            "pause_state_events": "Batch/suppress emitted state notifications inside a context manager.",
            "state_transaction": "Tag state events with a transaction id inside a context manager.",
            "create_observable_dict": "Create a standalone ObservableDict container.",
            "create_observable_list": "Create a standalone ObservableList container.",
            "configure_logging": "Configure logging profile, level, sinks, filters, and context behavior.",
            "set_logging_profile": "Switch between normal, production, inspect, developer, and kitchen_sink logging profiles.",
            "set_logging_level": "Set global minimum logging level.",
            "register_log_sink": "Attach a custom sink callable for structured log records.",
            "set_log_omit_rules": "Suppress logs by module/class/method/pattern rules.",
            "set_log_redaction_rules": "Redact sensitive keys/patterns from records before routing.",
            "set_log_filters": "Apply required/optional tag filters and event/tag pattern matching.",
            "log_event": "Emit a structured logging record manually.",
            "log_call": "Decorator for logging function calls with optional args/return capture.",
            "get_log_buffer": "Read latest records from the in-memory bounded log buffer.",
            "synthesize_regex": "Infer a regex pattern from a single representative example string.",
            "regex_from_examples": "Infer a generalized regex pattern from multiple example strings.",
            "build_json_shape_from_file": "Inspect a JSON file and return a compact structural shape summary.",
            "build_merged_json_shape": "Inspect a folder of JSON files and return merged schema and consistency details.",
        }

    @staticmethod
    def observable_patterns() -> Dict[str, str]:
        return {
            "api_managed_state": "Use api.on_state + api.set_state_root when state belongs to the shared runtime.",
            "standalone_containers": "Use create_observable_dict/list or ObservableDict/ObservableList directly for local domain models.",
            "batched_updates": "Wrap coordinated writes in api.pause_state_events(batch=True) to emit one batch event.",
            "transaction_tracing": "Wrap workflows in api.state_transaction('id') to correlate downstream listeners.",
            "bridge_pattern": "Observe local containers and emit path-scoped framework events for cross-module consumers.",
        }

    @staticmethod
    def checklist() -> List[str]:
        return [
            "Choose a consistent path shape before creating runtime objects or file aliases.",
            "Keep tags high-signal and stable; use metadata for nuance.",
            "Use path-aware subscriptions when event fanout can get large.",
            "Prefer explicit defaults and safe fallback behavior for config files.",
            "Use the registry as a relationship map, not as the source of truth for business state.",
        ]

    @staticmethod
    def tutorial_summary() -> Dict[str, Any]:
        summary = ImplementationGuide.framework_summary()
        summary["quick_start"] = SharedFrameworkTutorial.quick_start()
        summary["usage_examples"] = SharedFrameworkTutorial.use_cases()
        summary["command_reference"] = SharedFrameworkTutorial.command_reference()
        summary["observable_patterns"] = SharedFrameworkTutorial.observable_patterns()
        summary["checklist"] = SharedFrameworkTutorial.checklist()
        return summary


__all__ = ["SharedFrameworkTutorial"]
