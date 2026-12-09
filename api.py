from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from .framework import SharedFramework
from .observable import ObservableDict, ObservableList, Transaction
from .pathing import PathLike


class SharedFrameworkAPI:
    """High-level API for interacting with the shared runtime framework.

    This surface exposes the most useful operations across the framework as a single
    queryable API: path resolution, registration, tagging, search, event routing,
    config retrieval, and runtime graph introspection.
    """

    def __init__(self, workspace_root: Optional[str | Path] = None):
        """Create and initialize the shared framework runtime for a workspace root."""
        self.framework = SharedFramework(workspace_root=workspace_root)
        self.framework.initialize({})

    # Path operations
    def normalize_path(self, path: PathLike) -> Tuple[str, ...]:
        """Normalize a path-like value to the canonical tuple representation."""
        return self.framework.path_engine.normalize(path)

    def join_path(self, *parts: PathLike) -> str:
        """Join path parts using the framework path engine semantics."""
        return self.framework.path_engine.join(*parts)

    def resolve_state(self, container: Any, path: PathLike, default: Any = None):
        """Resolve and return the value at `path` from an arbitrary nested container."""
        return self.framework.path_engine.resolve_state(container, path, default)

    def set_state(self, container: Any, path: PathLike, value: Any, create_missing: bool = True):
        """Set a value at `path` in an arbitrary nested container."""
        return self.framework.path_engine.set_state(container, path, value, create_missing=create_missing)

    # Registry operations
    def register_object(self, key: str, obj: Any, *, kind: str = "object", path: Optional[PathLike] = None, tags: Optional[Iterable[str]] = None, **metadata):
        """Register an object in the runtime registry graph."""
        return self.framework.registry.register_object(key, obj, kind=kind, path=path, tags=tags, **metadata)

    def connect(self, source: str, target: str, *, kind: str = "relates_to", **metadata):
        """Create a directed relationship edge between two registry keys."""
        return self.framework.registry.connect(source, target, kind=kind, **metadata)

    def get_neighbors(self, key: str):
        """Return immediate neighboring nodes for a registry key."""
        return self.framework.registry.get_neighbors(key)

    def find_by_tag(self, tag: str):
        """Find registry objects associated with a tag."""
        return self.framework.registry.find_by_tag(tag)

    def find_by_path(self, path: PathLike):
        """Find registry objects associated with a normalized path."""
        return self.framework.registry.find_by_path(path)

    # Tagging/meta operations
    def tag(self, target: Any, tag: str, *, value: Any = None, source: Optional[str] = None, weight: float = 1.0, **metadata):
        """Attach a metadata tag to a target object or value."""
        return self.framework.meta_engine.tag(target, tag, value=value, source=source, weight=weight, **metadata)

    def classify(self, target: Any, **classification):
        """Apply a classification payload to a target and return resolved tags."""
        self.framework.meta_engine.classify(target, **classification)
        return self.framework.meta_engine.resolve_tags_for_object(target)

    def search_by_tag(self, tag: str):
        """Search metadata/tag engine index by tag name."""
        return self.framework.meta_engine.search_by_tag(tag)

    def register_tag(self, tag: str, **metadata):
        """Register a framework-level tag and mirror it into runtime state/registry."""
        return self.framework.register_tag(tag, **metadata)

    def register_path(self, name: str, path: str | Path):
        """Register a named filesystem path in the framework path registries."""
        return self.framework.register_path(name, path)

    # Event operations
    def subscribe(self, path: PathLike, callback: Callable, *, event_name: Optional[str] = None, predicate: Optional[Callable] = None):
        """Subscribe to path-scoped framework events."""
        return self.framework.event_bus.subscribe(path, callback, event_name=event_name, predicate=predicate)

    def emit(self, event_name: str, payload: Optional[Dict[str, Any]] = None, *, path: PathLike = (), source: Any = None, meta: Optional[Dict[str, Any]] = None):
        """Emit a structured framework event."""
        return self.framework.event_bus.emit(event_name, payload, path=path, source=source, meta=meta)

    # Config operations
    def load_config(self, defaults: Optional[Dict[str, Any]] = None):
        """Load config from defaults + persisted config files."""
        return self.framework.config.load(defaults)

    def save_config(self):
        """Persist the current framework config state to disk."""
        return self.framework.save_config()

    def get_config(self, key: str, default: Any = None):
        """Return a config value by key with optional fallback."""
        return self.framework.config.get(key, default)

    def set_config(self, key: str, value: Any):
        """Set a config key to a value in memory."""
        return self.framework.config.set(key, value)

    # Logging operations
    def configure_logging(self, profile: Optional[str] = None, level: Optional[str] = None, **overrides):
        """Configure the dynamic logging system profile, level, and optional overrides."""
        return self.framework.configure_logging(profile=profile, level=level, **overrides)

    def set_logging_profile(self, profile: str):
        """Set logging profile (normal, production, inspect, developer, kitchen_sink)."""
        return self.framework.configure_logging(profile=profile)

    def set_logging_level(self, level: str):
        """Set the global logging level for log routing and filtering."""
        return self.framework.configure_logging(level=level)

    def register_log_sink(self, name: str, sink_callable: Callable[[Dict[str, Any]], None], *, enabled: bool = True, level: str = "INFO"):
        """Register a custom log sink callable."""
        self.framework.logging_manager.register_sink(name, sink_callable, enabled=enabled, level=level)

    def set_file_sink_retry_policy(
        self,
        *,
        max_attempts: int = 3,
        initial_backoff_ms: int = 25,
        multiplier: float = 2.0,
        max_backoff_ms: int = 250,
    ) -> Dict[str, Any]:
        """Set retry/backoff policy for file sink writes on transient filesystem failures."""
        return self.framework.set_file_sink_retry_policy(
            max_attempts=max_attempts,
            initial_backoff_ms=initial_backoff_ms,
            multiplier=multiplier,
            max_backoff_ms=max_backoff_ms,
        )

    def unregister_log_sink(self, name: str):
        """Unregister a previously registered custom sink by name."""
        self.framework.logging_manager.unregister_sink(name)

    def add_log_tags(self, *tags: str) -> List[str]:
        """Add default logging tags applied to emitted records."""
        return self.framework.logging_manager.add_tags(*tags)

    def remove_log_tags(self, *tags: str) -> List[str]:
        """Remove default logging tags."""
        return self.framework.logging_manager.remove_tags(*tags)

    def set_log_categories(self, *categories: str) -> List[str]:
        """Set default logging categories applied to emitted records."""
        return self.framework.logging_manager.set_categories(*categories)

    def add_log_context(self, **fields):
        """Add persistent context fields to the current execution logging context."""
        self.framework.logging_manager.add_context(**fields)

    def clear_log_context(self, *keys: str):
        """Clear specific context keys, or all context when no keys are provided."""
        self.framework.logging_manager.clear_context(*keys)

    def with_log_context(self, **fields):
        """Return a context manager that temporarily augments logging context fields."""
        return self.framework.logging_manager.with_context(**fields)

    def with_log_transaction(self, txn_id: Optional[str] = None):
        """Return a context manager that sets transaction id for emitted logs."""
        return self.framework.logging_manager.with_transaction(txn_id)

    def set_log_omit_rules(self, **rules):
        """Set omit rules for modules/classes/methods/patterns in logging."""
        return self.framework.logging_manager.set_omit_rules(**rules)

    def set_log_redaction_rules(self, **rules):
        """Set redaction rules for sensitive fields and patterns."""
        return self.framework.logging_manager.set_redaction_rules(**rules)

    def set_log_filters(
        self,
        *,
        required: Optional[List[str]] = None,
        optional: Optional[List[str]] = None,
        event_patterns: Optional[List[str]] = None,
        tag_patterns: Optional[List[str]] = None,
        regex: bool = False,
    ):
        """Set required/optional tag filters and event/tag pattern filters."""
        return self.framework.logging_manager.set_filters(
            required=required,
            optional=optional,
            event_patterns=event_patterns,
            tag_patterns=tag_patterns,
            regex=regex,
        )

    def get_logging_config(self) -> Dict[str, Any]:
        """Return active logging configuration after profile/override resolution."""
        return self.framework.logging_manager.get_config()

    def get_log_buffer(self, limit: int = 200) -> List[Dict[str, Any]]:
        """Return the latest in-memory log records from the bounded ring buffer."""
        return self.framework.logging_manager.get_buffer(limit=limit)

    def log_event(
        self,
        event_name: str,
        *,
        level: str = "INFO",
        message: str = "",
        tags: Optional[List[str]] = None,
        category: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
        event_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        txn_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Emit a structured logging record and route it through configured sinks."""
        categories = [category] if category else None
        return self.framework.log_event(
            event_name,
            level=level,
            message=message,
            tags=tags,
            categories=categories,
            data=data,
            event_id=event_id,
            correlation_id=correlation_id,
            txn_id=txn_id,
            context=context,
        )

    def log_call(
        self,
        func: Optional[Callable] = None,
        *,
        event_name: Optional[str] = None,
        level: str = "INFO",
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        include_args: Optional[bool] = None,
        include_return: Optional[bool] = None,
        include_call_path: Optional[bool] = None,
        include_state: Optional[bool] = None,
        include_timing: bool = True,
        include_exceptions: bool = True,
        expected_types: Optional[Dict[str, Any]] = None,
        sink_targets: Optional[List[str]] = None,
        event_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        txn_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ):
        """Log function, method, or class initializer calls."""
        return self.framework.logging_manager.log_call(
            func,
            event_name=event_name,
            level=level,
            category=category,
            tags=tags,
            include_args=include_args,
            include_return=include_return,
            include_call_path=include_call_path,
            include_state=include_state,
            include_timing=include_timing,
            include_exceptions=include_exceptions,
            expected_types=expected_types,
            sink_targets=sink_targets,
            event_id=event_id,
            correlation_id=correlation_id,
            txn_id=txn_id,
            context=context,
        )

    # Search/index operations
    def index_search_text(self, key: str, text: str, **metadata):
        """Index searchable text and associated metadata in the runtime search index."""
        return self.framework.index_search_text(key, text, **metadata)

    def search(self, query: str, include_metadata: bool = False):
        """Search indexed text entries using the framework search index."""
        return self.framework.search(query, include_metadata=include_metadata)

    # Regex synthesis operations
    def synthesize_regex(self, example: str) -> str:
        """Infer a regex pattern from a single representative string example."""
        return self.framework.synthesize_regex(example)

    def regex_from_examples(self, examples: List[str]) -> str:
        """Infer a generalized regex pattern from multiple example strings."""
        return self.framework.regex_from_examples(examples)

    # JSON shape operations
    def build_json_shape(
        self,
        data: Any,
        *,
        max_depth: int = 6,
        samples: int = 3,
        key_sample_limit: int = 3,
        depth_limits: Optional[Dict[int, int]] = None,
        path_limits: Optional[Dict[str, int]] = None,
        include_paths: Optional[List[str]] = None,
    ):
        """Build a compact structural shape summary from in-memory JSON-like data."""
        return self.framework.build_json_shape(
            data,
            max_depth=max_depth,
            samples=samples,
            key_sample_limit=key_sample_limit,
            depth_limits=depth_limits,
            path_limits=path_limits,
            include_paths=include_paths,
        )

    def build_json_shape_from_file(
        self,
        json_path: str | Path,
        *,
        max_depth: int = 6,
        samples: int = 3,
        key_sample_limit: int = 3,
        depth_limits: Optional[Dict[int, int]] = None,
        path_limits: Optional[Dict[str, int]] = None,
        include_paths: Optional[List[str]] = None,
    ):
        """Build a compact structural shape summary from a JSON file."""
        return self.framework.build_json_shape_from_file(
            json_path,
            max_depth=max_depth,
            samples=samples,
            key_sample_limit=key_sample_limit,
            depth_limits=depth_limits,
            path_limits=path_limits,
            include_paths=include_paths,
        )

    def build_merged_json_shape(
        self,
        folder: str | Path,
        *,
        pattern: str = "*.json",
        max_depth: int = 8,
        samples: int = 3,
        key_sample_limit: int = 3,
        depth_limits: Optional[Dict[int, int]] = None,
        path_limits: Optional[Dict[str, int]] = None,
        include_paths: Optional[List[str]] = None,
        recursive: bool = True,
    ):
        """Build a merged shape summary across JSON files in a folder."""
        return self.framework.build_merged_json_shape(
            folder,
            pattern=pattern,
            max_depth=max_depth,
            samples=samples,
            key_sample_limit=key_sample_limit,
            depth_limits=depth_limits,
            path_limits=path_limits,
            include_paths=include_paths,
            recursive=recursive,
        )

    # Observable state operations
    def get_state(self):
        """Return the live observable state container."""
        return self.framework.state

    def get_state_plain(self) -> Any:
        """Return a plain deep representation of state for serialization/debugging."""
        return self.framework.state.to_plain()

    def set_state_root(self, key: str, value: Any):
        """Set a top-level key on observable state and emit state notifications."""
        self.framework.state[key] = value
        return value

    def on_state(
        self,
        callback: Callable,
        *,
        event_type: Optional[str] = None,
        key: Any = None,
        condition: Optional[Callable] = None,
        bubbles: bool = True,
    ):
        """Register an observable state listener and return its listener handle."""
        return self.framework.state.add_listener(
            callback,
            event_type=event_type,
            key=key,
            condition=condition,
            bubbles=bubbles,
        )

    def off_state(self, listener_or_callback: Any) -> None:
        """Remove an observable state listener by listener handle or callback."""
        if callable(listener_or_callback):
            self.framework.state.remove_listener_by_callback(listener_or_callback)
            return
        self.framework.state.remove_listener(listener_or_callback)

    def pause_state_events(self, *, batch: bool = True):
        """Pause observable state notifications in a context manager."""
        return self.framework.state.pause_events(batch=batch)

    def state_transaction(self, txn_id: Optional[str] = None):
        """Create a transaction context to tag subsequent state events."""
        return Transaction(txn_id)

    def create_observable_dict(self, initial: Optional[Dict[str, Any]] = None) -> ObservableDict:
        """Create a new ObservableDict for caller-managed reactive state."""
        return ObservableDict(initial or {})

    def create_observable_list(self, iterable: Optional[Iterable[Any]] = None) -> ObservableList:
        """Create a new ObservableList for caller-managed reactive collections."""
        return ObservableList(iterable or [])

    # Snapshot/export
    def graph_snapshot(self):
        """Return the current runtime graph snapshot as a dictionary."""
        return self.framework.registry.to_dict()

    def export_graph(self, export_path: str | Path):
        """Export the current runtime graph snapshot to a JSON file."""
        return self.framework.registry.export_json(export_path)

    def __getitem__(self, key):
        """Get a top-level state value using index syntax."""
        return self.framework.state[key]

    def __setitem__(self, key, value):
        """Set a top-level state value using index syntax."""
        self.framework.state[key] = value
        return value


__all__ = ["SharedFrameworkAPI"]
