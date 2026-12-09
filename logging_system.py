from __future__ import annotations

import atexit
import contextlib
import contextvars
import errno
import functools
import fnmatch
import inspect
import json
import logging
import os
import queue
import re
import sys
import threading
import time
import traceback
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


@contextlib.contextmanager
def _process_file_lock(path: Path):
    with path.open("a+b") as lock_file:
        if os.name == "nt":
            import msvcrt

            lock_file.seek(0)
            if not lock_file.read(1):
                lock_file.write(b"\0")
                lock_file.flush()
            while True:
                try:
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    time.sleep(0.05)
            try:
                yield
            finally:
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


class _AsyncFileWriter:
    def __init__(self):
        self._pid = os.getpid()
        self._queue = queue.Queue()
        self._lock = threading.Lock()
        self._errors: List[Exception] = []
        self._closed = False
        self._thread = threading.Thread(target=self._run, name="framework-log-writer", daemon=True)
        self._thread.start()
        atexit.register(self._shutdown)

    def _shutdown(self):
        if os.getpid() == self._pid:
            self.close()

    def _check_process(self):
        if os.getpid() != self._pid:
            raise RuntimeError("Create a new LoggingManager after forking a process")

    def submit(self, path: Path, line: str, retry: Dict[str, Any]):
        self._check_process()
        with self._lock:
            if self._closed:
                raise RuntimeError("LoggingManager is closed")
            self._queue.put((path, line, dict(retry)))

    def _run(self):
        while True:
            item = self._queue.get()
            try:
                if item is None:
                    return
                path, line, retry = item
                self._write(path, line, retry)
            except Exception as exc:
                with self._lock:
                    self._errors.append(exc)
                print(f"Logging file sink failed: {exc}", file=sys.__stderr__)
            finally:
                self._queue.task_done()

    @staticmethod
    def _write(path: Path, line: str, retry: Dict[str, Any]):
        max_attempts = max(1, int(retry.get("max_attempts", 1)))
        backoff = max(0, int(retry.get("initial_backoff_ms", 0)))
        multiplier = max(1.0, float(retry.get("multiplier", 2.0)))
        max_backoff = max(0, int(retry.get("max_backoff_ms", 250)))
        for attempt in range(max_attempts):
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                lock_path = path.parent / f".{path.name}.lock"
                with _process_file_lock(lock_path):
                    with path.open("a", encoding="utf-8") as handle:
                        handle.write(line + os.linesep)
                return
            except OSError:
                if attempt + 1 == max_attempts:
                    raise
                if backoff:
                    time.sleep(backoff / 1000.0)
                    backoff = min(int(backoff * multiplier), max_backoff)

    def flush(self):
        self._check_process()
        self._queue.join()
        with self._lock:
            if self._errors:
                error = self._errors.pop(0)
                self._errors.clear()
                raise RuntimeError("One or more log file writes failed") from error

    def close(self):
        self._check_process()
        with self._lock:
            if not self._closed:
                self._closed = True
                self._queue.put(None)
        self._thread.join()
        atexit.unregister(self._shutdown)
        self.flush()


class _PythonLoggingHandler(logging.Handler):
    def __init__(self, manager: "LoggingManager"):
        super().__init__()
        self.manager = manager

    def emit(self, record: logging.LogRecord):
        if _log_suppression_depth_var.get():
            return
        if record.levelno >= logging.CRITICAL:
            level = "CRITICAL"
        elif record.levelno >= logging.ERROR:
            level = "ERROR"
        elif record.levelno >= logging.WARNING:
            level = "WARNING"
        elif record.levelno >= logging.INFO:
            level = "INFO"
        else:
            level = "DEBUG"
        error = None
        if record.exc_info:
            error = {"traceback": "".join(traceback.format_exception(*record.exc_info))}
        self.manager.emit(
            event_name=f"python.{record.name}",
            level=level,
            message=record.getMessage(),
            dispatcher="python_logging",
            source={"module": record.module, "function": record.funcName, "line": record.lineno},
            error_info=error,
        )


class _CapturedStream:
    def __init__(self, manager: "LoggingManager", stream: Any, name: str):
        self.manager = manager
        self.stream = stream
        self.name = name
        self._pending = ""
        self._lock = threading.RLock()

    def write(self, text: str):
        with self._lock:
            result = self.stream.write(text)
            if _log_suppression_depth_var.get() or not text:
                return result
            self._pending += text
            lines = self._pending.split("\n")
            self._pending = lines.pop()
            for line in lines:
                self._emit(line.rstrip("\r"))
            return result

    def _emit(self, line: str):
        if line:
            self.manager.emit(
                event_name=f"python.{self.name}",
                level="ERROR" if self.name == "stderr" else "INFO",
                message=line,
                dispatcher="standard_stream",
            )

    def flush(self):
        with self._lock:
            self.stream.flush()
            if self._pending and not _log_suppression_depth_var.get():
                line, self._pending = self._pending, ""
                self._emit(line)

    def __getattr__(self, name: str):
        return getattr(self.stream, name)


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
        self._buffer_lock = threading.RLock()
        self._writer_lock = threading.Lock()
        self._writer: Optional[_AsyncFileWriter] = None
        self._pid = os.getpid()
        self._closed = False
        self._logging_handlers: List[tuple[logging.Logger, logging.Handler, int, bool, list]] = []
        self._captured_streams: Dict[str, Any] = {}

    def get_config(self) -> Dict[str, Any]:
        return self._config

    def capture_python_logging(
        self,
        logger_names: Iterable[str] = ("", "uvicorn", "uvicorn.access"),
        *,
        level: int = logging.DEBUG,
        replace_handlers: bool = False,
    ) -> None:
        """Attach Python logging handlers, including Uvicorn's non-propagating loggers."""
        if os.getpid() != self._pid or self._closed:
            raise RuntimeError("LoggingManager is closed or belongs to another process")
        for name in dict.fromkeys(logger_names):
            logger = logging.getLogger(name)
            if any(item[0] is logger for item in self._logging_handlers):
                continue
            handler = _PythonLoggingHandler(self)
            previous_handlers = list(logger.handlers) if replace_handlers else []
            old_level, old_propagate = logger.level, logger.propagate
            for old_handler in previous_handlers:
                logger.removeHandler(old_handler)
            logger.setLevel(level)
            if name:
                logger.propagate = False
            logger.addHandler(handler)
            self._logging_handlers.append((logger, handler, old_level, old_propagate, previous_handlers))

    def capture_standard_streams(self, *, stdout: bool = True, stderr: bool = True) -> None:
        """Tee selected Python streams into the logger until close()."""
        if os.getpid() != self._pid or self._closed:
            raise RuntimeError("LoggingManager is closed or belongs to another process")
        for name, enabled in (("stdout", stdout), ("stderr", stderr)):
            if enabled and name not in self._captured_streams:
                captured = _CapturedStream(self, getattr(sys, name), name)
                self._captured_streams[name] = captured
                setattr(sys, name, captured)

    def flush(self) -> None:
        """Wait for queued file writes and raise if any failed."""
        if os.getpid() != self._pid:
            raise RuntimeError("Create a new LoggingManager after forking a process")
        for stream in self._captured_streams.values():
            stream.flush()
        with self._writer_lock:
            writer = self._writer
        if writer is not None:
            writer.flush()

    def close(self) -> None:
        """Restore capture hooks, drain the writer, and report file errors."""
        if os.getpid() != self._pid:
            raise RuntimeError("Create a new LoggingManager after forking a process")
        for name, stream in list(self._captured_streams.items()):
            stream.flush()
            if getattr(sys, name) is stream:
                setattr(sys, name, stream.stream)
        self._captured_streams.clear()
        for logger, handler, level, propagate, old_handlers in self._logging_handlers:
            logger.removeHandler(handler)
            logger.setLevel(level)
            logger.propagate = propagate
            for old_handler in old_handlers:
                logger.addHandler(old_handler)
        self._logging_handlers.clear()
        with self._writer_lock:
            self._closed = True
            writer = self._writer
        if writer is not None:
            writer.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, exc_traceback):
        self.close()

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
        with self._buffer_lock:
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
        if os.getpid() != self._pid:
            raise RuntimeError("Create a new LoggingManager after forking a process")
        if self._closed:
            raise RuntimeError("LoggingManager is closed")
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
            with self._buffer_lock:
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
        """Log calls to a function, method, or class initializer."""

        def decorator(target: Callable):
            is_class = inspect.isclass(target)
            wrapped = target.__init__ if is_class else target
            func_name = f"{target.__module__}.{target.__qualname__}"
            event_label = event_name or f"call.{target.__name__}"

            if inspect.iscoroutinefunction(wrapped):

                @functools.wraps(wrapped)
                async def async_wrapper(*args: Any, **kwargs: Any):
                    return await self._invoke_logged_async(
                        wrapped,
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

            @functools.wraps(wrapped)
            def sync_wrapper(*args: Any, **kwargs: Any):
                return self._invoke_logged_sync(
                    wrapped,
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

            if is_class:
                target.__init__ = sync_wrapper
                return target
            return sync_wrapper

        return decorator(func) if func is not None else decorator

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
            record["routing"]["targets"] = targets + ["file"]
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
        date = record["timestamp"][:10].replace("-", "_")
        path = path.with_name(f"{date}_{path.stem}.log")

        as_json = bool(file_cfg.get("json", True))
        line = (
            json.dumps(record, ensure_ascii=False, default=str)
            if as_json
            else f"[{record['timestamp']}] {record['level']} {record['event_name']} {record.get('message')}"
        )

        if os.getpid() != self._pid:
            raise RuntimeError("Create a new LoggingManager after forking a process")
        with self._writer_lock:
            if self._closed:
                raise RuntimeError("LoggingManager is closed")
            if self._writer is None:
                self._writer = _AsyncFileWriter()
            self._writer.submit(path, line, file_cfg.get("retry", {}))
        return True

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
