import logging
import json
from pathlib import Path
from typing import Optional

from .config_manager import ConfigManager
from .events import EventBus
from .json_shape import build_merged_shape, build_shape
from .meta import PathRegistry, SearchIndex, TagRegistry
from .metadata import MetaTagEngine
from .logging_system import LoggingManager
from .observable import ObservableDict
from .pathing import PathEngine
from .regex_builder import regex_from_examples, synthesize_regex
from .registry import RuntimeRegistry


class SharedFramework:
    """A single shared runtime combining state, config, meta tagging, searching, and pathing."""

    def __init__(
        self,
        workspace_root: Optional[str | Path] = None,
        config_filename: str = "config.json",
        defaults_filename: str = "defaults.json",
        logger: Optional[logging.Logger] = None,
    ):
        self.workspace_root = Path(workspace_root).resolve() if workspace_root else Path.cwd()
        self.logger = logger or logging.getLogger("shared_framework")
        self.state = ObservableDict()
        self.config = ConfigManager(self.workspace_root, config_filename=config_filename, defaults_filename=defaults_filename, log=self.logger)
        self.path_registry = PathRegistry(self.workspace_root)
        self.path_engine = PathEngine(self.workspace_root)
        self.search_index = SearchIndex()
        self.tag_registry = TagRegistry()
        self.meta_engine = MetaTagEngine(self.path_engine)
        self.event_bus = EventBus(self.path_engine, self.meta_engine)
        self.registry = RuntimeRegistry(self.path_engine, self.meta_engine, self.event_bus)
        self.logging_manager = LoggingManager(
            workspace_root=self.workspace_root,
            event_bus=self.event_bus,
        )
        self._state_log_listener = None

    def initialize(self, defaults=None):
        self.config.load(defaults)
        self.logging_manager.configure(overrides=self.config.data.get("logging", {}))
        self.path_registry.register("root", self.workspace_root)
        self.path_engine.register_file("root", self.workspace_root)
        self.state["workspace_root"] = str(self.workspace_root)
        self.state["config"] = self.config.data
        self.state["tags"] = self.tag_registry.as_dict()
        self.state["paths"] = {"root": str(self.workspace_root)}
        self.meta_engine.tag_path(self.workspace_root, "workspace_root", source="framework", weight=1.0)
        self.registry.register_object("workspace_root", self.workspace_root, kind="workspace", path="root", tags={"workspace_root", "path"}, source="framework")
        if self._state_log_listener is None:
            self._state_log_listener = self.state.add_listener(
                self.logging_manager.log_state_change,
                event_type=None,
                bubbles=True,
            )
        return self

    def register_tag(self, tag: str, **metadata):
        self.tag_registry.register(tag, **metadata)
        self.meta_engine.tag(self.state, tag, source="framework", **metadata)
        self.registry.register_object(tag, self.state, kind="tag", path="tags", tags={tag, "meta"}, source="framework", **metadata)
        self.state.setdefault("tags", {})
        self.state["tags"][tag] = self.tag_registry.as_dict().get(tag, {})
        return self.tag_registry.as_dict()[tag]

    def register_path(self, name: str, path: str | Path):
        resolved = self.path_registry.register(name, path)
        self.path_engine.register_file(name, resolved)
        self.state.setdefault("paths", {})
        self.state["paths"][name] = str(resolved)
        self.registry.register_object(name, resolved, kind="path", path=name, tags={"path", name}, source="framework")
        return resolved

    def index_search_text(self, key: str, text: str, **metadata):
        kind = metadata.pop("kind", "search_item")
        self.search_index.index(key, text, **metadata)
        self.meta_engine.tag(key, "search_index_entry", source="framework", value=text, **metadata)
        self.registry.register_object(key, text, kind=kind, path="search", tags={"search", "index"}, source="framework", **metadata)
        return self.search_index._items[key]

    def search(self, query: str, include_metadata: bool = False):
        return self.search_index.search(query, include_metadata=include_metadata)

    def synthesize_regex(self, example: str) -> str:
        pattern = synthesize_regex(example)
        self.event_bus.emit(
            "regex_synthesized",
            {"example": example, "pattern": pattern},
            path="tooling/regex",
            source=self,
            meta={"kind": "regex"},
        )
        return pattern

    def regex_from_examples(self, examples: list[str]) -> str:
        pattern = regex_from_examples(examples)
        self.event_bus.emit(
            "regex_synthesized_from_examples",
            {"examples": examples, "pattern": pattern},
            path="tooling/regex",
            source=self,
            meta={"kind": "regex"},
        )
        return pattern

    def build_json_shape(
        self,
        data,
        *,
        max_depth: int = 6,
        samples: int = 3,
        key_sample_limit: int = 3,
        depth_limits: dict[int, int] | None = None,
        path_limits: dict[str, int] | None = None,
        include_paths: list[str] | None = None,
    ):
        shape = build_shape(
            data,
            max_depth=max_depth,
            samples=samples,
            key_sample_limit=key_sample_limit,
            depth_limits=depth_limits,
            path_limits=path_limits,
            include_paths=include_paths,
        )
        self.event_bus.emit(
            "json_shape_built",
            {
                "max_depth": max_depth,
                "samples": samples,
                "key_sample_limit": key_sample_limit,
            },
            path="tooling/json_shape",
            source=self,
            meta={"kind": "json_shape"},
        )
        return shape

    def build_json_shape_from_file(
        self,
        json_path: str | Path,
        *,
        max_depth: int = 6,
        samples: int = 3,
        key_sample_limit: int = 3,
        depth_limits: dict[int, int] | None = None,
        path_limits: dict[str, int] | None = None,
        include_paths: list[str] | None = None,
    ):
        path = Path(json_path).resolve()
        data = json.loads(path.read_text(encoding="utf-8"))
        shape = self.build_json_shape(
            data,
            max_depth=max_depth,
            samples=samples,
            key_sample_limit=key_sample_limit,
            depth_limits=depth_limits,
            path_limits=path_limits,
            include_paths=include_paths,
        )
        self.registry.register_object(
            f"json_shape:file:{path.name}",
            {"path": str(path), "shape": shape},
            kind="json_shape",
            path="tooling/json_shape/file",
            tags={"json_shape", "file", "tooling"},
            source="framework",
        )
        return shape

    def build_merged_json_shape(
        self,
        folder: str | Path,
        *,
        pattern: str = "*.json",
        max_depth: int = 8,
        samples: int = 3,
        key_sample_limit: int = 3,
        depth_limits: dict[int, int] | None = None,
        path_limits: dict[str, int] | None = None,
        include_paths: list[str] | None = None,
        recursive: bool = True,
    ):
        path = Path(folder).resolve()
        merged_shape = build_merged_shape(
            path,
            pattern=pattern,
            max_depth=max_depth,
            samples=samples,
            key_sample_limit=key_sample_limit,
            depth_limits=depth_limits,
            path_limits=path_limits,
            include_paths=include_paths,
            recursive=recursive,
        )
        self.registry.register_object(
            f"json_shape:folder:{path.name}",
            {"folder": str(path), "pattern": pattern, "shape": merged_shape},
            kind="json_shape_merged",
            path="tooling/json_shape/folder",
            tags={"json_shape", "merge", "tooling"},
            source="framework",
        )
        self.event_bus.emit(
            "json_shape_merged",
            {
                "folder": str(path),
                "pattern": pattern,
                "files_scanned": merged_shape.get("_files_scanned", 0),
                "schema_consistent": merged_shape.get("_schema_consistent", False),
            },
            path="tooling/json_shape",
            source=self,
            meta={"kind": "json_shape"},
        )
        return merged_shape

    def save_config(self):
        self.state["config"] = self.config.data
        self.state["paths"] = {k: str(v) for k, v in self.path_registry._paths.items()}
        self.event_bus.emit("config_saved", {"config": self.config.data}, path="config", source=self)
        return self.config.save(self.config.data)

    def configure_logging(self, profile: str | None = None, level: str | None = None, **overrides):
        merged = self.logging_manager.configure(profile=profile, level=level, overrides=overrides or None)
        self.config.data["logging"] = merged
        self.state["config"] = self.config.data
        return merged

    def set_file_sink_retry_policy(
        self,
        *,
        max_attempts: int = 3,
        initial_backoff_ms: int = 25,
        multiplier: float = 2.0,
        max_backoff_ms: int = 250,
    ):
        policy = self.logging_manager.set_file_sink_retry_policy(
            max_attempts=max_attempts,
            initial_backoff_ms=initial_backoff_ms,
            multiplier=multiplier,
            max_backoff_ms=max_backoff_ms,
        )
        self.config.data["logging"] = self.logging_manager.get_config()
        self.state["config"] = self.config.data
        return policy

    def log_event(
        self,
        event_name: str,
        *,
        level: str = "INFO",
        message: str = "",
        tags: list[str] | None = None,
        categories: list[str] | None = None,
        data: dict | None = None,
        event_id: str | None = None,
        correlation_id: str | None = None,
        txn_id: str | None = None,
        context: dict | None = None,
    ) -> str:
        return self.logging_manager.emit(
            event_name=event_name,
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

    def subscribe(self, path, callback, **kwargs):
        return self.event_bus.subscribe(path, callback, **kwargs)

    def emit(self, event_name, payload=None, **kwargs):
        return self.event_bus.emit(event_name, payload=payload, **kwargs)

    def __getitem__(self, key):
        return self.state[key]

    def __setitem__(self, key, value):
        self.state[key] = value
        return value


__all__ = ["SharedFramework"]
