import copy
import json
import logging
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

try:
    from .logging_system import default_logging_config
except ImportError:
    from logging_system import default_logging_config


class ConfigDefaults:
    
    @staticmethod
    def empty_dict():
        return {}

    @staticmethod
    def empty_list():
        return []


class ConfigManager:
    """A reusable configuration manager for layered defaults + user overrides + persistence."""

    def __init__(
        self,
        workspace_root: Optional[Path | str] = None,
        config_filename: str = "config.json",
        defaults_filename: str = "defaults.json",
        log: Optional[logging.Logger] = None,
    ):
        self.workspace_root = Path(workspace_root).resolve() if workspace_root else Path.cwd()
        self.config_filename = config_filename
        self.defaults_filename = defaults_filename
        self.logger = log or logging.getLogger("shared_framework.config")
        self.data: Dict[str, Any] = {}
        self._path_cache: Dict[str, Path] = {}

    @property
    def config_path(self) -> Path:
        return self.workspace_root / self.config_filename

    @property
    def defaults_path(self) -> Path:
        return self.workspace_root / self.defaults_filename

    def _read_json(self, path: Path, fallback: Any = None):
        if not path.exists():
            return copy.deepcopy(fallback)
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data
        except (json.JSONDecodeError, OSError):
            self.logger.warning("Failed to read JSON config from %s; falling back to defaults.", path)
            return copy.deepcopy(fallback)

    def _write_json(self, path: Path, data: Any):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.write("\n")

    def _deep_merge(self, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        merged = copy.deepcopy(base)
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = self._deep_merge(merged[key], value)
            else:
                merged[key] = copy.deepcopy(value)
        return merged

    def ensure_defaults(self, defaults: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        final_defaults = copy.deepcopy(defaults or {})
        default_file_data = self._read_json(self.defaults_path, {})
        if default_file_data:
            final_defaults = self._deep_merge(default_file_data, final_defaults)
        if not isinstance(final_defaults, dict):
            final_defaults = {}
        if "logging" not in final_defaults:
            final_defaults["logging"] = default_logging_config()
        if "paths" not in final_defaults:
            final_defaults["paths"] = {}
        if "meta" not in final_defaults:
            final_defaults["meta"] = {"tags": [], "annotations": {}}
        self.data = self._deep_merge(final_defaults, self.data)
        return self.data

    def load(self, defaults: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        file_data = self._read_json(self.config_path, {})
        if not isinstance(file_data, dict):
            file_data = {}
        self.data = self._deep_merge(self.ensure_defaults(defaults), file_data)
        return self.data

    def save(self, data: Optional[Dict[str, Any]] = None):
        payload = self._deep_merge(self.data, data or {})
        self.data = payload
        self._write_json(self.config_path, payload)
        return payload

    def get(self, key: str, default: Any = None):
        return self.data.get(key, default)

    def set(self, key: str, value: Any):
        self.data[key] = value
        return value

    def register_path(self, name: str, path: str | Path):
        if "paths" not in self.data:
            self.data["paths"] = {}
        self.data["paths"][name] = str(Path(path))
        return self.data["paths"][name]

    def resolve_path(self, name: str, fallback: Optional[str | Path] = None) -> Path:
        paths = self.data.get("paths", {})
        value = paths.get(name) if isinstance(paths, dict) else None
        if value is None and fallback is not None:
            value = fallback
        if value is None:
            raise KeyError(f"Unknown path key: {name}")
        return Path(value)

    def tag(self, *tags: str):
        if "meta" not in self.data:
            self.data["meta"] = {"tags": [], "annotations": {}}
        for tag in tags:
            if tag not in self.data["meta"]["tags"]:
                self.data["meta"]["tags"].append(tag)
        return self.data["meta"]["tags"]

    def annotate(self, key: str, value: Any):
        if "meta" not in self.data:
            self.data["meta"] = {"tags": [], "annotations": {}}
        self.data["meta"]["annotations"][key] = value
        return value


__all__ = ["ConfigManager", "ConfigDefaults"]
