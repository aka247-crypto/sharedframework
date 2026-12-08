from __future__ import annotations

import contextlib
import contextvars
import functools
import fnmatch
import inspect
import json
import os
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional


_log_context_var: contextvars.ContextVar[Dict[str, Any]] = contextvars.ContextVar(
    "shared_framework_log_context", default={}
)
_log_correlation_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "shared_framework_log_correlation_id", default=None
)
_log_txn_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "shared_framework_log_txn_id", default=None
)
_log_suppression_depth_var: contextvars.ContextVar[int] = contextvars.ContextVar(
    "shared_framework_log_suppression_depth", default=0
)
_log_call_path_stack_var: contextvars.ContextVar[tuple[str, ...]] = contextvars.ContextVar(
    "shared_framework_log_call_path", default=()
)


_LEVEL_RANK = {
    "DEBUG": 10,
    "INFO": 20,
    "WARNING": 30,
    "ERROR": 40,
    "CRITICAL": 50,
}


def default_logging_config() -> Dict[str, Any]:
    return {
        "enabled": True,
        "profile": "normal",
        "level": "INFO",
        "sinks": {
            "console": {"enabled": True, "level": "INFO", "json": False},
            "file": {
                "enabled": False,
                "level": "DEBUG",
                "path": "logs/framework.log",
                "json": True,
                "retry": {
                    "max_attempts": 1,
                    "initial_backoff_ms": 0,
                    "multiplier": 2.0,
                    "max_backoff_ms": 250,
                },
            },
        },
        "filters": {
            "required": [],
            "optional": [],
            "events": {"exact": [], "wildcard": [], "regex": []},
            "tags": {"exact": [], "wildcard": [], "regex": []},
        },
        "omit": {
            "modules": [],
            "classes": [],
            "methods": [],
            "types": [],
            "patterns": [],
        },
        "redact": {
            "keys": ["password", "token", "secret", "api_key", "authorization"],
            "patterns": [],
            "types": [],
        },
        "context": {
            "include_args": False,
            "include_return": False,
            "include_call_path": False,
            "include_state_values": False,
        },
        "buffer": {
            "enabled": True,
            "max_bytes": 5 * 1024 * 1024,
        },
        "profiles": {
            "production": {
                "level": "INFO",
                "context": {
                    "include_args": False,
                    "include_return": False,
                    "include_call_path": False,
                    "include_state_values": False,
                },
            },
            "normal": {
                "level": "INFO",
                "context": {
                    "include_args": False,
                    "include_return": False,
                    "include_call_path": False,
                    "include_state_values": False,
                },
            },
            "inspect": {
                "level": "DEBUG",
                "context": {
                    "include_args": True,
                    "include_return": False,
                    "include_call_path": True,
                    "include_state_values": True,
                },
            },
            "developer": {
                "level": "DEBUG",
                "context": {
                    "include_args": True,
                    "include_return": True,
                    "include_call_path": True,
                    "include_state_values": True,
                },
            },
            "kitchen_sink": {
                "level": "DEBUG",
                "context": {
                    "include_args": True,
                    "include_return": True,
                    "include_call_path": True,
                    "include_state_values": True,
                },
            },
        },
    }


@dataclass
class InMemoryLogBuffer:
    max_bytes: int

    def __post_init__(self):
        self.records: List[Dict[str, Any]] = []
        self.current_bytes = 0
        self.dropped_count = 0
        self.dropped_bytes = 0

    def append(self, record: Dict[str, Any]) -> None:
        serialized = json.dumps(record, ensure_ascii=False, default=str)
        record_size = len(serialized.encode("utf-8"))

        if record_size > self.max_bytes:
            self.dropped_count += 1
            self.dropped_bytes += record_size
            return

        while self.records and self.current_bytes + record_size > self.max_bytes:
            old = self.records.pop(0)
            old_size = len(json.dumps(old, ensure_ascii=False, default=str).encode("utf-8"))
            self.current_bytes -= old_size
            self.dropped_count += 1
            self.dropped_bytes += old_size

        self.records.append(record)
        self.current_bytes += record_size

    def snapshot(self, limit: int = 200) -> List[Dict[str, Any]]:
        if limit <= 0:
            return []
        return self.records[-limit:]


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _normalize_level(level: str) -> str:
    value = (level or "INFO").upper()
    return value if value in _LEVEL_RANK else "INFO"


def _level_allowed(record_level: str, sink_level: str) -> bool:
    return _LEVEL_RANK[_normalize_level(record_level)] >= _LEVEL_RANK[_normalize_level(sink_level)]


def _match_any(value: str, *, exact: Iterable[str], wildcard: Iterable[str], regex: Iterable[str]) -> bool:
    if value in set(exact):
        return True
    for pattern in wildcard:
        if fnmatch.fnmatch(value, pattern):
            return True
    for pattern in regex:
        try:
            if re.search(pattern, value):
                return True
        except re.error:
            continue
    return False


class LoggingManager:
    """Event-driven logging manager with configurable sinks, filters, and decorators."""

    def __init__(self, *, workspace_root: Path, event_bus: Any, config: Optional[Dict[str, Any]] = None):
        self.workspace_root = Path(workspace_root)
        self.event_bus = event_bus
        self._custom_sinks: Dict[str, Dict[str, Any]] = {}
        self._tags: List[str] = []
        self._categories: List[str] = []
        self._config = _deep_merge(default_logging_config(), config or {})

        max_bytes = int(self._config.get("buffer", {}).get("max_bytes", 5 * 1024 * 1024))
        self._buffer = InMemoryLogBuffer(max_bytes=max_bytes)

    def get_config(self) -> Dict[str, Any]:
        return self._config

    def configure(self, *, profile: Optional[str] = None, level: Optional[str] = None, overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if overrides:
            self._config = _deep_merge(self._config, overrides)

        selected_profile = profile or self._config.get("profile", "normal")
        self._config["profile"] = selected_profile

        profile_payload = self._config.get("profiles", {}).get(selected_profile, {})
        if profile_payload:
            self._config = _deep_merge(self._config, profile_payload)

        if level:
            self._config["level"] = _normalize_level(level)
        else:
            self._config["level"] = _normalize_level(self._config.get("level", "INFO"))

        max_bytes = int(self._config.get("buffer", {}).get("max_bytes", 5 * 1024 * 1024))
        self._buffer.max_bytes = max_bytes

        return self._config

    def set_profile(self, profile: str) -> Dict[str, Any]:
        return self.configure(profile=profile)

    def set_level(self, level: str) -> Dict[str, Any]:
        return self.configure(level=level)

    def register_sink(self, name: str, sink_callable: Callable[[Dict[str, Any]], None], *, enabled: bool = True, level: str = "INFO") -> None:
        self._custom_sinks[name] = {
            "callable": sink_callable,
            "enabled": enabled,
            "level": _normalize_level(level),
        }

    def unregister_sink(self, name: str) -> None:
        self._custom_sinks.pop(name, None)

    def add_tags(self, *tags: str) -> List[str]:
        for tag in tags:
            if tag and tag not in self._tags:
                self._tags.append(tag)
        return list(self._tags)

    def remove_tags(self, *tags: str) -> List[str]:
        remove = set(tags)
        self._tags = [tag for tag in self._tags if tag not in remove]
        return list(self._tags)

    def set_categories(self, *categories: str) -> List[str]:
        self._categories = [item for item in categories if item]
        return list(self._categories)

    def set_omit_rules(self, **rules: Any) -> Dict[str, Any]:
        self._config.setdefault("omit", {})
        self._config["omit"] = _deep_merge(self._config["omit"], rules)
        return self._config["omit"]

    def set_redaction_rules(self, **rules: Any) -> Dict[str, Any]:
        self._config.setdefault("redact", {})
        self._config["redact"] = _deep_merge(self._config["redact"], rules)
        return self._config["redact"]

    def set_file_sink_retry_policy(
        self,
        *,
        max_attempts: int = 3,
        initial_backoff_ms: int = 25,
        multiplier: float = 2.0,
        max_backoff_ms: int = 250,
    ) -> Dict[str, Any]:
        sinks = self._config.setdefault("sinks", {})
        file_cfg = sinks.setdefault("file", {})
        retry_cfg = file_cfg.setdefault("retry", {})

        retry_cfg["max_attempts"] = max(1, int(max_attempts))
        retry_cfg["initial_backoff_ms"] = max(0, int(initial_backoff_ms))
        retry_cfg["multiplier"] = max(1.0, float(multiplier))
        retry_cfg["max_backoff_ms"] = max(0, int(max_backoff_ms))
        return retry_cfg

    def set_filters(
        self,
        *,
        required: Optional[List[str]] = None,
        optional: Optional[List[str]] = None,
        event_patterns: Optional[List[str]] = None,
        tag_patterns: Optional[List[str]] = None,
        regex: bool = False,
    ) -> Dict[str, Any]:
        filters = self._config.setdefault("filters", {})
        if required is not None:
            filters["required"] = required
        if optional is not None:
            filters["optional"] = optional

        events = filters.setdefault("events", {"exact": [], "wildcard": [], "regex": []})
        if event_patterns is not None:
            if regex:
                events["regex"] = event_patterns
            else:
                events["wildcard"] = event_patterns

        tags = filters.setdefault("tags", {"exact": [], "wildcard": [], "regex": []})
        if tag_patterns is not None:
            if regex:
                tags["regex"] = tag_patterns
            else:
                tags["wildcard"] = tag_patterns

        return filters

    @contextlib.contextmanager
    def with_context(self, **fields: Any):
        current = dict(_log_context_var.get() or {})
        current.update(fields)
        token = _log_context_var.set(current)
        try:
            yield
        finally:
            _log_context_var.reset(token)

    @contextlib.contextmanager
    def with_transaction(self, txn_id: Optional[str] = None):
        token = _log_txn_id_var.set(txn_id or uuid.uuid4().hex)
        try:
            yield _log_txn_id_var.get()
        finally:
            _log_txn_id_var.reset(token)

    def add_context(self, **fields: Any) -> None:
        current = dict(_log_context_var.get() or {})
        current.update(fields)
        _log_context_var.set(current)

    def clear_context(self, *keys: str) -> None:
        if not keys:
            _log_context_var.set({})
            return
        current = dict(_log_context_var.get() or {})
        for key in keys:
            current.pop(key, None)
        _log_context_var.set(current)

    def get_buffer(self, limit: int = 200) -> List[Dict[str, Any]]:
        return self._buffer.snapshot(limit=limit)

    def emit(
        self,
        *,
        event_name: str,
        level: str = "INFO",
        message: str = "",
        operation: Optional[str] = None,
        dispatcher: str = "api",
        source: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None,
        categories: Optional[List[str]] = None,
        data: Optional[Dict[str, Any]] = None,
        event_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        txn_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        include_call_path: Optional[bool] = None,
        args_info: Optional[Dict[str, Any]] = None,
        return_info: Optional[Dict[str, Any]] = None,
        state_info: Optional[Dict[str, Any]] = None,
        error_info: Optional[Dict[str, Any]] = None,
    ) -> str:
        if not self._config.get("enabled", True):
            return ""

        if _log_suppression_depth_var.get() > 0:
            return ""

        log_id = event_id or uuid.uuid4().hex
        now = time.time()
        resolved_level = _normalize_level(level)
        active_context = dict(_log_context_var.get() or {})
        if context:
            active_context.update(context)

        corr_id = correlation_id or _log_correlation_id_var.get()
        txn_value = txn_id or _log_txn_id_var.get()

        record_tags = list(dict.fromkeys((tags or []) + self._tags + active_context.get("tags", [])))
        record_categories = list(
            dict.fromkeys((categories or []) + self._categories + active_context.get("categories", []))
        )

        profile = self._config.get("profile", "normal")
        call_path = list(_log_call_path_stack_var.get() or ())
        allow_call_path = self._config.get("context", {}).get("include_call_path", False)
        if include_call_path is not None:
            allow_call_path = include_call_path
        if not allow_call_path:
            call_path = []

        record = {
            "schema_version": "1.0",
            "log_id": log_id,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now)),
            "level": resolved_level,
            "profile": profile,
            "event_name": event_name,
            "message": message,
            "dispatcher": dispatcher,
            "operation": operation or event_name,
            "source": source or {},
            "txn_id": txn_value,
            "correlation_id": corr_id,
            "parent_log_id": active_context.get("parent_log_id"),
            "tags": record_tags,
            "categories": record_categories,
            "call_path": call_path,
            "args": args_info,
            "return": return_info,
            "state": state_info,
            "error": error_info,
            "routing": {
                "targets": [],
                "matched_filters": [],
                "dropped": False,
                "drop_reason": None,
            },
            "custom": data or {},
            "context": active_context,
        }

        self._apply_redaction(record)
        if not self._record_allowed(record):
            return log_id

        if self._config.get("buffer", {}).get("enabled", True):
            self._buffer.append(record)

        self._route(record)
        self._emit_log_event(record)
        return log_id

    def log_state_change(self, event: Any) -> str:
        include_values = self._config.get("context", {}).get("include_state_values", False)
        state_info = {
            "change_type": getattr(event, "type", None),
            "path": getattr(event, "path", None),
            "old_value_preview": self._preview(getattr(event, "old_value", None)) if include_values else None,
            "new_value_preview": self._preview(getattr(event, "value", None)) if include_values else None,
        }
        return self.emit(
            event_name="state_change",
            level="DEBUG",
            message="Observable state changed",
            operation="observable.state_change",
            dispatcher="state",
            tags=["state"],
            categories=["state"],
            state_info=state_info,
        )

    def log_call(
        self,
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
        """Decorator for logging function/method calls via the logging event pipeline."""

        def decorator(func: Callable):
            func_name = f"{func.__module__}.{func.__qualname__}"
            event_label = event_name or f"call.{func.__name__}"

            if inspect.iscoroutinefunction(func):

                @functools.wraps(func)
                async def async_wrapper(*args: Any, **kwargs: Any):
                    return await self._invoke_logged_async(
                        func,
                        args,
                        kwargs,
                        func_name=func_name,
                        event_label=event_label,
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

                return async_wrapper

            @functools.wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any):
                return self._invoke_logged_sync(
                    func,
                    args,
                    kwargs,
                    func_name=func_name,
                    event_label=event_label,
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

            return sync_wrapper

        return decorator

    def _invoke_logged_sync(
        self,
        func: Callable,
        args: Any,
        kwargs: Any,
        *,
        func_name: str,
        event_label: str,
        level: str,
        category: Optional[str],
        tags: Optional[List[str]],
        include_args: Optional[bool],
        include_return: Optional[bool],
        include_call_path: Optional[bool],
        include_state: Optional[bool],
        include_timing: bool,
        include_exceptions: bool,
        expected_types: Optional[Dict[str, Any]],
        sink_targets: Optional[List[str]],
        event_id: Optional[str],
        correlation_id: Optional[str],
        txn_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ):
        start = time.perf_counter()
        ctx = dict(context or {})
        stack = tuple(_log_call_path_stack_var.get() or ()) + (func_name,)
        token = _log_call_path_stack_var.set(stack)
        call_path_enabled = self._resolve_toggle(include_call_path, "include_call_path")
        try:
            args_enabled = self._resolve_toggle(include_args, "include_args")
            return_enabled = self._resolve_toggle(include_return, "include_return")

            args_info = None
            if args_enabled:
                args_info = self._build_args_info(func, args, kwargs, expected_types)

            result = func(*args, **kwargs)

            duration_ms = round((time.perf_counter() - start) * 1000.0, 3) if include_timing else None
            return_info = None
            if return_enabled:
                return_info = {
                    "enabled": True,
                    "type": type(result).__name__,
                    "value_preview": self._preview(result),
                }

            self.emit(
                event_name=event_label,
                level=level,
                message=f"Call succeeded: {func_name}",
                operation=func_name,
                dispatcher="decorator",
                source=self._source_from_callable(func),
                tags=(tags or []) + (["decorator"] if "decorator" not in (tags or []) else []),
                categories=[category] if category else [],
                data={"duration_ms": duration_ms, "sink_targets": sink_targets, "include_state": include_state},
                event_id=event_id,
                correlation_id=correlation_id,
                txn_id=txn_id,
                context=ctx,
                include_call_path=call_path_enabled,
                args_info=args_info,
                return_info=return_info,
            )
            return result
        except Exception as exc:
            if include_exceptions:
                duration_ms = round((time.perf_counter() - start) * 1000.0, 3) if include_timing else None
                self.emit(
                    event_name=f"{event_label}.error",
                    level="ERROR",
                    message=f"Call failed: {func_name}",
                    operation=func_name,
                    dispatcher="decorator",
                    source=self._source_from_callable(func),
                    tags=(tags or []) + ["error"],
                    categories=[category] if category else [],
                    data={"duration_ms": duration_ms},
                    event_id=event_id,
                    correlation_id=correlation_id,
                    txn_id=txn_id,
                    context=ctx,
                    include_call_path=call_path_enabled,
                    error_info={"type": type(exc).__name__, "message": str(exc)},
                )
            raise
        finally:
            _log_call_path_stack_var.reset(token)

    async def _invoke_logged_async(
        self,
        func: Callable,
        args: Any,
        kwargs: Any,
        *,
        func_name: str,
        event_label: str,
        level: str,
        category: Optional[str],
        tags: Optional[List[str]],
        include_args: Optional[bool],
        include_return: Optional[bool],
        include_call_path: Optional[bool],
        include_state: Optional[bool],
        include_timing: bool,
        include_exceptions: bool,
        expected_types: Optional[Dict[str, Any]],
        sink_targets: Optional[List[str]],
        event_id: Optional[str],
        correlation_id: Optional[str],
        txn_id: Optional[str],
        context: Optional[Dict[str, Any]],
    ):
        start = time.perf_counter()
        ctx = dict(context or {})
        stack = tuple(_log_call_path_stack_var.get() or ()) + (func_name,)
        token = _log_call_path_stack_var.set(stack)
        call_path_enabled = self._resolve_toggle(include_call_path, "include_call_path")
        try:
            args_enabled = self._resolve_toggle(include_args, "include_args")
            return_enabled = self._resolve_toggle(include_return, "include_return")

            args_info = None
            if args_enabled:
                args_info = self._build_args_info(func, args, kwargs, expected_types)

            result = await func(*args, **kwargs)

            duration_ms = round((time.perf_counter() - start) * 1000.0, 3) if include_timing else None
            return_info = None
            if return_enabled:
                return_info = {
                    "enabled": True,
                    "type": type(result).__name__,
                    "value_preview": self._preview(result),
                }

            self.emit(
                event_name=event_label,
                level=level,
                message=f"Call succeeded: {func_name}",
                operation=func_name,
                dispatcher="decorator",
                source=self._source_from_callable(func),
                tags=(tags or []) + (["decorator"] if "decorator" not in (tags or []) else []),
                categories=[category] if category else [],
                data={"duration_ms": duration_ms, "sink_targets": sink_targets, "include_state": include_state},
                event_id=event_id,
                correlation_id=correlation_id,
                txn_id=txn_id,
                context=ctx,
                include_call_path=call_path_enabled,
                args_info=args_info,
                return_info=return_info,
            )
            return result
        except Exception as exc:
            if include_exceptions:
                duration_ms = round((time.perf_counter() - start) * 1000.0, 3) if include_timing else None
                self.emit(
                    event_name=f"{event_label}.error",
                    level="ERROR",
                    message=f"Call failed: {func_name}",
                    operation=func_name,
                    dispatcher="decorator",
                    source=self._source_from_callable(func),
                    tags=(tags or []) + ["error"],
                    categories=[category] if category else [],
                    data={"duration_ms": duration_ms},
                    event_id=event_id,
                    correlation_id=correlation_id,
                    txn_id=txn_id,
                    context=ctx,
                    include_call_path=call_path_enabled,
                    error_info={"type": type(exc).__name__, "message": str(exc)},
                )
            raise
        finally:
            _log_call_path_stack_var.reset(token)

    def _resolve_toggle(self, explicit: Optional[bool], config_key: str) -> bool:
        if explicit is not None:
            return explicit
        return bool(self._config.get("context", {}).get(config_key, False))

    def _source_from_callable(self, func: Callable) -> Dict[str, Any]:
        source = {
            "module": getattr(func, "__module__", None),
            "class": None,
            "function": getattr(func, "__name__", None),
            "file": None,
            "line": None,
        }
        try:
            source["file"] = inspect.getsourcefile(func)
            _, line = inspect.getsourcelines(func)
            source["line"] = line
        except (OSError, TypeError):
            pass

        qualname = getattr(func, "__qualname__", "")
        if "." in qualname:
            source["class"] = qualname.split(".")[0]
        return source

    def _build_args_info(
        self,
        func: Callable,
        args: Any,
        kwargs: Any,
        expected_types: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        signature = inspect.signature(func)
        bound = signature.bind_partial(*args, **kwargs)
        entries = []
        expected_types = expected_types or {}
        for name, value in bound.arguments.items():
            expected = expected_types.get(name)
            expected_name = None
            if expected is not None:
                expected_name = getattr(expected, "__name__", str(expected))
            passed_name = type(value).__name__
            entries.append(
                {
                    "name": name,
                    "passed_type": passed_name,
                    "expected_type": expected_name if expected_name and expected_name != passed_name else None,
                    "value_preview": self._preview(value),
                }
            )
        return {"enabled": True, "items": entries}

    def _record_allowed(self, record: Dict[str, Any]) -> bool:
        if not _level_allowed(record["level"], self._config.get("level", "INFO")):
            return False

        omit = self._config.get("omit", {})
        source = record.get("source", {})

        module_name = source.get("module") or ""
        class_name = source.get("class") or ""
        method_name = source.get("function") or ""

        if module_name in set(omit.get("modules", [])):
            return False
        if class_name in set(omit.get("classes", [])):
            return False
        if method_name in set(omit.get("methods", [])):
            return False

        for pattern in omit.get("patterns", []):
            if fnmatch.fnmatch(record.get("event_name", ""), pattern):
                return False

        filters = self._config.get("filters", {})
        required = set(filters.get("required", []))
        if required and not required.issubset(set(record.get("tags", []))):
            return False

        optional = set(filters.get("optional", []))
        if optional and optional.isdisjoint(set(record.get("tags", []))):
            return False

        events = filters.get("events", {})
        if any(events.get(key) for key in ("exact", "wildcard", "regex")):
            if not _match_any(
                record.get("event_name", ""),
                exact=events.get("exact", []),
                wildcard=events.get("wildcard", []),
                regex=events.get("regex", []),
            ):
                return False

        tag_filters = filters.get("tags", {})
        if any(tag_filters.get(key) for key in ("exact", "wildcard", "regex")):
            matches = any(
                _match_any(tag, exact=tag_filters.get("exact", []), wildcard=tag_filters.get("wildcard", []), regex=tag_filters.get("regex", []))
                for tag in record.get("tags", [])
            )
            if not matches:
                return False

        return True

    def _apply_redaction(self, record: Dict[str, Any]) -> None:
        redact = self._config.get("redact", {})
        redact_keys = {item.lower() for item in redact.get("keys", [])}
        redact_patterns = redact.get("patterns", [])

        def sanitize_key(key: str, value: Any) -> Any:
            lowered = key.lower()
            if lowered in redact_keys:
                return "<redacted>"
            for pattern in redact_patterns:
                try:
                    if re.search(pattern, key):
                        return "<redacted>"
                except re.error:
                    continue
            return value

        def sanitize(value: Any) -> Any:
            if isinstance(value, dict):
                return {k: sanitize(sanitize_key(str(k), v)) for k, v in value.items()}
            if isinstance(value, list):
                return [sanitize(item) for item in value]
            return value

        sanitized = sanitize(record)
        record.clear()
        record.update(sanitized)

    def _route(self, record: Dict[str, Any]) -> None:
        sinks_cfg = self._config.get("sinks", {})
        targets = []

        console_cfg = sinks_cfg.get("console", {})
        if console_cfg.get("enabled", False) and _level_allowed(record["level"], console_cfg.get("level", "INFO")):
            targets.append("console")
            self._console_sink(record, as_json=bool(console_cfg.get("json", False)))

        file_cfg = sinks_cfg.get("file", {})
        if file_cfg.get("enabled", False) and _level_allowed(record["level"], file_cfg.get("level", "DEBUG")):
            if self._file_sink(record, file_cfg):
                targets.append("file")

        for name, sink in list(self._custom_sinks.items()):
            if not sink.get("enabled", True):
                continue
            if not _level_allowed(record["level"], sink.get("level", "INFO")):
                continue
            targets.append(f"custom:{name}")
            with self._suppressed_logging():
                sink["callable"](record)

        record["routing"]["targets"] = targets

    def _console_sink(self, record: Dict[str, Any], *, as_json: bool) -> None:
        with self._suppressed_logging():
            if as_json:
                print(json.dumps(record, ensure_ascii=False, default=str))
            else:
                print(
                    f"[{record['timestamp']}] {record['level']} {record['event_name']} "
                    f"({record.get('operation')}) - {record.get('message')}"
                )

    def _file_sink(self, record: Dict[str, Any], file_cfg: Dict[str, Any]) -> bool:
        path = Path(file_cfg.get("path", "logs/framework.log"))
        if not path.is_absolute():
            path = self.workspace_root / path
        path.parent.mkdir(parents=True, exist_ok=True)

        as_json = bool(file_cfg.get("json", True))
        line = (
            json.dumps(record, ensure_ascii=False, default=str)
            if as_json
            else f"[{record['timestamp']}] {record['level']} {record['event_name']} {record.get('message')}"
        )

        retry_cfg = file_cfg.get("retry", {})
        max_attempts = max(1, int(retry_cfg.get("max_attempts", 1)))
        backoff_ms = max(0, int(retry_cfg.get("initial_backoff_ms", 0)))
        multiplier = max(1.0, float(retry_cfg.get("multiplier", 2.0)))
        max_backoff_ms = max(0, int(retry_cfg.get("max_backoff_ms", 250)))

        with self._suppressed_logging():
            last_error: Optional[OSError] = None
            current_backoff = backoff_ms
            for attempt in range(1, max_attempts + 1):
                try:
                    with path.open("a", encoding="utf-8") as handle:
                        handle.write(line + os.linesep)
                    return True
                except OSError as exc:
                    last_error = exc
                    if attempt >= max_attempts:
                        break
                    if current_backoff > 0:
                        time.sleep(current_backoff / 1000.0)
                        current_backoff = min(int(current_backoff * multiplier), max_backoff_ms)

            # Rotation/permissions/transient FS errors must not break app execution.
            error_name = type(last_error).__name__ if last_error else "OSError"
            record["routing"]["drop_reason"] = f"file_sink_error:{error_name}:attempts={max_attempts}"
            return False

    def _emit_log_event(self, record: Dict[str, Any]) -> None:
        with self._suppressed_logging():
            try:
                self.event_bus.emit(
                    "log_record",
                    payload=record,
                    path="logs/runtime",
                    source="logging_system",
                    meta={"kind": "log"},
                )
            except Exception:
                pass

    @contextlib.contextmanager
    def _suppressed_logging(self):
        current = int(_log_suppression_depth_var.get() or 0)
        token = _log_suppression_depth_var.set(current + 1)
        try:
            yield
        finally:
            _log_suppression_depth_var.reset(token)

    def _preview(self, value: Any, max_len: int = 120) -> Any:
        if isinstance(value, (dict, list, tuple, set)):
            text = repr(value)
            return text if len(text) <= max_len else text[: max_len - 3] + "..."
        if isinstance(value, str):
            return value if len(value) <= max_len else value[: max_len - 3] + "..."
        return value


__all__ = ["LoggingManager", "default_logging_config"]
